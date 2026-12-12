"""An owner deletes their business. Needs the password and a second proof (authenticator code, or a code by e-mail), then waits
WAIT_DAYS so a mistake or a stolen session can be undone. The scheduler erases it (db/migrations/0022)."""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from .. import auth
from ..errors import ApiError
from .auth_routes import Password, _check_password, second_step
from .deps import Ctx, audit, read_ctx, require_owner, svc, throttle, write_ctx
from .signup import _issue, _redeem

r = APIRouter(prefix="/api/me/business/deletion")
WAIT_DAYS = 7


class Confirm(Password):
    code: str = Field(min_length=6, max_length=20)


def _state(ctx: Ctx) -> dict:
    t = ctx.conn.execute("select name, delete_after from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    two = ctx.conn.execute("select totp_secret_enc is not null as on from users where id=%s", (ctx.user_id,)).fetchone()["on"]
    return {"name": t["name"], "delete_after": t["delete_after"], "method": "app" if two else "email", "wait_days": WAIT_DAYS}


def _tell_owners(ctx: Ctx, request: Request, subject: str, text: str):
    for u in ctx.conn.execute("select email from users where tenant_id=%s and role='owner' and active and email is not null", (ctx.tenant_id,)).fetchall():
        svc(request).mail(u["email"], subject, text, category="account")


@r.get("")
def state(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return _state(ctx)


@r.post("/code")
def send_code(body: Password, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    u = _check_password(ctx, body.password)
    if u["totp_secret_enc"]:
        return {"method": "app"}
    throttle(f"delete-code:{ctx.user_id}", 3, 900, "Too many codes requested. Try again later.")
    code = _issue(ctx.conn, ctx.user_id, ctx.tenant_id, "delete")
    if not u["email"] or not svc(request).mail(u["email"], "Your LARIS code to delete your business",
                                               f"Code to delete your business: {code}\nIf you did not ask for this, change your password now.", category="account"):
        raise ApiError(503, "email_unavailable", "We could not e-mail a code. Switch on two-step sign-in and use your authenticator app instead.")
    return {"method": "email"}


@r.post("")
def schedule(body: Confirm, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    u = _check_password(ctx, body.password)
    throttle(f"delete-try:{ctx.user_id}", 8, 900, "Too many attempts. Wait a few minutes and try again.")
    if u["totp_secret_enc"]:
        second_step(ctx.conn, ctx.user_id, body.code, f"delete:{ctx.user_id}", auth.client_ip(request))
    elif not _redeem(ctx.conn, [{"id": ctx.user_id}], "delete", body.code.strip()):
        raise ApiError(401, "bad_code", "That code is not right or has expired.")
    ctx.conn.execute("update tenants set delete_after = now() + %s * interval '1 day' where id=%s and delete_after is null", (WAIT_DAYS, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "business_deletion_scheduled")
    out = _state(ctx)
    _tell_owners(ctx, request, "Your LARIS business will be deleted",
                 f"{out['name']} and all its data will be deleted on {out['delete_after']:%d %B %Y}. To stop this, sign in, open Account and choose Keep my business.")
    return out


@r.delete("")
def cancel(request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set delete_after = null where id=%s", (ctx.tenant_id,))
    audit(ctx, "tenants", ctx.tenant_id, "business_deletion_cancelled")
    out = _state(ctx)
    _tell_owners(ctx, request, "Your LARIS business will be kept", f"The deletion of {out['name']} was cancelled. Nothing was removed.")
    return out
