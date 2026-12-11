"""Quoting settings and tools (owner): the pricing rules the engine in src/pricing.py reads, and a price calculator."""
import re
import secrets
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from .. import pipeline, pricing
from ..errors import ApiError
from ..templates import load_template
from .deps import Ctx, audit, read_ctx, reply, require_owner, write_ctx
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


class Loyalty(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=40)
    discount_pct: Decimal = Field(ge=0, le=90, decimal_places=2)


class PriceRules(BaseModel, extra="forbid"):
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
    ctx.conn.execute("update tenants set price_rules=%s where id=%s", (Jsonb(body.model_dump(mode="json")), ctx.tenant_id))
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
        raise ApiError(422, "bad_items", str(e))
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
