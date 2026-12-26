"""Batch D, the rest: multi-level quote approval and delegation (db/batch_d.sql holds the rule itself, so every way of approving obeys it)."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import license as lic
from .. import mailer, pipeline, quote_pdf, revenue, tabular
from ..errors import ApiError
from .deps import Depends, Ctx, Services, audit, guarded, read_ctx, reply, require_owner, require_perm, svc, write_ctx
from .receivables import report as aging_report
from .revenue import EXPENSES, ORDERS, PAYMENTS
from .routes import read_capped

r = APIRouter(prefix="/api")


# ---------------------------------------------------------------- approval levels and delegation
def stands_for(ctx: Ctx) -> set:
    """Whose levels this person may sign today: their own, and those delegated to them."""
    today = pipeline.today_my()
    rows = ctx.conn.execute("select from_user from approval_delegations where tenant_id=%s and to_user=%s and %s between starts_on and ends_on",
                            (ctx.tenant_id, ctx.user_id, today)).fetchall()
    return {ctx.user_id, *(x["from_user"] for x in rows)}


def require_approver(ctx: Ctx) -> list[dict]:
    """The levels this person may sign (403 when none)."""
    mine = ctx.conn.execute("select level, min_total, user_id from approval_levels where tenant_id=%s and user_id = any(%s) order by level",
                            (ctx.tenant_id, list(stands_for(ctx)))).fetchall()
    if not mine:
        raise ApiError(403, "permission_required", "you are not an approver at any level")
    return mine


PENDING = """
select d.id, d.doc_no, p.name as customer, quote_total(d.id) as total, a.level
from documents d left join parties p on p.id = d.party_id
join approval_levels a on a.tenant_id = d.tenant_id and a.level = (
  select min(x.level) from approval_levels x where x.tenant_id = d.tenant_id and x.min_total <= quote_total(d.id)
  and not exists (select 1 from document_signoffs s where s.document_id = d.id and s.level = x.level))
where d.tenant_id = %s and d.direction = 'out' and d.kind = 'quotation' and d.status = 'draft' and a.user_id = any(%s)
order by d.created_at desc limit 100
"""


@r.get("/approvals/setup")
def approval_setup(ctx: Ctx = Depends(read_ctx)):
    c, t = ctx.conn, ctx.tenant_id
    levels = c.execute("select level, min_total, user_id from approval_levels where tenant_id=%s order by level", (t,)).fetchall()
    mine = stands_for(ctx)
    approver = any(x["user_id"] in mine for x in levels)
    if not (ctx.owner or approver):
        return reply(ctx, {"levels": [], "people": [], "delegations": [], "pending": [], "approver": False})
    people = c.execute("select id, name from users where tenant_id=%s and active order by name", (t,)).fetchall()
    dels = c.execute("""select id, from_user, to_user, starts_on, ends_on from approval_delegations
                        where tenant_id=%s and ends_on >= %s and (%s or from_user=%s or to_user=%s) order by starts_on""",
                     (t, pipeline.today_my(), ctx.owner, ctx.user_id, ctx.user_id)).fetchall()
    return reply(ctx, {"levels": levels, "people": people, "delegations": dels, "approver": approver, "me": ctx.user_id,
                       "pending": c.execute(PENDING, (t, list(mine))).fetchall()})


class Level(BaseModel, extra="forbid"):
    min_total: Decimal = Field(ge=0, max_digits=14, decimal_places=2)
    user_id: UUID


class LevelsIn(BaseModel, extra="forbid"):
    levels: list[Level] = Field(max_length=3)


def _active(ctx: Ctx, uid) -> bool:
    return bool(ctx.conn.execute("select 1 from users where id=%s and tenant_id=%s and active", (uid, ctx.tenant_id)).fetchone())


@r.put("/settings/approval-levels")
def put_levels(body: LevelsIn, ctx: Ctx = Depends(write_ctx)):
    """The whole ladder, level 1 first. An empty list switches it off (the default)."""
    require_owner(ctx)
    if not all(_active(ctx, x.user_id) for x in body.levels):
        raise ApiError(422, "bad_user", "each approver must be an active person in your business")
    ctx.conn.execute("delete from approval_levels where tenant_id=%s", (ctx.tenant_id,))
    for n, x in enumerate(body.levels, 1):
        ctx.conn.execute("insert into approval_levels(tenant_id, level, min_total, user_id) values (%s,%s,%s,%s)", (ctx.tenant_id, n, x.min_total, x.user_id))
    audit(ctx, "tenants", ctx.tenant_id, f"approval levels set ({len(body.levels)})", None, body.model_dump())
    return reply(ctx, {"levels": len(body.levels)})


@r.post("/documents/{doc_id}/signoff")
def sign_off(doc_id: UUID, ctx: Ctx = Depends(write_ctx)):
    mine = {x["level"]: x["user_id"] for x in require_approver(ctx)}
    x = next((x for x in ctx.conn.execute(PENDING, (ctx.tenant_id, list(stands_for(ctx)))).fetchall() if x["id"] == doc_id), None)
    if not x or x["level"] not in mine:
        raise ApiError(409, "not_waiting", "this quote is not waiting for your sign-off")
    with guarded():
        ctx.conn.execute("insert into document_signoffs(document_id, tenant_id, level, user_id, for_user) values (%s,%s,%s,%s,%s)",
                         (doc_id, ctx.tenant_id, x["level"], ctx.user_id, mine[x["level"]]))
    audit(ctx, "documents", doc_id, f"level {x['level']} sign-off" + (" (as delegate)" if mine[x["level"]] != ctx.user_id else ""))
    return reply(ctx, {"level": x["level"]}, 201)


class DelegationIn(BaseModel, extra="forbid"):
    from_user: UUID | None = None  # the owner may set it for someone else; otherwise yourself
    to_user: UUID
    starts_on: date
    ends_on: date


@r.post("/approval-delegations")
def delegate(body: DelegationIn, ctx: Ctx = Depends(write_ctx)):
    giver = body.from_user or ctx.user_id
    if giver != ctx.user_id:
        require_owner(ctx)
    elif not ctx.owner and not ctx.conn.execute("select 1 from approval_levels where tenant_id=%s and user_id=%s", (ctx.tenant_id, giver)).fetchone():
        raise ApiError(403, "permission_required", "only an approver can hand their approval to someone")
    if giver == body.to_user or body.ends_on < body.starts_on or not (_active(ctx, giver) and _active(ctx, body.to_user)):
        raise ApiError(422, "bad_param", "pick another active person and an end date after the start")
    x = ctx.conn.execute("""insert into approval_delegations(tenant_id, from_user, to_user, starts_on, ends_on) values (%s,%s,%s,%s,%s) returning id""",
                         (ctx.tenant_id, giver, body.to_user, body.starts_on, body.ends_on)).fetchone()
    audit(ctx, "tenants", ctx.tenant_id, f"approval delegated {body.starts_on} to {body.ends_on}", None, body.model_dump(mode="json"))
    return reply(ctx, x, 201)


@r.delete("/approval-delegations/{did}")
def undelegate(did: UUID, ctx: Ctx = Depends(write_ctx)):
    if not ctx.conn.execute("delete from approval_delegations where id=%s and tenant_id=%s and (%s or from_user=%s) returning id",
                            (did, ctx.tenant_id, ctx.owner, ctx.user_id)).fetchone():
        if not ctx.owner:
            raise ApiError(403, "permission_required", "that delegation is not yours")
        raise ApiError(404, "not_found", "no such delegation")
    audit(ctx, "tenants", ctx.tenant_id, "approval delegation removed")
    return reply(ctx, {"deleted": True})


# ---------------------------------------------------------------- scheduled PDF report to the owner
def last_period(every: str, today: date) -> tuple[date, date]:
    """The last whole week (Monday to Sunday) or calendar month before today."""
    end = today - timedelta(days=today.weekday() + 1) if every == "weekly" else today.replace(day=1) - timedelta(days=1)
    return (end - timedelta(days=6) if every == "weekly" else end.replace(day=1)), end


def owner_report_pdf(c, tenant_id, every: str) -> tuple[bytes, str]:
    start, end = last_period(every, pipeline.today_my())
    s = revenue.summarise(c.execute(ORDERS, (tenant_id, tenant_id, tenant_id, start, end)).fetchall(), c.execute(PAYMENTS, (tenant_id, start, end)).fetchall(),
                          c.execute(EXPENSES, (tenant_id, start, end)).fetchall(), start, end)
    owed = aging_report(c, tenant_id)
    name = c.execute("select coalesce(display_name, name) as n from tenants where id=%s", (tenant_id,)).fetchone()["n"]
    rows = [[k, f"RM {v:,.2f}"] for k, v in (("Sales", s["sales"]), ("Cost of goods", s["goods"]), ("Gross profit (untung kasar)", s["gross"]),
                                             ("Running costs", s["running"]), ("Net profit (untung bersih)", s["net"]), ("Money in", s["money_in"]),
                                             ("Customers owe (invoiced)", owed["outstanding"]), ("of which overdue", owed["overdue"]))]
    rows += [["Orders counted", s["orders_counted"]], ["Orders with no cost recorded", s["orders_without_cost"]]]
    return quote_pdf.table_pdf(f"{name}: {every} report", f"{start:%d %b %Y} to {end:%d %b %Y}", ["Figure", "Amount"], rows, widths=[90 * 2.8346, 50 * 2.8346]), f"laris-report-{end}.pdf"


def send_owner_report(c, tenant_id, svc=None) -> int:
    """Scheduler step: once per period, from 8 am, to the owners' own email addresses, only when switched on."""
    t = c.execute("select report_pdf_every as every, report_pdf_sent_for as sent from tenants where id=%s", (tenant_id,)).fetchone()
    now = datetime.now(pipeline.MY)
    if not t["every"] or now.hour < 8 or lic.status(c, tenant_id)["read_only"]:
        return 0
    start, end = last_period(t["every"], now.date())
    if t["sent"] == end:
        return 0
    to = c.execute("select email, language from users where tenant_id=%s and role='owner' and active and email is not null", (tenant_id,)).fetchall()
    if not to:
        return 0
    pdf, filename = owner_report_pdf(c, tenant_id, t["every"])
    brand = mail_brand(c, tenant_id)
    svc, sent = svc or Services(), 0
    for o in to:
        sent += bool(svc.mail(o["email"], *mailer.report_mail(brand, start, end, o["language"]), "report", attachments=[{"filename": filename, "content": pdf, "mime": "application/pdf"}]))
    if sent:  # none went: tried again on the next pass
        c.execute("update tenants set report_pdf_sent_for=%s where id=%s", (end, tenant_id))
    return sent


class ReportIn(BaseModel, extra="forbid"):
    every: Literal["weekly", "monthly"] | None


@r.get("/settings/pdf-report")
def get_report(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute("select report_pdf_every as every, report_pdf_sent_for as sent_for from tenants where id=%s", (ctx.tenant_id,)).fetchone())


@r.put("/settings/pdf-report")
def put_report(body: ReportIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set report_pdf_every=%s, report_pdf_sent_for=null where id=%s", (body.every, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"emailed PDF report: {body.every or 'off'}")
    return reply(ctx, {"every": body.every})


@r.get("/reports/owner.pdf")
def owner_pdf(every: Literal["weekly", "monthly"] = "monthly", ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    pdf, filename = owner_report_pdf(ctx.conn, ctx.tenant_id, every)
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


# ---------------------------------------------------------------- price list import
@r.post("/import/price-list/preview")
def price_list_preview(file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """Rows of a CSV or Excel price list, for the person to match the columns. Records nothing: the import goes through POST /api/documents/manual."""
    require_perm(ctx, "upload_documents")
    data = read_capped(file, 2_000_000, "file over 2 MB")
    mime = tabular.sniff(data, file.filename, file.content_type)
    if mime not in ("text/csv", tabular.XLSX):
        raise ApiError(415, "unsupported_media", "send a CSV or Excel (.xlsx) price list")
    try:
        text = tabular.to_text(data, mime)
    except Exception as e:
        raise ApiError(422, "unreadable", "could not read that file") from e
    rows = [x.split("\t") for x in text.split("\n") if x and not x.startswith(("## sheet:", "[truncated"))]
    return reply(ctx, {"rows": rows[:201], "more": len(rows) > 201})


def mail_brand(c, tenant_id) -> str:
    """The name in a subject line: the business's own while white label is on."""
    t = c.execute("select white_label, coalesce(display_name, name) as name from tenants where id=%s", (tenant_id,)).fetchone()
    return " ".join(t["name"].split()) if t["white_label"] else "LARIS"


# ---------------------------------------------------------------- workflow rules: if X then Y, wait for the owner
# What each trigger matches. %(since)s keeps a newly switched-on rule from reaching back over old orders.
MATCH = {
    "invoice_overdue": """select j.id from jobs j join deal_docs i on i.job_id = j.id and i.kind = 'invoice' and i.status <> 'void'
        left join lateral (select sum(case when reverses_payment_id is null then amount else -amount end) as paid from payments where job_id = j.id) pay on true
        where j.tenant_id = %(t)s and j.order_total > coalesce(pay.paid, 0) and nullif(i.extra->>'due_on', '')::date < %(today)s::date - %(n)s::int""",
    "order_done": "select j.id from jobs j where j.tenant_id = %(t)s and j.status = 'done' and j.done_at >= %(since)s",
    "large_order": """select j.id from jobs j where j.tenant_id = %(t)s and j.created_at >= %(since)s and coalesce(j.order_total, j.amount,
        (select sum(qty * unit_price * (1 - coalesce(discount_pct, 0) / 100)) from document_lines where document_id = j.quote_id and not is_header)) >= %(n)s""",
}
RUNS = """select w.id, w.job_id, r.trigger, r.threshold, r.action, r.note, coalesce(d.doc_no, j.title) as ref
          from workflow_runs w join workflow_rules r on r.id = w.rule_id join jobs j on j.id = w.job_id left join documents d on d.id = j.quote_id
          where w.tenant_id = %s and w.status = 'waiting' order by w.created_at limit 200"""


def find_matches(c, tenant_id) -> int:
    """Queue (never perform) each enabled rule's new matches, once per rule and order. Returns how many are new."""
    n = 0
    for x in c.execute("select * from workflow_rules where tenant_id=%s and enabled_at is not null", (tenant_id,)).fetchall():
        found = MATCH[x["trigger"]]
        n += len(c.execute(f"insert into workflow_runs(tenant_id, rule_id, job_id) select %(t)s, %(rule)s, m.id from ({found}) m on conflict do nothing returning id",
                           {"t": tenant_id, "rule": x["id"], "today": pipeline.today_my(), "n": x["threshold"], "since": x["enabled_at"]}).fetchall())
    return n


class RuleIn(BaseModel, extra="forbid"):
    trigger: Literal["invoice_overdue", "order_done", "large_order"]
    threshold: Decimal = Field(Decimal(0), ge=0, max_digits=14, decimal_places=2)
    action: Literal["raise_priority", "add_note", "email_owner"]
    note: str | None = Field(None, max_length=200)


class RuleSwitch(BaseModel, extra="forbid"):
    enabled: bool


class Decide(BaseModel, extra="forbid"):
    approve: bool


@r.get("/workflow")
def workflow(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    rules = ctx.conn.execute("""select id, trigger, threshold, action, note, enabled_at is not null as enabled from workflow_rules
                                where tenant_id=%s order by created_at""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"rules": rules, "waiting": ctx.conn.execute(RUNS, (ctx.tenant_id,)).fetchall()})


@r.post("/workflow/rules")
def new_rule(body: RuleIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if ctx.conn.execute("select count(*) as n from workflow_rules where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] >= 20:
        raise ApiError(409, "too_many", "20 rules at most")
    x = ctx.conn.execute("insert into workflow_rules(tenant_id, trigger, threshold, action, note) values (%s,%s,%s,%s,%s) returning id",
                         (ctx.tenant_id, body.trigger, body.threshold, body.action, (body.note or "").strip() or None)).fetchone()
    audit(ctx, "tenants", ctx.tenant_id, "workflow rule added (off)", None, body.model_dump(mode="json"))
    return reply(ctx, x, 201)


@r.post("/workflow/rules/{rule_id}")
def switch_rule(rule_id: UUID, body: RuleSwitch, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("update workflow_rules set enabled_at = case when %s then coalesce(enabled_at, now()) end where id=%s and tenant_id=%s returning id",
                            (body.enabled, rule_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such rule")
    audit(ctx, "tenants", ctx.tenant_id, f"workflow rule switched {'on' if body.enabled else 'off'}", None, {"rule_id": rule_id})
    return reply(ctx, {"enabled": body.enabled})


@r.delete("/workflow/rules/{rule_id}")
def delete_rule(rule_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("delete from workflow_rules where id=%s and tenant_id=%s returning id", (rule_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such rule")
    audit(ctx, "tenants", ctx.tenant_id, "workflow rule removed")
    return reply(ctx, {"deleted": True})


@r.post("/workflow/check")
def check_now(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return reply(ctx, {"new": find_matches(ctx.conn, ctx.tenant_id)})


@r.post("/workflow/runs/{run_id}")
def decide_run(run_id: UUID, body: Decide, request: Request, ctx: Ctx = Depends(write_ctx)):
    """The owner's yes or no. Only a yes performs the action, once."""
    require_owner(ctx)
    c = ctx.conn
    x = c.execute("""select w.job_id, r.action, r.note, coalesce(d.doc_no, j.title) as ref from workflow_runs w join workflow_rules r on r.id = w.rule_id
                     join jobs j on j.id = w.job_id left join documents d on d.id = j.quote_id
                     where w.id=%s and w.tenant_id=%s and w.status='waiting' for update of w""", (run_id, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "nothing waiting under that id")
    if body.approve:
        if x["action"] == "raise_priority":
            c.execute("update jobs set priority='high' where id=%s", (x["job_id"],))
        elif x["action"] == "add_note":
            c.execute("update jobs set notes = left(concat_ws(E'\\n', notes, %s::text), 2000) where id=%s", (x["note"] or "Follow up", x["job_id"]))
        else:
            to = c.execute("select email from users where id=%s", (ctx.user_id,)).fetchone()["email"]
            if not to or not svc(request).mail(to, f"{mail_brand(c, ctx.tenant_id)} reminder: {x['ref']}", x["note"] or f"Check order {x['ref']}."):
                raise ApiError(409, "not_sent", "the email could not be sent; add your email address or try again")
        audit(ctx, "jobs", x["job_id"], f"workflow action approved: {x['action']}")
    c.execute("update workflow_runs set status=%s where id=%s", ("done" if body.approve else "dismissed", run_id))
    return reply(ctx, {"done": body.approve})


# ---------------------------------------------------------------- branches
BRANCH_JOBS = """select j.id, coalesce(d.doc_no, j.title) as ref, coalesce(p.name, j.title) as customer, j.status, j.branch_id
                 from jobs j left join documents d on d.id = j.quote_id left join parties p on p.id = coalesce(d.party_id, j.party_id)
                 where j.tenant_id = %s order by (j.status = 'done'), j.created_at desc limit 100"""
BRANCH_TOTALS = """select j.branch_id, count(*) as orders, count(*) filter (where j.status <> 'done') as open,
                   coalesce(sum(coalesce(j.order_total, j.amount, l.sales)), 0)::numeric(14,2) as value
                   from jobs j left join lateral (select round(sum(qty * unit_price * (1 - coalesce(discount_pct, 0) / 100)), 2) as sales
                                                  from document_lines where document_id = j.quote_id and not is_header) l on true
                   where j.tenant_id = %s group by j.branch_id"""


class BranchIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=80)


class JobBranch(BaseModel, extra="forbid"):
    branch_id: UUID | None


@r.get("/branches")
def branches(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    c, t = ctx.conn, ctx.tenant_id
    rows = c.execute("select id, name from branches where tenant_id=%s order by name", (t,)).fetchall()
    if not rows:
        return reply(ctx, {"branches": [], "totals": [], "jobs": []})
    totals = c.execute(BRANCH_TOTALS, (t,)).fetchall()
    if not ctx.owner:  # sales added up across the business are the owner's
        totals = [{k: v for k, v in x.items() if k != "value"} for x in totals]
    return reply(ctx, {"branches": rows, "totals": totals, "jobs": c.execute(BRANCH_JOBS, (t,)).fetchall()})


@r.post("/branches")
def new_branch(body: BranchIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    with guarded():
        x = ctx.conn.execute("insert into branches(tenant_id, name) values (%s,%s) returning id, name", (ctx.tenant_id, body.name.strip())).fetchone()
    audit(ctx, "tenants", ctx.tenant_id, f"branch added: {x['name']}")
    return reply(ctx, x, 201)


@r.delete("/branches/{branch_id}")
def delete_branch(branch_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update jobs set branch_id=null where tenant_id=%s and branch_id=%s", (ctx.tenant_id, branch_id))
    if not ctx.conn.execute("delete from branches where id=%s and tenant_id=%s returning id", (branch_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such branch")
    audit(ctx, "tenants", ctx.tenant_id, "branch removed")
    return reply(ctx, {"deleted": True})


@r.put("/jobs/{job_id}/branch")
def set_branch(job_id: UUID, body: JobBranch, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    c = ctx.conn
    if body.branch_id and not c.execute("select 1 from branches where id=%s and tenant_id=%s", (body.branch_id, ctx.tenant_id)).fetchone():
        raise ApiError(422, "bad_branch", "that is not one of your branches")
    if not c.execute("update jobs set branch_id=%s where id=%s and tenant_id=%s returning id", (body.branch_id, job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "order not found")
    audit(ctx, "jobs", job_id, "order moved to a branch" if body.branch_id else "order taken off its branch")
    return reply(ctx, {"branch_id": body.branch_id})
