"""Stock (LARIS 2.0 batch B): a ledger by place and batch with expiry, items with reorder points, and reorder suggestions the owner approves into a draft supplier PO.
Quantities are Decimal; anything that decides from a quantity locks the stock item row first."""
import math
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from . import deals
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_owner, require_perm, write_ctx
from .suppliers import OFFER_SQL

r = APIRouter(prefix="/api/stock")
OPEN_PO = ["draft", "pending_approval", "sent", "partially_received"]
Qty = Field(None, ge=0, max_digits=14, decimal_places=3)


def item(ctx: Ctx, item_id: UUID, lock: bool = False) -> dict:
    row = ctx.conn.execute("select * from stock_items where id=%s and tenant_id=%s" + (" for update" if lock else ""), (item_id, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "stock item not found")
    return row


def open_po(ctx: Ctx, item_id) -> dict | None:
    return ctx.conn.execute("""select d.id, d.doc_no, d.status, d.expected_on from stock_reorders s join chain_docs d on d.id = s.chain_doc_id
                               where s.tenant_id=%s and s.stock_item_id=%s and d.status = any(%s) order by d.created_at desc limit 1""",
                            (ctx.tenant_id, item_id, OPEN_PO)).fetchone()


def available(it: dict) -> Decimal:
    return it["on_hand"] - it["reserved"]


def suggested_qty(it: dict) -> Decimal | None:
    """None while there is enough. Otherwise the owner's reorder quantity, or what brings it back to twice the reorder point."""
    point = it["reorder_point"]
    if point is None or available(it) > point:
        return None
    return it["reorder_qty"] or max(point * 2 - available(it), Decimal(1))


def best_offer(ctx: Ctx, it: dict, qty: Decimal, vendor_id: UUID | None = None) -> dict | None:
    """The cheapest per unit among suppliers' offers for this item key in this unit: whole packs, the minimum order and the price tier respected."""
    rows = ctx.conn.execute(OFFER_SQL.replace("where o.tenant_id=%s", "join products pr on pr.id=o.product_id where o.tenant_id=%s")
                            + " and pr.item_key=%s and lower(pr.base_uom)=lower(%s) and coalesce(sp.standing,'') <> 'blocked'"
                              " and (o.valid_until is null or o.valid_until >= %s)", (ctx.tenant_id, it["item_key"], it["uom"], pipeline.today_my())).fetchall()
    best = None
    rows = [o for o in rows if vendor_id is None or o["supplier_id"] == vendor_id]
    for o in rows:
        packs = math.ceil(max(qty, o["moq"] or 0) / o["pack_size"])
        tiers = sorted((int(t["min_packs"]), Decimal(str(t["price"]))) for t in o["tiers"])
        price = next((p for m, p in reversed(tiers) if m <= packs), tiers[0][1])
        packs = max(packs, tiers[0][0])
        price = (price * (100 - o["discount_pct"]) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        per_unit = price / o["pack_size"]
        if best is None or per_unit < best["per_unit"]:
            best = {"vendor_id": o["supplier_id"], "vendor": o["supplier_name"], "packs": packs, "pack_label": o["pack_label"], "pack_size": o["pack_size"],
                    "pack_price": price, "per_unit": per_unit, "lead_days": o["lead_days"], "qty": packs * o["pack_size"]}
    return best


@r.get("")
def overview(ctx: Ctx = Depends(read_ctx)):
    """Every stock item, what is on order, and a reorder suggestion where it is at or below its reorder point. Supplier prices need view_costs."""
    require_perm(ctx, "manage_contacts")
    lots: dict = {}
    for x in ctx.conn.execute("""select l.stock_item_id, l.location_id, p.name as location, l.batch, l.expires_on, l.qty from stock_lots l
                                 join stock_locations p on p.id = l.location_id where l.tenant_id=%s and l.qty > 0
                                 order by l.expires_on nulls last, p.name, l.batch""", (ctx.tenant_id,)).fetchall():
        lots.setdefault(x["stock_item_id"], []).append(x)
    places = ctx.conn.execute("select id, name from stock_locations where tenant_id=%s order by created_at, name", (ctx.tenant_id,)).fetchall()
    items = []
    for it in ctx.conn.execute("select * from stock_items where tenant_id=%s order by lower(name), id", (ctx.tenant_id,)).fetchall():
        po, want = open_po(ctx, it["id"]), suggested_qty(it)
        s = None
        if want is not None and not po:
            s = {"qty": want, "offer": best_offer(ctx, it, want) if ctx.costs else None}
        items.append({**it, "available": available(it), "open_po": po, "suggestion": s, "lots": lots.get(it["id"], [])})
    keys = ctx.conn.execute("""select distinct on (item_key) item_key, uom from cost_items where tenant_id=%s
                               order by item_key, effective_date desc, created_at desc""", (ctx.tenant_id,)).fetchall()
    vendors = ctx.conn.execute("select id, name from parties where tenant_id=%s and role='supplier' order by name", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"items": items, "known_keys": keys, "vendors": vendors, "locations": places, "today": pipeline.today_my()})


class ItemIn(BaseModel, extra="forbid"):
    item_key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,60}$")
    name: str = Field(min_length=1, max_length=120)
    uom: str = Field(min_length=1, max_length=20)
    reorder_point: Decimal | None = Qty
    reorder_qty: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=3)
    barcode: str | None = Field(None, max_length=100)


def _check_unit(ctx: Ctx, key: str, uom: str) -> None:
    """Bills of material count in the cost book's unit: stock of the same key must too."""
    c = ctx.conn.execute("select uom from cost_items where tenant_id=%s and item_key=%s order by effective_date desc limit 1", (ctx.tenant_id, key)).fetchone()
    if c and c["uom"] and c["uom"].lower() != uom.strip().lower():
        raise ApiError(422, "bad_unit", f"the cost book counts {key} in {c['uom']}: use the same unit")


@r.post("/items")
def add_item(body: ItemIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    _check_unit(ctx, body.item_key, body.uom)
    with guarded():
        iid = ctx.conn.execute("insert into stock_items(tenant_id,item_key,name,uom,reorder_point,reorder_qty,barcode) values (%s,%s,%s,%s,%s,%s,%s) returning id",
                               (ctx.tenant_id, body.item_key, body.name.strip(), body.uom.strip(), body.reorder_point, body.reorder_qty,
                                (body.barcode or "").strip() or None)).fetchone()["id"]
    audit(ctx, "stock_items", iid, "stock item added")
    return reply(ctx, {"id": iid}, 201)


class ItemEdit(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=120)
    reorder_point: Decimal | None = Qty
    reorder_qty: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=3)
    barcode: str | None = Field(None, max_length=100)


@r.put("/items/{item_id}")
def edit_item(item_id: UUID, body: ItemEdit, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    item(ctx, item_id, lock=True)
    with guarded():
        ctx.conn.execute("update stock_items set name=%s, reorder_point=%s, reorder_qty=%s, barcode=%s where id=%s",
                         (body.name.strip(), body.reorder_point, body.reorder_qty, (body.barcode or "").strip() or None, item_id))
    audit(ctx, "stock_items", item_id, "stock item changed")
    return reply(ctx, {"ok": True})


def move_stock(ctx: Ctx, item_id, location_id, batch: str, qty: Decimal, kind: str, note=None, expires_on=None, job_id=None) -> None:
    """One ledger line; the database applies it to the balances and refuses to go below zero."""
    with guarded():
        ctx.conn.execute("""insert into stock_moves(tenant_id,stock_item_id,location_id,batch,expires_on,qty,kind,note,job_id,created_by)
                            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                         (ctx.tenant_id, item_id, location_id, batch, expires_on, qty, kind, note, job_id, ctx.user_id))


def default_location(ctx: Ctx):
    return ctx.conn.execute("select stock_default_location(%s) as id", (ctx.tenant_id,)).fetchone()["id"]


def _location(ctx: Ctx, location_id: UUID | None):
    if location_id is None:
        return default_location(ctx)
    if not ctx.conn.execute("select 1 from stock_locations where id=%s and tenant_id=%s", (location_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such location")
    return location_id


class LocationIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=60)


@r.post("/locations")
def add_location(body: LocationIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    default_location(ctx)  # the first place stays the default
    with guarded():
        lid = ctx.conn.execute("insert into stock_locations(tenant_id,name) values (%s,%s) returning id", (ctx.tenant_id, body.name.strip())).fetchone()["id"]
    return reply(ctx, {"id": lid}, 201)


class MoveIn(BaseModel, extra="forbid"):
    action: Literal["receive", "use", "count", "transfer"]
    qty: Decimal = Field(ge=0, max_digits=14, decimal_places=3)  # for 'count': what is on that shelf now
    location_id: UUID | None = None
    to_location_id: UUID | None = None
    batch: str = Field("", max_length=60)
    expires_on: date | None = None
    note: str | None = Field(None, max_length=200)


@r.post("/items/{item_id}/move")
def move(item_id: UUID, body: MoveIn, ctx: Ctx = Depends(write_ctx)):
    """Receive, use, count or transfer stock of one place and batch. Every change is a ledger line."""
    require_perm(ctx, "manage_contacts")
    item(ctx, item_id, lock=True)
    loc, batch = _location(ctx, body.location_id), body.batch.strip()
    lot = ctx.conn.execute("select qty, expires_on from stock_lots where stock_item_id=%s and location_id=%s and batch=%s", (item_id, loc, batch)).fetchone()
    expires = body.expires_on or (lot and lot["expires_on"])
    if body.action == "count":
        if diff := body.qty - (lot["qty"] if lot else 0):
            move_stock(ctx, item_id, loc, batch, diff, "count", body.note, expires)
    elif not body.qty:
        raise ApiError(422, "bad_qty", "the quantity must be above zero")
    elif body.action == "transfer":
        if body.to_location_id is None or (to := _location(ctx, body.to_location_id)) == loc:
            raise ApiError(422, "bad_location", "choose a different place to move it to")
        move_stock(ctx, item_id, loc, batch, -body.qty, "transfer", body.note)
        move_stock(ctx, item_id, to, batch, body.qty, "transfer", body.note, expires)
    else:
        move_stock(ctx, item_id, loc, batch, body.qty if body.action == "receive" else -body.qty, body.action, body.note, expires)
    return reply(ctx, {"on_hand": item(ctx, item_id)["on_hand"]})


@r.get("/items/{item_id}/moves")
def moves(item_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    item(ctx, item_id)
    return reply(ctx, ctx.conn.execute("""select m.created_at, m.kind, m.qty, m.batch, m.note, l.name as location, u.name as by from stock_moves m
                                          join stock_locations l on l.id = m.location_id left join users u on u.id = m.created_by
                                          where m.tenant_id=%s and m.stock_item_id=%s order by m.created_at desc, m.id limit 50""", (ctx.tenant_id, item_id)).fetchall())


def receive_into_stock(ctx: Ctx, spo_id, note: dict) -> None:
    """Goods received against a supplier PO that came from a reorder go onto the shelf, the GRN number as the batch."""
    links = {x["line_no"]: x for x in ctx.conn.execute("select line_no, stock_item_id, units_per from stock_reorders where chain_doc_id=%s and tenant_id=%s",
                                                       (spo_id, ctx.tenant_id)).fetchall()}
    for ln in note["lines"]:
        good = Decimal(ln["qty"]) - Decimal(ln.get("defective", 0))
        if (x := links.get(ln["src"])) and good > 0:
            move_stock(ctx, x["stock_item_id"], default_location(ctx), note["doc_no"], (good * x["units_per"]).quantize(Decimal("0.001")), "receive")


class Reorder(BaseModel, extra="forbid"):
    vendor_id: UUID
    qty: Decimal = Field(gt=0, lt=10**7, decimal_places=3)  # in the stock unit
    unit_price: Decimal | None = Field(None, ge=0, lt=10**9)  # per stock unit; not needed when the supplier has an offer


@r.post("/items/{item_id}/reorder")
def approve_reorder(item_id: UUID, body: Reorder, ctx: Ctx = Depends(write_ctx)):
    """The owner approves a suggestion: a DRAFT supplier PO is made (nothing is sent; it goes out through Supplier orders like any other)."""
    require_owner(ctx)
    it = item(ctx, item_id, lock=True)  # two approvals at once: the second waits here, then sees the first one's order
    if po := open_po(ctx, item_id):
        raise ApiError(409, "already_ordered", f"{po['doc_no']} is already open for this item")
    deals.party(ctx, body.vendor_id, "supplier")
    offer = best_offer(ctx, it, body.qty, body.vendor_id)
    expected = None
    if offer and body.unit_price is None:
        qty, uom, price, per = offer["packs"], offer["pack_label"], offer["pack_price"], offer["pack_size"]
        expected = pipeline.today_my() + timedelta(days=offer["lead_days"])
    elif body.unit_price is not None:
        qty, uom, price, per = body.qty, it["uom"], body.unit_price, Decimal(1)
    else:
        raise ApiError(422, "price_needed", "type a unit price: this supplier has no offer on file for this item")
    doc = deals.make(ctx, "spo", party_id=body.vendor_id, lines=[{"description": it["name"], "qty": qty, "uom": uom, "unit_price": price}],
                     note=f"Reorder of {it['name']}")
    ctx.conn.execute("update chain_docs set expected_on=%s where id=%s", (expected, doc["id"]))
    ctx.conn.execute("insert into stock_reorders(chain_doc_id,line_no,tenant_id,stock_item_id,units_per) values (%s,1,%s,%s,%s)",
                     (doc["id"], ctx.tenant_id, item_id, per))
    audit(ctx, "stock_items", item_id, f"reorder approved: {doc['doc_no']}")
    return reply(ctx, {"id": doc["id"], "doc_no": doc["doc_no"]}, 201)


@r.get("/jobs/{job_id}")
def job_materials(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """What this order's bill of materials holds or has taken from stock."""
    if not ctx.conn.execute("select 1 from jobs where id=%s and tenant_id=%s", (job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such order")
    return reply(ctx, ctx.conn.execute("""select i.name, i.uom, v.qty, v.state, v.short from stock_reservations v join stock_items i on i.id = v.stock_item_id
                                          join jobs j on j.quote_id = v.document_id where j.id=%s and v.tenant_id=%s order by i.name""", (job_id, ctx.tenant_id)).fetchall())


WEEKS = 4


@r.get("/forecast")
def forecast(ctx: Ctx = Depends(read_ctx)):
    """Demand per item as a simple moving average of what the ledger shows as used (by hand or by jobs) in the last four 7-day weeks.
    An item first stocked more recently is averaged over the weeks it has existed. The numbers behind each figure come with it."""
    require_perm(ctx, "manage_contacts")
    today = pipeline.today_my()
    rows = ctx.conn.execute("""select i.id, i.name, i.uom, i.item_key, i.on_hand - i.reserved as available, i.reorder_point,
                                 (min(m.created_at) at time zone current_setting('TimeZone'))::date as since
                               from stock_items i join stock_moves m on m.stock_item_id = i.id
                               where i.tenant_id=%s group by i.id order by lower(i.name)""", (ctx.tenant_id,)).fetchall()
    used: dict = {}
    for x in ctx.conn.execute("""select stock_item_id, (%s::date - (created_at at time zone current_setting('TimeZone'))::date) / 7 as ago, -sum(qty) as qty
                                 from stock_moves where tenant_id=%s and kind in ('use','bom') group by 1, 2""", (today, ctx.tenant_id)).fetchall():
        used[x["stock_item_id"], x["ago"]] = x["qty"]
    items = []
    for it in rows:
        n = min(WEEKS, (today - it["since"]).days // 7 + 1)
        weekly = [used.get((it["id"], ago), Decimal(0)) for ago in range(n - 1, -1, -1)]  # oldest first; the last one is the seven days up to today
        per_week = (sum(weekly) / n).quantize(Decimal("0.001"), ROUND_HALF_UP)
        if not per_week:
            continue
        offer = best_offer(ctx, it, per_week)
        lead = offer["lead_days"] if offer else None
        items.append({"id": it["id"], "name": it["name"], "uom": it["uom"], "weekly": weekly, "weeks": n, "per_week": per_week, "available": it["available"],
                      "weeks_left": max(it["available"] / per_week, Decimal(0)).quantize(Decimal("0.1"), ROUND_HALF_UP),
                      "lead_days": lead, "reorder_point": it["reorder_point"],
                      "suggested_point": (per_week * lead / 7).quantize(Decimal("0.001"), ROUND_HALF_UP) if lead else None})
    return reply(ctx, items)
