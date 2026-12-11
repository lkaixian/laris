"""The Performance page: staff performance and the figures worked out from the records by fixed rules (src/insights.py). Read-only. No AI."""
from datetime import timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query

from .. import insights, pipeline
from . import receivables
from .deps import Ctx, read_ctx, reply, require_owner, require_perm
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
