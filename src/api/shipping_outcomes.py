"""Shipment outcomes and fair reviews (switch CROSSBORDER_SHIPPING). After the owner chose a company LARIS holds a shipment; the owner records the real dates, what was paid, any problems and an optional
1-5 rating and short text. Per-company figures come only from these recorded shipments and appear only at 5 or more (shipping_stats). One review per shipment; an owner whose email domain matches the
company's is never counted; the platform admin may hide abusive text but never changes a number; the company gets one public reply through a private link. No tenant name or person is ever shown.
LARIS does not verify the goods arrived: 'verified on LARIS' means the shipment was recorded here. Nothing here calls a model."""
import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .. import auth, db, mailer, opportunity, pipeline
from ..errors import ApiError
from ..flags import need
from .cohorts import _admin
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_perm, throttle, write_ctx
from .license_routes import _all_tenants
from .shipping_quotes import CUR, _req

r = APIRouter(prefix="/api", dependencies=[need("CROSSBORDER_SHIPPING")])
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "outlook.com", "hotmail.com", "live.com", "icloud.com", "qq.com", "163.com", "126.com", "proton.me", "protonmail.com"}  # a shared inbox domain proves nothing
REPLY_DAYS = 60


class Outcome(BaseModel, extra="forbid"):
    ship_on: date
    delivered_on: date
    total_paid: Decimal = Field(gt=0, lt=10**10, max_digits=14, decimal_places=2)
    currency: CUR
    problems: list[Literal["late", "damaged", "extra_charges", "paperwork", "communication", "other"]] = Field(default_factory=list, max_length=6)
    rating: int | None = Field(None, ge=1, le=5)
    review: str | None = Field(None, max_length=300)

    @field_validator("review")
    @classmethod
    def _clean(cls, v):
        v = (v or "").strip()
        return opportunity.clean(v) if v else None


def _domain(v: str | None) -> str:
    v = (v or "").strip().lower()
    host = urlparse(v).hostname if "//" in v else v.rsplit("@", 1)[-1]
    return (host or "").removeprefix("www.")


def _shipment(ctx: Ctx, rid: UUID) -> dict:
    s = ctx.conn.execute("select * from shipments where request_id=%s and tenant_id=%s", (rid, ctx.tenant_id)).fetchone()
    if not s:
        raise ApiError(409, "not_chosen", "choose a company first")
    return s


@r.put("/shipping-requests/{rid}/outcome")
def put_outcome(rid: UUID, body: Outcome, ctx: Ctx = Depends(write_ctx)):
    req = _req(ctx, rid)
    s = _shipment(ctx, rid)
    if s["delivered_on"]:
        raise ApiError(409, "already_recorded", "the outcome of this shipment is already recorded and cannot be changed")
    if not (req["created_at"].date() - timedelta(days=1) <= body.ship_on <= body.delivered_on <= pipeline.today_my()):
        raise ApiError(422, "bad_dates", "dates must run: after the request, shipped, delivered, and not in the future")
    q = ctx.conn.execute("select q.price, q.currency from shipping_quotes q where q.target_id=%s and q.tenant_id=%s", (req["chosen_target_id"], ctx.tenant_id)).fetchone()
    extra = (body.total_paid > q["price"]) if q and q["currency"] == body.currency else None  # compared only in the same currency; never converted
    extra = True if "extra_charges" in body.problems else extra  # the owner's own tick counts too
    problems = sorted(set(body.problems) | ({"extra_charges"} if extra else set()))
    d = {x["id"]: x for x in ctx.conn.execute("select shipping_directory() as d").fetchone()["d"]}.get(str(s["company_id"])) or {}
    theirs = {_domain(d.get("contact_email")), _domain(d.get("website"))} - {""}
    mine = {_domain(x["email"]) for x in ctx.conn.execute("select email from users where tenant_id=%s and email is not null", (ctx.tenant_id,)).fetchall()}
    excluded = any(a == b or a.endswith("." + b) or b.endswith("." + a) for a in theirs for b in mine if a not in FREE_MAIL and b not in FREE_MAIL)  # mail.acme.com matches acme.com
    if ctx.conn.execute("""update shipments set ship_on=%s, delivered_on=%s, total_paid=%s, paid_currency=%s, problems=%s, extra_charges=%s, excluded=%s, outcome_at=now()
                           where id=%s and tenant_id=%s and delivered_on is null returning id""", (body.ship_on, body.delivered_on, body.total_paid, body.currency, problems, extra, excluded, s["id"], ctx.tenant_id)).fetchone() is None:
        raise ApiError(409, "already_recorded", "the outcome of this shipment is already recorded and cannot be changed")
    link = None
    if body.rating or body.review:
        tok = secrets.token_urlsafe(24)
        ctx.conn.execute("""insert into shipment_reviews(tenant_id, shipment_id, company_id, rating, body, reply_token_hash, reply_expires_at) values (%s,%s,%s,%s,%s,%s, now() + %s * interval '1 day')""",
                         (ctx.tenant_id, s["id"], s["company_id"], body.rating, body.review, auth.token_hash(tok), REPLY_DAYS))
        if not excluded and d.get("contact_email") and mailer.base_url():
            link = (d["contact_email"], f"{mailer.base_url()}/#/shipping/reply/{tok}")
    audit(ctx, "shipments", s["id"], "shipment outcome recorded" + (" (excluded: same email domain)" if excluded else ""))
    if link:
        mailer.send(link[0], *mailer.shipping_review_mail(link[1]), category="shipping_review")
    return reply(ctx, {"ok": True, "counted": not excluded, "extra_charges": extra})


@r.get("/shipping-requests/{rid}/outcome")
def get_outcome(rid: UUID, ctx: Ctx = Depends(read_ctx)):
    _req(ctx, rid)
    s = _shipment(ctx, rid)
    rv = ctx.conn.execute("select rating, body, reply, hidden_at is not null as hidden from shipment_reviews where shipment_id=%s and tenant_id=%s", (s["id"], ctx.tenant_id)).fetchone()
    return reply(ctx, {"shipment": {k: s[k] for k in ("ship_on", "delivered_on", "total_paid", "paid_currency", "problems", "extra_charges", "excluded", "quoted_transit_days")}, "review": rv})


# ---------- the platform admin: hide abusive text only ----------
@r.get("/admin/shipping/reviews")
def admin_reviews(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute("""select v.id, c.name as company, v.rating, v.body, v.reply, v.hidden_at, v.created_at from shipment_reviews v join shipping_companies c on c.id=v.company_id
                                   order by v.created_at desc limit 100""").fetchall()
    return reply(ctx, {"reviews": rows})


class Hide(BaseModel, extra="forbid"):
    hidden: bool
    reason: str = Field(min_length=3, max_length=200)


@r.post("/admin/shipping/reviews/{vid}/hide")
def admin_hide(vid: UUID, body: Hide, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        row = ctx.conn.execute("update shipment_reviews set hidden_at = case when %s then now() end where id=%s returning company_id", (body.hidden, vid)).fetchone()  # the rating is untouched
        if not row:
            raise ApiError(404, "not_found", "review not found")
        ctx.conn.execute("insert into shipping_company_log(company_id, actor, event) values (%s,%s,%s)", (row["company_id"], str(ctx.user_id), f"review text {'hidden' if body.hidden else 'shown'}: {body.reason}"[:300]))
    return reply(ctx, {"ok": True})


# ---------- the company's one public reply ----------
def _review(c, token: str):
    v = c.execute("""select v.id, v.rating, v.body, v.reply, c.name as company from shipment_reviews v join shipping_companies c on c.id=v.company_id
                     where v.reply_token_hash=%s and v.reply_expires_at > now() and v.hidden_at is null""", (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
    if not v:
        raise ApiError(404, "not_found", "This link is not valid.")
    return v


@r.get("/public/shipping/reply/{token}")
def public_review(token: str, request: Request):
    throttle(f"shiprv:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "shipping:reply", tenant=db.ALL_TENANTS) as c:
        v = _review(c, token)
    return JR({"company": v["company"], "rating": v["rating"], "text": v["body"], "answered": bool(v["reply"])})  # no business, no person


class Reply(BaseModel, extra="forbid"):
    text: str = Field(min_length=2, max_length=300)

    @field_validator("text")
    @classmethod
    def _clean(cls, v):
        return opportunity.clean(v)


@r.post("/public/shipping/reply/{token}", status_code=201)
def public_reply(token: str, body: Reply, request: Request):
    throttle(f"shiprvw:{auth.client_ip(request)}", 20, 600, "Too many requests. Try again later.")
    with db.tx("staff", "shipping:reply", tenant=db.ALL_TENANTS) as c:
        v = _review(c, token)
        if c.execute("update shipment_reviews set reply=%s, replied_at=now() where id=%s and reply is null returning id", (body.text, v["id"])).fetchone() is None:
            raise ApiError(409, "already_replied", "This review already has a reply.")
    return JR({"ok": True}, 201)
