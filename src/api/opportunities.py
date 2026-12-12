"""The opportunity board. A buyer (no account) posts a need; the email is confirmed; businesses that opted in and chose that category are ranked by fixed rules
(src/opportunity.py), told by email, and can start a quote from their inbox. The buyer's contact reaches a business only when it sends its quote.
Public surface: hashed tokens, expiry, rate limits by IP and by email, length caps, no links or markup. No model is called."""
import hashlib
import logging
import os
import secrets
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, field_validator

from .. import auth, db, mailer, opportunity, pipeline
from ..errors import ApiError
from ..flags import need
from .cohorts import _admin
from .deps import JR, Ctx, audit, read_ctx, reply, require_owner, throttle, write_ctx
from .inbox import EMAIL
from .license_routes import _all_tenants

log = logging.getLogger("laris")
r = APIRouter(prefix="/api", dependencies=[need("OPPORTUNITIES")])
CONSENT = ("I agree that LARIS may tell me about buyer needs in the categories I choose, and share my business name and my quote with the buyer who posted. "
           "I can turn this off at any time.")


def _link(path: str) -> str:
    return f"{mailer.base_url() or ''}/#/opportunities/{path}"


# ------------------------------------------------------------------ the buyer (no sign-in)
class PostIn(BaseModel, extra="forbid"):
    company: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=6, max_length=254)
    need: str = Field(min_length=1, max_length=500)
    category: Literal[tuple(opportunity.CATEGORIES)]  # type: ignore[valid-type]
    msic: str | None = Field(None, pattern=r"^[0-9]{5}$")
    quantity: str | None = Field(None, max_length=40)
    needed_by: date
    currencies: list[Literal["MYR", "SGD"]] = Field(min_length=1, max_length=2)
    location: Literal[tuple(opportunity.LOCATIONS)]  # type: ignore[valid-type]

    @field_validator("company", "need", "quantity")
    @classmethod
    def plain(cls, v):
        return opportunity.clean(v) if v else v

    @field_validator("email")
    @classmethod
    def mail(cls, v):
        v = v.strip().lower()
        if not EMAIL.fullmatch(v):
            raise ValueError("check the email address")
        return v


def _hash(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


@r.get("/public/opportunities/categories")
def categories():
    return JR({"categories": opportunity.CATEGORIES})


@r.post("/public/opportunities", status_code=202)
def create_post(body: PostIn, request: Request):
    ip = auth.client_ip(request)
    throttle(f"opp-ip:{ip}", 5, 3600, "Too many postings from this network. Try again later.")
    throttle("opp-all", 300, 3600, "The board is busy. Try again later.")
    throttle(f"opp-mail:{_hash(body.email)}", 3, 86400, "Too many postings for this email address today.")
    today = pipeline.today_my()
    if not today <= body.needed_by <= today + timedelta(days=opportunity.POST_DAYS):
        raise ApiError(422, "bad_date", "Choose a needed-by date from today to 60 days ahead.")
    tok = secrets.token_urlsafe(24)
    with db.tx("staff", "buyer:opportunity", tenant=db.ALL_TENANTS) as c:
        c.execute("""insert into opportunity_posts(company, contact_email, need, category, msic, quantity, needed_by, currencies, location, verify_hash)
                     values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (body.company, body.email, body.need, body.category, body.msic, body.quantity, body.needed_by, sorted(set(body.currencies)), body.location,
                   _hash(tok)))
    mailer.send(body.email, *mailer.opp_verify_mail(_link(f"verify/{tok}")))
    return JR({"ok": True, "message": "Check your email and confirm to publish the posting."}, 202)  # the same answer whatever the address


def _candidates(c, post: dict) -> list[dict]:
    rows = c.execute("""select t.id as tenant_id, t.einvoice_msic as msic, (t.fx_currency = 'SGD' and t.fx_rate is not null) as sgd,
                               s.score, s.median_quote_minutes as quote_minutes
                        from tenants t left join lateral (select score, median_quote_minutes from readiness_snapshots where tenant_id = t.id order by week_of desc limit 1) s on true
                        where t.opp_opted_in_at is not null and %s = any(t.opp_tags)""", (post["category"],)).fetchall()
    return opportunity.rank(post, rows)


def _alert(c, post: dict, tenant_id) -> None:
    label, where = opportunity.CATEGORIES[post["category"]], opportunity.LOCATIONS[post["location"]]
    for u in c.execute("select email from users where tenant_id=%s and role='owner' and active and email is not null and email_verified_at is not null", (tenant_id,)).fetchall():
        mailer.send(u["email"], *mailer.opp_alert_mail(label, where, post["needed_by"], _link("inbox")))
    token = os.environ.get("LARIS_HELPER_BOT_TOKEN", "").strip()  # one Telegram line to an owner who linked the helper bot; no buyer name, email or phone in it
    if token:
        from .deps import Services
        from .ops import briefing_chats
        text = f"New buyer need on the LARIS opportunity board: {label}, {where}, needed by {post['needed_by']}. Open Opportunities in LARIS to quote it."
        for chat in briefing_chats(c, tenant_id):
            try:
                Services().send("telegram", chat, text, token)
            except Exception as e:  # never the exception text: it can carry a URL with a token
                log.warning("opportunity alert not sent: %s", type(e).__name__)


class TokenIn(BaseModel, extra="forbid"):
    token: str = Field(min_length=10, max_length=64)


@r.post("/public/opportunities/verify")
def verify_post(body: TokenIn, request: Request):
    throttle(f"opp-verify:{auth.client_ip(request)}", 20, 3600, "Too many attempts. Try again later.")
    manage = secrets.token_urlsafe(24)
    with db.tx("staff", "buyer:opportunity", tenant=db.ALL_TENANTS) as c:
        p = c.execute("""update opportunity_posts set status='live', live_at=now(), verify_hash=null, manage_hash=%s, manage_expires_at=now() + %s * interval '1 day'
                         where verify_hash=%s and status='pending' and created_at > now() - %s * interval '1 hour' and needed_by >= %s
                         returning id, contact_email, category, msic, currencies, location, needed_by""",
                      (_hash(manage), opportunity.MANAGE_DAYS, _hash(body.token), opportunity.VERIFY_HOURS, pipeline.today_my())).fetchone()
        if not p:
            raise ApiError(404, "not_found", "This link is not valid or has expired.")
        told = [m["tenant_id"] for m in _candidates(c, p)]
        for i, tid in enumerate(told, 1):
            c.execute("insert into opportunity_matches(post_id, tenant_id, rank, alerted_at) values (%s,%s,%s,now())", (p["id"], tid, i))
    with db.tx("staff", "buyer:opportunity", tenant=db.ALL_TENANTS) as c:  # alerts only after the matches are committed, so a failure never re-sends them
        for tid in told:
            _alert(c, p, tid)
    mailer.send(p["contact_email"], *mailer.opp_manage_mail(_link(f"manage/{manage}")))
    return JR({"ok": True, "manage_path": f"/#/opportunities/manage/{manage}"})  # shown once here and emailed once


def _owned(c, token: str):
    if len(token) > 64:
        raise ApiError(404, "not_found", "This link is not valid.")
    p = c.execute("""select id, company, need, category, quantity, needed_by, currencies, location, status, live_at from opportunity_posts
                     where manage_hash=%s and manage_expires_at > now()""", (_hash(token),)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "This link is not valid.")
    return p


@r.get("/public/opportunities/manage/{token}")
def manage_view(token: str, request: Request):
    throttle(f"opp-manage:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "buyer:opportunity", tenant=db.ALL_TENANTS) as c:
        p = _owned(c, token)
        # what a reply shows the buyer: the business name, when it quoted and whether LHDN confirmed its tax number. Never its prices or other customers.
        replies = c.execute("""select coalesce(t.display_name, t.name) as business, m.quoted_at::date as quoted_on,
                                      exists (select 1 from tin_checks k where k.tenant_id = t.id and k.party_id is null and k.result = 'valid' and k.environment = 'production') as lhdn_verified
                               from opportunity_matches m join tenants t on t.id = m.tenant_id where m.post_id=%s and m.quoted_at is not null order by m.quoted_at""", (p["id"],)).fetchall()
        matched = c.execute("select count(*) as n from opportunity_matches where post_id=%s", (p["id"],)).fetchone()["n"]
    status = "expired" if p["status"] == "live" and p["needed_by"] < pipeline.today_my() else p["status"]
    return JR({"post": {k: p[k] for k in ("company", "need", "category", "quantity", "needed_by", "currencies", "location", "live_at")} | {"status": status},
               "matched": matched, "replies": replies, "categories": opportunity.CATEGORIES})


class EndIn(BaseModel, extra="forbid"):
    status: Literal["closed", "filled"]


@r.post("/public/opportunities/manage/{token}/end")
def manage_end(token: str, body: EndIn, request: Request):
    throttle(f"opp-manage:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "buyer:opportunity", tenant=db.ALL_TENANTS) as c:
        p = _owned(c, token)
        c.execute("update opportunity_posts set status=%s, ended_at=now(), contact_email=null where id=%s and status='live'", (body.status, p["id"]))  # nobody needs the address now
    return JR({"ok": True, "status": body.status})


# ------------------------------------------------------------------ the business
class OptIn(BaseModel, extra="forbid"):
    opt_in: bool
    tags: list[Literal[tuple(opportunity.CATEGORIES)]] = Field(default_factory=list, max_length=opportunity.MAX_TAGS)  # type: ignore[valid-type]


def _settings(ctx: Ctx) -> dict:
    t = ctx.conn.execute("select opp_opted_in_at as opted_in_at, opp_tags as tags from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return {**t, "categories": opportunity.CATEGORIES, "max_tags": opportunity.MAX_TAGS, "consent": CONSENT}


@r.get("/settings/opportunities")
def get_settings(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _settings(ctx))


@r.put("/settings/opportunities")
def put_settings(body: OptIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    tags = sorted(set(body.tags))
    if body.opt_in and not tags:
        raise ApiError(422, "no_tags", "Choose at least one category.")
    ctx.conn.execute("""update tenants set opp_opted_in_at = case when %s then coalesce(opp_opted_in_at, now()) end, opp_tags = %s where id=%s""",
                     (body.opt_in, tags if body.opt_in else [], ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"opportunity board {'joined' if body.opt_in else 'left'} ({len(tags)} categories)")
    return reply(ctx, _settings(ctx))


@r.get("/opportunities")
def my_matches(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    rows = ctx.conn.execute("""select m.id, m.rank, m.seen_at is null as unseen, m.quoted_at, m.enquiry_id, opportunity_for_me(m.post_id) as post
                               from opportunity_matches m where m.tenant_id=%s order by m.created_at desc limit 100""", (ctx.tenant_id,)).fetchall()
    rows = [x for x in rows if x["post"] and (x["post"]["status"] == "live" or x["enquiry_id"])]
    return reply(ctx, {"matches": rows, "unseen": sum(x["unseen"] for x in rows), "categories": opportunity.CATEGORIES, "locations": opportunity.LOCATIONS})


@r.post("/opportunities/{mid}/seen")
def mark_seen(mid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update opportunity_matches set seen_at = coalesce(seen_at, now()) where id=%s and tenant_id=%s", (mid, ctx.tenant_id))
    return reply(ctx, {"ok": True})


@r.post("/opportunities/{mid}/quote", status_code=201)
def quote_this(mid: UUID, ctx: Ctx = Depends(write_ctx)):
    """Opens the need as an enquiry in the inbox (status new) under a customer record that holds the buyer's company name only. The owner then quotes it the usual way:
    prices come from the rules engine. Nothing here calls a model. The buyer's email is added when the quote is sent."""
    require_owner(ctx)
    m = ctx.conn.execute("select id, enquiry_id, opportunity_for_me(post_id) as post from opportunity_matches where id=%s and tenant_id=%s for update", (mid, ctx.tenant_id)).fetchone()
    if not m or not m["post"]:
        raise ApiError(404, "not_found", "not found")
    if m["enquiry_id"]:
        return reply(ctx, {"enquiry_id": m["enquiry_id"]})
    p = m["post"]
    if p["status"] != "live":
        raise ApiError(409, "post_ended", "This need is no longer open.")
    name = p["company"]
    row = ctx.conn.execute("insert into parties(tenant_id, role, name) values (%s,'customer',%s) on conflict do nothing returning id", (ctx.tenant_id, name)).fetchone()
    pid = row["id"] if row else ctx.conn.execute("insert into parties(tenant_id, role, name) values (%s,'customer',%s) returning id",
                                                 (ctx.tenant_id, f"{name} (board {secrets.token_hex(3)})")).fetchone()["id"]
    enq = ctx.conn.execute("insert into enquiries(tenant_id, party_id, channel, status) values (%s,%s,'web','new') returning id", (ctx.tenant_id, pid)).fetchone()["id"]
    text = (f"Opportunity board: {opportunity.CATEGORIES[p['category']]}, {opportunity.LOCATIONS[p['location']]}. Needed by {p['needed_by']}. "
            f"Quantity: {p['quantity'] or 'not stated'}. Currencies: {', '.join(p['currencies'])}. {p['need']}")
    pipeline._record_message(ctx.conn, enq, None, "in", "web", text, None)
    ctx.conn.execute("update opportunity_matches set party_id=%s, enquiry_id=%s, seen_at=coalesce(seen_at, now()) where id=%s", (pid, enq, mid))
    audit(ctx, "opportunity_matches", mid, "opportunity board need opened as an enquiry")
    return reply(ctx, {"enquiry_id": enq}, 201)


def reveal_email(conn, party_id) -> None:
    """Called by send_quote: a customer record made from a board match gets the buyer's email now that the business is sending its quote."""
    from ..flags import on
    if on("OPPORTUNITIES"):
        em = conn.execute("select opportunity_reveal_email(%s) as e", (party_id,)).fetchone()["e"]
        if em:
            conn.execute("update parties set email=coalesce(nullif(email, ''), %s) where id=%s", (em, party_id))


# ------------------------------------------------------------------ the platform admin
@r.get("/admin/opportunities")
def admin_list(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute("""select id, company, category, location, needed_by, status, created_at, left(need, 80) as need,
                                          (select count(*) from opportunity_matches m where m.post_id = p.id) as matches
                                   from opportunity_posts p order by created_at desc limit 200""").fetchall()
    return reply(ctx, {"posts": rows})


class RemoveIn(BaseModel, extra="forbid"):
    reason: str = Field(min_length=3, max_length=300)


@r.post("/admin/opportunities/{pid}/remove")
def admin_remove(pid: UUID, body: RemoveIn, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        n = ctx.conn.execute("""update opportunity_posts set status='removed', ended_at=now(), contact_email=null, moderation_note=%s
                                where id=%s and status in ('pending','live')""", (opportunity.clean(body.reason), pid)).rowcount
    if not n:
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "opportunity_posts", pid, "opportunity posting removed by the platform admin")
    return reply(ctx, {"ok": True})
