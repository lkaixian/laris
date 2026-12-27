"""Quoting settings and tools (owner): the pricing rules the engine in src/pricing.py reads, and a price calculator."""
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, ROUND_UP, Decimal
from statistics import median
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, StringConstraints, field_validator

from .. import db, fx, numbering, pipeline, pricing, tgbots
from ..errors import ApiError
from ..templates import load_template
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .public_api import current_costs
from .routes import get_doc

r = APIRouter(prefix="/api")
BIG = Decimal(10) ** 9


def tenant_template(ctx: Ctx):
    t = dict(ctx.conn.execute("select * from tenants where id=%s", (ctx.tenant_id,)).fetchone())
    return t, pricing.with_rules(load_template(t["trade_template"]), t)


class AreaProduct(BaseModel, extra="forbid"):
    key: str | None = Field(None, pattern=r"^area_[a-z0-9_]{1,35}$")  # none = a new product
    name: str = Field(min_length=1, max_length=60)
    unit: Literal["sqft", "m2"]
    rate: Decimal = Field(gt=0, lt=BIG, decimal_places=2)
    cost: Decimal | None = Field(None, ge=0, lt=BIG, decimal_places=2)
    min_area: Decimal = Field(Decimal(0), ge=0, lt=10000, decimal_places=2)
    ask: list[Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,29}$")]] = Field(default_factory=list, max_length=5)  # details to ask the customer for when an enquiry leaves them out


class Loyalty(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=40)
    discount_pct: Decimal = Field(ge=0, le=90, decimal_places=2)


class Volume(BaseModel, extra="forbid"):
    min_subtotal: Decimal = Field(gt=0, lt=BIG, decimal_places=2)  # the items before any discount or charge
    discount_pct: Decimal = Field(gt=0, le=90, decimal_places=2)


class PriceRules(BaseModel, extra="forbid"):
    markup_pct: Decimal | None = Field(None, ge=0, le=1000, decimal_places=2)  # null = each product keeps the trade template's markup
    volume: list[Volume] = Field(default_factory=list, max_length=10)
    minimum_charge: Decimal = Field(Decimal(0), ge=0, lt=BIG, decimal_places=2)
    rush_pct: Decimal = Field(Decimal(0), ge=0, le=300, decimal_places=2)
    peak_pct: Decimal = Field(Decimal(0), ge=0, le=300, decimal_places=2)
    peak_from: str | None = None  # MM-DD
    peak_to: str | None = None
    area: list[AreaProduct] = Field(default_factory=list, max_length=50)
    loyalty: list[Loyalty] = Field(default_factory=list, max_length=10)

    @field_validator("peak_from", "peak_to")
    @classmethod
    def day(cls, v):
        if v:
            if not re.fullmatch(r"\d\d-\d\d", v):
                raise ValueError("use MM-DD")
            date.fromisoformat("2024-" + v)  # a leap year, so 02-29 is allowed
        return v or None


@r.get("/settings/price-rules")
def get_rules(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    t, tpl = tenant_template(ctx)
    return reply(ctx, {"rules": PriceRules(**(t["price_rules"] or {})).model_dump(mode="json"),
                       "products": [{"key": k, "name": x.get("description", k), "uom": x["uom"], "by_area": "area" in x} for k, x in tpl["recipes"].items()]})


@r.put("/settings/price-rules")
def put_rules(body: PriceRules, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    keys = set()
    for a in body.area:
        slug = re.sub(r"[^a-z0-9]+", "_", a.name.lower()).strip("_")[:30]
        a.key = a.key or f"area_{slug or secrets.token_hex(4)}"
        while a.key in keys:
            a.key = f"area_{secrets.token_hex(4)}"
        keys.add(a.key)
    old = ctx.conn.execute("select price_rules from tenants where id=%s for update", (ctx.tenant_id,)).fetchone()["price_rules"]
    ctx.conn.execute("update tenants set price_rules=%s, price_rules_first_at=coalesce(price_rules_first_at, now()) where id=%s", (Jsonb(body.model_dump(mode="json")), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "pricing rules changed", old, body.model_dump(mode="json"))
    return get_rules(ctx)


class PreviewItem(BaseModel, extra="forbid"):
    key: str = Field(min_length=1, max_length=60)
    qty: Decimal = Field(gt=0, le=pipeline.MAX_QTY)
    width: Decimal | None = Field(None, gt=0, lt=BIG)
    height: Decimal | None = Field(None, gt=0, lt=BIG)
    size_unit: Literal["mm", "cm", "m", "in", "ft"] | None = None


class Preview(BaseModel, extra="forbid"):
    items: list[PreviewItem] = Field(min_length=1, max_length=pipeline.MAX_ITEMS)
    rush: bool = False
    customer_id: UUID | None = None


@r.post("/price-preview")
def preview(body: Preview, ctx: Ctx = Depends(write_ctx)):
    """What the engine would charge today. Nothing is stored."""
    require_owner(ctx)
    t, tpl = tenant_template(ctx)
    items = [{"item_key": i.key, "qty": i.qty, "attrs": {k: v for k, v in (("width", i.width), ("height", i.height), ("size_unit", i.size_unit)) if v}}
             for i in body.items]
    try:
        q = pricing.price_quote(items, current_costs(ctx.conn, ctx.tenant_id), tpl, t, rush=body.rush, today=pipeline.today_my(),
                                customer=pipeline.customer_pricing(ctx.conn, t, body.customer_id) if body.customer_id else None)
    except pricing.MissingCost as e:
        raise ApiError(422, "missing_cost", f"no current supplier cost for {e.args[0]}")
    except (KeyError, ValueError) as e:
        raise ApiError(422, "bad_items", str(e.args[0]))  # str() of a KeyError adds quotes
    return reply(ctx, {"lines": [{"description": x["description"] or tpl["recipes"][x["item_key"]].get("description", x["item_key"]),
                                  "qty": x["qty"], "unit_price": x["unit_price"], "line_total": x["line_total"]} for x in q["lines"]],
                       "total": q["subtotal"],
                       "below_margin_floor": bool(pricing.margin_guard(q, t["min_margin_pct"]))})


# ---- good / better / best and add-ons on one quote
class Option(BaseModel, extra="forbid"):
    kind: Literal["tier", "addon"]  # tier: pick at most one instead of the quote as it stands ("good"); addon: any number
    name: str = Field(min_length=1, max_length=80)
    details: str = Field("", max_length=300)
    price: Decimal = Field(ge=0, lt=BIG, decimal_places=2)  # what it ADDS to the quote as it stands


class Options(BaseModel, extra="forbid"):
    options: list[Option] = Field(max_length=12)


def draft_quote(ctx: Ctx, doc_id: UUID) -> dict:
    d = get_doc(ctx, doc_id, lock=True)
    if d["direction"] != "out":
        raise ApiError(404, "not_found", "not a customer quote")
    if d["status"] != "draft":
        raise ApiError(409, "locked", f"quote is {d['status']}; this can only be changed while it is a draft")
    return d


@r.put("/documents/{doc_id}/options")
def put_options(doc_id: UUID, body: Options, ctx: Ctx = Depends(write_ctx)):
    """Owner only and only while a draft, so approving the quote approves the option prices too."""
    require_owner(ctx)
    draft_quote(ctx, doc_id)
    if sum(o.kind == "tier" for o in body.options) > 2:
        raise ApiError(422, "too_many_tiers", "the quote itself is Good; add at most Better and Best")
    out = [{"id": secrets.token_hex(4), **o.model_dump(mode="json")} for o in body.options]
    ctx.conn.execute("update documents set options=%s where id=%s", (Jsonb(out), doc_id))
    audit(ctx, "documents", doc_id, "quote options changed", None, {"options": out})
    return reply(ctx, {"options": out})


# ---- one customer's own prices and loyalty tier
class CustomerPrices(BaseModel, extra="forbid"):
    tier: str | None = Field(None, max_length=40)
    prices: dict[str, Annotated[Decimal, Field(ge=0, lt=BIG, decimal_places=2)]] = Field(default_factory=dict, max_length=200)


def _customer(ctx: Ctx, cid: UUID) -> dict:
    require_owner(ctx)
    p = ctx.conn.execute("select price_list, price_tier from parties where id=%s and tenant_id=%s and role='customer'",
                         (cid, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "customer not found")
    return p


@r.get("/customers/{cid}/prices")
def get_prices(cid: UUID, ctx: Ctx = Depends(read_ctx)):
    p = _customer(ctx, cid)
    t, tpl = tenant_template(ctx)
    return reply(ctx, {"tier": p["price_tier"], "prices": p["price_list"] or {},
                       "tiers": (t["price_rules"] or {}).get("loyalty") or [],
                       "products": [{"key": k, "name": x.get("description", k)} for k, x in tpl["recipes"].items()]})


@r.put("/customers/{cid}/prices")
def put_prices(cid: UUID, body: CustomerPrices, ctx: Ctx = Depends(write_ctx)):
    p = _customer(ctx, cid)
    t, tpl = tenant_template(ctx)
    if body.tier and body.tier not in [x["name"] for x in (t["price_rules"] or {}).get("loyalty") or []]:
        raise ApiError(422, "unknown_tier", "add this loyalty tier under Settings, Quotes first")
    if unknown := sorted(set(body.prices) - set(tpl["recipes"])):
        raise ApiError(422, "unknown_product", "unknown product: " + ", ".join(unknown))
    new = {k: str(v) for k, v in body.prices.items()}
    ctx.conn.execute("update parties set price_list=%s, price_tier=%s where id=%s", (Jsonb(new), body.tier or None, cid))
    audit(ctx, "parties", cid, "customer prices changed", {"tier": p["price_tier"], "prices": p["price_list"]}, {"tier": body.tier, "prices": new})
    return get_prices(cid, ctx)


# ---- discounts: each staff role may give up to its own limit; more, or below the margin floor, waits for the owner
CHARGE = "(item_key is null and price_source='fixed_rate_card')"  # rush / peak / minimum charge lines are never discounted


class Limits(BaseModel, extra="forbid"):
    limits: dict[UUID, Annotated[Decimal, Field(ge=0, le=90, decimal_places=2)]] = Field(max_length=50)


@r.get("/settings/discount-limits")
def get_limits(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute("""select id, name, max_discount_pct from roles where tenant_id=%s and class='staff'
                                          order by is_system desc, name""", (ctx.tenant_id,)).fetchall())


@r.put("/settings/discount-limits")
def put_limits(body: Limits, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    for rid, pct in body.limits.items():
        ctx.conn.execute("update roles set max_discount_pct=%s where id=%s and tenant_id=%s and class='staff'", (pct, rid, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "discount limits changed", None, {str(k): str(v) for k, v in body.limits.items()})
    return get_limits(ctx)


def _limit(ctx: Ctx):
    """None = no limit (owner)."""
    if ctx.owner:
        return None
    return ctx.conn.execute("""select coalesce((select r.max_discount_pct from users u join roles r on r.id=u.role_id where u.id=%s),
                                  (select max_discount_pct from roles where tenant_id=%s and key='staff'), 0) as pct""",
                            (ctx.user_id, ctx.tenant_id)).fetchone()["pct"]


def _under_floor(ctx: Ctx, doc_id: UUID, pct: Decimal) -> bool:
    return ctx.conn.execute("""select 1 from v_quote_margin m, tenants t where m.quote_id=%(d)s and t.id=%(t)s and m.sell_price > 0
                                 and (m.qty * m.sell_price * (1 - %(p)s::numeric / 100) - m.line_cost)
                                     < t.min_margin_pct / 100 * (m.qty * m.sell_price * (1 - %(p)s::numeric / 100)) limit 1""",
                            {"d": doc_id, "t": ctx.tenant_id, "p": pct}).fetchone() is not None


def _apply(ctx: Ctx, doc_id: UUID, pct: Decimal):
    ctx.conn.execute(f"update document_lines set discount_pct=%s where document_id=%s and not is_header and not {CHARGE}",
                     (pct or None, doc_id))
    ctx.conn.execute("update documents set discount_request=null where id=%s", (doc_id,))
    audit(ctx, "documents", doc_id, f"discount {pct}% put on the quote")


class Discount(BaseModel, extra="forbid"):
    pct: Decimal = Field(ge=0, le=90, decimal_places=2)
    reason: str = Field("", max_length=200)


@r.get("/documents/{doc_id}/discount")
def get_discount(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    get_doc(ctx, doc_id)
    req = ctx.conn.execute("select discount_request from documents where id=%s", (doc_id,)).fetchone()["discount_request"]
    return reply(ctx, {"limit": _limit(ctx), "request": req})


@r.post("/documents/{doc_id}/discount")
def discount(doc_id: UUID, body: Discount, ctx: Ctx = Depends(write_ctx)):
    """Sets this discount on every priced line of a draft (replacing line discounts). Over the person's limit, or under the margin
    floor, it is only recorded as a request."""
    require_perm(ctx, "manage_contacts")
    draft_quote(ctx, doc_id)
    limit = _limit(ctx)
    if limit is not None and (body.pct > limit or (body.pct > 0 and _under_floor(ctx, doc_id, body.pct))):
        req = {"pct": str(body.pct), "reason": body.reason, "by": str(ctx.user_id), "name": ctx.name}
        ctx.conn.execute("update documents set discount_request=%s where id=%s", (Jsonb(req), doc_id))
        audit(ctx, "documents", doc_id, f"discount {body.pct}% asked for", None, req)
        return reply(ctx, {"status": "needs_owner"}, 202)
    _apply(ctx, doc_id, body.pct)
    return reply(ctx, {"status": "applied"})


class DiscountDecision(BaseModel, extra="forbid"):
    approve: bool


@r.post("/documents/{doc_id}/discount/decide")
def decide_discount(doc_id: UUID, body: DiscountDecision, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    draft_quote(ctx, doc_id)
    req = ctx.conn.execute("select discount_request from documents where id=%s", (doc_id,)).fetchone()["discount_request"]
    if not req:
        raise ApiError(409, "no_request", "no discount is waiting")
    if body.approve:
        _apply(ctx, doc_id, Decimal(req["pct"]))
    else:
        ctx.conn.execute("update documents set discount_request=null where id=%s", (doc_id,))
        audit(ctx, "documents", doc_id, f"discount {req['pct']}% refused")
    return reply(ctx, {"status": "applied" if body.approve else "refused"})


# ---- revisions: a new draft version of a quote; the old one stays as it was, as history
class QuoteLine(BaseModel, extra="forbid"):
    description: str = Field(min_length=1, max_length=500)
    qty: Decimal = Field(gt=0, lt=BIG)
    uom: str = Field(min_length=1, max_length=20)
    unit_price: Decimal = Field(ge=0, lt=BIG, decimal_places=4)
    discount_pct: Decimal | None = Field(None, ge=0, le=90, decimal_places=2)


class RevLine(QuoteLine):
    id: UUID | None = None  # a line of the quote being revised: keeps its item and cost basis


class Revision(BaseModel, extra="forbid"):
    lines: list[RevLine] = Field(min_length=1, max_length=200)


class TypedLine(QuoteLine):
    unit_cost: Decimal | None = Field(None, ge=0, lt=BIG, decimal_places=4)  # what one costs the business; the customer never sees it


class TypedQuote(BaseModel, extra="forbid"):
    customer: str = Field(min_length=1, max_length=120, pattern=r"\S")
    lines: list[TypedLine] = Field(min_length=1, max_length=200)


# a quote that can no longer be answered once it has a newer version; others (rejected, expired) simply stay
RETIRE = {"draft": "cancelled", "approved": "cancelled", "sent": "superseded", "read": "superseded"}
CHAIN = """with recursive up(id, parent_id) as (select id, parent_id from documents where id=%(d)s and tenant_id=%(t)s
              union all select d.id, d.parent_id from documents d join up on d.id=up.parent_id),
           tree(id) as (select id from up where parent_id is null
              union all select d.id from documents d join tree on d.parent_id=tree.id where d.tenant_id=%(t)s and d.direction='out')
           select d.id, d.parent_id, d.doc_no, d.status, d.created_at,
             (select coalesce(sum(round(l.qty * coalesce(l.unit_price, 0) * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0)
              from document_lines l where l.document_id=d.id and not l.is_header) as total
           from documents d join tree on tree.id=d.id order by d.created_at, d.doc_no"""


def _lines(ctx: Ctx, doc_id) -> list:
    return ctx.conn.execute("""select item_key, description, qty, uom, unit_price, discount_pct from document_lines
                               where document_id=%s and not is_header order by line_no""", (doc_id,)).fetchall()


def diff(old: list, new: list) -> dict:
    """Lines are paired by item and wording (in order, so two equal lines pair one to one)."""
    left: dict = {}
    for x in old:
        left.setdefault((x["item_key"], x["description"]), []).append(x)
    added, changed = [], []
    for y in new:
        same = left.get((y["item_key"], y["description"]))
        if not same:
            added.append(y)
            continue
        x = same.pop(0)
        what = {k: [x[k], y[k]] for k in ("qty", "uom", "unit_price", "discount_pct") if x[k] != y[k]}
        if what:
            changed.append({"description": y["description"], "changes": what})
    return {"added": added, "removed": [x for rest in left.values() for x in rest], "changed": changed}


@r.get("/documents/{doc_id}/versions")
def versions(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """Every version of this quote, and what this one changed from the one before it. Selling figures only."""
    if get_doc(ctx, doc_id)["direction"] != "out":
        raise ApiError(404, "not_found", "not a customer quote")
    rows = ctx.conn.execute(CHAIN, {"d": doc_id, "t": ctx.tenant_id}).fetchall()
    parent = next((x["parent_id"] for x in rows if x["id"] == doc_id), None)
    return reply(ctx, {"versions": rows, "diff": diff(_lines(ctx, parent), _lines(ctx, doc_id)) if parent else None})


@r.post("/documents/quote", status_code=201)
def typed_quote(body: TypedQuote, ctx: Ctx = Depends(write_ctx)):
    """Owner only: a customer quote typed by hand. No model reads anything and nothing has to be on the price list; it starts as a draft like any other.
    A line with a cost typed in has a margin like any other; without one its margin is not known, and is not shown."""
    require_owner(ctx)
    c, tid = ctx.conn, ctx.tenant_id
    t = c.execute("select * from tenants where id=%s", (tid,)).fetchone()
    doc_no = numbering.next_no(c, tid, "quote")
    new = c.execute("""insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,source_channel,created_by,payment_terms,terms_text)
                       values (%s,'out','quotation',%s,%s,'draft',%s,%s,'upload',%s,%s,%s) returning id""",
                    (tid, pipeline.party(c, tid, "customer", body.customer.strip()), doc_no, pipeline.today_my() + timedelta(days=t["quote_validity_days"]),
                     t["currency"], ctx.user_id, t["quote_payment_terms"], t["quote_terms_text"])).fetchone()["id"]
    for no, l in enumerate(body.lines, 1):
        c.execute("""insert into document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,discount_pct,other_cost_per_unit)
                     values (%s,%s,%s,%s,%s,%s,'owner_override',%s,%s)""", (new, no, l.description, l.qty, l.uom, l.unit_price, l.discount_pct, l.unit_cost or 0))
    audit(ctx, "documents", new, f"quote typed by hand: {doc_no}")
    return reply(ctx, {"id": new, "doc_no": doc_no}, 201)


@r.post("/documents/{doc_id}/revise")
def revise(doc_id: UUID, body: Revision, ctx: Ctx = Depends(write_ctx)):
    """Owner only. ponytail: prices are the ones typed; changing a quantity does not pick another supplier or quantity tier."""
    require_owner(ctx)
    d = get_doc(ctx, doc_id, lock=True)
    c = ctx.conn
    if d["direction"] != "out" or d["status"] not in (*RETIRE, "rejected", "expired"):
        raise ApiError(409, "not_revisable", f"quote is {d['status']}; an accepted or replaced quote cannot be revised")
    if c.execute("select 1 from documents where parent_id=%s and tenant_id=%s and direction='out'", (doc_id, ctx.tenant_id)).fetchone():
        raise ApiError(409, "already_revised", "there is already a newer version; revise that one")
    old = {x["id"]: x for x in c.execute("select * from document_lines where document_id=%s", (doc_id,))}
    if any(l.id and l.id not in old for l in body.lines):
        raise ApiError(422, "bad_line", "a line does not belong to this quote")
    base = re.sub(r"-R\d+$", "", d["doc_no"] or "")
    if base != d["doc_no"] and not c.execute("select 1 from documents where tenant_id=%s and direction='out' and doc_no=%s", (ctx.tenant_id, base)).fetchone():
        base = d["doc_no"]  # the shop's own number ends like that
    n = 2
    while c.execute("select 1 from documents where tenant_id=%s and direction='out' and doc_no=%s", (ctx.tenant_id, f"{base}-R{n}")).fetchone():
        n += 1
    validity = c.execute("select quote_validity_days from tenants where id=%s", (ctx.tenant_id,)).fetchone()["quote_validity_days"]
    new = c.execute("""insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,enquiry_id,source_channel,
                                             created_by,payment_terms,terms_text,lead_time_days,deposit_pct,customer_ref,tax_inclusive,options,parent_id)
                       select tenant_id,direction,kind,party_id,%s,'draft',%s,currency,enquiry_id,source_channel,%s,payment_terms,terms_text,
                              lead_time_days,deposit_pct,customer_ref,tax_inclusive,options,id from documents where id=%s returning id""",
                    (f"{base}-R{n}", pipeline.today_my() + timedelta(days=validity), ctx.user_id, doc_id)).fetchone()["id"]
    for no, l in enumerate(body.lines, 1):
        o = old.get(l.id) or {}
        same_price = o and o["unit_price"] == l.unit_price
        lid = c.execute("""insert into document_lines(document_id,line_no,description,item_key,qty,uom,unit_price,price_source,discount_pct,tax_rate,
                                                      section,attrs,other_cost_per_unit)
                           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                        (new, no, l.description, o.get("item_key"), l.qty, l.uom, l.unit_price, o["price_source"] if same_price else "owner_override",
                         l.discount_pct, o.get("tax_rate"), o.get("section"), Jsonb(o.get("attrs") or {}), o.get("other_cost_per_unit") or 0)).fetchone()["id"]
        if l.id:
            c.execute("""insert into line_cost_basis(out_line_id,cost_item_id,qty_consumed,cost_snapshot)
                         select %s, cost_item_id, qty_consumed, cost_snapshot from line_cost_basis where out_line_id=%s""", (lid, l.id))
    if to := RETIRE.get(d["status"]):
        with guarded():
            c.execute("update documents set status=%s::doc_status where id=%s", (to, doc_id))
    c.execute("update followups set state='skipped' where document_id=%s and state='pending'", (doc_id,))
    audit(ctx, "documents", new, f"quote revised: {base}-R{n} replaces {d['doc_no']}")
    return reply(ctx, {"id": new, "doc_no": f"{base}-R{n}"}, 201)


# ---- price suggestion from the business's own won and lost quotes. Arithmetic only: no model, and nothing is changed here.
MIN_DECIDED = 5  # ponytail: fixed; below this a win rate is noise. All customers and quantities are pooled; split by size band if asked.


def suggest(history: list, current: Decimal, floor: Decimal | None) -> dict:
    """history: [(price per unit after discount, won?)]. Suggests the middle price of the won quotes, never under the margin floor."""
    won = sorted(p for p, w in history if w)
    cheaper = [w for p, w in history if p <= current]
    out = {"decided": len(history), "won": len(won), "at_or_below_current": {"won": sum(cheaper), "decided": len(cheaper)}, "suggested": None}
    if len(history) >= MIN_DECIDED and won:
        price = Decimal(median(won)).quantize(Decimal("0.01"))
        out["floor_applied"] = floor is not None and price < floor
        out["suggested"] = floor if out["floor_applied"] else price
    return out


@r.get("/documents/{doc_id}/price-suggestions")
def price_suggestions(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """Owner only: the floor comes from cost."""
    require_owner(ctx)
    c = ctx.conn
    if get_doc(ctx, doc_id)["direction"] != "out":
        raise ApiError(404, "not_found", "not a customer quote")
    min_margin = c.execute("select min_margin_pct from tenants where id=%s", (ctx.tenant_id,)).fetchone()["min_margin_pct"]
    cost = {x["line_id"]: x["line_cost"] / x["qty"] for x in c.execute("select line_id, line_cost, qty from v_quote_margin where quote_id=%s", (doc_id,))}
    out = []
    for l in c.execute("""select id, item_key, description, unit_price, discount_pct from document_lines
                          where document_id=%s and item_key is not null and unit_price is not null order by line_no""", (doc_id,)).fetchall():
        history = [(x["price"], x["won"]) for x in c.execute(
            """select l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100) as price, d.status in ('accepted','job_created') as won
               from document_lines l join documents d on d.id=l.document_id
               where d.tenant_id=%s and d.direction='out' and d.id<>%s and l.item_key=%s and l.unit_price is not null
                 and d.status in ('accepted','job_created','rejected','expired') and d.created_at >= now() - interval '365 days'""",
            (ctx.tenant_id, doc_id, l["item_key"]))]
        floor = (cost[l["id"]] / (1 - min_margin / 100)).quantize(Decimal("0.01"), ROUND_UP) if l["id"] in cost and min_margin < 100 else None
        now = l["unit_price"] * (1 - (l["discount_pct"] or 0) / Decimal(100))
        out.append({"line_id": l["id"], "description": l["description"], "current": l["unit_price"], **suggest(history, now, floor)})
    return reply(ctx, {"lines": out, "min_decided": MIN_DECIDED})


# ---- showing quotes in another currency at the business's own rate, typed or read by src/fx.py. The books stay in the business currency.
Code = Literal["SGD", "USD", "EUR", "GBP", "AUD", "NZD", "CNY", "JPY", "KRW", "TWD", "HKD", "THB", "IDR", "BND", "VND", "PHP", "INR", "AED", "SAR", "CHF", "CAD"]


class Currency(BaseModel, extra="forbid", ignored_types=(type(lambda: 0),)):  # a compiled release (enterprise/windows/build.ps1): its methods are not FunctionType
    currency: Code | None = None  # none: the business's own currency
    rate: Decimal | None = Field(None, gt=0, lt=BIG, decimal_places=6)  # business currency per 1 unit of `currency`

    def pair(self):
        if self.currency and not self.rate:
            raise ApiError(422, "rate_needed", "type the exchange rate you want to use")
        return (self.currency, self.rate) if self.currency else (None, None)


FX_WORDS = {"bad_address": "The link must start with https:// and lead to a public address.", "unreachable": "The link did not answer in time.",
            "refused": "The link answered with an error. Check the address and any key in it.", "too_big": "The answer is too long. Use a link that returns only exchange rates.",
            "not_json": "The link does not answer with data LARIS can read. It must return JSON, not a web page.",
            "number_missing": "The number you chose is not in the answer. Read the link again and choose it.",
            "not_quoted": "Bank Negara Malaysia does not publish this rate.", "link_unreadable": "The saved link cannot be read any more. Paste it again."}


def _fx_error(e: fx.FxError):
    return ApiError(422, f"rate_{e}", FX_WORDS.get(str(e), "The rate could not be read."))


class DefaultCurrency(Currency):
    source: Literal["typed", "bnm", "link"] = "typed"
    link: str | None = Field(None, min_length=9, max_length=500)  # left out: keep the saved one
    field: str | None = Field(None, min_length=1, max_length=200)
    flip: bool = False  # the link says how much foreign money one unit of ours buys


class Link(BaseModel, extra="forbid"):
    currency: Code
    link: str | None = Field(None, min_length=9, max_length=500)


def _fx_link(ctx, link):
    """The link to use: the one just pasted, else the saved one."""
    if not os.environ.get("SECRET_KEY", "").strip():
        raise ApiError(422, "secret_key_unset", "The server has no SECRET_KEY, so your link cannot be stored safely. Ask whoever runs this server to set it.")
    enc = ctx.conn.execute("select fx_link_enc from tenants where id=%s", (ctx.tenant_id,)).fetchone()["fx_link_enc"]
    if not link and not enc:
        raise ApiError(422, "link_needed", "Paste the link first.")
    try:
        return link.strip() if link else tgbots.decrypt(enc)
    except RuntimeError:
        raise _fx_error(fx.FxError("link_unreadable")) from None


@r.get("/settings/quote-currency")
def get_currency(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    t = ctx.conn.execute("select currency, fx_currency, fx_rate, fx_source, fx_link_enc, fx_field, fx_flip, fx_on, fx_checked_at, fx_error from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    host = None
    if t["fx_link_enc"]:
        try:
            host = urlsplit(tgbots.decrypt(t["fx_link_enc"])).hostname  # the name only: the rest can hold the business's key
        except (RuntimeError, ApiError):
            pass
    return reply(ctx, {"business": t["currency"], "currency": t["fx_currency"], "rate": fx.plain(t["fx_rate"]), "source": t["fx_source"], "link_host": host, "field": t["fx_field"],
                       "flip": t["fx_flip"], "on": t["fx_on"], "checked_at": t["fx_checked_at"], "error": t["fx_error"], "bnm": t["currency"] == "MYR"})


@r.post("/settings/quote-currency/read")
def read_link(body: Link, ctx: Ctx = Depends(write_ctx)):
    """The numbers behind the link, for the owner to choose the rate from. Nothing is saved."""
    require_owner(ctx)
    throttle(f"fx:{ctx.tenant_id}", 20, 600, "Too many tries. Wait a few minutes.")
    business = ctx.conn.execute("select currency from tenants where id=%s", (ctx.tenant_id,)).fetchone()["currency"]
    try:
        out = fx.offer(fx.fetch(_fx_link(ctx, body.link)), body.currency, business)
    except fx.FxError as e:
        raise _fx_error(e) from None
    if not out["numbers"]:
        raise ApiError(422, "rate_no_numbers", "There is no number in the answer.")
    return reply(ctx, out)


@r.post("/settings/quote-currency/refresh")
def refresh_rate(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    throttle(f"fx:{ctx.tenant_id}", 20, 600, "Too many tries. Wait a few minutes.")
    fx.refresh(ctx.conn, ctx.tenant_id, force=True)
    return get_currency(ctx)


@r.put("/settings/quote-currency")
def put_currency(body: DefaultCurrency, ctx: Ctx = Depends(write_ctx)):
    """The default for NEW draft quotes; quotes already made keep theirs. An automatic source is read now, so a broken one is never saved."""
    require_owner(ctx)
    source, today = body.source if body.currency else "typed", datetime.now(db.tz()).date()
    if source == "typed":
        (cur, rate), on, enc = body.pair(), today, None
    else:
        throttle(f"fx:{ctx.tenant_id}", 20, 600, "Too many tries. Wait a few minutes.")
        cur, enc = body.currency, None
        try:
            if source == "bnm":
                rate, on = fx.from_bnm(cur, ctx.conn.execute("select currency from tenants where id=%s", (ctx.tenant_id,)).fetchone()["currency"])
            else:
                if not body.field:
                    raise ApiError(422, "field_needed", "Read the link and choose the number to use.")
                link = _fx_link(ctx, body.link)
                enc = tgbots.encrypt(link)
                rate, on = fx.from_link(link, body.field, body.flip)
        except fx.FxError as e:
            raise _fx_error(e) from None
    ctx.conn.execute("""update tenants set fx_currency=%s, fx_rate=%s, fx_on=%s, fx_source=%s, fx_link_enc=%s, fx_field=%s, fx_flip=%s, fx_error=null,
                          fx_checked_at=case when %s then now() end where id=%s""",
                     (cur, rate, on, source, enc, body.field if enc else None, bool(enc) and body.flip, source != "typed", ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"quote currency set to {body.currency or 'business currency'}", None, {"source": source})
    return get_currency(ctx)


@r.put("/documents/{doc_id}/currency")
def put_quote_currency(doc_id: UUID, body: Currency, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    draft_quote(ctx, doc_id)
    ctx.conn.execute("update documents set fx_currency=%s, fx_rate=%s, fx_on=(now() at time zone current_setting('TimeZone'))::date where id=%s", (*body.pair(), doc_id))
    audit(ctx, "documents", doc_id, f"quote currency set to {body.currency or 'business currency'}")
    return reply(ctx, {"currency": body.currency, "rate": fx.plain(body.rate)})


# ---- re-pricing after a supplier price change. Arithmetic only: a new DRAFT version through revise(); nothing is approved or sent.
# Each priced line: its cost basis at today's cost against the cost it was priced on. Same margin: price x (new unit cost / old unit cost).
MOVED = """select d.id as quote_id, d.doc_no, d.status, p.name as customer, l.id as line_id, l.description, l.unit_price, l.other_cost_per_unit,
                  sum(b.qty_consumed * b.cost_snapshot) as old_cost, sum(b.qty_consumed * coalesce(cur.unit_cost, b.cost_snapshot)) as new_cost
           from documents d join document_lines l on l.document_id = d.id and not l.is_header and l.unit_price is not null
           join line_cost_basis b on b.out_line_id = l.id join cost_items ci on ci.id = b.cost_item_id
           left join parties p on p.id = d.party_id
           left join lateral (select unit_cost from cost_items c2 where c2.tenant_id = ci.tenant_id and c2.item_key = ci.item_key and c2.uom = ci.uom
                              and c2.min_qty = ci.min_qty and c2.superseded_by is null order by c2.effective_date desc, c2.created_at desc limit 1) cur on true
           where d.tenant_id = %s and d.direction = 'out' and d.status in ('draft','approved','sent','read')
             and not exists (select 1 from documents n where n.parent_id = d.id and n.direction = 'out')
             and (%s::uuid is null or d.id = %s::uuid)
           group by d.id, p.name, l.id order by d.doc_no, l.line_no"""


def moved(ctx: Ctx, doc_id: UUID | None = None) -> list[dict]:
    """Lines whose cost has moved, each with the price that keeps its margin."""
    out = []
    for x in ctx.conn.execute(MOVED, (ctx.tenant_id, doc_id, doc_id)).fetchall():
        was, now = x["old_cost"] + x["other_cost_per_unit"], x["new_cost"] + x["other_cost_per_unit"]
        if x["old_cost"] != x["new_cost"] and was > 0:
            price = (x["unit_price"] * now / was).quantize(Decimal("0.01"), ROUND_HALF_UP)
            if price != x["unit_price"]:
                out.append({**x, "new_price": price})
    return out


@r.get("/quotes/outdated")
def outdated(ctx: Ctx = Depends(read_ctx)):
    """Open quotes (draft, approved, sent) priced on a supplier cost that has since changed, up or down."""
    require_perm(ctx, "view_costs")
    quotes: dict = {}
    for x in moved(ctx):
        q = quotes.setdefault(x["quote_id"], {"quote_id": x["quote_id"], "doc_no": x["doc_no"], "status": x["status"], "customer": x["customer"], "lines": []})
        q["lines"].append({"description": x["description"], "price": x["unit_price"], "new_price": x["new_price"]})
    return reply(ctx, list(quotes.values()))


@r.post("/documents/{doc_id}/reprice")
def reprice(doc_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Owner: a new draft version at today's costs, keeping each line's margin. As with any revision, the version it replaces is retired."""
    require_owner(ctx)
    get_doc(ctx, doc_id, lock=True)
    prices = {x["line_id"]: x["new_price"] for x in moved(ctx, doc_id)}
    if not prices:
        raise ApiError(409, "nothing_to_reprice", "no cost under this quote has changed (or there is already a newer version)")
    old = ctx.conn.execute("""select id, description, qty, uom, unit_price, discount_pct from document_lines
                              where document_id=%s and not is_header order by line_no""", (doc_id,)).fetchall()
    res = revise(doc_id, Revision(lines=[RevLine(**{**x, "unit_price": prices.get(x["id"], x["unit_price"])}) for x in old]), ctx)
    new = json.loads(res.body)
    # the new draft stands on today's costs, so it is not reported as stale again
    ctx.conn.execute("""update line_cost_basis b set cost_item_id = cur.id, cost_snapshot = cur.unit_cost
                        from document_lines l, cost_items ci
                        join lateral (select id, unit_cost from cost_items c2 where c2.tenant_id = ci.tenant_id and c2.item_key = ci.item_key and c2.uom = ci.uom
                                      and c2.min_qty = ci.min_qty and c2.superseded_by is null order by c2.effective_date desc, c2.created_at desc limit 1) cur on true
                        where b.out_line_id = l.id and l.document_id = %s and ci.id = b.cost_item_id and ci.tenant_id = %s""", (new["id"], ctx.tenant_id))
    return reply(ctx, new, 201)
