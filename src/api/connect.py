"""LARIS Connect: a purchase order from another shop that uses LARIS becomes an order here, and the delivery date goes back, with nothing typed twice.

The buying shop makes its ordinary supplier link (portal.py) and sends it. This shop pastes it once. From then on that shop's open orders can be read here
and taken with one press. Only what the supplier page shows ever travels, in either direction; neither shop can see the other's data.
The other LARIS may be this server or any other one, so its address and its answer are treated as hostile (src/outbound.py: https, public addresses, no redirects)."""
import os
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, ValidationError

from .. import auth, db, mailer, pipeline, tgbots
from ..errors import ApiError
from ..fx import FxError, fetch
from . import deals, portal
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx

r = APIRouter(prefix="/api")
TOKEN = re.compile(r"/s/([A-Za-z0-9_-]{20,64})/?$")
MAX_ANSWER = 2 * 1024 * 1024


class TheirLine(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    qty: Decimal = Field(gt=0, lt=10**7)
    uom: str | None = Field(None, max_length=20)
    unit_price: Decimal = Field(ge=0, lt=10**9)


class TheirOrder(BaseModel):
    id: UUID
    doc_no: str = Field(min_length=1, max_length=80)
    status: str = Field(max_length=30)
    lines: list[TheirLine] = Field(max_length=200)
    total: Decimal
    expected_on: date | None = None
    supplier_confirmed_at: datetime | None = None
    supplier_date: date | None = None
    discount_pct: Decimal = Field(Decimal(0), ge=0, le=100)  # missing from a LARIS older than Connect
    sst_rate: Decimal = Field(Decimal(0), ge=0, le=100)
    round5: bool = False
    currency: str | None = Field(None, max_length=3)


class TheirPage(BaseModel):
    business: str = Field(min_length=1, max_length=200)
    orders: list[TheirOrder] = Field(max_length=50)


def _parse(link: str) -> tuple[str, str]:
    """-> (origin, token). The address of a supplier page: https://their-laris/#/s/<token>."""
    u = urlsplit(link.strip())
    m = TOKEN.search(u.fragment.split("?")[0])
    if u.scheme not in ("https", "http") or not u.hostname or not m or u.username or u.password:
        raise ApiError(422, "bad_link", "that is not a LARIS supplier link; copy the whole address of the page they sent you")
    return f"{u.scheme}://{u.netloc.lower()}", m[1]


def _here(origin: str, request: Request) -> bool:
    """True when the link points at this very server: it is asked directly, since a server often cannot reach its own public address."""
    mine = {request.headers.get("host", "").lower(), urlsplit(mailer.base_url() or "").netloc.lower(), *os.environ.get("OLD_ADDRESSES", "").lower().replace(",", " ").split()}
    return urlsplit(origin).netloc in mine - {""}


def _ask(request: Request, ctx: Ctx, link: str, confirm: tuple[UUID, portal.Confirm] | None = None):
    """Their supplier page, or (confirm) this shop's answer to one order on it."""
    origin, token = _parse(link)
    if _here(origin, request):  # the shop next door: the link opens that business on this same connection, for this one question, as it would for any holder
        c, scope = ctx.conn, "select set_config('laris.role', %s, true), set_config('laris.actor', %s, true), set_config('laris.tenant', %s, true)"
        was = c.execute("select current_setting('laris.role') as r, current_setting('laris.actor') as a, current_setting('laris.tenant') as t").fetchone()
        c.execute(scope, ("staff", portal.ACTOR, db.ALL_TENANTS))
        theirs = portal.open_link(c, token)
        said = portal.confirm_in(c, theirs, *confirm) if confirm else portal.view_of(c, theirs)
        c.execute(scope, (was["r"], was["a"], was["t"]))
        db.zone(c, was["t"])  # an error above ends the whole request, so nothing runs in the other scope
        return said
    try:
        return fetch(f"{origin}/api/public/supplier/{token}" + (f"/orders/{confirm[0]}/confirm" if confirm else ""),
                     body=confirm[1].model_dump(mode="json") if confirm else None, cap=MAX_ANSWER)
    except FxError as e:
        if str(e) == "bad_address":
            raise ApiError(422, "bad_address", "their LARIS must be on the public internet with an https address") from None
        if str(e) == "refused":
            raise ApiError(409, "link_refused", "their LARIS did not accept this link; it may have ended or been replaced. Ask them for a new one") from None
        raise ApiError(502, "no_answer", "their LARIS did not answer; try again in a few minutes") from None


def _page(request: Request, ctx: Ctx, link: str) -> TheirPage:
    try:
        return TheirPage.model_validate(_ask(request, ctx, link))
    except ValidationError:
        raise ApiError(502, "no_answer", "their LARIS did not answer; try again in a few minutes") from None


def _link(ctx: Ctx, lid: UUID, lock: bool = False) -> dict:
    x = ctx.conn.execute("select l.id, l.party_id, l.url_enc, p.name from shop_links l join parties p on p.id=l.party_id where l.id=%s and l.tenant_id=%s"
                         + (" for update of l" if lock else ""), (lid, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "shop not found")
    return x


def _taken(ctx: Ctx, party_id) -> dict[str, dict]:
    """Their order number -> the order here. An order typed in by hand from the same paper counts too, so none is made twice."""
    return {x["ref"].lower(): x for x in ctx.conn.execute("""select id, doc_no, ref, job_id from chain_docs where tenant_id=%s and party_id=%s and kind='cpo'
                                                             and ref is not null and status <> 'cancelled'""", (ctx.tenant_id, party_id)).fetchall()}


class ShopIn(BaseModel, extra="forbid"):
    supplier_link: str = Field(min_length=20, max_length=600)


@r.get("/shops")
def shops(ctx: Ctx = Depends(read_ctx)):
    """The shops that send this one their orders from their own LARIS. The links themselves are never shown again."""
    require_perm(ctx, "manage_contacts")
    return reply(ctx, ctx.conn.execute("select l.id, p.name, l.host, l.created_at, l.party_id from shop_links l join parties p on p.id=l.party_id where l.tenant_id=%s order by p.name",
                                       (ctx.tenant_id,)).fetchall())


@r.post("/shops")
def add_shop(body: ShopIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Owner. Paste the supplier link another shop sent. It is opened once to see whose it is; that shop becomes (or already is) a customer here.
    The same shop's newer link takes the place of the old one."""
    require_owner(ctx)
    throttle(f"connect:{ctx.tenant_id}", 20, 600, "Too many tries. Wait a while.")
    c, link = ctx.conn, body.supplier_link.strip()
    origin, token = _parse(link)
    if c.execute("select 1 from supplier_links where token_hash=%s and tenant_id=%s", (auth.token_hash(token), ctx.tenant_id)).fetchone():
        raise ApiError(409, "own_link", "that is your own supplier link; send it to your supplier. Here you paste one that a customer sent you")
    name = " ".join(_page(request, ctx, link).business.split())
    p = c.execute("select id from parties where tenant_id=%s and role='customer' and lower(name)=lower(%s)", (ctx.tenant_id, name)).fetchone()
    if not p:
        p = c.execute("insert into parties(tenant_id, role, name) values (%s,'customer',%s) returning id", (ctx.tenant_id, name)).fetchone()
        audit(ctx, "parties", p["id"], "contact added (customer)")
    x = c.execute("""insert into shop_links(tenant_id, party_id, url_enc, host, created_by) values (%s,%s,%s,%s,%s)
                     on conflict (tenant_id, party_id) do update set url_enc=excluded.url_enc, host=excluded.host, created_by=excluded.created_by, created_at=now()
                     returning id, host""", (ctx.tenant_id, p["id"], tgbots.encrypt(f"{origin}/#/s/{token}"), urlsplit(origin).netloc, ctx.user_id)).fetchone()
    audit(ctx, "shop_links", x["id"], f"connected to {name} at {x['host']}")
    return reply(ctx, {"id": x["id"], "name": name, "host": x["host"]}, 201)


@r.delete("/shops/{lid}")
def drop_shop(lid: UUID, ctx: Ctx = Depends(write_ctx)):
    """Owner. Forget the link. Orders already taken and the customer stay."""
    require_owner(ctx)
    x = _link(ctx, lid)
    ctx.conn.execute("delete from shop_links where id=%s", (lid,))
    audit(ctx, "shop_links", lid, f"disconnected from {x['name']}")
    return reply(ctx, {"ok": True})


@r.get("/shops/{lid}/orders")
def their_orders(lid: UUID, request: Request, ctx: Ctx = Depends(read_ctx)):
    """Their orders to this shop, read from their LARIS now, each with the order it became here (`taken`), if any."""
    require_perm(ctx, "manage_contacts")
    throttle(f"connect:{ctx.tenant_id}", 60, 600, "Too many tries. Wait a while.")
    x = _link(ctx, lid)
    taken = _taken(ctx, x["party_id"])
    return reply(ctx, [{**o.model_dump(), "taken": taken.get(o.doc_no.lower())} for o in _page(request, ctx, tgbots.decrypt(x["url_enc"])).orders])


@r.post("/shops/{lid}/orders/{oid}/take")
def take(lid: UUID, oid: UUID, body: portal.Confirm, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Owner. Make their order an order here (a confirmed customer PO and its job) and confirm it to them with the delivery date.
    Their LARIS is told last: if it does not take the answer, nothing is made here either."""
    require_owner(ctx)
    today = pipeline.today_my()
    if body.delivery_date and not today <= body.delivery_date <= today + timedelta(days=365):
        raise ApiError(422, "bad_date", "give a delivery date from today to a year ahead")
    x = _link(ctx, lid, lock=True)  # two presses at once: the second waits, then finds the order taken
    link = tgbots.decrypt(x["url_enc"])
    o = next((o for o in _page(request, ctx, link).orders if o.id == oid), None)
    if not o or o.status not in ("sent", "partially_received"):
        raise ApiError(409, "order_closed", "this order is no longer open at their side")
    if o.currency not in (None, "MYR"):
        raise ApiError(409, "foreign_order", "this order is not in ringgit; enter it by hand")
    if o.doc_no.lower() in _taken(ctx, x["party_id"]):
        raise ApiError(409, "duplicate_po", "this customer's PO number is already recorded")
    doc = deals.make(ctx, "cpo", party_id=x["party_id"], lines=[l.model_dump() for l in o.lines], discount_pct=o.discount_pct, sst_rate=o.sst_rate, round5=o.round5,
                     ref=o.doc_no, new_job=True)
    c = ctx.conn
    c.execute("update chain_docs set status='confirmed' where id=%s", (doc["id"],))
    c.execute("update jobs set due_on=%s where id=%s", (body.delivery_date or o.expected_on, doc["job_id"]))
    audit(ctx, "chain_docs", doc["id"], f"{doc['doc_no']}: taken from {x['name']} ({o.doc_no}) and confirmed to them", None, {"status": "confirmed"})
    _ask(request, ctx, link, (oid, body))
    return reply(ctx, {"id": doc["id"], "doc_no": doc["doc_no"], "job_id": doc["job_id"], "total": doc["total"], "same_total": doc["total"] == o.total}, 201)
