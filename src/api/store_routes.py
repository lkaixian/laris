"""The front door: which address leads to which business, and the way back in with a recovery code (src/stores.py, docs/STORES.md)."""
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, db, stores
from ..errors import ApiError
from .deps import JR, Ctx, Depends, audit, read_ctx, reply, require_owner, throttle, write_ctx

r = APIRouter(prefix="/api")


@r.get("/door/{name}")
def door(name: str, request: Request):
    """Where a business's LARIS is. The address is public anyway (its customers use it); whether it runs with us or on its own server is not said."""
    throttle(f"door:{auth.client_ip(request)}", 30, 600, "Too many tries. Wait a few minutes and try again.")
    slug = name.strip().lower()
    row = stores.find(slug) if stores.domain() and stores.SLUG.fullmatch(slug) else None
    if not row:
        raise ApiError(404, "no_store", "No business uses this address. Check the spelling, or look in your invitation email.")
    return JR({"name": row["name"], "url": stores.web(slug)})


@r.get("/store")
def mine(ctx: Ctx = Depends(read_ctx)):
    """Does this business have a database of its own, and at which address?"""
    st = stores.here()
    return reply(ctx, {"own_database": bool(st), "address": st.web() if st else None, "keep_open": bool(st) and stores.kept_open(st)})


class Recover(BaseModel, extra="forbid"):
    code: str = Field(min_length=20, max_length=60)
    login: str = Field(min_length=1, max_length=254)
    new_password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


@r.post("/store/recover")
def recover(body: Recover, request: Request):
    """Everybody forgot, or LARIS restarted and nobody who signed in before is at hand: the owner's recovery code opens the store and sets a password."""
    ip = auth.client_ip(request)
    throttle(f"recover:{ip}", 8, 3600, "Too many tries. Try again in an hour.")
    if not stores.here():
        raise ApiError(404, "no_store", "This page belongs to a business's own address.")
    if why := auth.weak_password(body.new_password, body.login.split("@")[0]):
        raise ApiError(422, "weak_password", why)
    if not stores.recover(body.code):
        raise ApiError(401, "bad_recovery_code", "That is not this business's recovery code.")
    who = body.login.strip().lower()
    with db.tx("owner", "store:recovery", tenant=db.ALL_TENANTS) as c:
        u = c.execute("select id, username, email from users where active and role = 'owner' and (lower(username) = %s or lower(email) = %s)", (who, who)).fetchone()
        if not u:
            raise ApiError(404, "no_owner", "The code is right, but no owner here has that email or user name.")
        c.execute("update users set password_hash = %s where id = %s", (auth.hash_password(body.new_password), u["id"]))
        auth.forget_unproven(c, u["id"])
        auth.revoke_credentials(c, u["id"])
    stores.hold_password((u["username"], u["email"]), body.new_password)
    auth.cleared(who)
    return {"ok": True}


class NewCode(BaseModel, extra="forbid"):
    password: str = Field(min_length=1, max_length=200)


@r.post("/store/recovery-code")
def new_code(body: NewCode, ctx: Ctx = Depends(write_ctx)):
    """A new recovery code; the old one stops working. Shown once."""
    require_owner(ctx)
    st, key = stores.here(), f"pw:{ctx.user_id}"
    if not st:
        raise ApiError(409, "no_store", "This business does not have a database of its own.")
    if auth.throttled(key):
        raise ApiError(429, "too_many_attempts", "Too many wrong passwords. Wait a few minutes and try again.")
    if not auth.verify_password(body.password, ctx.conn.execute("select password_hash from users where id=%s", (ctx.user_id,)).fetchone()["password_hash"]):
        auth.failed(key)
        raise ApiError(403, "bad_credentials", "Current password is wrong.")
    auth.cleared(key)
    code = stores.recovery_code()
    stores.hold(st, "recovery", "", stores._plain(code))
    audit(ctx, "tenants", ctx.tenant_id, "recovery code replaced")
    return reply(ctx, {"code": code})


class KeepOpen(BaseModel, extra="forbid"):
    on: bool


@r.put("/store/keep-open")
def keep_open(body: KeepOpen, ctx: Ctx = Depends(write_ctx)):
    """The owner's choice: let this server open the store by itself after a restart (messages at night are answered), or only people (the default)."""
    require_owner(ctx)
    if not (st := stores.here()):
        raise ApiError(409, "no_store", "This business does not have a database of its own.")
    stores.keep_open(st, body.on)
    audit(ctx, "tenants", ctx.tenant_id, f"store opens by itself after a restart: {'on' if body.on else 'off'}")
    return reply(ctx, {"on": body.on})
