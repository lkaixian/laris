"""The Performance page: staff performance and the figures worked out from the records by fixed rules (src/insights.py). Read-only. No AI."""
from datetime import timedelta

from fastapi import APIRouter, Depends, Query

from .. import pipeline
from .deps import Ctx, read_ctx, reply, require_owner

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
