"""Where a business is in getting started (its owner), and the platform's funnel (the platform admin only, aggregates)."""
from fastapi import APIRouter, Depends

from .. import funnel
from .deps import Ctx, read_ctx, reply, require_owner
from .license_routes import _admin, _all_tenants

r = APIRouter(prefix="/api")


@r.get("/onboarding/next")
def next_for_me(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    m = funnel.mine(ctx.conn, ctx.tenant_id)
    return reply(ctx, {"next": funnel.next_step(m), "reached": [k for k in funnel.MILESTONES if m[k]]})


@r.get("/admin/funnel")
def platform_funnel(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        return reply(ctx, funnel.platform(ctx.conn))
