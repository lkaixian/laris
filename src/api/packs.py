"""Sector packs for the JS-SEZ Supplier Passport (config/sector_packs.yaml, src/sector_packs.py). The owner picks up to three target sectors and answers the
yes/no checks of a pack; everything else a pack shows is worked out from records by fixed rules. Owner only. No model is called."""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import pipeline, sector_packs
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api")


@r.get("/sectors")
def sectors(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    t = ctx.conn.execute("select target_sectors from tenants where id=%s", (ctx.tenant_id,)).fetchone()["target_sectors"]
    return reply(ctx, {"max": sector_packs.MAX_TARGETS, "targets": t, "packs": [{"id": p["id"], "name": p["name"], "sector": p["sector"], "checks": len(p["checks"])} for p in sector_packs.packs().values()]})


class Targets(BaseModel, extra="forbid"):
    sectors: list[str] = Field(max_length=sector_packs.MAX_TARGETS)


@r.put("/settings/target-sectors")
def put_targets(body: Targets, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if len(set(body.sectors)) != len(body.sectors) or any(s not in sector_packs.packs() for s in body.sectors):
        raise ApiError(422, "bad_param", "Pick each sector once, from the list.")
    ctx.conn.execute("update tenants set target_sectors=%s where id=%s", (body.sectors, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "target sectors changed")
    return reply(ctx, {"targets": body.sectors})


@r.get("/readiness/packs")
def pack_status(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, sector_packs.evaluate_targets(ctx.conn, ctx.tenant_id, pipeline.today_my()))


class Answer(BaseModel, extra="forbid"):
    answer: bool


@r.put("/readiness/packs/{pack_id}/{check_key}")
def answer_check(pack_id: str, check_key: str, body: Answer, ctx: Ctx = Depends(write_ctx)):
    """The owner's yes or no for a self-declared check. It is stored with its time and shown to buyers as SELF-DECLARED, never as checked."""
    require_owner(ctx)
    pack = sector_packs.packs().get(pack_id)
    chk = next((c for c in pack["checks"] if c["key"] == check_key), None) if pack else None
    if not chk:
        raise ApiError(404, "not_found", "not found")
    if chk["eval"]["kind"] != "declared":
        raise ApiError(422, "bad_param", "This check is worked out from your records. It cannot be answered by hand.")
    ctx.conn.execute("""insert into pack_answers(tenant_id, pack_id, check_key, answer, answered_by) values (%s,%s,%s,%s,%s)
                        on conflict (tenant_id, pack_id, check_key) do update set answer=excluded.answer, answered_at=now(), answered_by=excluded.answered_by""",
                     (ctx.tenant_id, pack_id, check_key, body.answer, ctx.user_id))
    audit(ctx, "tenants", ctx.tenant_id, f"sector check answered: {pack_id}.{check_key}")
    return reply(ctx, {"ok": True})
