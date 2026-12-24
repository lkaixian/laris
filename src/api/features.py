"""The owner's switches for parts of LARIS (src/features.py)."""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import features, license as lic
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api")


def _off(ctx: Ctx) -> list[str]:
    return ctx.conn.execute("select features_off from tenants where id=%s", (ctx.tenant_id,)).fetchone()["features_off"]


@r.get("/settings/features")
def get_features(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, {"all": list(features.FEATURES), "off": _off(ctx), "locked": lic.locked(ctx)})


class Features(BaseModel, extra="forbid"):
    off: list[str] = Field(max_length=len(features.FEATURES))


@r.put("/settings/features")
def put_features(body: Features, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if set(body.off) - set(features.FEATURES):
        raise ApiError(422, "unknown_feature", "No such feature.")
    off = [k for k in features.FEATURES if k in body.off]
    ctx.conn.execute("update tenants set features_off=%s where id=%s", (off, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "features changed", None, {"off": off})
    return reply(ctx, {"all": list(features.FEATURES), "off": off, "locked": lic.locked(ctx)})
