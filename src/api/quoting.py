"""Quoting settings and tools (owner): the pricing rules the engine in src/pricing.py reads, and a price calculator."""
import re
import secrets
from datetime import date
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from .. import pipeline, pricing
from ..errors import ApiError
from ..templates import load_template
from .deps import Ctx, audit, read_ctx, reply, require_owner, write_ctx
from .public_api import current_costs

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


class PriceRules(BaseModel, extra="forbid"):
    minimum_charge: Decimal = Field(Decimal(0), ge=0, lt=BIG, decimal_places=2)
    rush_pct: Decimal = Field(Decimal(0), ge=0, le=300, decimal_places=2)
    peak_pct: Decimal = Field(Decimal(0), ge=0, le=300, decimal_places=2)
    peak_from: str | None = None  # MM-DD
    peak_to: str | None = None
    area: list[AreaProduct] = Field(default_factory=list, max_length=50)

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


@r.post("/price-preview")
def preview(body: Preview, ctx: Ctx = Depends(write_ctx)):
    """What the engine would charge today. Nothing is stored."""
    require_owner(ctx)
    t, tpl = tenant_template(ctx)
    items = [{"item_key": i.key, "qty": i.qty, "attrs": {k: v for k, v in (("width", i.width), ("height", i.height), ("size_unit", i.size_unit)) if v}}
             for i in body.items]
    try:
        q = pricing.price_quote(items, current_costs(ctx.conn, ctx.tenant_id), tpl, t, rush=body.rush, today=pipeline.today_my())
    except pricing.MissingCost as e:
        raise ApiError(422, "missing_cost", f"no current supplier cost for {e.args[0]}")
    except (KeyError, ValueError) as e:
        raise ApiError(422, "bad_items", str(e))
    return reply(ctx, {"lines": [{"description": x["description"] or tpl["recipes"][x["item_key"]].get("description", x["item_key"]),
                                  "qty": x["qty"], "unit_price": x["unit_price"], "line_total": x["line_total"]} for x in q["lines"]],
                       "total": q["subtotal"],
                       "below_margin_floor": bool(pricing.margin_guard(q, t["min_margin_pct"]))})
