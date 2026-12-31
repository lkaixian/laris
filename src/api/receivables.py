"""Receivables over the API (src/receivables.py holds the rules): the 30/60/90 aging report of unpaid invoices, its CSV, and overdue-payment reminders.
Reading needs record_payments (it shows what customers owe, never cost). Sending reminders and the automatic switch are the owner's. The wording is fixed
text per level in the customer's language; the amounts come from the ledger. No AI is involved, so no AI can set or change what is owed."""
import logging
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import pipeline, receivables, tgbots
from ..channels import telegram
from ..errors import ApiError
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_owner, require_perm, svc, throttle, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")

# An invoice is open while its order still has a balance. due_on was frozen into the invoice when it was issued.
OPEN = """
select j.id as job_id, i.id as invoice_id, i.doc_no as invoice_no, nullif(i.extra->>'due_on', '')::date as due_on,
       coalesce(p.name, j.title) as customer, j.order_total - coalesce(pay.paid, 0) as balance
from deal_docs i
join jobs j on j.id = i.job_id and j.tenant_id = i.tenant_id
left join documents q on q.id = j.quote_id
left join parties p on p.id = coalesce(q.party_id, j.party_id)
left join lateral (select sum(case when reverses_payment_id is null then amount else -amount end) as paid from payments where job_id = j.id and tenant_id = i.tenant_id) pay on true
where i.tenant_id = %s and i.kind = 'invoice' and i.status <> 'void' and j.order_total is not null
"""


def open_invoices(conn, tenant_id) -> list[dict]:
    return conn.execute(OPEN, (tenant_id,)).fetchall()


def report(conn, tenant_id, today: date | None = None) -> dict:
    return receivables.aging(open_invoices(conn, tenant_id), today or pipeline.today_my())


def _out(rep: dict) -> dict:
    """The aging report as plain JSON (money strings come from the JR encoder)."""
    return {**rep, "buckets": list(receivables.BUCKETS), "totals": rep["totals"]}


@r.get("/receivables/aging")
def aging(ctx: Ctx = Depends(read_ctx)):
    """Unpaid invoices by how long they are past due: current, 1-30, 31-60, 61-90 and 90+ days, in total and per customer."""
    require_perm(ctx, "record_payments")
    return reply(ctx, _out(report(ctx.conn, ctx.tenant_id)))


@r.get("/receivables/aging.csv")
def aging_csv(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    return Response(receivables.aging_csv(report(ctx.conn, ctx.tenant_id)), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="aging-report.csv"'})


def _reach(conn, job_id) -> dict | None:
    """Where the order's customer can be written to: {channel, to, phone_id}, or None. Telegram needs the chat id, WhatsApp the number."""
    row = conn.execute("""select p.contact, e.channel, t.wa_phone_number_id as pn, j.tenant_id from jobs j
                          left join documents q on q.id = j.quote_id left join parties p on p.id = coalesce(q.party_id, j.party_id)
                          left join enquiries e on e.id = q.enquiry_id join tenants t on t.id = j.tenant_id where j.id = %s""", (job_id,)).fetchone()
    if not row or not (row["contact"] or "").strip():
        return None
    contact = row["contact"].strip()
    if row["channel"] == "whatsapp":
        digits = "".join(ch for ch in contact if ch.isdigit())
        return {"channel": "whatsapp", "to": digits, "phone_id": row["pn"]} if digits else None
    to = contact if row["channel"] == "telegram" else telegram.chat_of(contact)
    return {"channel": "telegram", "to": to, "phone_id": tgbots.via(conn, row["tenant_id"], "telegram", row["pn"], to)} if to else None


def _last_level(conn, invoice_id) -> int:
    return conn.execute("select coalesce(max(level), 0) as n from payment_reminders where invoice_id=%s and status='sent'", (invoice_id,)).fetchone()["n"]


def send_due(conn, s, tenant_id, *, today: date | None = None, sent_by=None, source: str = "manual", dry_run: bool = False) -> list[dict]:
    """Send every reminder that is now due, once per invoice and level. -> one dict per invoice that has one due:
    {invoice_no, customer, level, days_overdue, status: sent|failed|skipped|would_send, detail}. Never raises on a delivery failure."""
    today = today or pipeline.today_my()
    t = conn.execute("select name, doc_language from tenants where id=%s", (tenant_id,)).fetchone()
    lang = t["doc_language"] if t["doc_language"] in receivables.LANGS else "en"
    out = []
    for inv in open_invoices(conn, tenant_id):
        if inv["balance"] <= 0:
            continue
        days = receivables.days_overdue(inv["due_on"], today)
        level = receivables.next_level(days, _last_level(conn, inv["invoice_id"]))
        if level is None:
            continue
        if source == "scheduler" and conn.execute("""select 1 from payment_reminders where invoice_id=%s and level=%s and status <> 'sent'
                                                     and created_at > now() - interval '24 hours'""", (inv["invoice_id"], level)).fetchone():
            continue  # a miss (no chat, or the app refused it) is retried once a day, not every pass
        item = {"invoice_no": inv["invoice_no"], "customer": inv["customer"], "level": level, "days_overdue": max(days, 0), "balance": inv["balance"]}
        if dry_run:
            out.append({**item, "status": "would_send", "detail": None})
            continue
        text = receivables.reminder_text(level, lang, customer=inv["customer"], invoice_no=inv["invoice_no"], amount=inv["balance"], due_on=inv["due_on"], days=days, business=t["name"])
        to = _reach(conn, inv["job_id"])
        status, detail = "skipped", "no chat on file for this customer"
        if to:
            try:
                s.send(to["channel"], to["to"], text, to["phone_id"])
                status, detail = "sent", None
            except RuntimeError as e:
                status, detail = "failed", str(e)[:300]
            except Exception as e:
                log.warning("payment reminder for %s failed: %s", inv["invoice_no"], type(e).__name__)
                status, detail = "failed", "the chat app did not accept it; try again"
        conn.execute("""insert into payment_reminders(tenant_id, job_id, invoice_id, level, channel, status, detail, source, sent_by) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                     (tenant_id, inv["job_id"], inv["invoice_id"], level, to["channel"] if to else None, status, detail, source, sent_by))
        out.append({**item, "status": status, "detail": detail})
    return out


class RunIn(BaseModel, extra="forbid"):
    dry_run: bool = False


@r.post("/receivables/reminders/run")
def run_reminders(request: Request, body: RunIn = RunIn(), ctx: Ctx = Depends(write_ctx)):
    """Send the overdue reminders that are due now (owner). dry_run lists them without sending. A level goes to a customer once per invoice."""
    require_owner(ctx)
    throttle(f"remind:{ctx.tenant_id}", 20, 3600, "Too many reminder runs in an hour. Wait a while.")
    with guarded():
        res = send_due(ctx.conn, svc(request), ctx.tenant_id, sent_by=ctx.user_id, dry_run=body.dry_run)
    if not body.dry_run and res:
        n = sum(x["status"] == "sent" for x in res)
        audit(ctx, "tenants", ctx.tenant_id, f"payment reminders run: {n} sent, {len(res) - n} not sent")
    return reply(ctx, {"dry_run": body.dry_run, "reminders": res})


@r.get("/jobs/{job_id}/reminders")
def reminders_of(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """The reminders already sent (or tried) for one order."""
    require_perm(ctx, "record_payments")
    if not ctx.conn.execute("select 1 from jobs where id=%s and tenant_id=%s", (job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such order")
    rows = ctx.conn.execute("select level, channel, status, detail, source, created_at from payment_reminders where tenant_id=%s and job_id=%s order by created_at, level",
                            (ctx.tenant_id, job_id)).fetchall()
    return reply(ctx, rows)


class AutoIn(BaseModel, extra="forbid"):
    enabled: bool


@r.get("/settings/payment-reminders")
def get_auto(ctx: Ctx = Depends(read_ctx)):
    row = ctx.conn.execute("select auto_payment_reminders as enabled from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return reply(ctx, {**row, "ladder": {str(k): v for k, v in receivables.LADDER.items()}})


@r.put("/settings/payment-reminders")
def put_auto(body: AutoIn, ctx: Ctx = Depends(write_ctx)):
    """Turn automatic reminders on or off (owner). Off by default: LARIS never writes to a customer about money until the owner says so."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set auto_payment_reminders=%s where id=%s", (body.enabled, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"automatic payment reminders turned {'on' if body.enabled else 'off'}")
    return reply(ctx, {"enabled": body.enabled})
