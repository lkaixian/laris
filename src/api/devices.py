"""Approved devices (src/devices.py): the switch, the list, and the answer from the owner's email."""
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, devices, mailer
from ..errors import ApiError
from ..own import own
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, throttle, write_ctx

r = APIRouter(prefix="/api")


def _session(request: Request) -> str:
    return auth.token_hash(request.headers.get("authorization", "")[7:])


class Switch(BaseModel, extra="forbid"):
    on: bool


class Decision(BaseModel, extra="forbid"):
    approve: bool


class Link(BaseModel, extra="forbid"):
    token: str = Field(min_length=20, max_length=60)
    approve: bool | None = None  # nothing: only show what asks


@r.get("/settings/devices")
def show(request: Request, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    now = ctx.conn.execute("select known_device_id from sessions where token_sha256=%s", (_session(request),)).fetchone()
    return reply(ctx, {"on": ctx.conn.execute("select devices_only from tenants where id=%s", (ctx.tenant_id,)).fetchone()["devices_only"], "main_computer": devices.main_computer(request),
                       "devices": [{**d, "current": bool(now and d["id"] == now["known_device_id"])} for d in devices.listed(ctx.conn, ctx.tenant_id)]})


@r.put("/settings/devices")
def switch(body: Switch, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Only approved devices may sign in (owner). The device it is switched on from is approved at once; everybody else is signed out and asks."""
    require_owner(ctx)
    me = ctx.conn.execute("select email_verified_at is not null as ok from users where id=%s", (ctx.user_id,)).fetchone()
    if body.on and not own() and not (me["ok"] and mailer.enabled()):
        raise ApiError(409, "email_first", "Confirm your email address first, under Account. It is your way back in when every approved device is lost.")
    if body.on and not ctx.conn.execute("select 1 from sessions where token_sha256=%s", (_session(request),)).fetchone():
        raise ApiError(409, "sign_in_first", "Sign in with your password to do this: the device you use is the first one approved.")
    more = devices.switch(ctx.conn, ctx.tenant_id, ctx.user_id, body.on, request, _session(request))
    audit(ctx, "tenants", ctx.tenant_id, "only approved devices: on" if body.on else "only approved devices: off")
    return reply(ctx, {"on": body.on, **more})


def _not_mine(ctx: Ctx, did: UUID, request: Request):
    if ctx.conn.execute("select 1 from sessions where token_sha256=%s and known_device_id=%s", (_session(request), did)).fetchone():
        raise ApiError(409, "would_lock_you_out", "This is the device you are using. Do it from another approved device.")


@r.post("/settings/devices/{did}")
def decide(did: UUID, body: Decision, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not body.approve:
        _not_mine(ctx, did, request)
    if not devices.decide(ctx.conn, did, body.approve, ctx.name):
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "tenants", ctx.tenant_id, "device approved" if body.approve else "device refused")
    return reply(ctx, {"ok": True})


@r.delete("/settings/devices/{did}")
def remove(did: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Forgotten and signed out. If it signs in again, it asks again."""
    require_owner(ctx)
    _not_mine(ctx, did, request)
    if not ctx.conn.execute("delete from known_devices where id=%s", (did,)).rowcount:
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "tenants", ctx.tenant_id, "device removed")
    return reply(ctx, {"ok": True})


@r.post("/login/device")
def from_email(body: Link, request: Request):
    """The link in the owner's email. Opening it changes nothing, so a mail scanner cannot approve a device."""
    throttle(f"device-link:{auth.client_ip(request)}", 30, 600, "Slow down.")
    return devices.by_link(body.token, body.approve)
