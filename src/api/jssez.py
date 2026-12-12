"""The supplier profile a business can send to a Singapore or JS-SEZ buyer: one secret, revocable, read-only link. It shows what the owner
wrote about the business and figures worked out by fixed rules (src/readiness.py). Never costs, margins, customer names or prices.
The link follows the other public links: only the token's SHA-256 is stored, it expires, one generic 404, rate limited."""
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from .. import auth, db, pipeline, readiness
from ..errors import ApiError
from .deps import JR, Ctx, audit, read_ctx, reply, require_owner, throttle, write_ctx

r = APIRouter(prefix="/api")
LINK_DAYS = 180


def _revoke(ctx: Ctx) -> int:
    return ctx.conn.execute("update buyer_links set revoked_at=now() where tenant_id=%s and revoked_at is null", (ctx.tenant_id,)).rowcount


@r.get("/settings/buyer-link")
def link_status(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    x = ctx.conn.execute("""select created_at, expires_at, last_used_at from buyer_links where tenant_id=%s and revoked_at is null and expires_at > now()
                            order by created_at desc limit 1""", (ctx.tenant_id,)).fetchone()
    about = ctx.conn.execute("select buyer_about from tenants where id=%s", (ctx.tenant_id,)).fetchone()["buyer_about"]
    return reply(ctx, {"link": x, "about": about})


class About(BaseModel, extra="forbid"):
    about: str = Field(max_length=1000)


@r.put("/settings/buyer-link/about")
def put_about(body: About, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set buyer_about=%s where id=%s", (body.about.strip() or None, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "buyer profile description changed")
    return reply(ctx, {"ok": True})


@r.post("/settings/buyer-link")
def new_link(ctx: Ctx = Depends(write_ctx)):
    """A new link (owner); the old one stops working. The address is shown once: only its hash is stored. LARIS sends nothing."""
    require_owner(ctx)
    _revoke(ctx)
    tok = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)
    ctx.conn.execute("insert into buyer_links(tenant_id,token_hash,expires_at,created_by) values (%s,%s,%s,%s)",
                     (ctx.tenant_id, auth.token_hash(tok), expires, ctx.user_id))
    audit(ctx, "tenants", ctx.tenant_id, "buyer profile link created")
    return reply(ctx, {"path": f"/#/p/{tok}", "expires_at": expires}, 201)


@r.delete("/settings/buyer-link")
def revoke_link(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if _revoke(ctx):
        audit(ctx, "tenants", ctx.tenant_id, "buyer profile link revoked")
    return reply(ctx, {"ok": True})


@r.get("/public/profile/{token}")
def public_profile(token: str, request: Request):
    throttle(f"profile:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "buyer:link", tenant=db.ALL_TENANTS) as c:
        link = c.execute("select id, tenant_id from buyer_links where token_hash=%s and revoked_at is null and expires_at > now()",
                         (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
        if not link:
            raise ApiError(404, "not_found", "This link is not valid.")
        tid = link["tenant_id"]
        c.execute("select set_config('laris.tenant', %s, true)", (str(tid),))
        c.execute("update buyer_links set last_used_at=now() where id=%s", (link["id"],))
        t = c.execute("""select coalesce(display_name, name) as business, buyer_about, currency, einvoice_city, einvoice_state, issuer_email, issuer_phone
                         from tenants where id=%s""", (tid,)).fetchone()
        cats = [x["category"] for x in c.execute("""select distinct category from listing_items where tenant_id=%s and status='confirmed'
                                                    and category is not null order by 1 limit 30""", (tid,))]
        f = readiness.facts(c, tid, pipeline.today_my())
    # a fixed list of fields: nothing else about the business, its customers or its money leaves through this page
    return JR({"business": t["business"], "about": t["buyer_about"], "categories": cats, "city": t["einvoice_city"], "johor": t["einvoice_state"] == "01",
               "sst_no": f["sst_no"] if f["sst_registered"] else None,
               "einvoice_ready": all(f[k] for k in ("einvoice_tin", "einvoice_msic", "einvoice_state", "einvoice_postcode")),
               "median_minutes": f["median_minutes"], "quotes": f["quotes"], "on_time": f["on_time"], "dated": f["dated"], "days": readiness.DAYS,
               "currencies": [t["currency"]] + (["SGD"] if f["fx_currency"] == "SGD" and f["fx_rate"] and t["currency"] != "SGD" else []),
               "email": t["issuer_email"], "phone": t["issuer_phone"]})
