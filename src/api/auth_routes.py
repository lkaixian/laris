"""Login, logout, password change and (owner) user management."""
import base64
import io
import os
import secrets
import time
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from .. import auth, db, duitnow, mailer, ocr, own, stores, tgbots, totp, two_step_reset
from .. import license as lic
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, svc, throttle, write_ctx
from .app_auth import challenge
from .roles import find_role
from .signup import _issue, _redeem

r = APIRouter(prefix="/api")
USERNAME = r"^[A-Za-z0-9._-]{3,40}$"
USER = """select u.id, u.name, u.username, u.role, u.role_id, r.key as role_key, r.name as role_name, u.active, u.photo"""
FROM = " from users u left join roles r on r.id = u.role_id"  # users.role is the class (owner|staff); role_key / role_name the role itself


def pick_role(ctx: Ctx, role_id, key):
    """The role row of this tenant named by role_id or by key (an old client sends owner / staff as `role`)."""
    if (role_id is None) == (key is None):
        raise ApiError(422, "role_needed", "send exactly one of role_id or role")
    row = find_role(ctx.conn, ctx.tenant_id, role_id, key)
    if not row:
        raise ApiError(422, "unknown_role", "no such role")
    return row


def _bearer_hash(request: Request) -> str:
    got = request.headers.get("authorization", "")
    return auth.token_hash(got[7:]) if got.startswith("Bearer ") else ""


@r.get("/auth/config")
def config():
    st = stores.here()
    if st:  # a business with a database of its own; after a restart it is shut until somebody signs in, and the page still has to open
        return {"login_required": True, "business": own.business() if st.key else {"name": st.name, "logo_url": None}, "locked": st.key is None,
                "front_door": (os.environ.get("APP_PUBLIC_URL") or "").rstrip("/")}
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        need = {"login_required": not auth.header_mode_allowed(c)}
    if stores.domain():
        need["stores"] = True
    return need | {"business": own.business()} if own.own() else need


Way = Literal["app", "totp", "email"]


class Login(BaseModel, extra="forbid"):
    username: str = Field(min_length=1)  # a user name or an email (up to 254); longer or odd input is just a non-match (401), never a 422
    password: str = Field(min_length=1, max_length=200)
    business_id: UUID | None = None  # an email with accounts in several businesses: which one to sign in to
    code: str | None = Field(None, max_length=20)  # two-step sign-in: a code of any way that is on, or a recovery code
    use: Way | None = None  # which way to ask, when several are on


@r.post("/login")
def login(body: Login, request: Request, bg: BackgroundTasks):
    who = body.username[:255]  # (the request body size is capped elsewhere)
    name, ip = who.lower(), auth.caller(request)
    key = f"{name}|{ip}"  # locked per address, so a stranger's wrong guesses do not lock the owner out; `name` carries a higher ceiling
    locked = ApiError(429, "too_many_attempts", "Too many failed sign-ins. Wait a few minutes and try again.")
    if auth.throttled(key, ip, name):
        raise locked
    stores.knock(who, body.password)
    if (st := stores.here()) and st.key is None:
        auth.failed(key, ip, name)
        raise ApiError(401, "store_locked", "Wrong user name or password, or this account has not signed in at this address before. LARIS was restarted, so the first sign-in has to be "
                       "by someone who has. The owner's recovery code works too.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        cands = c.execute("""select u.id, u.name, u.role, u.password_hash, u.username, u.email, t.id as tenant_id, coalesce(t.display_name, t.name) as business
                             from users u join tenants t on t.id = u.tenant_id
                             where u.active and (lower(u.username) = lower(%s) or (lower(u.email) = lower(%s) and u.email_verified_at is not null))
                               and (%s::uuid is null or u.tenant_id = %s) order by t.name, u.id limit 5""",
                          (who, who, body.business_id, body.business_id)).fetchall()  # an email works as the user name
        if not cands:
            auth.verify_password(body.password, None)  # one dummy scrypt: timing does not reveal unknown accounts
        good = [u for u in cands if auth.verify_password(body.password, u["password_hash"])]
        if auth.throttled(key, ip, name):  # attempts sent together all passed the check above: those that failed while this one hashed count
            raise locked
        if not good:
            auth.failed(key, ip, name)
            raise ApiError(401, "bad_credentials", "Wrong username or password.")
        if len(good) > 1:  # a correct password for several businesses: nothing is signed in, and it is not a failure
            raise ApiError(409, "choose_business", "Choose which business to sign in to",
                           businesses=[{"id": str(u["tenant_id"]), "name": u["business"]} for u in good])
        u = good[0]
        two_step_reset.due(c, u["id"])
        wait = second_step(c, u["id"], request, body.code, body.use, key, ip, name)  # recorded (code issued, wrong tries counted) before the error below is raised
        if not wait:
            auth.cleared(key)
            if auth.needs_rehash(u["password_hash"]):  # weaker scrypt parameters than today's: upgrade now that we hold the plaintext
                c.execute("update users set password_hash=%s where id=%s", (auth.hash_password(body.password), u["id"]))
            tok, exp = auth.new_session(c, u["id"], request)
    if wait:  # outside the transaction, so the code and the counted tries are kept
        if wait.get("send"):
            # sent now, not as a background task: those are dropped when the answer is an error, and this one is
            svc(request).mail(wait["send"][0], *mailer.login_code_mail(*wait["send"][1:]), category="login-code")
        raise wait["error"]
    if st:
        bg.add_task(stores.hold_password, (u["username"], u["email"]), body.password)
        bg.add_task(stores.hold_token, tok)
    return {"token": tok, "expires_at": exp.isoformat(), "user": {"id": str(u["id"]), "name": u["name"], "role": u["role"]}}


@r.post("/logout")
def logout(request: Request):
    got = request.headers.get("authorization", "")
    if got.startswith("Bearer "):
        with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
            c.execute("delete from sessions where token_sha256 = %s", (auth.token_hash(got[7:]),))
    return {"ok": True}


class Language(BaseModel, extra="forbid"):
    language: Literal["en", "ms", "zh", "ta"]


@r.put("/me/language")
def set_language(body: Language, ctx: Ctx = Depends(write_ctx)):
    ctx.conn.execute("update users set language=%s where id=%s", (body.language, ctx.user_id))
    return reply(ctx, {"language": body.language})


class Picture(BaseModel, extra="forbid"):
    photo: str | None = Field(max_length=2_800_000)  # a data URL; null takes it away


@r.put("/me/photo")
def set_photo(body: Picture, ctx: Ctx = Depends(write_ctx)):
    """One's own picture, drawn again as a small square: whatever else was in the file (a phone's location) is gone."""
    from PIL import Image, ImageOps
    from .routes import logo_ok  # local: routes imports this module's neighbours
    url = None
    if body.photo:
        data = base64.b64decode(logo_ok(body.photo, 2_000_000, "picture").partition(",")[2])
        try:
            im = ocr.open_picture(data)
            im = ImageOps.fit(ImageOps.exif_transpose(im).convert("RGBA"), (192, 192))
            flat = Image.new("RGB", im.size, "white")
            flat.paste(im, mask=im.getchannel("A"))
            out = io.BytesIO()
            flat.save(out, "JPEG", quality=82)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise ApiError(415, "unsupported_media", "send a PNG, JPEG or WebP picture") from None
        url = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
    ctx.conn.execute("update users set photo=%s where id=%s", (url, ctx.user_id))
    return reply(ctx, {"photo": url})


class NewPassword(BaseModel, extra="forbid"):
    current: str = Field(min_length=1, max_length=200)
    new: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


@r.post("/me/password")
def change_password(body: NewPassword, request: Request, ctx: Ctx = Depends(write_ctx)):
    key = f"pw:{ctx.user_id}"
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong passwords. Wait a few minutes and try again.")
    row = ctx.conn.execute("select username, email, password_hash from users where id=%s", (ctx.user_id,)).fetchone()
    if not auth.verify_password(body.current, row["password_hash"]):
        auth.failed(key)
        raise ApiError(403, "bad_credentials", "Current password is wrong.")
    auth.cleared(key)
    if why := auth.weak_password(body.new, row["username"]):
        raise ApiError(422, "weak_password", why)
    must_confirm(ctx, request)
    ctx.conn.execute("update users set password_hash=%s where id=%s", (auth.hash_password(body.new), ctx.user_id))
    auth.forget_unproven(ctx.conn, ctx.user_id)
    auth.revoke_credentials(ctx.conn, ctx.user_id, _bearer_hash(request))  # API token dies, other devices sign in again
    audit(ctx, "users", ctx.user_id, "password changed")
    stores.hold_password((row["username"], row["email"]), body.new)
    return reply(ctx, {"ok": True})


# ---- own sessions (devices)
@r.get("/me/sessions")
def my_sessions(request: Request, ctx: Ctx = Depends(read_ctx)):
    """One entry for each browser, however many of its tabs are signed in (`tabs`); a program or phone has one sign-in each."""
    return reply(ctx, ctx.conn.execute(
        """select (array_agg(id order by token_sha256 = %(h)s desc, created_at desc))[1] as id, max(created_at) as created_at, max(last_seen_at) as last_seen_at,
                  (array_agg(user_agent order by created_at desc))[1] as user_agent, bool_or(token_sha256 = %(h)s) as current, count(*) as tabs
           from sessions where user_id=%(u)s and expires_at > now() group by coalesce(browser_sha256, id::text) order by 2 desc""", {"h": _bearer_hash(request), "u": ctx.user_id}).fetchall())


@r.post("/me/sessions/revoke-others")
def revoke_other_sessions(request: Request, ctx: Ctx = Depends(write_ctx)):
    n = ctx.conn.execute("delete from sessions where user_id=%s and token_sha256 <> %s", (ctx.user_id, _bearer_hash(request))).rowcount
    return reply(ctx, {"revoked": n})


@r.delete("/me/sessions/{sid}")
def revoke_session(sid: UUID, ctx: Ctx = Depends(write_ctx)):
    if not ctx.conn.execute("""delete from sessions where user_id=%(u)s and (id=%(s)s or browser_sha256 = (select browser_sha256 from sessions where id=%(s)s and user_id=%(u)s))""",
                            {"s": sid, "u": ctx.user_id}).rowcount:  # every tab of that browser
        raise ApiError(404, "not_found", "session not found")
    return reply(ctx, {"ok": True})


# ---- owner: manage accounts
@r.get("/users")
def users(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute(
        USER + """, u.password_hash is not null as has_password,
                  (select count(distinct coalesce(s.browser_sha256, s.id::text)) from sessions s where s.user_id = u.id and s.expires_at > now()) as sessions,
                  coalesce(u.channel_handle, '') ~* '^\\s*(tg|telegram):' as telegram_linked"""
        + FROM + " where u.tenant_id=%s order by u.active desc, u.name", (ctx.tenant_id,)).fetchall())


class NewUser(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=80)
    username: str = Field(pattern=USERNAME)
    role: str | None = Field(None, pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")  # a role key
    role_id: UUID | None = None
    password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


@r.post("/users")
def create_user(body: NewUser, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("select 1 from tenants where id=%s for update", (ctx.tenant_id,))  # serialise seat checks per business
    lic.check_seat(ctx)
    if why := auth.weak_password(body.password, body.username):
        raise ApiError(422, "weak_password", why)
    role = pick_role(ctx, body.role_id, body.role)
    try:
        uid = ctx.conn.execute(  # the class (users.role) follows the role row, by trigger
            "insert into users(tenant_id, name, username, role, role_id, password_hash) values (%s,%s,%s,%s,%s,%s) returning id",
            (ctx.tenant_id, body.name, body.username, role["class"], role["id"], auth.hash_password(body.password))).fetchone()["id"]
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "username_taken", "That username is already taken.")
    audit(ctx, "users", uid, f"user created ({role['key']})")
    return reply(ctx, ctx.conn.execute(USER + FROM + " where u.id=%s", (uid,)).fetchone(), 201)


class EditUser(BaseModel, extra="forbid"):
    name: str | None = Field(None, min_length=1, max_length=80)
    role: str | None = Field(None, pattern=r"^[a-z0-9][a-z0-9-]{0,39}$")  # a role key
    role_id: UUID | None = None
    active: bool | None = None
    password: str | None = Field(None, min_length=auth.MIN_PASSWORD, max_length=200)


@r.post("/users/{uid}")
def edit_user(uid: UUID, body: EditUser, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    c = ctx.conn
    # Lock every active owner (in id order, so two edits cannot deadlock) before reading anything: two simultaneous demotions
    # then queue, and the second one sees the first one's result when it counts owners.
    owners = {o["id"] for o in c.execute("select id from users where tenant_id=%s and role='owner' and active order by id for update", (ctx.tenant_id,))}
    u = c.execute("select id, username, email, role, active from users where id=%s and tenant_id=%s for update", (uid, ctx.tenant_id)).fetchone()
    if not u:
        raise ApiError(404, "not_found", "user not found")
    sets = body.model_dump(exclude_unset=True)
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    if sets.get("active") and not u["active"]:
        c.execute("select 1 from tenants where id=%s for update", (ctx.tenant_id,))
        lic.check_seat(ctx)  # reactivating takes a seat too
    if sets.keys() & {"role", "role_id"}:
        sets["role_id"] = pick_role(ctx, sets.pop("role_id", None), sets.pop("role", None))["id"]  # users.role follows it, by trigger
        new_class = find_role(ctx.conn, ctx.tenant_id, sets["role_id"])["class"]
    loses_owner = u["role"] == "owner" and u["active"] and (("role_id" in sets and new_class != "owner") or sets.get("active") is False)
    if loses_owner and not owners - {uid}:
        raise ApiError(409, "last_owner", "There must be at least one active owner.")
    if "password" in sets:
        if why := auth.weak_password(sets["password"], u["username"]):
            raise ApiError(422, "weak_password", why)
        must_confirm(ctx, request)  # also one's own: otherwise this would be the way round POST /me/password
        stores.hold_password((sets.get("username", u["username"]), sets.get("email", u["email"])), sets["password"])
        sets["password_hash"] = auth.hash_password(sets.pop("password"))
    c.execute("update users set " + ", ".join(f"{k}=%({k})s" for k in sets) + " where id=%(id)s", {**sets, "id": uid})
    if "password_hash" in sets:
        auth.forget_unproven(c, uid)
    if sets.keys() & {"password_hash", "active", "role_id"}:
        auth.revoke_credentials(c, uid)  # API token and every session: force a fresh sign-in
    audit(ctx, "users", uid, "user changed: " + ",".join(sorted(k for k in sets if k != "password_hash")) + (", password" if "password_hash" in sets else ""))
    return reply(ctx, c.execute(USER + FROM + " where u.id=%s", (uid,)).fetchone())


# ---- two-step sign-in: what every method shares
def new_recovery(c, user_id) -> list[str]:
    """Eight codes, each good for one sign-in, shown once. They replace any older ones."""
    codes = [secrets.token_hex(5) for _ in range(8)]
    c.execute("update users set totp_recovery=%s where id=%s", ([auth.token_hash(x) for x in codes], user_id))
    return codes


def use_recovery(c, user_id, code: str) -> bool:
    h = auth.token_hash(code.strip().lower())
    return bool(c.execute("update users set totp_recovery=array_remove(totp_recovery, %s) where id=%s and %s = any(totp_recovery)", (h, user_id, h)).rowcount)


FRESH_MINUTES = 10


ON = "app_2fa or email_2fa or totp_secret_enc is not null"  # any way at all, in users


def any_on(c, user_id) -> bool:
    return c.execute(f"select {ON} as x from users where id=%s", (user_id,)).fetchone()["x"]


def code_ok(c, user_id, code: str) -> bool:
    """A code of any way that is on: the authenticator app, a live one we e-mailed, or a recovery code (used up). A wrong try counts against the
    e-mailed code, so callers commit before they raise."""
    u = c.execute("select totp_secret_enc, totp_last_step, email_2fa from users where id=%s for update", (user_id,)).fetchone()
    if u["totp_secret_enc"] and (step := totp.match(tgbots.decrypt(u["totp_secret_enc"]), code, time.time(), u["totp_last_step"])) is not None:
        c.execute("update users set totp_last_step=%s where id=%s", (step, user_id))
        return True
    return use_recovery(c, user_id, code) or bool(u["email_2fa"] and _redeem(c, [{"id": user_id}], "login", code.strip()))


def prove_again(ctx: Ctx, request: Request, code: str | None = None) -> None:
    """Before a change that would weaken two-step sign-in. The password is not enough (that is what the second step is for), so also: a sign-in
    of the last few minutes, which passed the second step, or a code. Nothing to prove while no method is on."""
    if not any_on(ctx.conn, ctx.user_id):
        return
    key = f"2fa:{ctx.user_id}"
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong codes. Wait a few minutes and try again.")
    if (code or "").strip():
        if code_ok(ctx.conn, ctx.user_id, code):
            return
        ctx.conn.commit()
        auth.failed(key)
        raise ApiError(403, "bad_code", "That code is not right.")
    if not ctx.conn.execute("select 1 from sessions where token_sha256=%s and user_id=%s and greatest(created_at, confirmed_at) > now() - %s * interval '1 minute'",
                            (_bearer_hash(request), ctx.user_id, FRESH_MINUTES)).fetchone():
        raise ApiError(403, "sign_in_again", f"To change this, type a recovery code, or sign out, sign in again and do it within {FRESH_MINUTES} minutes.")


def confirm_ways(c, user_id) -> tuple[list[str], dict]:
    """How this person can prove it is them, besides the password: every way of two-step sign-in that is on; without one a code to the proven address;
    without an address there is only the password."""
    u = c.execute("""select app_2fa, email_2fa, totp_secret_enc is not null as totp, case when email_verified_at is not null then lower(email) end as email, language, totp_recovery is not null as recovery
                     from users where id=%s""", (user_id,)).fetchone()
    on = [w for w, x in (("app", u["app_2fa"]), ("totp", u["totp"]), ("email", u["email_2fa"] and u["email"])) if x]
    return on or (["email"] if u["email"] else ["password"]), u


def must_confirm(ctx: Ctx, request: Request) -> None:
    """Before account details, bank details and the like change: this sign-in must have passed a second proof in the last minutes (src/api/account.py).
    A stolen session, even with the password, is not enough. The page asks and then sends the same change again."""
    h = _bearer_hash(request)
    s = h and ctx.conn.execute("select confirmed_at > now() - %s * interval '1 minute' as ok from sessions where token_sha256=%s and user_id=%s", (FRESH_MINUTES, h, ctx.user_id)).fetchone()
    if s and s["ok"]:
        return
    if not s:
        if h and ctx.conn.execute("select 1 from users where id=%s and token_sha256=%s", (ctx.user_id, h)).fetchone():
            raise ApiError(403, "session_needed", "An API token cannot change this. Sign in to LARIS and change it there.")
        return  # the demo without sign-in: there is nobody to ask
    ways, u = confirm_ways(ctx.conn, ctx.user_id)
    raise ApiError(403, "confirm_needed", "Confirm that it is you first. If this app does not ask you how, make this change on the LARIS website.",
                   methods=ways, recovery=u["recovery"], **({"to": mask(u["email"])} if "email" in ways else {}))


def switched_on(ctx: Ctx, request: Request, what: str) -> dict:
    """The answer after a way was switched on. The first one brings the recovery codes; a second one leaves the codes the person has already kept."""
    auth.revoke_credentials(ctx.conn, ctx.user_id, _bearer_hash(request))
    audit(ctx, "users", ctx.user_id, what + " switched on")
    have = ctx.conn.execute("select totp_recovery from users where id=%s", (ctx.user_id,)).fetchone()["totp_recovery"]
    return {"enabled": True, "recovery_codes": [] if have else new_recovery(ctx.conn, ctx.user_id)}


def switched_off(ctx: Ctx, what: str) -> dict:
    """After a way was switched off: the recovery codes go with the last one, which the owner may ask everybody to keep."""
    if not any_on(ctx.conn, ctx.user_id):
        if ctx.conn.execute("select two_step_required from tenants where id=%s", (ctx.tenant_id,)).fetchone()["two_step_required"]:
            raise ApiError(409, "two_step_required", "Your business asks for two-step sign-in. Switch another way on first, then this one off.")
        ctx.conn.execute("update users set totp_recovery=null where id=%s", (ctx.user_id,))
    audit(ctx, "users", ctx.user_id, what + " switched off")
    return {"enabled": False}


def mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def second_step(c, user_id, request: Request, code: str | None, use: str | None, key: str, ip: str, account: str | None = None) -> dict | None:
    """Call after the password is right. None when nothing (more) is needed; else {"error": ApiError, "send": (to, code, language)?}: returned, not
    raised, so the caller can commit the challenge, the issued code and the counted wrong tries first. Several ways can be on: `use` says which
    one to ask, else the strongest, and the error lists them all. A code of any of them will do."""
    u = c.execute("select app_2fa, email_2fa, email, language, tenant_id, totp_secret_enc is not null as totp from users where id=%s", (user_id,)).fetchone()
    ways = [w for w, on in (("app", u["app_2fa"]), ("totp", u["totp"]), ("email", u["email_2fa"] and u["email"])) if on]
    if not ways:
        return None
    if (code or "").strip():
        if code_ok(c, user_id, code):
            return None
        auth.failed(key, ip, account)
        return {"error": ApiError(401, "bad_code", "That code is not right or has expired.", methods=ways)}
    way = use if use in ways else ways[0]
    if way == "app":
        return {"error": challenge(c, user_id, u["tenant_id"], request, ways)}
    if way == "totp":
        return {"error": ApiError(401, "totp_required", "Enter the code from your authenticator app.", methods=ways)}
    throttle(f"login-code:{user_id}", 3, 600, "Too many codes asked for. Wait a few minutes and try again.")
    new = _issue(c, user_id, u["tenant_id"], "login")
    return {"send": (u["email"], new, u["language"]),
            "error": ApiError(401, "email_code_required", f"We e-mailed a code to {mask(u['email'])}. Enter it to sign in.", to=mask(u["email"]), methods=ways)}


class Password(BaseModel, extra="forbid"):
    password: str = Field(min_length=1, max_length=200)


class Proof(Password):
    code: str | None = Field(None, max_length=20)  # a code, when the sign-in is older than a few minutes


class Code(BaseModel, extra="forbid"):
    code: str = Field(min_length=6, max_length=20)


def _check_password(ctx: Ctx, password: str) -> dict:
    """A stolen session alone must not be able to change two-step sign-in."""
    key = f"2fa:{ctx.user_id}"
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong passwords. Wait a few minutes and try again.")
    u = ctx.conn.execute("select username, email, password_hash, totp_secret_enc from users where id=%s", (ctx.user_id,)).fetchone()
    if not auth.verify_password(password, u["password_hash"]):
        auth.failed(key)
        raise ApiError(403, "bad_credentials", "Password is wrong.")
    auth.cleared(key)
    return u


@r.get("/me/2fa")
def two_factor_state(ctx: Ctx = Depends(read_ctx)):
    u = ctx.conn.execute("""select totp_secret_enc is not null as enabled, coalesce(array_length(totp_recovery, 1), 0) as recovery_left,
                         email_2fa as email_enabled, app_2fa as app_enabled, (select two_step_required from tenants t where t.id = users.tenant_id) as required, email is not null and email_verified_at is not null as email_usable, email from users where id=%s""", (ctx.user_id,)).fetchone()
    return reply(ctx, {**u, "email": mask(u["email"]) if u["email"] else None})


@r.post("/me/2fa/setup")
def two_factor_setup(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    u = _check_password(ctx, body.password)
    if u["totp_secret_enc"]:
        raise ApiError(409, "already_on", "Two-step sign-in is already on. Switch it off first.")
    prove_again(ctx, request, body.code)  # another way is on: a new one must not be a way round it
    secret = totp.new_secret()
    ctx.conn.execute("update users set totp_pending_enc=%s where id=%s", (tgbots.encrypt(secret), ctx.user_id))
    return reply(ctx, {"secret": secret, "svg": duitnow.svg(totp.uri(secret, u["username"] or u["email"] or "account"))})


@r.post("/me/2fa/enable")
def two_factor_enable(body: Code, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Prove the app has the secret, then switch on. Returns recovery codes once; other devices and the API token are signed out."""
    key = f"2fa:{ctx.user_id}"
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong codes. Wait a few minutes and try again.")
    u = ctx.conn.execute("select totp_pending_enc from users where id=%s for update", (ctx.user_id,)).fetchone()
    if not u["totp_pending_enc"]:
        raise ApiError(409, "not_set_up", "Start the set-up first.")
    step = totp.match(tgbots.decrypt(u["totp_pending_enc"]), body.code, time.time())
    if step is None:
        auth.failed(key)
        raise ApiError(403, "bad_code", "That code is not right. Check the time on your phone.")
    ctx.conn.execute("update users set totp_secret_enc=totp_pending_enc, totp_pending_enc=null, totp_last_step=%s where id=%s", (step, ctx.user_id))
    return reply(ctx, switched_on(ctx, request, "two-step sign-in"))


@r.post("/me/2fa/recovery")
def fresh_recovery_codes(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    """New recovery codes for whichever method is on; the old ones stop working."""
    _check_password(ctx, body.password)
    prove_again(ctx, request, body.code)
    if not any_on(ctx.conn, ctx.user_id):
        raise ApiError(409, "not_on", "Switch on two-step sign-in first.")
    audit(ctx, "users", ctx.user_id, "new recovery codes made")
    return reply(ctx, {"recovery_codes": new_recovery(ctx.conn, ctx.user_id)})




@r.post("/me/2fa/disable")
def two_factor_disable(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    """The authenticator app only; other ways stay on."""
    _check_password(ctx, body.password)
    prove_again(ctx, request, body.code)
    ctx.conn.execute("update users set totp_secret_enc=null, totp_pending_enc=null, totp_last_step=null where id=%s", (ctx.user_id,))
    return reply(ctx, switched_off(ctx, "two-step sign-in"))


# ---- two-step sign-in by e-mailed code
@r.post("/me/2fa/email/send")
def email_two_factor_send(body: Proof, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    """A code to the account's verified address: to switch the method on, or (with it on) to switch it off."""
    u = _check_password(ctx, body.password)
    row = ctx.conn.execute("select email, language, email_verified_at is not null as verified, email_2fa from users where id=%s", (ctx.user_id,)).fetchone()
    if not (row["email"] and row["verified"]):
        raise ApiError(409, "no_verified_email", "Add and verify an e-mail address first.")
    if not row["email_2fa"]:
        prove_again(ctx, request, body.code)  # another way is on: a new one must not be a way round it
    throttle(f"login-code:{ctx.user_id}", 3, 600, "Too many codes asked for. Wait a few minutes and try again.")
    code = _issue(ctx.conn, ctx.user_id, ctx.tenant_id, "login")
    bg.add_task(svc(request).mail, row["email"], *mailer.login_code_mail(code, row["language"]), category="login-code")
    return reply(ctx, {"sent": True, "to": mask(row["email"]), "username": u["username"]})


@r.post("/me/2fa/email/enable")
def email_two_factor_enable(body: Code, request: Request, ctx: Ctx = Depends(write_ctx)):
    throttle(f"login-try:{ctx.user_id}", 8, 900, "Too many attempts. Wait a few minutes and try again.")
    if not _redeem(ctx.conn, [{"id": ctx.user_id}], "login", body.code.strip()):
        # the wrong try is counted in the database; commit it before the error leaves
        ctx.conn.commit()
        raise ApiError(403, "bad_code", "That code is not right or has expired.")
    ctx.conn.execute("update users set email_2fa=true where id=%s", (ctx.user_id,))
    return reply(ctx, switched_on(ctx, request, "two-step sign-in by e-mailed code"))


@r.post("/me/2fa/email/disable")
def email_two_factor_disable(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    _check_password(ctx, body.password)
    prove_again(ctx, request, body.code)
    ctx.conn.execute("update users set email_2fa=false where id=%s", (ctx.user_id,))
    return reply(ctx, switched_off(ctx, "two-step sign-in by e-mailed code"))


# ---- two-step sign-in for everybody (owner)
TEAM = """exists (select 1 from users i where i.tenant_id = t.id and i.active and i.role = 'owner' and i.email_verified_at is not null and lower(i.email) = %(team)s)"""


def _team() -> str:
    return os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()


def team_needs_two_step(conn) -> bool:
    """At every start: the business whose owner issues licences always asks everybody for two-step sign-in, because that account reaches all the others."""
    return bool(_team() and conn.execute(f"update tenants t set two_step_required=true where not two_step_required and {TEAM}", {"team": _team()}).rowcount)


class ForAll(BaseModel, extra="forbid"):
    required: bool


@r.get("/settings/two-step")
def two_step_for_all(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    rows = ctx.conn.execute(f"select name, ({ON}) as on from users where tenant_id=%s and active and password_hash is not null order by name", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"required": ctx.conn.execute("select two_step_required from tenants where id=%s", (ctx.tenant_id,)).fetchone()["two_step_required"],
                       "mine": any_on(ctx.conn, ctx.user_id), "people": len(rows), "without": [x["name"] for x in rows if not x["on"]]})


@r.put("/settings/two-step")
def set_two_step_for_all(body: ForAll, ctx: Ctx = Depends(write_ctx)):
    """Whoever has no way on can open only the pages that set one up, from now (src/api/deps.py). Nobody is signed out."""
    require_owner(ctx)
    if body.required and not any_on(ctx.conn, ctx.user_id):
        raise ApiError(409, "own_first", "Switch on two-step sign-in for yourself first, under Account.")
    if not body.required and _team() and ctx.conn.execute(f"select 1 from tenants t where id=%(id)s and {TEAM}", {"id": ctx.tenant_id, "team": _team()}).fetchone():
        raise ApiError(409, "team_two_step", "This business issues LARIS licences, so two-step sign-in stays on for everybody in it.")
    ctx.conn.execute("update tenants set two_step_required=%s where id=%s", (body.required, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "two-step sign-in for everybody: on" if body.required else "two-step sign-in for everybody: off")
    return two_step_for_all(ctx)


@r.delete("/users/{uid}/2fa")
def two_factor_reset(uid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """The owner's way out for a staff member who lost their phone and recovery codes."""
    require_owner(ctx)
    if uid == ctx.user_id:
        raise ApiError(409, "use_own", "Switch your own off from the Account page, with your password and a code.")
    must_confirm(ctx, request)
    if not ctx.conn.execute(two_step_reset.OFF, (uid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "user not found")
    auth.forget_unproven(ctx.conn, uid)  # approval is off now, so this drops the lost phone
    auth.revoke_credentials(ctx.conn, uid)
    audit(ctx, "users", uid, "two-step sign-in reset by the owner")
    return reply(ctx, {"enabled": False})
