"""The Performance page: staff performance and the figures worked out from the records by fixed rules (src/insights.py). Read-only. No AI."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel

from .. import insights, pipeline, readiness, snapshots
from ..errors import ApiError
from . import receivables
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .revenue import ORDERS

r = APIRouter(prefix="/api")
KL = "(%s at time zone current_setting('TimeZone'))::date"


@r.get("/insights/staff")
def staff(days: int = Query(30, ge=1, le=365), ctx: Ctx = Depends(read_ctx)):
    """Per active person: jobs finished in the last `days` (and how many by their due date), still open and overdue now; enquiries they answered and how long the
    first answer took; quotes they created that were sent, and how many of those became an order. Owner only: it is about people."""
    require_owner(ctx)
    today = pipeline.today_my()
    done = f"j.status = 'done' and {KL % 'j.done_at'} > %(since)s"
    rows = ctx.conn.execute(
        f"""select u.id, u.name,
                   count(*) filter (where {done}) as done,
                   count(*) filter (where {done} and j.due_on is not null) as done_with_due,
                   count(*) filter (where {done} and {KL % 'j.done_at'} <= j.due_on) as on_time,
                   count(*) filter (where j.status <> 'done') as open,
                   count(*) filter (where j.status <> 'done' and j.due_on < %(today)s) as overdue
            from users u left join jobs j on j.assignee_id = u.id and j.tenant_id = u.tenant_id
            where u.tenant_id = %(t)s and u.active group by u.id, u.name order by done desc, u.name""",
        {"t": ctx.tenant_id, "today": today, "since": today - timedelta(days=days)}).fetchall()
    since = today - timedelta(days=days)
    answered = {x["uid"]: x for x in ctx.conn.execute(
        f"""select e.assigned_to as uid, count(*) as n, round(avg(greatest(0, extract(epoch from (e.responded_at - e.created_at)) / 60)))::int as avg_minutes
            from enquiries e where e.tenant_id=%s and e.assigned_to is not null and e.responded_at is not null and {KL % 'e.responded_at'} > %s
            group by e.assigned_to""", (ctx.tenant_id, since)).fetchall()}
    quotes = {x["uid"]: x for x in ctx.conn.execute(
        f"""select d.created_by as uid, count(*) as sent, count(*) filter (where exists (select 1 from jobs j where j.quote_id = d.id)) as won
            from documents d where d.tenant_id=%s and d.direction='out' and d.created_by is not null and d.sent_at is not null and {KL % 'd.sent_at'} > %s
            group by d.created_by""", (ctx.tenant_id, since)).fetchall()}
    for p in rows:
        a, q = answered.get(p["id"]), quotes.get(p["id"])
        p["enquiries_answered"], p["first_answer_minutes"] = (a["n"], a["avg_minutes"]) if a else (0, None)
        p["quotes_sent"], p["quotes_won"] = (q["sent"], q["won"]) if q else (0, 0)
    return reply(ctx, {"days": days, "people": rows})


LOCAL = "(%s at time zone current_setting('TimeZone'))"
AFTER_HOURS = f"(extract(hour from {LOCAL % 'e.created_at'}) < 9 or extract(hour from {LOCAL % 'e.created_at'}) >= 18 or extract(isodow from {LOCAL % 'e.created_at'}) = 7)"


@r.get("/insights/value")
def value(days: int = Query(30, ge=1, le=365), manual_minutes: int = Query(20, ge=1, le=240), ctx: Ctx = Depends(read_ctx)):
    """What LARIS did for the business in the last `days`, from the records alone: enquiries received (and how many came outside 9am to 6pm
    the business's own time or on a Sunday), quotes sent, the median minutes from enquiry to sent quote, and an ESTIMATE of hours saved against the minutes one quote
    takes by hand (`manual_minutes`, the owner's own figure: nothing here knows it). Cost-rise alerts are included only for people who may see costs."""
    require_perm(ctx, "view_business_report")
    c, t = ctx.conn, ctx.tenant_id
    since = pipeline.today_my() - timedelta(days=days)
    enq = c.execute(f"""select count(*) as n, count(*) filter (where {AFTER_HOURS}) as after_hours from enquiries e
                        where e.tenant_id=%s and {KL % 'e.created_at'} > %s""", (t, since)).fetchone()
    q = c.execute(f"""select count(*) as sent, count(e.id) as from_enquiry,
                             count(e.id) filter (where d.sent_at >= e.created_at) as timed,
                             percentile_cont(0.5) within group (order by extract(epoch from (d.sent_at - e.created_at)) / 60) filter (where d.sent_at >= e.created_at) as median,
                             count(*) filter (where {AFTER_HOURS} and d.sent_at >= e.created_at and d.sent_at - e.created_at <= interval '15 minutes') as after_hours_fast
                      from documents d left join enquiries e on e.id = d.enquiry_id and e.tenant_id = d.tenant_id
                      where d.tenant_id=%s and d.direction='out' and d.sent_at is not null and {KL % 'd.sent_at'} > %s""", (t, since)).fetchone()
    median = round(float(q["median"]), 1) if q["median"] is not None else None
    saved = round(q["timed"] * max(0.0, manual_minutes - median) / 60, 1) if median is not None else 0.0
    out = {"days": days, "manual_minutes": manual_minutes, "enquiries": enq["n"], "after_hours_enquiries": enq["after_hours"],
           "quotes_sent": q["sent"], "quotes_from_enquiries": q["from_enquiry"], "median_minutes": median,
           "after_hours_quoted_within_15_min": q["after_hours_fast"], "hours_saved_estimate": saved}
    if ctx.costs:
        st = c.execute("select count(distinct quote_id) as n, coalesce(sum(margin_delta), 0) as lost from v_stale_alerts where tenant_id=%s", (t,)).fetchone()
        out["cost_alerts"] = {"quotes": st["n"], "margin_at_risk": st["lost"]}
    return reply(ctx, out)


@r.get("/insights/readiness")
def get_readiness(ctx: Ctx = Depends(read_ctx)):
    """JS-SEZ readiness: fixed rules over the business's own records (src/readiness.py). Owner only."""
    require_owner(ctx)
    return reply(ctx, readiness.checks(readiness.facts(ctx.conn, ctx.tenant_id, pipeline.today_my())))


SNAP = "week_of, taken_on, score, done, total, checks, median_quote_minutes, on_time_pct, chain_pct"


@r.get("/insights/readiness/history")
def readiness_history(ctx: Ctx = Depends(read_ctx)):
    """The saved weekly snapshots, oldest first (two years at most). Owner only."""
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute(f"select {SNAP} from (select {SNAP} from readiness_snapshots where tenant_id=%s order by week_of desc limit 104) x order by week_of",
                                       (ctx.tenant_id,)).fetchall())


@r.post("/insights/readiness/snapshot", status_code=201)
def save_snapshot(ctx: Ctx = Depends(write_ctx)):
    """Save a snapshot now. It replaces this week's snapshot, never an older one."""
    require_owner(ctx)
    throttle(f"snapshot:{ctx.tenant_id}", 20, 3600, "Too many snapshots in an hour. Try again later.")
    today = pipeline.today_my()
    snapshots.put(ctx.conn, ctx.tenant_id, today)
    audit(ctx, "readiness_snapshots", ctx.tenant_id, "readiness snapshot saved")
    return reply(ctx, ctx.conn.execute(f"select {SNAP} from readiness_snapshots where tenant_id=%s and week_of=%s", (ctx.tenant_id, snapshots.week_of(today))).fetchone(), 201)


@r.get("/insights/health")
def health(ctx: Ctx = Depends(read_ctx)):
    """The business health score: money collected on time, jobs finished by their date, quotes won, and sales against the 30 days before."""
    require_perm(ctx, "view_business_report")
    require_perm(ctx, "view_revenue")
    c, t, today = ctx.conn, ctx.tenant_id, pipeline.today_my()
    ag = receivables.report(c, t, today)
    j = c.execute(f"""select count(*) as n, count(*) filter (where {KL % 'done_at'} <= due_on) as ok from jobs
                      where tenant_id=%s and status='done' and due_on is not null and {KL % 'done_at'} > %s""", (t, today - timedelta(days=90))).fetchone()
    q = c.execute(f"""select count(*) as sent, count(*) filter (where exists (select 1 from jobs j where j.quote_id = d.id)) as won from documents d
                      where d.tenant_id=%s and d.direction='out' and d.sent_at is not null and {KL % 'd.sent_at'} > %s""", (t, today - timedelta(days=90))).fetchone()
    orders = c.execute(ORDERS, (t, t, t, today - timedelta(days=59), today)).fetchall()
    cut = today - timedelta(days=29)
    return reply(ctx, insights.health_score(
        outstanding=ag["outstanding"], overdue=ag["overdue"], done_with_due=j["n"], on_time=j["ok"], quotes_sent=q["sent"], quotes_won=q["won"],
        sales=sum((o["sales"] for o in orders if o["on"] >= cut), Decimal(0)), sales_before=sum((o["sales"] for o in orders if o["on"] < cut), Decimal(0))))


Category = Literal["price", "timing", "competitor", "product", "relationship", "no_reply", "other"]
# Quotes that are decided: won (an order exists) or lost (rejected, or expired without one).
DECIDED = f"""
select d.id, d.doc_no, d.status, p.name as customer, o.category, j.id is not null as won,
       (select coalesce(sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0) from document_lines l where l.document_id = d.id and not l.is_header) as value
from documents d left join jobs j on j.quote_id = d.id left join parties p on p.id = d.party_id
left join quote_outcomes o on o.document_id = d.id
where d.tenant_id = %s and d.direction = 'out' and (j.id is not null or d.status in ('rejected', 'expired')) and {KL % 'coalesce(d.decided_at, d.sent_at, d.created_at)'} > %s
order by coalesce(d.decided_at, d.sent_at, d.created_at) desc
"""


@r.get("/insights/outcomes")
def outcomes(days: int = Query(90, ge=1, le=730), ctx: Ctx = Depends(read_ctx)):
    """Quotes won and lost in the last `days`, counted and valued by the reason recorded for each, and the latest ones to label."""
    require_perm(ctx, "manage_followups")
    rows = ctx.conn.execute(DECIDED, (ctx.tenant_id, pipeline.today_my() - timedelta(days=days))).fetchall()
    return reply(ctx, {"days": days, "summary": insights.outcome_summary(rows), "quotes": rows[:50]})


class OutcomeIn(BaseModel, extra="forbid"):
    category: Category


@r.put("/documents/{doc_id}/outcome-reason")
def put_outcome(doc_id: UUID, body: OutcomeIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_followups")
    if not ctx.conn.execute("select 1 from documents where id=%s and tenant_id=%s and direction='out'", (doc_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "quote not found")
    ctx.conn.execute("""insert into quote_outcomes(tenant_id, document_id, category, set_by) values (%s,%s,%s,%s)
                        on conflict (document_id) do update set category=excluded.category, set_by=excluded.set_by, set_at=now()""",
                     (ctx.tenant_id, doc_id, body.category, ctx.user_id))
    audit(ctx, "documents", doc_id, f"won/lost reason set: {body.category}")
    return reply(ctx, {"category": body.category})


def orders_by_customer(ctx: Ctx) -> dict:
    """Every order (the Revenue page's definition of one) grouped by customer id."""
    out: dict = {}
    for o in ctx.conn.execute(ORDERS, (ctx.tenant_id, ctx.tenant_id, ctx.tenant_id, date(2000, 1, 1), pipeline.today_my())).fetchall():
        if o["party_id"]:
            out.setdefault(o["party_id"], []).append(o)
    return out


PAID = """
select nullif(i.extra->>'due_on', '')::date as due_on, coalesce(j.order_total, i.total) - coalesce(pay.paid, 0) as balance, pay.last_paid_on
from deal_docs i join jobs j on j.id = i.job_id and j.tenant_id = i.tenant_id left join documents q on q.id = j.quote_id
left join lateral (select sum(case when reverses_payment_id is null then amount else -amount end) as paid, max(paid_on) filter (where reverses_payment_id is null) as last_paid_on
                   from payments where job_id = j.id and tenant_id = i.tenant_id) pay on true
where i.tenant_id = %s and i.kind = 'invoice' and i.status <> 'void' and coalesce(q.party_id, j.party_id) = %s
"""


@r.get("/contacts/{pid}/profile")
def customer_profile(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    """A customer's sales value and order frequency; how they pay is added only for people who may record payments."""
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("select 1 from parties where id=%s and tenant_id=%s and role='customer'", (pid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "customer not found")
    today = pipeline.today_my()
    out = insights.profile(orders_by_customer(ctx).get(pid, []), today)
    if "record_payments" in ctx.perms:
        out["payments"] = insights.pay_behaviour(ctx.conn.execute(PAID, (ctx.tenant_id, pid)).fetchall(), today)
    return reply(ctx, out)


def customer_profiles(ctx: Ctx) -> list[dict]:
    """profile() of every customer with an order, with their name."""
    today = pipeline.today_my()
    return [{"id": pid, "name": os_[0]["customer"], **insights.profile(os_, today)} for pid, os_ in orders_by_customer(ctx).items()]


@r.get("/insights/repeat")
def repeat_orders(ctx: Ctx = Depends(read_ctx)):
    """Customers whose usual gap between orders has about passed: a list to act on. Nothing is sent to them."""
    require_perm(ctx, "manage_contacts")
    return reply(ctx, sorted((p for p in customer_profiles(ctx) if insights.repeat_due(p)), key=lambda p: p["days_between"] - p["days_since_last"]))


@r.get("/insights/quiet")
def quiet_customers(days: int = Query(90, ge=14, le=730), ctx: Ctx = Depends(read_ctx)):
    """Customers who ordered before but not in the last `days`, the most valuable first."""
    require_perm(ctx, "manage_contacts")
    return reply(ctx, sorted((p for p in customer_profiles(ctx) if p["days_since_last"] >= days), key=lambda p: -p["value"]))


@r.get("/insights/leads")
def leads(ctx: Ctx = Depends(read_ctx)):
    """Quotes sent and still undecided, the most promising first, by fixed rules (insights.lead_score). Selling prices only."""
    require_perm(ctx, "manage_followups")
    today = pipeline.today_my()
    rows = ctx.conn.execute(
        f"""with orders as (select coalesce(q.party_id, j.party_id) as party_id, count(*) as n from jobs j left join documents q on q.id = j.quote_id where j.tenant_id=%s group by 1)
            select d.id, d.doc_no, p.name as customer, d.read_at is not null as read, p.referred_by is not null as referred, {KL % 'd.sent_at'} as sent_on,
                   coalesce(o.n, 0) as earlier_orders,
                   (select coalesce(sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0) from document_lines l where l.document_id = d.id and not l.is_header) as value
            from documents d left join parties p on p.id = d.party_id left join orders o on o.party_id = d.party_id
            where d.tenant_id=%s and d.direction='out' and d.status in ('sent','read') and d.sent_at is not null and not exists (select 1 from jobs j where j.quote_id = d.id)""",
        (ctx.tenant_id, ctx.tenant_id)).fetchall()
    for x in rows:
        x["score"] = insights.lead_score(read=x["read"], earlier_orders=x["earlier_orders"], referred=x["referred"], days_since_sent=(today - x["sent_on"]).days)
    return reply(ctx, sorted(rows, key=lambda x: (-x["score"], -x["value"]))[:30])


@r.get("/contacts/{pid}/upsell")
def upsell(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    """Items this customer has not ordered that appear in the same orders as items they have, across other customers' orders. Names only, never a price."""
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("select 1 from parties where id=%s and tenant_id=%s and role='customer'", (pid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "customer not found")
    rows = ctx.conn.execute(
        """select j.id as order_id, coalesce(q.party_id, j.party_id) as party_id, btrim(l.description) as item
           from jobs j join documents q on q.id = j.quote_id join document_lines l on l.document_id = q.id and not l.is_header
           where j.tenant_id=%s and btrim(coalesce(l.description, '')) <> ''""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, insights.bought_together(rows, pid))


ODD_DISCOUNT, THIN_MARGIN, FAT_MARGIN = 20, 0, 80   # percent: a discount this big, a line sold under cost, or a margin so high a cost is probably wrong


@r.get("/insights/anomalies")
def anomalies(days: int = Query(90, ge=1, le=730), ctx: Ctx = Depends(read_ctx)):
    """Things worth a second look, by fixed rules: the same bill twice, a line under cost or with an implausible margin, a large discount."""
    require_perm(ctx, "view_costs")
    c, t, since = ctx.conn, ctx.tenant_id, pipeline.today_my() - timedelta(days=days)
    supplier = c.execute(
        f"""select p.name, x.total, count(*) as n, string_agg(coalesce(d.doc_no, '?'), ', ') as nos from documents d join parties p on p.id = d.party_id
            cross join lateral (select sum(round(l.qty * l.unit_price, 2)) as total from document_lines l where l.document_id = d.id and not l.is_header) x
            where d.tenant_id=%s and d.direction='in' and x.total > 0 and d.status not in ('cancelled','superseded','rejected') and {KL % 'd.created_at'} > %s
            group by p.id, p.name, x.total having count(*) > 1""", (t, since)).fetchall()
    sales = c.execute(
        f"""select coalesce(p.name, j.title) as name, d.total, count(*) as n, string_agg(d.doc_no, ', ') as nos
            from deal_docs d join jobs j on j.id = d.job_id and j.tenant_id = d.tenant_id left join documents q on q.id = j.quote_id left join parties p on p.id = coalesce(q.party_id, j.party_id)
            where d.tenant_id=%s and d.kind='invoice' and d.status <> 'void' and {KL % 'd.issued_at'} > %s group by 1, d.total having count(*) > 1""", (t, since)).fetchall()
    lines = c.execute(
        f"""select d.id, d.doc_no, l.description, l.discount_pct, case when vm.line_total > 0 then round((vm.line_total - vm.line_cost) / vm.line_total * 100, 1) end as margin_pct
            from documents d join document_lines l on l.document_id = d.id and not l.is_header left join v_quote_margin vm on vm.line_id = l.id
            where d.tenant_id=%s and d.direction='out' and d.status not in ('cancelled','superseded') and {KL % 'd.created_at'} > %s order by d.created_at desc""", (t, since)).fetchall()
    odd = [x for x in lines if x["margin_pct"] is not None and (x["margin_pct"] < THIN_MARGIN or x["margin_pct"] > FAT_MARGIN)]
    big = [x for x in lines if (x["discount_pct"] or 0) >= ODD_DISCOUNT]
    return reply(ctx, {"duplicate_supplier_bills": supplier, "duplicate_invoices": sales, "odd_margins": odd[:50], "big_discounts": big[:50]})
