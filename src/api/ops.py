"""Day-to-day operations records (LARIS 2.0 wave 2). Licence and permit renewals: the owner lists them; the scheduler emails the owner before each expires."""
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import pipeline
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
