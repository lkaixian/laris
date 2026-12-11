"""Batch D, the rest: multi-level quote approval and delegation (db/batch_d.sql holds the rule itself, so every way of approving obeys it)."""
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import license as lic
from .. import pipeline, quote_pdf, revenue, tabular
from ..errors import ApiError
from .deps import Ctx, Services, audit, guarded, read_ctx, reply, require_owner, require_perm, write_ctx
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
    end = last_period(t["every"], now.date())[1]
    if t["sent"] == end:
        return 0
    to = [x["email"] for x in c.execute("select email from users where tenant_id=%s and role='owner' and active and email is not null", (tenant_id,)).fetchall()]
    if not to:
        return 0
    pdf, filename = owner_report_pdf(c, tenant_id, t["every"])
    svc, sent = svc or Services(), 0
    for email in to:
        sent += bool(svc.mail(email, "Your LARIS report", "Your report is attached.", attachments=[{"filename": filename, "content": pdf, "mime": "application/pdf"}]))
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
