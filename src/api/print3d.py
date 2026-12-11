"""STL upload: measure the model (src/print3d/stl.py), price it by rules (src/print3d/pricing.py) and, if wanted, make a draft quote.
The file is read, measured and dropped; nothing of it is stored. The rates are the sample ones in config/print3d.yaml with the
owner's own laid over them. Print time and weight are estimates."""
import json
import re
from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, UploadFile
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from ..pricing import PriceInjection
from ..print3d import pricing as engine
from ..print3d.stl import StlError, analyse, parse_stl
from .deps import Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .routes import MAX_UPLOAD, read_capped

r = APIRouter(prefix="/api")
SIMPLE = ("target_margin_pct", "labour_rate_hour", "design_rate_hour", "min_order_charge")


def _config(ctx: Ctx) -> tuple[dict, bool]:
    """-> (engine config for this business, True while it still runs on the sample rates)."""
    t = ctx.conn.execute("select print_rates, min_margin_pct from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    cfg, own = engine.load_config(), t["print_rates"] or {}
    cfg.update({k: float(own[k]) for k in SIMPLE if own.get(k) is not None})
    for k, v in (own.get("price_per_kg") or {}).items():
        if k in cfg["materials"]:
            cfg["materials"][k]["price_per_kg"] = float(v)
    for k, v in (own.get("rate_hour") or {}).items():
        if k in cfg["printers"]:
            cfg["printers"][k]["rate_hour"] = float(v)
    cfg["margin_floor_pct"] = min(float(t["min_margin_pct"]), cfg["target_margin_pct"])
    return cfg, not own


class Rates(BaseModel, extra="forbid"):
    target_margin_pct: Decimal = Field(ge=0, le=89)
    labour_rate_hour: Decimal = Field(ge=0, le=10000)
    design_rate_hour: Decimal = Field(ge=0, le=10000)
    min_order_charge: Decimal = Field(ge=0, le=100000)
    price_per_kg: dict[str, Decimal] = Field(default_factory=dict, max_length=30)
    rate_hour: dict[str, Decimal] = Field(default_factory=dict, max_length=30)


@r.get("/print3d/options")
def options(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    cfg, sample = _config(ctx)
    out = {"sample_rates": sample, "finishing": {k: v["name"] for k, v in cfg["finishing"].items()}, "rush": list(cfg["rush"]),
           "delivery": list(cfg["packaging"]), "max_mb": MAX_UPLOAD // 1_000_000,
           "materials": {k: {x: m[x] for x in ("name", "colours", "layer_heights")} for k, m in cfg["materials"].items()}}
    if ctx.owner:
        out["rates"] = {**{k: cfg[k] for k in SIMPLE}, "price_per_kg": {k: m["price_per_kg"] for k, m in cfg["materials"].items()},
                        "rate_hour": {k: p["rate_hour"] for k, p in cfg["printers"].items()}}
        out["printer_names"] = {k: p["name"] for k, p in cfg["printers"].items()}
    return reply(ctx, out)


@r.put("/print3d/rates")
def set_rates(body: Rates, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if any(not 0 < v <= 100000 for v in body.price_per_kg.values()) or any(not 0 <= v <= 10000 for v in body.rate_hour.values()):
        raise ApiError(422, "bad_rate", "a material price must be above 0 and a machine rate 0 or more")
    ctx.conn.execute("update tenants set print_rates=%s where id=%s", (Jsonb(body.model_dump(mode="json")), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "3D printing rates changed", None, body.model_dump(mode="json"))
    return options(ctx)


def _price(ctx: Ctx, file: UploadFile, unit: str, spec: str):
    throttle(f"stl:{ctx.tenant_id}", 60, 600, "Too many models in 10 minutes. Wait a while.")  # measuring a big mesh takes seconds of CPU
    data = read_capped(file, MAX_UPLOAD, f"file over {MAX_UPLOAD // 1_000_000} MB")
    cfg, sample = _config(ctx)
    try:
        choices = json.loads(spec)
        if isinstance(choices, dict) and not ctx.owner:
            choices.pop("discount_pct", None)  # a discount goes through the role limits on the draft, not through here
        mesh = analyse(parse_stl(data), unit)
        quote = engine.price_quote(cfg, mesh, choices)
    except (StlError, engine.QuoteInputError) as e:
        raise ApiError(422, e.code, str(e))
    except (json.JSONDecodeError, PriceInjection, TypeError, ValueError, ArithmeticError):
        raise ApiError(422, "bad_input", "the choices could not be read")
    model = {"size_mm": [round(v, 1) for v in mesh.size_mm], "volume_cm3": round(mesh.volume_cm3, 2), "triangles": mesh.triangles,
             "warnings": mesh.warnings}
    return quote, model, sample


@r.post("/print3d/estimate")
def estimate(file: UploadFile = File(...), unit: str = Form("mm"), spec: str = Form("{}", max_length=2000), ctx: Ctx = Depends(write_ctx)):
    """Nothing is stored. Cost lines and margin only with See costs."""
    require_perm(ctx, "manage_contacts")
    quote, model, sample = _price(ctx, file, unit, spec)
    return reply(ctx, {"model": model, "sample_rates": sample, "quote": quote if ctx.costs else engine.customer_view(quote)})


@r.post("/print3d/quote")
def draft(file: UploadFile = File(...), unit: str = Form("mm"), spec: str = Form("{}", max_length=2000),
          customer: str = Form(..., min_length=1, max_length=120), ctx: Ctx = Depends(write_ctx)):
    """A draft quote with the price before tax as one line. Approving and sending it work like any quote."""
    require_perm(ctx, "manage_contacts")
    q, _, sample = _price(ctx, file, unit, spec)
    if sample:
        raise ApiError(409, "sample_rates", "the owner must save the business's own 3D printing rates before quoting a customer")
    if not q["printable"]:
        raise ApiError(409, "does_not_fit", "this model does not fit any of the printers")
    c = ctx.conn
    t = c.execute("select * from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    party = pipeline.party(c, ctx.tenant_id, "customer", customer.strip())
    no = pipeline.next_quote_no(c, ctx.tenant_id, t["quote_prefix"])
    doc = c.execute("""insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,source_channel,created_by,
                                             payment_terms,terms_text,lead_time_days)
                       values (%s,'out','quotation',%s,%s,'draft',%s,%s,'upload',%s,%s,%s,%s) returning id""",
                    (ctx.tenant_id, party, no, pipeline.today_my() + timedelta(days=t["quote_validity_days"]), t["currency"], ctx.user_id,
                     t["quote_payment_terms"], t["quote_terms_text"], q["lead_days"])).fetchone()["id"]
    name = re.sub(r"[^\w .()-]", "_", file.filename or "model.stl")[:80]
    s = q["spec"]
    text = (f"3D print of {name}: {s['quantity']} pcs, {s['material'].upper()} {s['colour']}, {s['layer_height']} mm layers, {s['infill_pct']}% infill"
            + (f", {', '.join(s['finishing'])}" if s["finishing"] else "") + (f", {s['rush']}" if s["rush"] != "standard" else ""))
    c.execute("""insert into document_lines(document_id,line_no,description,qty,uom,unit_price,price_source,needs_review,review_reason)
                 values (%s,1,%s,1,'job',%s,'fixed_rate_card',%s,%s)""",
              (doc, text[:500], q["price_ex_tax"], q["requires_approval"], ", ".join(q["approval_reasons"]) or None))
    audit(ctx, "documents", doc, "draft quote made from an STL file")
    return reply(ctx, {"doc_id": doc, "doc_no": no}, 201)
