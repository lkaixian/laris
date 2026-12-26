"""Supplier portal: one secret link per supplier. Through it they see the purchase orders sent to them, confirm them, and propose new prices,
which change nothing until the owner approves. The public routes follow the customer-link rules: only the token's SHA-256 is stored, links
expire and can be revoked, one generic 404, rate limited, small bodies, and only that supplier's own data (never other suppliers, costs,
margins, customers or internal notes)."""
import json
import secrets
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, db, pipeline
from ..errors import ApiError
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .invites import page_qr

r = APIRouter(prefix="/api")
LINK_DAYS = 90
ACTOR = "supplier:link"
MAX_BODY = 4096
SENT = ["sent", "partially_received", "received"]  # a draft or a PO waiting for approval is not the supplier's business yet


# ---------- the owner's side ----------
def _supplier(ctx: Ctx, sid: UUID) -> None:
    if not ctx.conn.execute("select 1 from parties where id=%s and tenant_id=%s and role='supplier'", (sid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "supplier not found")


def _revoke(ctx: Ctx, sid: UUID) -> int:
    return ctx.conn.execute("update supplier_links set revoked_at=now() where supplier_id=%s and tenant_id=%s and revoked_at is null", (sid, ctx.tenant_id)).rowcount


@r.get("/suppliers/{sid}/portal-link")
def link_status(sid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    _supplier(ctx, sid)
    x = ctx.conn.execute("""select created_at, expires_at, last_used_at from supplier_links where supplier_id=%s and tenant_id=%s and revoked_at is null
                            and expires_at > now() order by created_at desc limit 1""", (sid, ctx.tenant_id)).fetchone()
    return reply(ctx, {"link": x})


@r.post("/suppliers/{sid}/portal-link")
def new_link(sid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """A new link for this supplier (owner); the old one stops working. The address is shown once: only its hash is stored. LARIS sends nothing."""
    require_owner(ctx)
    _supplier(ctx, sid)
    _revoke(ctx, sid)
    tok = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)
    ctx.conn.execute("insert into supplier_links(tenant_id,supplier_id,token_hash,expires_at,created_by) values (%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, sid, auth.token_hash(tok), expires, ctx.user_id))
    audit(ctx, "parties", sid, "supplier portal link created")
    return reply(ctx, {"path": f"/#/s/{tok}", "expires_at": expires, "qr": page_qr(request, f"/#/s/{tok}")}, 201)


@r.delete("/suppliers/{sid}/portal-link")
def revoke_link(sid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _supplier(ctx, sid)
    if _revoke(ctx, sid):
        audit(ctx, "parties", sid, "supplier portal link revoked")
    return reply(ctx, {"ok": True})


@r.get("/portal-updates")
def pending_updates(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "view_costs")
    rows = ctx.conn.execute("""select u.id, p.name as vendor, pr.name as product, o.pack_label, u.min_packs, u.price, u.note, u.created_at,
                                 (select t->>'price' from jsonb_array_elements(o.tiers) t where (t->>'min_packs')::int = u.min_packs) as old_price
                               from supplier_price_updates u join supplier_offers o on o.id=u.offer_id join parties p on p.id=o.supplier_id
                               join products pr on pr.id=o.product_id where u.tenant_id=%s and u.status='pending' order by u.created_at""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, rows)


class Decide(BaseModel, extra="forbid"):
    approve: bool


@r.post("/portal-updates/{uid}/decide")
def decide(uid: UUID, body: Decide, ctx: Ctx = Depends(write_ctx)):
    """Owner. Approving changes that price step of the supplier's offer and its price history. The cost book changes only through the offer's own button."""
    require_owner(ctx)
    u = ctx.conn.execute("select * from supplier_price_updates where id=%s and tenant_id=%s and status='pending' for update", (uid, ctx.tenant_id)).fetchone()
    if not u:
        raise ApiError(404, "not_found", "no pending price update with that id")
    if body.approve:
        o = ctx.conn.execute("select tiers, pack_size from supplier_offers where id=%s and tenant_id=%s for update", (u["offer_id"], ctx.tenant_id)).fetchone()
        if not any(int(t["min_packs"]) == u["min_packs"] for t in o["tiers"]):
            raise ApiError(409, "tier_gone", "that price step is no longer on the offer")
        tiers = [{**t, "price": str(u["price"])} if int(t["min_packs"]) == u["min_packs"] else t for t in o["tiers"]]
        ctx.conn.execute("update supplier_offers set tiers=%s::jsonb, updated_at=now() where id=%s", (json.dumps(tiers), u["offer_id"]))
        first = Decimal(str(min(tiers, key=lambda t: int(t["min_packs"]))["price"])) / o["pack_size"]
        ctx.conn.execute("""insert into offer_history(tenant_id,offer_id,month,price_per_base) values (%s,%s,date_trunc('month', current_date)::date,%s)
                            on conflict (offer_id,month) do update set price_per_base=excluded.price_per_base""", (ctx.tenant_id, u["offer_id"], first))
    ctx.conn.execute("update supplier_price_updates set status=%s, decided_by=%s, decided_at=now() where id=%s",
                     ("approved" if body.approve else "rejected", ctx.user_id, uid))
    audit(ctx, "supplier_offers", u["offer_id"], f"supplier's price update {'approved' if body.approve else 'rejected'}")
    return reply(ctx, {"ok": True})


# ---------- the supplier's side: no account; the secret in the address is the credential ----------
@contextmanager
def _portal(request: Request, token: str, write: bool = False):
    ip = auth.client_ip(request)
    throttle(f"portal{'w' if write else ''}:{ip}", 20 if write else 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", ACTOR, tenant=db.ALL_TENANTS) as c:
        link = open_link(c, token)
        if write:
            throttle(f"portallink:{link['id']}", 60, 3600, "Too many changes in an hour. Try again later.")
        yield c, link


def open_link(c, token: str) -> dict:
    """The live link behind a secret, on a connection that may see every tenant; from here on the connection sees that one business only."""
    link = c.execute("""select l.id, l.tenant_id, l.supplier_id, p.name as vendor, coalesce(t.display_name, t.name) as business
                        from supplier_links l join parties p on p.id=l.supplier_id and p.tenant_id=l.tenant_id and p.role='supplier'
                        join tenants t on t.id=l.tenant_id left join supplier_profiles sp on sp.supplier_id=l.supplier_id
                        where l.token_hash=%s and l.revoked_at is null and l.expires_at > now() and coalesce(sp.standing,'') <> 'blocked'""",
                     (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
    if not link:
        raise ApiError(404, "not_found", "This link is not valid.")
    c.execute("select set_config('laris.tenant', %s, true)", (str(link["tenant_id"]),))
    c.execute("update supplier_links set last_used_at=now() where id=%s", (link["id"],))
    return link


def _log(c, link, entity: str, entity_id, event: str):
    c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'supplier:link',%s,%s,%s)", (link["tenant_id"], entity, entity_id, event))


@r.get("/public/supplier/{token}")
def portal_view(token: str, request: Request):
    with _portal(request, token) as (c, link):
        return JR(view_of(c, link))


def view_of(c, link: dict) -> dict:
    who = (link["tenant_id"], link["supplier_id"])
    orders = c.execute("""select id, doc_no, status, lines, total, expected_on, supplier_confirmed_at, supplier_date, discount_pct, sst_rate, round5, currency from chain_docs
                          where tenant_id=%s and party_id=%s and kind='spo' and status = any(%s) order by created_at desc limit 50""", (*who, SENT)).fetchall()
    offers = c.execute("""select o.id, pr.name as product, pr.base_uom, o.pack_label, o.pack_size, o.tiers from supplier_offers o join products pr on pr.id=o.product_id
                          where o.tenant_id=%s and o.supplier_id=%s order by pr.name limit 200""", who).fetchall()
    updates = c.execute("""select u.offer_id, u.min_packs, u.price, u.status from supplier_price_updates u join supplier_offers o on o.id=u.offer_id
                           where u.tenant_id=%s and o.supplier_id=%s order by u.created_at desc limit 50""", who).fetchall()
    for o in orders:  # only what a PO line shows the supplier
        o["lines"] = [{k: x.get(k) for k in ("description", "qty", "uom", "unit_price")} for x in o["lines"]]
    # not reply(): there is no signed-in user to scrub for, and every figure here is the supplier's own
    return {"business": link["business"], "vendor": link["vendor"], "orders": orders, "offers": offers, "updates": updates}


class Confirm(BaseModel, extra="forbid"):
    delivery_date: date | None = None
    note: str | None = Field(None, max_length=300)


@r.post("/public/supplier/{token}/orders/{po_id}/confirm")
def confirm(token: str, po_id: UUID, body: Confirm, request: Request):
    with _portal(request, token, write=True) as (c, link):
        confirm_in(c, link, po_id, body)
    return JR({"ok": True})


def confirm_in(c, link: dict, po_id: UUID, body: Confirm) -> None:
    today = pipeline.today_my()
    if body.delivery_date and not today <= body.delivery_date <= today + timedelta(days=365):
        raise ApiError(422, "bad_date", "give a delivery date from today to a year ahead")
    po = c.execute("select id from chain_docs where id=%s and tenant_id=%s and party_id=%s and kind='spo' and status in ('sent','partially_received') for update",
                   (po_id, link["tenant_id"], link["supplier_id"])).fetchone()
    if not po:
        raise ApiError(404, "not_found", "no open order with that number")
    # their date is recorded; it becomes the date the order is judged against only when we had none
    c.execute("update chain_docs set supplier_confirmed_at=now(), supplier_date=%s, supplier_note=%s, expected_on=coalesce(expected_on, %s) where id=%s",
              (body.delivery_date, (body.note or "").strip() or None, body.delivery_date, po_id))
    _log(c, link, "chain_docs", po_id, "purchase order confirmed by the supplier")


class PriceIn(BaseModel, extra="forbid"):
    offer_id: UUID
    min_packs: int = Field(ge=1, le=10**6)
    price: Decimal = Field(gt=0, lt=10**9, decimal_places=4)
    note: str | None = Field(None, max_length=300)


@r.post("/public/supplier/{token}/prices")
def propose_price(token: str, body: PriceIn, request: Request):
    """A new price for one step of one of their own offers. It waits for the owner; sending again replaces the waiting one."""
    with _portal(request, token, write=True) as (c, link):
        o = c.execute("select tiers from supplier_offers where id=%s and tenant_id=%s and supplier_id=%s", (body.offer_id, link["tenant_id"], link["supplier_id"])).fetchone()
        if not o or not any(int(t["min_packs"]) == body.min_packs for t in o["tiers"]):
            raise ApiError(404, "not_found", "no such price on your list")
        c.execute("""insert into supplier_price_updates(tenant_id,offer_id,min_packs,price,note) values (%s,%s,%s,%s,%s)
                     on conflict (offer_id,min_packs) where status='pending' do update set price=excluded.price, note=excluded.note, created_at=now()""",
                  (link["tenant_id"], body.offer_id, body.min_packs, body.price, (body.note or "").strip() or None))
        _log(c, link, "supplier_offers", body.offer_id, "price update proposed by the supplier")
    return JR({"ok": True}, status_code=201)
