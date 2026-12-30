"""Shipping quote requests and a neutral recommendation (switch CROSSBORDER_SHIPPING). From an overseas PO the owner asks up to five directory companies for a quote; each company
replies once through its own hashed, expiring link (no company login). LARIS ranks the received quotes by fixed arithmetic (src/shipping_rank.py), records the owner's choice and shows the
company's own contact. It does not book, pay or track, and it never sends a company the business name. Nothing here calls a model."""
import json
import secrets
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .. import auth, db, mailer, opportunity, pipeline, shipping_rank
from ..errors import ApiError
from ..flags import need
from . import import_guide as ig
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_perm, throttle, write_ctx

r = APIRouter(prefix="/api", dependencies=[need("CROSSBORDER_SHIPPING")])
LINK_DAYS = 14
CUR = Literal["MYR", "SGD", "USD", "CNY", "EUR", "GBP", "JPY", "HKD", "THB", "IDR", "AUD", "VND", "KRW", "TWD"]
SERVICES = Literal["sea_fcl", "sea_lcl", "air", "courier", "road_sg_jb", "rail"]


def _text(v: str | None) -> str | None:
    v = (v or "").strip()
    return opportunity.clean(v) if v else None


class RequestIn(BaseModel, extra="forbid"):
    service: SERVICES
    origin: str = Field(min_length=2, max_length=80)
    destination: str = Field(min_length=2, max_length=80)
    incoterm: str | None = Field(None, pattern=r"^(EXW|FCA|FOB|CFR|CIF|CPT|CIP|DAP|DPU|DDP)$")
    weight_kg: Decimal = Field(gt=0, lt=10**7, max_digits=12, decimal_places=2)
    cbm: Decimal = Field(gt=0, lt=10**6, max_digits=10, decimal_places=3)
    packages: int = Field(ge=1, le=100000)
    goods_description: str = Field(min_length=2, max_length=300)
    hs_code: str | None = Field(None, pattern=r"^[0-9]{8,10}$")  # typed by the person; LARIS never classifies
    dangerous_goods: bool = False
    ready_on: date
    needs_clearance: bool = False
    company_ids: list[UUID] = Field(min_length=1, max_length=5)

    @field_validator("origin", "destination", "goods_description")
    @classmethod
    def _clean(cls, v):
        return opportunity.clean(v)


def _req(ctx: Ctx, rid: UUID) -> dict:
    require_perm(ctx, "manage_contacts")
    require_perm(ctx, "view_costs")
    row = ctx.conn.execute("select * from shipping_requests where id=%s and tenant_id=%s", (rid, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "request not found")
    return row


@r.post("/chain/{doc_id}/shipping-requests", status_code=201)
def create(doc_id: UUID, body: RequestIn, ctx: Ctx = Depends(write_ctx)):
    ig._po(ctx, doc_id)  # an overseas PO of this business, and manage_contacts + view_costs
    if not mailer.base_url():  # the email to each company is only a link
        raise ApiError(409, "public_url_missing", "The server has no public address configured (APP_PUBLIC_URL), so it cannot build the link.")
    throttle(f"shipreq:{ctx.tenant_id}", 20, 86400, "Too many quote requests today.")
    ids = list(dict.fromkeys(body.company_ids))
    comps = {c["id"]: c for c in ctx.conn.execute("select shipping_directory() as d").fetchone()["d"]}
    chosen = []
    for i in ids:
        c = comps.get(str(i))
        if not c:
            raise ApiError(404, "not_found", "a chosen company is not in the directory")
        if body.service not in (c["services"] or []):
            raise ApiError(422, "no_service", f"{c['name']} does not list this service")
        if not c.get("contact_email"):
            raise ApiError(422, "no_email", f"{c['name']} has no email address on file, so LARIS cannot send it a request")
        chosen.append(c)
    q = body.model_dump(exclude={"company_ids"})
    rid = ctx.conn.execute("""insert into shipping_requests(tenant_id, po_id, service, origin, destination, incoterm, weight_kg, cbm, packages, goods_description, hs_code, dangerous_goods, ready_on, needs_clearance, created_by)
                              values (%(t)s,%(po)s,%(service)s,%(origin)s,%(destination)s,%(incoterm)s,%(weight_kg)s,%(cbm)s,%(packages)s,%(goods_description)s,%(hs_code)s,%(dangerous_goods)s,%(ready_on)s,%(needs_clearance)s,%(u)s) returning id""",
                           {**q, "t": ctx.tenant_id, "po": doc_id, "u": ctx.user_id}).fetchone()["id"]
    mails = []
    for c in chosen:
        tok = secrets.token_urlsafe(24)
        ctx.conn.execute("""insert into shipping_request_targets(tenant_id, request_id, company_id, company_name, token_hash, expires_at, mailed_at)
                            values (%s,%s,%s,%s,%s, now() + %s * interval '1 day', now())""", (ctx.tenant_id, rid, c["id"], c["name"], auth.token_hash(tok), LINK_DAYS))
        mails.append((c["contact_email"], f"{mailer.base_url()}/#/shipping/quote/{tok}", auth.token_hash(tok), c["name"]))
    audit(ctx, "shipping_requests", rid, f"quote requested from {len(chosen)} companies")
    failed = []
    for to, url, h, name in mails:
        if not mailer.send(to, *mailer.shipping_request_mail(url, body.origin, body.destination), category="shipping_request"):
            failed.append(name)
            ctx.conn.execute("update shipping_request_targets set mailed_at=null where token_hash=%s and tenant_id=%s", (h, ctx.tenant_id))
    return reply(ctx, {"id": rid, "sent": len(mails) - len(failed), "not_sent": failed}, 201)


@r.get("/chain/{doc_id}/shipping-requests")
def listing(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    ig._po(ctx, doc_id)
    rows = ctx.conn.execute("select * from shipping_requests where po_id=%s and tenant_id=%s order by created_at desc limit 20", (doc_id, ctx.tenant_id)).fetchall()
    for x in rows:
        x["targets"] = ctx.conn.execute("""select t.id, t.company_name, t.expires_at, (q.id is not null) as quoted from shipping_request_targets t
                                           left join shipping_quotes q on q.target_id=t.id where t.request_id=%s and t.tenant_id=%s order by t.company_name""", (x["id"], ctx.tenant_id)).fetchall()
    return reply(ctx, {"requests": rows})


class FxIn(BaseModel, extra="forbid"):
    currency: CUR
    rate: Decimal = Field(gt=0, lt=10**6, max_digits=14, decimal_places=6)  # MYR per 1 unit, typed by the owner
    on: date
    source: str = Field(min_length=2, max_length=80)


@r.put("/shipping-requests/{rid}/fx")
def put_fx(rid: UUID, body: FxIn, ctx: Ctx = Depends(write_ctx)):
    _req(ctx, rid)
    ctx.conn.execute("update shipping_requests set fx = fx || %s::jsonb where id=%s and tenant_id=%s",
                     (json.dumps({body.currency: {"rate": str(body.rate), "on": body.on.isoformat(), "source": body.source.strip()}}), rid, ctx.tenant_id))
    audit(ctx, "shipping_requests", rid, f"exchange rate set for {body.currency}")
    return reply(ctx, {"ok": True})


def _rows(ctx: Ctx, req: dict) -> tuple[list[dict], str]:
    base = ctx.conn.execute("select currency from tenants where id=%s", (ctx.tenant_id,)).fetchone()["currency"]
    qs = ctx.conn.execute("""select q.*, t.company_id, t.company_name from shipping_quotes q join shipping_request_targets t on t.id=q.target_id and t.tenant_id=q.tenant_id
                             where q.request_id=%s and q.tenant_id=%s""", (req["id"], ctx.tenant_id)).fetchall()
    rel = ctx.conn.execute("select shipping_reliability(%s::uuid[]) as r", ([x["company_id"] for x in qs],)).fetchone()["r"] if qs else {}
    today = pipeline.today_my()
    for x in qs:
        fx = (req["fx"] or {}).get(x["currency"])
        x["price_base"] = x["price"] if x["currency"] == base else (Decimal(str(fx["rate"])) * x["price"] if fx else None)
        if x["price_base"] is not None:
            x["price_base"] = x["price_base"].quantize(Decimal("0.01"), ROUND_HALF_UP)
        x["fx"] = None if x["currency"] == base else fx
        x["expired"] = x["valid_until"] < today
        h = rel.get(str(x["company_id"])) or {"n": 0, "on_time": 0}
        x["history"] = h["n"]
        x["reliability"] = shipping_rank.reliability_pct(h["n"], h["on_time"])
    return qs, base


@r.get("/shipping-requests/{rid}/recommendation")
def recommendation(rid: UUID, price: int = 50, speed: int = 30, reliability: int = 20, ctx: Ctx = Depends(read_ctx)):
    """The quotes side by side, ranked by the owner's weights. Quotes past their validity date or with no exchange rate yet are listed but not ranked."""
    req = _req(ctx, rid)
    try:
        w = shipping_rank.weights({"price": price, "speed": speed, "reliability": reliability})
    except ValueError as e:
        raise ApiError(422, "bad_weights", str(e))
    qs, base = _rows(ctx, req)
    live = [{"id": x["id"], "price_myr": x["price_base"], "transit_days": x["transit_days"], "reliability": x["reliability"], "received_at": x["received_at"]} for x in qs if not x["expired"]]
    res = shipping_rank.rank(live, w)
    by = {x["id"]: x for x in res["rows"]}
    d, sp, tn = ig._po(ctx, req["po_id"])
    f = ig._file(ctx, req["po_id"])
    out = []
    for x in qs:
        row = by.get(x["id"])
        allin = None
        if x["price_base"] is not None and not x["expired"]:
            inc = req["incoterm"] in ("CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP")  # freight is already in the supplier's price: the quote is not added to the customs value
            est, missing = ig._estimate(d, f, d["currency"] or tn["currency"], tn["currency"], freight_myr=None if inc else x["price_base"])
            allin = {"landed": est, "missing": missing}  # the quote is added to the landed-cost lines; shown apart from the price
        out.append({"id": x["id"], "company": x["company_name"], "price": x["price"], "currency": x["currency"], "price_base": x["price_base"], "fx": x["fx"], "inclusions": x["inclusions"],
                    "transit_days": x["transit_days"], "valid_until": x["valid_until"], "notes": x["notes"], "received_at": x["received_at"], "expired": x["expired"],
                    "reliability": x["reliability"], "reliability_note": None if x["reliability"] is not None else "Not enough history",
                    "rank": row["rank"] if row else None, "score": row["score"] if row else None, "why": row["parts"] if row else [],
                    "flags": ([] if not row else [f"not compared on {p}" for p in row["not_compared_on"]]) + (["no exchange rate: not ranked"] if x["price_base"] is None else []) + (["expired: not ranked"] if x["expired"] else []),
                    "all_in": allin})
    out.sort(key=lambda o: (o["rank"] is None, o["rank"] or 0, o["received_at"]))
    return reply(ctx, {"base": base, "weights": res["weights"], "notes": res["notes"], "quotes": out, "chosen": req["chosen_target_id"] and str(req["chosen_target_id"]),
                       "how": "Lower price and shorter transit rank higher; higher on-time share ranks higher. Each part is scaled 0 to 1 across the quotes received. Ties go to the earliest quote received. No company can pay for a better rank.",
                       "footer": "LARIS does not book, pay for or track shipments. Contact the company directly."})


class Choose(BaseModel, extra="forbid"):
    quote_id: UUID


@r.post("/shipping-requests/{rid}/choose")
def choose(rid: UUID, body: Choose, ctx: Ctx = Depends(write_ctx)):
    req = _req(ctx, rid)
    if req["chosen_target_id"]:
        raise ApiError(409, "already_chosen", "a company is already chosen for this request")
    q = ctx.conn.execute("""select q.target_id, q.transit_days, q.valid_until, t.company_id, t.company_name from shipping_quotes q join shipping_request_targets t on t.id=q.target_id and t.tenant_id=q.tenant_id
                            where q.id=%s and q.request_id=%s and q.tenant_id=%s""", (body.quote_id, rid, ctx.tenant_id)).fetchone()
    if not q:
        raise ApiError(404, "not_found", "quote not found")
    if q["valid_until"] < pipeline.today_my():
        raise ApiError(409, "quote_expired", "this quote is past its validity date: ask the company for a new one")
    ctx.conn.execute("update shipping_requests set chosen_target_id=%s, chosen_at=now() where id=%s and tenant_id=%s", (q["target_id"], rid, ctx.tenant_id))
    ctx.conn.execute("insert into shipments(tenant_id, request_id, company_id, service, quoted_transit_days) values (%s,%s,%s,%s,%s)", (ctx.tenant_id, rid, q["company_id"], req["service"], q["transit_days"]))
    audit(ctx, "shipping_requests", rid, "company chosen")
    c = next((c for c in ctx.conn.execute("select shipping_directory() as d").fetchone()["d"] if c["id"] == str(q["company_id"])), None) or {}
    return reply(ctx, {"company": q["company_name"], "contact": {k: c.get(k) for k in ("contact_name", "contact_email", "contact_phone", "website")},
                       "note": "Contact the company directly to book. LARIS does not book, pay for or track the shipment."})


# ---------- the company's side: no account; the secret in the address is the credential ----------
class QuoteIn(BaseModel, extra="forbid"):
    price: Decimal = Field(gt=0, lt=10**10, max_digits=14, decimal_places=2)
    currency: CUR
    inclusions: str | None = Field(None, max_length=300)
    transit_days: int | None = Field(None, ge=1, le=365)
    valid_until: date
    notes: str | None = Field(None, max_length=300)

    @field_validator("inclusions", "notes")
    @classmethod
    def _clean(cls, v):
        return _text(v)


def _target(c, token: str):
    t = c.execute("""select t.id, t.tenant_id, t.request_id, t.company_name, t.expires_at, q.id as quote_id from shipping_request_targets t
                     left join shipping_quotes q on q.target_id=t.id where t.token_hash=%s and t.expires_at > now()""", (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
    if not t:
        raise ApiError(404, "not_found", "This link is not valid.")
    db.enter(c, t["tenant_id"])
    return t


@r.get("/public/shipping/quote/{token}")
def public_view(token: str, request: Request):
    throttle(f"shipq:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "shipping:link", tenant=db.ALL_TENANTS) as c:
        t = _target(c, token)
        q = c.execute("""select service, origin, destination, incoterm, weight_kg, cbm, packages, goods_description, hs_code, dangerous_goods, ready_on, needs_clearance, chosen_at
                         from shipping_requests where id=%s and tenant_id=%s""", (t["request_id"], t["tenant_id"])).fetchone()
        c.execute("update shipping_request_targets set last_used_at=now() where id=%s", (t["id"],))
    return JR({"company": t["company_name"], "request": q, "answered": bool(t["quote_id"]), "closed": bool(q["chosen_at"]), "expires_at": t["expires_at"]})  # no business name, no contact


@r.post("/public/shipping/quote/{token}", status_code=201)
def public_quote(token: str, body: QuoteIn, request: Request):
    throttle(f"shipqw:{auth.client_ip(request)}", 20, 600, "Too many requests. Try again later.")
    today = pipeline.today_my()
    if body.valid_until < today or body.valid_until > today + timedelta(days=120):
        raise ApiError(422, "bad_validity", "the quote must be valid from today, for at most 120 days")
    with db.tx("staff", "shipping:link", tenant=db.ALL_TENANTS) as c:
        t = _target(c, token)
        throttle(f"shipqlink:{t['id']}", 10, 3600, "Too many attempts. Try again later.")
        if c.execute("select chosen_at from shipping_requests where id=%s and tenant_id=%s", (t["request_id"], t["tenant_id"])).fetchone()["chosen_at"]:
            raise ApiError(409, "closed", "This request is closed.")
        if c.execute("""insert into shipping_quotes(tenant_id, request_id, target_id, price, currency, inclusions, transit_days, valid_until, notes) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        on conflict (target_id) do nothing returning id""", (t["tenant_id"], t["request_id"], t["id"], body.price, body.currency, body.inclusions, body.transit_days, body.valid_until, body.notes)).fetchone() is None:
            raise ApiError(409, "already_quoted", "A quote was already sent on this link. Contact the business directly to change it.")
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'shipping:link','shipping_requests',%s,'quote received')", (t["tenant_id"], t["request_id"]))
    return JR({"ok": True}, 201)
