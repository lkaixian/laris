"""One's own account: "confirm it's you" (like GitHub's sudo mode) and changing the sign-in email.

Confirm: a change to account or bank details answers 403 confirm_needed (auth_routes.must_confirm) until this sign-in has passed a second proof in the last
FRESH_MINUTES: the LARIS app on the phone, an authenticator or recovery code, or an emailed code. The page asks, then sends the same change again.

Email: the new address gets a code first. The licence goes with the owner: the business's licence and its open requests get the new address, and the old one is
kept with the account, because a licence key is signed for the address it was issued to and nobody here can sign it again."""
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from .. import auth, mailer, stores
from ..errors import ApiError
from .app_auth import CHALLENGE_SECONDS, ask_phone
from .auth_routes import FRESH_MINUTES, _bearer_hash, _check_password, code_ok, confirm_ways, mask, must_confirm
from .deps import Ctx, Depends, audit, reply, svc, throttle, write_ctx
from .license_routes import issuer_email
from .signup import Code, Email, _issue, _quota, _redeem

r = APIRouter(prefix="/api")


# ---- confirm it's you
def _confirmed(ctx: Ctx, request: Request):
    if not ctx.conn.execute("update sessions set confirmed_at=now() where token_sha256=%s and user_id=%s returning 1", (_bearer_hash(request), ctx.user_id)).fetchone():
        raise ApiError(409, "session_needed", "Sign in to LARIS to do this.")
    return reply(ctx, {"status": "approved", "minutes": FRESH_MINUTES})


class Start(BaseModel, extra="forbid"):
    way: Literal["app", "email"]


@r.post("/me/confirm/start")
def confirm_start(body: Start, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    """Ask the phone, or email a code. An authenticator app needs no start."""
    ways, u = confirm_ways(ctx.conn, ctx.user_id)
    if body.way not in ways:
        raise ApiError(409, "not_on", "Switch on two-step sign-in first.")
    if body.way == "app":
        cid, number = ask_phone(ctx.conn, ctx.user_id, ctx.tenant_id, request, _bearer_hash(request), "confirm")
        return reply(ctx, {"challenge": cid, "number": number, "seconds": CHALLENGE_SECONDS})
    throttle(f"confirm-code:{ctx.user_id}", 3, 600, "Too many codes asked for. Wait a few minutes and try again.")
    code = _issue(ctx.conn, ctx.user_id, ctx.tenant_id, "confirm")
    bg.add_task(svc(request).mail, u["email"], *mailer.confirm_mail(code, u["language"]), category="confirm-code")
    return reply(ctx, {"to": mask(u["email"])})


class Asked(BaseModel, extra="forbid"):
    challenge: UUID


@r.post("/me/confirm/approval")
def confirm_approval(body: Asked, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Has the phone answered? Only for the sign-in that asked, and once."""
    throttle(f"app-poll:{body.challenge}", 90, 120, "Slow down.")
    ch = ctx.conn.execute("""select id, status, expires_at < now() as expired from app_challenges
                             where id=%s and user_id=%s and purpose='confirm' and secret_hash=%s for update""", (body.challenge, ctx.user_id, _bearer_hash(request))).fetchone()
    if not ch or ch["status"] == "used":
        raise ApiError(404, "not_found", "That request is gone. Ask again.")
    if ch["status"] == "denied":
        raise ApiError(403, "denied", "It was refused on the phone.")
    if ch["expired"]:
        raise ApiError(410, "expired", "The request ran out of time. Ask again.")
    if ch["status"] == "pending":
        return reply(ctx, {"status": "pending"})
    ctx.conn.execute("update app_challenges set status='used' where id=%s", (ch["id"],))
    return _confirmed(ctx, request)


class Confirm(BaseModel, extra="forbid"):
    code: str | None = Field(None, max_length=20)  # of the authenticator app, one we emailed, or a recovery code
    password: str | None = Field(None, max_length=200)  # only for an account with neither a second way nor a proven address


@r.post("/me/confirm")
def confirm(body: Confirm, request: Request, ctx: Ctx = Depends(write_ctx)):
    ways, _ = confirm_ways(ctx.conn, ctx.user_id)
    if ways == ["password"]:
        _check_password(ctx, body.password or "")
        return _confirmed(ctx, request)
    key, code = f"2fa:{ctx.user_id}", (body.code or "").strip()
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong codes. Wait a few minutes and try again.")
    if not (code and (("email" in ways and _redeem(ctx.conn, [{"id": ctx.user_id}], "confirm", code)) or code_ok(ctx.conn, ctx.user_id, code))):
        ctx.conn.commit()  # the wrong try is counted in the database
        auth.failed(key)
        raise ApiError(403, "bad_code", "That code is not right or has expired.")
    auth.cleared(key)
    return _confirmed(ctx, request)


# ---- the sign-in email
def _free(ctx: Ctx, new: str) -> dict:
    """The person's row, locked, when `new` may become their address."""
    u = ctx.conn.execute("""select username, role, language, lower(email) as email, email_verified_at is not null as proven from users where id=%s for update""", (ctx.user_id,)).fetchone()
    if u["proven"] and u["email"] == new:
        raise ApiError(409, "same_email", "That is your address already.")
    if u["role"] == "owner" and u["proven"] and u["email"] == issuer_email():
        raise ApiError(409, "issuer_email", "This account issues licences by its address. Change LICENSE_ISSUER_EMAIL on the server together with it.")
    if ctx.conn.execute("select 1 from users where tenant_id=%s and lower(email)=%s and id<>%s", (ctx.tenant_id, new, ctx.user_id)).fetchone():
        raise ApiError(409, "email_taken", "Somebody else in your business uses that address.")
    return u


class NewEmail(BaseModel, extra="forbid"):
    email: Email
    password: str = Field(min_length=1, max_length=200)


@r.post("/me/email")
def new_email(body: NewEmail, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    """A code to the new address. Nothing changes until it comes back."""
    _check_password(ctx, body.password)
    u = _free(ctx, body.email)
    must_confirm(ctx, request)
    throttle(f"email-change:{ctx.user_id}", 5, 3600, "Too many codes asked for. Wait an hour and try again.")
    _quota(body.email)
    code = _issue(ctx.conn, ctx.user_id, ctx.tenant_id, "email", ident=f"{ctx.user_id}:{body.email}")  # good for this address only
    bg.add_task(svc(request).mail, body.email, *mailer.new_email_mail(code, u["language"]), category="email-change")
    bg.add_task(stores.hold_password, (body.email,), body.password)  # a business with a database of its own: the new address opens it after a restart too
    return reply(ctx, {"sent": True, "to": body.email})


class ProveEmail(BaseModel, extra="forbid"):
    email: Email
    code: Code


@r.post("/me/email/confirm")
def prove_email(body: ProveEmail, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    throttle(f"email-try:{ctx.user_id}", 8, 900, "Too many attempts. Wait a few minutes and try again.")
    c, new = ctx.conn, body.email
    u = _free(ctx, new)
    if not _redeem(c, [{"id": ctx.user_id}], "email", body.code, f"{ctx.user_id}:{new}"):
        c.commit()  # the wrong try is counted in the database
        raise ApiError(403, "bad_code", "That code is not right or has expired.")
    old = u["email"] if u["proven"] else None
    try:
        with c.transaction():
            c.execute("""update users set email=%(new)s, email_verified_at=now(),
                         past_emails=case when %(old)s::text is null or %(old)s = any(past_emails) then past_emails else past_emails || %(old)s::text end
                         where id=%(id)s""", {"new": new, "old": old, "id": ctx.user_id})
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "email_taken", "Somebody else in your business uses that address.") from None
    c.execute("update email_codes set used_at=now() where user_id=%s and used_at is null", (ctx.user_id,))  # what went to the old mailbox opens nothing any more
    licence = False
    if old and u["role"] == "owner":
        licence = bool(c.execute("update tenants set license_email=%s where id=%s and license_email=%s", (new, ctx.tenant_id, old)).rowcount)
        c.execute("update license_requests set email=%s where tenant_id=%s and lower(email)=%s", (new, ctx.tenant_id, old))
    audit(ctx, "users", ctx.user_id, "sign-in email changed" + (", with the licence" if licence else ""), {"email": mask(old)} if old else None, {"email": mask(new)})
    if old:
        bg.add_task(svc(request).mail, old, *mailer.email_changed_mail(mask(new), u["language"]), category="security")
    return reply(ctx, {"email": new, "licence": licence})
