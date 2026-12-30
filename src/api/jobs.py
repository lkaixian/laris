"""Job board and scheduling: one job per accepted quote, or a job made by hand for work that did not start as a quote; each with a due
date, an assignee, a priority and notes. Selling side only."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from . import finance
from .deps import Depends, Ctx, audit, read_ctx, reply, require_perm, write_ctx

r = APIRouter(prefix="/api")
STATUS = Literal["todo", "doing", "done"]
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MAX_DAYS = 62  # agenda span, both ends included

SELECT = """select j.id, j.status, j.created_at, d.id as quote_id, d.doc_no as quote_no, p.name as customer, p.id as customer_id, j.title,
                  case when d.id is null then j.amount else
                  (select coalesce(sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0)
                   from document_lines l where l.document_id = d.id and not l.is_header) end as total,
                  (select string_agg(l.description || ' x ' || trim(trailing '.' from trim(trailing '0' from l.qty::text)), '; ' order by l.line_no)
                   from document_lines l where l.document_id = d.id and not l.is_header) as summary,
                  j.due_on, j.assignee_id, u.name as assignee_name, j.priority, j.notes, j.started_at, j.done_at
           from jobs j left join documents d on d.id = j.quote_id left join parties p on p.id = coalesce(d.party_id, j.party_id)
           left join users u on u.id = j.assignee_id where j.tenant_id = %(t)s"""
# the facts chain.stage() needs, for every job of a list at once; the line-by-line delivery count runs only where something was signed for
STAGE = """select j.id, j.order_total, pay.paid, pay.dep, (pf.extra->>'deposit_amount')::numeric as dep_due,
                  exists (select 1 from deal_docs i where i.job_id=j.id and i.kind='invoice' and i.status <> 'void') as invoiced,
                  case when exists (select 1 from deal_docs o where o.job_id=j.id and o.kind='delivery_order' and o.status='signed')
                       then (select bool_and(l.signed >= l.ordered) from delivery_lines(j.id) l) else false end as delivered
           from jobs j
           left join lateral (select coalesce(sum(x.a), 0) as paid, coalesce(sum(x.a) filter (where x.purpose='deposit'), 0) as dep from
             (select case when reverses_payment_id is null then amount else -amount end as a, purpose from payments where job_id=j.id) x) pay on true
           left join lateral (select extra from deal_docs where job_id=j.id and kind='proforma' and status <> 'void' order by issued_at limit 1) pf on true
           where j.tenant_id=%s and j.id = any(%s)"""
RANK = "case j.priority when 'high' then 0 when 'normal' then 1 else 2 end"


def shape(row: dict, today: date) -> dict:
    due = row["due_on"]
    out = {k: v for k, v in row.items() if k not in ("assignee_id", "assignee_name")}
    out["assignee"] = {"id": row["assignee_id"], "name": row["assignee_name"]} if row["assignee_id"] else None
    out["quote_total"] = row["total"]
    out["manual"] = row["quote_id"] is None
    out["label"] = row["quote_no"] or row["title"] or "Job"  # what to call the job on cards and in messages
    out["overdue"] = bool(due and due < today and row["status"] != "done")
    out["days_to_due"] = (due - today).days if due else None
    return out


def fetch(ctx: Ctx, where: str = "", params: dict | None = None, order: str = "j.created_at desc, j.id", limit: int = 500) -> list[dict]:
    today = pipeline.today_my()
    rows = ctx.conn.execute(f"{SELECT} {where} order by {order} limit %(n)s", {"t": ctx.tenant_id, "n": limit, **(params or {})}).fetchall()
    out = [shape(x, today) for x in rows]
    if out and "record_payments" in ctx.perms:  # the same people who may open the order page
        from .chain import stage  # local: chain is loaded after this module
        facts = {x["id"]: x for x in ctx.conn.execute(STAGE, (ctx.tenant_id, [j["id"] for j in out])).fetchall()}
        for j in out:
            f = facts[j["id"]]
            total = f["order_total"] if f["order_total"] is not None else j["total"]
            if total is not None:  # a job made by hand with no amount is not an order yet
                j["stage"] = stage(total, f["paid"], f["dep_due"], f["dep"], f["invoiced"], bool(f["delivered"]))
                j["total"], j["balance"] = total, total - f["paid"]  # what the customer owes, tax included once the order fixed it
    return out


@r.get("/jobs")
def jobs(status: STATUS | None = None, assignee: str | None = Query(None, max_length=36), overdue: bool = False,
         due_before: date | None = None, limit: int | None = Query(None, ge=1, le=500), ctx: Ctx = Depends(read_ctx)):
    """Job board. Filters: status, assignee (a user id or 'me'), overdue=1, due_before=YYYY-MM-DD (jobs with a due date only)."""
    who = None
    if assignee:
        try:
            who = ctx.user_id if assignee == "me" else UUID(assignee)
        except ValueError:
            raise ApiError(422, "bad_param", "assignee is a user id or 'me'")
    where = ["(%(s)s::text is null or j.status = %(s)s)", "(%(a)s::uuid is null or j.assignee_id = %(a)s)",
             "(%(b)s::date is null or j.due_on < %(b)s)", "(not %(o)s or (j.due_on < %(today)s and j.status <> 'done'))"]
    rows = fetch(ctx, "and " + " and ".join(where), {"s": status, "a": who, "b": due_before, "o": overdue, "today": pipeline.today_my()},
                            order="(j.status = 'done'), j.created_at desc, j.id", limit=limit or 200)  # unfinished ones first: an old open job must not fall off the end
    if limit is None and status is None and len(rows) == 200 and rows[-1]["status"] != "done":  # open work fills the board: still show what was finished lately
        rows += fetch(ctx, "and " + " and ".join(where), {"s": "done", "a": who, "b": due_before, "o": overdue, "today": pipeline.today_my()}, limit=50)
    return reply(ctx, rows)


@r.get("/jobs/agenda")
def agenda(from_: date | None = Query(None, alias="from"), to: date | None = None, ctx: Ctx = Depends(read_ctx)):
    """Jobs by due date over a range (default: this Monday to Sunday, the business's own time), plus jobs with no date and jobs overdue from before the range."""
    today = pipeline.today_my()
    if from_ is None:
        from_ = to - timedelta(days=6) if to else today - timedelta(days=today.weekday())
    if to is None:
        to = from_ + timedelta(days=6)
    if to < from_ or (to - from_).days >= MAX_DAYS:
        raise ApiError(422, "bad_range", f"'to' must not be before 'from', and the range is at most {MAX_DAYS} days")
    by_day: dict[date, list] = {from_ + timedelta(days=i): [] for i in range((to - from_).days + 1)}
    for j in fetch(ctx, "and j.due_on between %(a)s and %(b)s", {"a": from_, "b": to}, f"j.due_on, {RANK}, j.created_at, j.id", 2000):
        by_day[j["due_on"]].append(j)
    open_ = "and j.status <> 'done'"
    return reply(ctx, {"from": from_, "to": to,
                       "days": [{"date": d, "weekday": WEEKDAYS[d.weekday()], "jobs": js} for d, js in by_day.items()],
                       "unscheduled": fetch(ctx, f"{open_} and j.due_on is null", None, f"{RANK}, j.created_at, j.id", 500),
                       "overdue": fetch(ctx, f"{open_} and j.due_on < %(a)s", {"a": from_}, f"j.due_on, {RANK}, j.id", 500)})


class NewJob(BaseModel, extra="forbid"):
    title: str = Field(min_length=1, max_length=200)
    customer_id: UUID | None = None
    amount: Decimal | None = Field(None, ge=0, lt=Decimal(10) ** 12, decimal_places=2)
    due_on: date | None = None
    assignee_id: UUID | None = None
    priority: Literal["low", "normal", "high"] = "normal"
    notes: str | None = Field(None, max_length=2000)


@r.post("/jobs")
def new_job(body: NewJob, ctx: Ctx = Depends(write_ctx)):
    """A job for work that did not start as a quote. The amount is what the person typed (shown like a quote total), never a rules-engine
    price. It starts in To do and is audited like every job (jobs_audit trigger plus an event)."""
    require_perm(ctx, "manage_contacts")
    c = ctx.conn
    title = body.title.strip()
    if not title:
        raise ApiError(422, "bad_param", "title cannot be blank")
    if body.customer_id and not c.execute("select 1 from parties where id=%s and tenant_id=%s and role='customer'", (body.customer_id, ctx.tenant_id)).fetchone():
        raise ApiError(422, "bad_customer", "customer_id is not one of your customers")
    if body.assignee_id and not c.execute("select 1 from users where id=%s and tenant_id=%s and active", (body.assignee_id, ctx.tenant_id)).fetchone():
        raise ApiError(422, "bad_assignee", "the assignee must be an active person in your business")
    jid = c.execute("""insert into jobs(tenant_id, title, party_id, amount, due_on, assignee_id, priority, notes, created_by)
                       values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                    (ctx.tenant_id, title, body.customer_id, body.amount, body.due_on, body.assignee_id, body.priority,
                     (body.notes or "").strip() or None, ctx.user_id)).fetchone()["id"]
    audit(ctx, "jobs", jid, "job created by hand", None, {"title": title})
    return reply(ctx, fetch(ctx, "and j.id = %(id)s", {"id": jid})[0], 201)


class JobEdit(BaseModel, extra="forbid"):
    status: STATUS | None = None
    due_on: date | None = None
    assignee_id: UUID | None = None
    priority: Literal["low", "normal", "high"] | None = None
    notes: str | None = Field(None, max_length=2000)


@r.post("/jobs/{job_id}")
def edit_job(job_id: UUID, body: JobEdit, ctx: Ctx = Depends(write_ctx)):
    """Move a job and/or set its due date, assignee (an active person of this business), priority and notes. Null clears due_on, assignee_id, notes."""
    require_perm(ctx, "manage_contacts")
    sets = body.model_dump(exclude_unset=True)
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    if sets.get("status", 1) is None or sets.get("priority", 1) is None:
        raise ApiError(422, "bad_param", "status and priority cannot be null")
    if sets.get("notes") == "":
        sets["notes"] = None
    c = ctx.conn
    old = c.execute("select status, due_on, assignee_id, priority, notes from jobs where id=%s and tenant_id=%s for update", (job_id, ctx.tenant_id)).fetchone()
    if not old:
        raise ApiError(404, "not_found", "job not found")
    sets = {k: v for k, v in sets.items() if v != old[k]}
    if sets.get("assignee_id") and not c.execute("select 1 from users where id=%s and tenant_id=%s and active", (sets["assignee_id"], ctx.tenant_id)).fetchone():
        raise ApiError(422, "bad_assignee", "the assignee must be an active person in your business")
    if sets.get("status") == "done" and (qc := c.execute("select name from job_stages where job_id=%s and tenant_id=%s and needs_qc and status <> 'done' order by seq limit 1",
                                                         (job_id, ctx.tenant_id)).fetchone()):
        raise ApiError(409, "qc_pending", f"the quality check '{qc['name']}' has not passed yet")
    if sets.get("status") in ("doing", "done"):
        finance.require_not_held(c, ctx.tenant_id, job_id)
    if sets:
        extra = ""
        if "status" in sets:
            extra = ", started_at = coalesce(started_at, now())" if sets["status"] == "doing" else \
                    ", done_at = now()" if sets["status"] == "done" else ", done_at = null"
        c.execute("update jobs set " + ", ".join(f"{k}=%({k})s" for k in sets) + extra + " where id=%(id)s",  # jobs_audit trigger records the row too
                  {**sets, "id": job_id})
        audit(ctx, "jobs", job_id, "job changed: " + ",".join(sorted(sets)), {k: old[k] for k in sets}, sets)
    return reply(ctx, fetch(ctx, "and j.id = %(id)s", {"id": job_id})[0])
