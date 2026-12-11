"""The Performance page: staff performance and the figures worked out from the records by fixed rules (src/insights.py). Read-only. No AI."""
from datetime import timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from .. import insights, pipeline
from ..errors import ApiError
from . import receivables
from .deps import Ctx, audit, read_ctx, reply, require_owner, require_perm, write_ctx
from .revenue import ORDERS

r = APIRouter(prefix="/api")
KL = "(%s at time zone 'Asia/Kuala_Lumpur')::date"


@r.get("/insights/staff")
def staff(days: int = Query(30, ge=1, le=365), ctx: Ctx = Depends(read_ctx)):
    """Jobs per active person: finished in the last `days` (and how many by their due date), still open and overdue now. Owner only: it is about people."""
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
    return reply(ctx, {"days": days, "people": rows})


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
