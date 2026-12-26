"""Sign in with Google (through Firebase) for the web app and the desktop app.
The browser signs in to Google with the Firebase SDK and hands us the ID token; src/firebase_id.py checks it. A Google sign-in only works for
an account whose owner linked that Google account while signed in (with the password). Any two-step sign-in the account has still applies.
The desktop shows no Google window: it opens the browser with a short code, the page approves the code, and the desktop collects the result."""
import json
import os
import secrets

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, model_validator

from .. import auth, db, firebase_id, mailer, two_step_reset
from ..errors import ApiError
from .app_auth import Password, app_step
from .auth_routes import email_step, second_step
from .deps import Depends, Ctx, audit, read_ctx, reply, svc, throttle, write_ctx

r = APIRouter(prefix="/api")
DEVICE_MINUTES = 5
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I: the code is read off a screen


def _on():
    if not firebase_id.project():
        raise ApiError(404, "not_enabled", "Google sign-in is not switched on for this server.")


def _who(id_token: str) -> dict:
    try:
        return firebase_id.verify(id_token)
    except firebase_id.BadToken:
        raise ApiError(401, "bad_google_token", "Google did not accept that sign-in. Try again.") from None


@r.get("/auth/google")
def public_config():
    """What the sign-in page needs to show the Google button: nothing secret (a Firebase web config is public by design)."""
    on = bool(firebase_id.project())
    try:
        web = json.loads(os.environ.get("FIREBASE_WEB_CONFIG", "") or "{}") if on else {}
    except ValueError:
        web = {}
    return {"enabled": on and bool(web.get("apiKey")), "web": web if on else {}}


# ---------------------------------------------------------------- link and unlink (signed in, with the password)
class LinkIn(Password):
    id_token: str = Field(min_length=20, max_length=4000)


@r.get("/me/google")
def state(ctx: Ctx = Depends(read_ctx)):
    row = ctx.conn.execute("select email from google_links where user_id=%s", (ctx.user_id,)).fetchone()
    return reply(ctx, {"available": bool(firebase_id.project()), "linked": bool(row), "email": row and row["email"]})


@r.post("/me/google/link")
def link(body: LinkIn, ctx: Ctx = Depends(write_ctx)):
    from .auth_routes import _check_password
    _on()
    _check_password(ctx, body.password)
    g = _who(body.id_token)
    if ctx.conn.execute("select 1 from google_links where google_sub=%s and tenant_id=%s and user_id <> %s", (g["sub"], ctx.tenant_id, ctx.user_id)).fetchone():
        raise ApiError(409, "already_linked", "That Google account is already linked to another person in this business.")
    ctx.conn.execute("""insert into google_links(tenant_id, user_id, google_sub, email) values (%s,%s,%s,%s)
                        on conflict (user_id) do update set google_sub = excluded.google_sub, email = excluded.email, created_at = now()""",
                     (ctx.tenant_id, ctx.user_id, g["sub"], g["email"]))
    audit(ctx, "users", ctx.user_id, "Google account linked")
    return reply(ctx, {"linked": True, "email": g["email"]})


@r.delete("/me/google")
def unlink(body: Password, ctx: Ctx = Depends(write_ctx)):
    from .auth_routes import _check_password
    _check_password(ctx, body.password)
    ctx.conn.execute("delete from google_links where user_id=%s", (ctx.user_id,))
    audit(ctx, "users", ctx.user_id, "Google account unlinked")
    return reply(ctx, {"linked": False})


# ---------------------------------------------------------------- the desktop's way in
@r.post("/login/google/device")
def device_start(request: Request):
    _on()
    throttle(f"google-device:{auth.client_ip(request)}", 10, 600, "Too many sign-in attempts. Wait a few minutes and try again.")
    code, secret = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8)), secrets.token_urlsafe(24)
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        c.execute("delete from google_device_logins where expires_at < now() - interval '1 hour'")
        c.execute("insert into google_device_logins(code_hash, secret_hash, expires_at) values (%s,%s, now() + %s * interval '1 minute')",
                  (auth.token_hash(code), auth.token_hash(secret), DEVICE_MINUTES))
    return {"code": code, "secret": secret, "minutes": DEVICE_MINUTES}


class Approve(BaseModel, extra="forbid"):
    code: str = Field(min_length=8, max_length=12)
    id_token: str = Field(min_length=20, max_length=4000)


@r.post("/login/google/device/approve")
def device_approve(body: Approve, request: Request):
    """Called by the web page after Google sign-in: ties the code to the one account linked to that Google account (not yet a session)."""
    _on()
    throttle(f"google-approve:{auth.client_ip(request)}", 20, 600, "Too many attempts. Wait a few minutes and try again.")
    g = _who(body.id_token)
    code = body.code.strip().upper().replace("-", "").replace(" ", "")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        users = c.execute("select u.id from google_links l join users u on u.id = l.user_id where l.google_sub=%s and u.active", (g["sub"],)).fetchall()
        row = c.execute("select id, status, expires_at < now() as expired from google_device_logins where code_hash=%s for update", (auth.token_hash(code),)).fetchone()
        if not row or row["status"] != "pending" or row["expired"]:
            raise ApiError(404, "not_found", "That code is wrong or has run out. Start again in the app.")
        if len(users) != 1:  # none linked, or the same Google account in several businesses (use the password and pick one)
            raise ApiError(403, "google_not_linked" if not users else "choose_business",
                           "This Google account is not linked to a LARIS user. Sign in with your password, then link it under Account." if not users
                           else "This Google account is linked to more than one business. Sign in to the app with your password instead.")
        c.execute("update google_device_logins set status='approved', user_id=%s where id=%s", (users[0]["id"], row["id"]))
    return {"ok": True}


# ---------------------------------------------------------------- sign in
class GoogleLogin(BaseModel, extra="forbid"):
    id_token: str | None = Field(None, min_length=20, max_length=4000)  # the web page
    code: str | None = Field(None, max_length=20)                        # two-step sign-in: authenticator or recovery code (or the e-mailed one)
    business_id: str | None = None
    secret: str | None = Field(None, min_length=10, max_length=100)    # the desktop: the secret of an approved device code
    device: str | None = Field(None, max_length=12)

    @model_validator(mode="after")
    def one_way(self):
        if (self.id_token is None) == (self.secret is None) or (self.secret is not None) != (self.device is not None):
            raise ValueError("send an id_token, or a device code with its secret")
        return self


@r.post("/login/google")
def login(body: GoogleLogin, request: Request):
    _on()
    ip = auth.client_ip(request)
    key = f"google|{ip}"
    throttle(f"google-login:{ip}", 20, 600, "Too many sign-in attempts. Wait a few minutes and try again.")
    sub = _who(body.id_token)["sub"] if body.id_token else None
    wait = None
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        if sub:
            cands = c.execute("""select u.id, u.name, u.username, u.role, t.id as tenant_id, coalesce(t.display_name, t.name) as business from google_links l
                                 join users u on u.id = l.user_id join tenants t on t.id = u.tenant_id
                                 where l.google_sub=%s and u.active and (%s::uuid is null or u.tenant_id = %s::uuid) order by t.name, u.id limit 5""",
                              (sub, body.business_id, body.business_id)).fetchall()
            ticket = None
        else:
            ticket = c.execute("""select d.id, d.status, u.id as user_id, u.name, u.username, u.role, u.tenant_id from google_device_logins d join users u on u.id = d.user_id
                                  where d.code_hash=%s and d.secret_hash=%s and d.status = 'approved' and d.expires_at > now() and u.active for update of d""",
                               (auth.token_hash((body.device or "").strip().upper()), auth.token_hash(body.secret))).fetchone()
            if ticket is None:
                waiting = c.execute("select 1 from google_device_logins where code_hash=%s and secret_hash=%s and status='pending' and expires_at > now()",
                                    (auth.token_hash((body.device or "").strip().upper()), auth.token_hash(body.secret))).fetchone()
                if waiting:
                    return {"status": "pending"}
                raise ApiError(404, "not_found", "That sign-in request is gone. Start again.")
            cands = [{"id": ticket["user_id"], "name": ticket["name"], "username": ticket["username"], "role": ticket["role"], "tenant_id": ticket["tenant_id"]}]
        if not cands:
            raise ApiError(401, "google_not_linked", "This Google account is not linked to a LARIS user. Sign in with your password, then link it under Account.")
        if len(cands) > 1:
            raise ApiError(409, "choose_business", "Choose which business to sign in to",
                           businesses=[{"id": str(u["tenant_id"]), "name": u["business"]} for u in cands])
        u = cands[0]
        account = f"google:{u['id']}"  # wrong second-step codes lock this route too, per address and per person
        if auth.throttled(key, ip, account):
            raise ApiError(429, "too_many_attempts", "Too many failed sign-ins. Wait a few minutes and try again.")
        two_step_reset.due(c, u["id"])
        second_step(c, u["id"], body.code, key, ip, account)
        wait = app_step(c, u["id"], request, body.code, key, ip, account) or email_step(c, u["id"], body.code, key, ip, account)
        if not wait:
            if ticket:
                c.execute("update google_device_logins set status='used' where id=%s", (ticket["id"],))
            tok, exp = auth.new_session(c, u["id"], request.headers.get("user-agent", ""))
    if wait:
        if wait.get("send"):
            svc(request).mail(wait["send"][0], *mailer.login_code_mail(*wait["send"][1:]), category="login-code")
        raise wait["error"]
    return {"status": "approved", "token": tok, "expires_at": exp.isoformat(), "username": u["username"], "user": {"id": str(u["id"]), "name": u["name"], "role": u["role"]}}
