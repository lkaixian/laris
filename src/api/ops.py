"""Day-to-day operations records (LARIS 2.0 wave 2). Licence and permit renewals: the owner lists them; the scheduler emails the owner before each expires."""
from datetime import date
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import briefing, pipeline
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api")
PERMIT_DAYS = (60, 30, 7, 0)  # days before expiry at which the owner is emailed


def permit_rows(conn, tenant_id) -> list[dict]:
    today = pipeline.today_my()
    rows = conn.execute("select id, name, number, expires_on, reminded_at_days from permits where tenant_id=%s order by expires_on, name", (tenant_id,)).fetchall()
    return [{**x, "days_left": (x["expires_on"] - today).days} for x in rows]


@r.get("/permits")
def permits(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, permit_rows(ctx.conn, ctx.tenant_id))


class PermitIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=120)
    number: str | None = Field(None, max_length=60)
    expires_on: date


@r.post("/permits")
def add_permit(body: PermitIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not body.name.strip():
        raise ApiError(422, "bad_param", "name cannot be blank")
    pid = ctx.conn.execute("insert into permits(tenant_id, name, number, expires_on, created_by) values (%s,%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, body.name.strip(), body.number, body.expires_on, ctx.user_id)).fetchone()["id"]
    audit(ctx, "permits", pid, "licence or permit added")
    return reply(ctx, {"id": pid}, 201)


@r.delete("/permits/{permit_id}")
def remove_permit(permit_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Renewed or no longer needed: remove it (add the new expiry as a new entry)."""
    require_owner(ctx)
    if not ctx.conn.execute("delete from permits where id=%s and tenant_id=%s returning id", (permit_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "permits", permit_id, "licence or permit removed")
    return reply(ctx, {"removed": True})


class SwitchIn(BaseModel, extra="forbid"):
    enabled: bool


def briefing_chats(conn, tenant_id) -> list[str]:
    """The Telegram chats of the active owners who linked their account to the LARIS helper bot."""
    rows = conn.execute("select channel_handle from users where tenant_id=%s and active and role='owner' and channel_handle like 'tg:%%'", (tenant_id,)).fetchall()
    return [x["channel_handle"][3:] for x in rows]


@r.get("/settings/briefing")
def get_briefing(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    on = ctx.conn.execute("select daily_briefing from tenants where id=%s", (ctx.tenant_id,)).fetchone()["daily_briefing"]
    return reply(ctx, {"enabled": on, "linked": bool(briefing_chats(ctx.conn, ctx.tenant_id)), "preview": briefing.text(ctx.conn, ctx.tenant_id)})


@r.put("/settings/briefing")
def put_briefing(body: SwitchIn, ctx: Ctx = Depends(write_ctx)):
    """Turn the daily Telegram briefing to the owner on or off. Off by default."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set daily_briefing=%s where id=%s", (body.enabled, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"daily briefing turned {'on' if body.enabled else 'off'}")
    return reply(ctx, {"enabled": body.enabled})


class AutoFollowupIn(BaseModel, extra="forbid"):
    enabled: bool
    daily_max: int = Field(5, ge=1, le=50)
    max_value: Decimal = Field(Decimal(1000), gt=0, max_digits=14, decimal_places=2)


AUTO_COLS = "auto_followups as enabled, auto_followup_daily_max as daily_max, auto_followup_max_value as max_value"


@r.get("/settings/followup-auto")
def get_auto_followups(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute(f"select {AUTO_COLS} from tenants where id=%s", (ctx.tenant_id,)).fetchone())


@r.put("/settings/followup-auto")
def put_auto_followups(body: AutoFollowupIn, ctx: Ctx = Depends(write_ctx)):
    """Let the scheduler send the fixed-wording follow-up itself, within these limits. Off by default."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set auto_followups=%s, auto_followup_daily_max=%s, auto_followup_max_value=%s where id=%s",
                     (body.enabled, body.daily_max, body.max_value, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"automatic follow-ups {'on' if body.enabled else 'off'}: up to {body.daily_max} a day, quotes up to {body.max_value}")
    return get_auto_followups(ctx)
