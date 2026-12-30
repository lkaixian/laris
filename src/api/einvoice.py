"""LHDN MyInvois e-invoicing over the API (src/myinvois.py builds and sends; db/einvoice.sql keeps the log). Preview and submit an issued invoice or credit
note, cancel it, follow its status, and send a consolidated e-invoice for the month's walk-in sales (customers with no TIN on file).
Everything here is owner only: it files documents with the tax authority in the business's name. LARIS logs in to MyInvois as an intermediary
(MYINVOIS_CLIENT_ID / MYINVOIS_CLIENT_SECRET on the installation) on behalf of each business's TIN; the sandbox is used until the owner switches to production.
Nothing is sent until every check passes, and a document is never sent twice: a database index allows one live submission per invoice."""
import logging
import os
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import myinvois as mi
from .. import mailer, pipeline
from ..error_words import say
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, svc, throttle, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")
_ENV_CLIENTS: dict[tuple, mi.Client] = {}
STATUS = {"Submitted": "submitted", "Valid": "valid", "Invalid": "invalid", "Cancelled": "cancelled"}
HTTP = {"unreachable": 503, "login_refused": 422, "login_failed": 503, "rate_limited": 429, "rejected": 422, "submit_failed": 503, "status_failed": 503, "not_found": 404,
        "cancel_failed": 422, "too_big": 422, "no_original": 409, "no_lines": 409}


def _fail(e: mi.EInvoiceError):
    raise ApiError(HTTP.get(e.code, 503), "einvoice_" + e.code, str(e)) from None


def _client(request: Request, production: bool) -> mi.Client:
    s = svc(request)
    if s.myinvois:
        return s.myinvois
    cid, secret = os.environ.get("MYINVOIS_CLIENT_ID"), os.environ.get("MYINVOIS_CLIENT_SECRET")
    if not cid or not secret:
        raise ApiError(409, "einvoice_off", "Sending to LHDN is not switched on for this LARIS yet. Your invoices work as usual.")
    return _ENV_CLIENTS.setdefault((cid, secret, production), mi.Client(cid, secret, production=production))


# ---------------------------------------------------------------- settings
class EinvoiceIn(BaseModel, extra="forbid"):
    tin: str = Field(pattern=r"^[A-Za-z0-9]{6,20}$")
    msic: str = Field(pattern=r"^\d{5}$")
    msic_desc: str | None = Field(None, max_length=150)
    state: str = Field(pattern=r"^(0[1-9]|1[0-7])$")
    postcode: str = Field(pattern=r"^\d{5}$")
    city: str = Field(min_length=2, max_length=60)
    tax_type: str = Field("01", pattern=r"^0[12]$")
    production: bool = False


def _settings(conn, tid) -> dict:
    t = conn.execute("""select einvoice_tin as tin, einvoice_msic as msic, einvoice_msic_desc as msic_desc, einvoice_state as state, einvoice_postcode as postcode,
                               einvoice_city as city, einvoice_tax_type as tax_type, einvoice_production as production from tenants where id=%s""", (tid,)).fetchone()
    return {**t, "configured": bool(t["tin"] and t["msic"] and t["state"] and t["postcode"] and t["city"])}


@r.get("/settings/einvoice")
def get_settings(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, {**_settings(ctx.conn, ctx.tenant_id), "states": {k: v for k, v in mi.STATES.items() if k != "17"}, "connected": bool(os.environ.get("MYINVOIS_CLIENT_ID") and os.environ.get("MYINVOIS_CLIENT_SECRET"))})


@r.put("/settings/einvoice")
def put_settings(body: EinvoiceIn, ctx: Ctx = Depends(write_ctx)):
    """The business's tax identity for e-invoices (owner). `production` stays false until the owner has tried the sandbox."""
    require_owner(ctx)
    ctx.conn.execute("""update tenants set einvoice_tin=%s, einvoice_msic=%s, einvoice_msic_desc=%s, einvoice_state=%s, einvoice_postcode=%s, einvoice_city=%s,
                        einvoice_tax_type=%s, einvoice_production=%s where id=%s""",
                     (mi.clean_tin(body.tin), body.msic, (body.msic_desc or "").strip() or None, body.state, body.postcode, body.city.strip(), body.tax_type, body.production, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"e-invoice settings saved ({'production' if body.production else 'sandbox'})")
    return reply(ctx, _settings(ctx.conn, ctx.tenant_id))


class PartyEinvoiceIn(BaseModel, extra="forbid"):
    tin: str | None = Field(None, pattern=r"^[A-Za-z0-9]{6,20}$")
    postcode: str | None = Field(None, pattern=r"^\d{5}$")
    city: str | None = Field(None, max_length=60)
    state_code: str | None = Field(None, pattern=r"^(0[1-9]|1[0-7])$")


@r.put("/contacts/{pid}/einvoice")
def put_party(pid: UUID, body: PartyEinvoiceIn, ctx: Ctx = Depends(write_ctx)):
    """A customer's TIN and address parts for their e-invoices."""
    require_perm(ctx, "manage_contacts")
    row = ctx.conn.execute("""update parties set tin=%s, postcode=%s, city=%s, state_code=%s where id=%s and tenant_id=%s and role='customer'
                              returning id, tin, postcode, city, state_code""", (mi.clean_tin(body.tin) or None, body.postcode, (body.city or "").strip() or None, body.state_code, pid, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "customer not found")
    audit(ctx, "parties", pid, "customer e-invoice details changed")
    return reply(ctx, row)


# ---------------------------------------------------------------- building
def _supplier(conn, tid) -> dict:
    t = conn.execute("""select coalesce(display_name, name) as name, ssm_no as brn, address, sst_registered, sst_no, issuer_phone as phone, issuer_email as email,
                               einvoice_tin as tin, einvoice_msic as msic, einvoice_msic_desc as msic_desc, einvoice_state as state, einvoice_postcode as postcode,
                               einvoice_city as city from tenants where id=%s""", (tid,)).fetchone()
    t["sst_no"] = t["sst_no"] if t.pop("sst_registered") else None
    return t


def _buyer(conn, tid, job_id) -> dict:
    p = conn.execute("""select p.name, p.tin, p.ssm_no as brn, p.sst_no, p.address, p.postcode, p.city, p.state_code as state, p.phone, p.email
                        from jobs j left join documents q on q.id = j.quote_id join parties p on p.id = coalesce(q.party_id, j.party_id) where j.id=%s and j.tenant_id=%s""", (job_id, tid)).fetchone()
    return p or {}


def _doc(conn, tid, doc_id) -> dict:
    d = conn.execute("select id, job_id, kind, doc_no, status, lines, subtotal, tax_total, total, extra from deal_docs where id=%s and tenant_id=%s", (doc_id, tid)).fetchone()
    if not d:
        raise ApiError(404, "not_found", "document not found")
    if d["kind"] not in ("invoice", "credit_note"):
        raise ApiError(409, "not_einvoiceable", "only an invoice or a credit note is an e-invoice")
    if d["status"] == "void":
        raise ApiError(409, "void", "this document is void")
    return d


def _live(conn, doc_id):
    return conn.execute("select * from einvoice_submissions where deal_doc_id=%s and status in ('submitted','valid') order by created_at desc limit 1", (doc_id,)).fetchone()


def _assemble(ctx: Ctx, d: dict, now: datetime | None = None) -> tuple[dict | None, list[str]]:
    """(document, problems) for an issued invoice or credit note. The document is None when something blocks building it at all."""
    c, tid = ctx.conn, ctx.tenant_id
    cfg = _settings(c, tid)
    supplier, buyer = _supplier(c, tid), _buyer(c, tid, d["job_id"])
    issues = mi.problems(supplier, buyer)
    original = None
    if d["kind"] == "credit_note":
        inv_id = (d["extra"] or {}).get("invoice_id")
        sub = _live(c, inv_id) if inv_id else None
        if not sub or not sub["doc_uuid"]:
            issues.append("This credit note is against an invoice LHDN has not accepted yet. Submit the invoice first.")
        else:
            original = {"uuid": sub["doc_uuid"], "no": (d["extra"] or {}).get("invoice_no") or sub["doc_no"]}
    if not cfg["configured"]:
        issues.insert(0, "Set up your e-invoice details first (TIN, MSIC code, state, postcode, city).")
    back = Decimal(((d["extra"] or {}).get("refund") or {}).get("amount") or 0)  # LHDN's refund note is a credit whose whole amount was given back in money
    try:
        doc = mi.build(kind="refund_note" if back and back == d["total"] else d["kind"], doc_no=d["doc_no"], supplier=supplier, buyer=buyer, lines=d["lines"], tax_total=d["tax_total"], tax_type=cfg["tax_type"], now=now,
                       original=original, note=(d["extra"] or {}).get("reason"))
    except mi.EInvoiceError as e:
        return None, [*issues, str(e)]
    t = mi.totals(doc)
    if t["payable"] != mi.q(d["total"]) or t["net"] != mi.q(d["subtotal"]):
        issues.append(f"The e-invoice adds up to RM{t['payable']:,.2f} but the invoice says RM{mi.q(d['total']):,.2f}. Do not send it; ask for help.")
    return doc, issues


def _buyer_warnings(ctx: Ctx, d: dict) -> list[str]:
    """Warnings (never a block): the customer's TIN has not been checked with LHDN, or LHDN said it does not match. The owner decides."""
    from .. import tin_checks as tc
    p = ctx.conn.execute("""select p.id, p.tin, p.ssm_no from jobs j left join documents q on q.id = j.quote_id join parties p on p.id = coalesce(q.party_id, j.party_id)
                            where j.id=%s and j.tenant_id=%s""", (d["job_id"], ctx.tenant_id)).fetchone()
    if not p or not p["tin"]:
        return []
    brn = (p["ssm_no"] or "").strip().upper()
    row = tc.latest(ctx.conn, ctx.tenant_id, p["id"], p["tin"], brn) if brn else None
    if row and row["result"] == "valid":
        return []
    if row:
        return [f"LHDN did not confirm this customer's TIN on {row['checked_at'].date()}: {tc.PLAIN[row['result']]} LHDN may reject the e-invoice. You can still send it."]
    return ["This customer's TIN has not been checked with LHDN" + ("" if brn else " (add their SSM number to check it)") + ". You can still send the e-invoice."]


def _out(row) -> dict:
    return ({k: row[k] for k in ("id", "deal_doc_id", "kind", "doc_no", "period", "status", "submission_uid", "doc_uuid", "long_id", "errors", "production", "created_at", "updated_at")}
            | {"link": mi.share_url(row["doc_uuid"], row["long_id"], row["production"]) if row["status"] == "valid" else None}) if row else None


@r.get("/deal-docs/{doc_id}/einvoice")
def preview(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """What would be sent to LHDN for this invoice or credit note, and what is still missing. Sends nothing."""
    require_owner(ctx)
    d = _doc(ctx.conn, ctx.tenant_id, doc_id)
    doc, issues = _assemble(ctx, d)
    last = ctx.conn.execute("select * from einvoice_submissions where deal_doc_id=%s order by created_at desc limit 1", (doc_id,)).fetchone()
    return reply(ctx, {"ready": doc is not None and not issues, "problems": [say(x, mailer.LANG.get()) for x in issues], "warnings": _buyer_warnings(ctx, d), "document": doc, "totals": mi.totals(doc) if doc else None, "submission": _out(last),
                       "environment": "production" if _settings(ctx.conn, ctx.tenant_id)["production"] else "sandbox"})


def _send(ctx: Ctx, request: Request, *, kind: str, doc_no: str, doc: dict, deal_doc_id=None, period=None, covers=None, import_file_id=None) -> dict:
    """Reserve the submission row, send it, and record LHDN's answer. A transport failure raises (the row is rolled back, so it can be retried)."""
    cfg = _settings(ctx.conn, ctx.tenant_id)
    client = _client(request, cfg["production"])
    packed = mi.pack(doc)
    try:
        row = ctx.conn.execute("""insert into einvoice_submissions(tenant_id, deal_doc_id, kind, doc_no, period, covers, status, document_hash, document, production, created_by, import_file_id)
                                  values (%s,%s,%s,%s,%s,%s,'submitted',%s,%s,%s,%s,%s) returning *""",
                               (ctx.tenant_id, deal_doc_id, kind, doc_no, period, Jsonb(covers or []), packed["documentHash"], Jsonb(doc), cfg["production"], ctx.user_id, import_file_id)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "already_submitted", "this document has already been sent to LHDN") from None
    try:
        res = client.submit(cfg["tin"], [packed])
    except mi.EInvoiceError as e:
        _fail(e)
    if res["accepted"]:
        row = ctx.conn.execute("update einvoice_submissions set submission_uid=%s, doc_uuid=%s, updated_at=now() where id=%s returning *", (res["submissionUid"], res["accepted"][0]["uuid"], row["id"])).fetchone()
    else:
        why = [str((x.get("error") or {}).get("message") or x.get("error") or "rejected")[:300] for x in res["rejected"]] or ["LHDN did not accept the document"]
        row = ctx.conn.execute("update einvoice_submissions set status='rejected', errors=%s, submission_uid=%s, updated_at=now() where id=%s returning *", (Jsonb(why), res["submissionUid"], row["id"])).fetchone()
    audit(ctx, "tenants", ctx.tenant_id, f"e-invoice {doc_no} {'sent to LHDN' if res['accepted'] else 'rejected by LHDN'} ({'production' if cfg['production'] else 'sandbox'})")
    return row


@r.post("/deal-docs/{doc_id}/einvoice/submit")
def submit(doc_id: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Send this invoice or credit note to LHDN MyInvois (owner). Refused, with the reasons, while anything is missing."""
    require_owner(ctx)
    throttle(f"einvoice:{ctx.tenant_id}", 60, 3600, "Too many e-invoice submissions in an hour. Wait a while.")
    d = _doc(ctx.conn, ctx.tenant_id, doc_id)
    doc, issues = _assemble(ctx, d, datetime.now(timezone.utc))
    if doc is None or issues:
        raise ApiError(422, "einvoice_not_ready", "; ".join(issues))
    row = _send(ctx, request, kind=d["kind"], doc_no=d["doc_no"], doc=doc, deal_doc_id=doc_id)
    return reply(ctx, _out(row), 201 if row["status"] != "rejected" else 422)


def _sub(ctx: Ctx, sid: UUID) -> dict:
    row = ctx.conn.execute("select * from einvoice_submissions where id=%s and tenant_id=%s for update", (sid, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "no such e-invoice submission")
    return row


@r.get("/einvoice")
def listing(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, [_out(x) for x in ctx.conn.execute("select * from einvoice_submissions where tenant_id=%s order by created_at desc limit 200", (ctx.tenant_id,))])


@r.post("/einvoice/{sid}/refresh")
def refresh(sid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask LHDN where this document stands (valid, invalid with reasons) and record it."""
    require_owner(ctx)
    row = _sub(ctx, sid)
    if not row["doc_uuid"] or row["status"] in ("cancelled", "rejected"):
        return reply(ctx, _out(row))
    throttle(f"einvoice-status:{ctx.tenant_id}", 120, 3600, "Too many status checks in an hour. Wait a while.")
    cfg = _settings(ctx.conn, ctx.tenant_id)
    try:
        st = _client(request, row["production"]).status(cfg["tin"], row["doc_uuid"])
    except mi.EInvoiceError as e:
        _fail(e)
    new = STATUS.get(st["status"], row["status"])
    row = ctx.conn.execute("update einvoice_submissions set status=%s, long_id=%s, errors=%s, updated_at=now() where id=%s returning *", (new, st["long_id"], Jsonb(st["errors"]), sid)).fetchone()
    return reply(ctx, _out(row))


class CancelIn(BaseModel, extra="forbid"):
    reason: str = Field(min_length=3, max_length=300)


@r.post("/einvoice/{sid}/cancel")
def cancel(sid: UUID, body: CancelIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Cancel a document at LHDN (owner; LHDN allows it for a limited time after validation). The reason is sent to LHDN and kept."""
    require_owner(ctx)
    row = _sub(ctx, sid)
    if row["status"] != "valid" and row["status"] != "submitted" or not row["doc_uuid"]:
        raise ApiError(409, "not_cancellable", "only a document LHDN has accepted can be cancelled")
    cfg = _settings(ctx.conn, ctx.tenant_id)
    try:
        _client(request, row["production"]).cancel(cfg["tin"], row["doc_uuid"], body.reason.strip())
    except mi.EInvoiceError as e:
        _fail(e)
    row = ctx.conn.execute("update einvoice_submissions set status='cancelled', updated_at=now() where id=%s returning *", (sid,)).fetchone()
    audit(ctx, "tenants", ctx.tenant_id, f"e-invoice {row['doc_no']} cancelled at LHDN: {body.reason.strip()}")
    return reply(ctx, _out(row))


# ---------------------------------------------------------------- consolidated e-invoice for walk-ins
class ConsolidatedIn(BaseModel, extra="forbid"):
    month: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    dry_run: bool = False


def walk_in_invoices(conn, tid, month: str) -> list[dict]:
    """Invoices issued in the month (the business's own time) to customers with no TIN, not void, not already sent on their own or in another consolidated document,
    with credit notes against them taken off. Returns [{id, doc_no, net, tax}] with a positive net."""
    first = date.fromisoformat(month + "-01")
    nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    rows = conn.execute("""select i.id, i.doc_no, i.subtotal, i.tax_total,
                                  coalesce((select sum(cn.subtotal) from deal_docs cn where cn.tenant_id=i.tenant_id and cn.kind='credit_note' and cn.status<>'void' and cn.extra->>'invoice_id' = i.id::text), 0) as cn_net,
                                  coalesce((select sum(coalesce(cn.tax_total,0)) from deal_docs cn where cn.tenant_id=i.tenant_id and cn.kind='credit_note' and cn.status<>'void' and cn.extra->>'invoice_id' = i.id::text), 0) as cn_tax
                           from deal_docs i join jobs j on j.id=i.job_id and j.tenant_id=i.tenant_id
                           left join documents q on q.id=j.quote_id left join parties p on p.id=coalesce(q.party_id, j.party_id)
                           where i.tenant_id=%s and i.kind='invoice' and i.status<>'void' and p.tin is null
                             and (i.issued_at at time zone current_setting('TimeZone'))::date >= %s and (i.issued_at at time zone current_setting('TimeZone'))::date < %s
                             and not exists (select 1 from einvoice_submissions s where s.deal_doc_id=i.id and s.status in ('submitted','valid'))
                             and not exists (select 1 from einvoice_submissions s where s.kind='consolidated' and s.tenant_id=i.tenant_id and s.status in ('submitted','valid') and s.covers ? i.id::text)
                           order by i.issued_at, i.doc_no""", (tid, first, nxt)).fetchall()
    out = []
    for x in rows:
        net, tax = x["subtotal"] - x["cn_net"], (x["tax_total"] or Decimal(0)) - x["cn_tax"]
        if net > 0:
            out.append({"id": x["id"], "doc_no": x["doc_no"], "net": net, "tax": max(tax, Decimal(0))})
    return out


@r.post("/einvoice/consolidated")
def consolidated(body: ConsolidatedIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """One consolidated e-invoice for the month's sales to customers who gave no TIN (owner; the month must be over). dry_run shows what it would hold."""
    require_owner(ctx)
    today = pipeline.today_my()
    if body.month >= today.strftime("%Y-%m"):
        raise ApiError(422, "month_not_over", "a consolidated e-invoice is made after the month has ended")
    c, tid = ctx.conn, ctx.tenant_id
    items = walk_in_invoices(c, tid, body.month)
    if not items:
        raise ApiError(409, "nothing_to_consolidate", "no unsent invoices to customers without a TIN in that month")
    lines = [{"description": f"Sale {i['doc_no']}", "qty": 1, "uom": "lot", "unit_price": str(i["net"]), "amount": str(i["net"])} for i in items]
    tax = sum((i["tax"] for i in items), Decimal(0))
    cfg = _settings(c, tid)
    supplier = _supplier(c, tid)
    issues = mi.problems(supplier, {}, consolidated=True)
    if not cfg["configured"]:
        issues.insert(0, "Set up your e-invoice details first (TIN, MSIC code, state, postcode, city).")
    doc_no = f"CONS-{body.month}"
    doc = mi.build(kind="invoice", doc_no=doc_no, supplier=supplier, buyer=None, lines=lines, tax_total=tax, tax_type=cfg["tax_type"], consolidated=True, now=datetime.now(timezone.utc))
    summary = {"doc_no": doc_no, "invoices": [{"doc_no": i["doc_no"], "net": i["net"], "tax": i["tax"]} for i in items], "totals": mi.totals(doc), "problems": [say(x, mailer.LANG.get()) for x in issues]}
    if body.dry_run:
        return reply(ctx, {"dry_run": True, **summary, "ready": not issues})
    if issues:
        raise ApiError(422, "einvoice_not_ready", "; ".join(issues))
    throttle(f"einvoice:{tid}", 60, 3600, "Too many e-invoice submissions in an hour. Wait a while.")
    row = _send(ctx, request, kind="consolidated", doc_no=doc_no, doc=doc, period=body.month, covers=[str(i["id"]) for i in items])
    return reply(ctx, {**_out(row), "invoices": summary["invoices"]}, 201 if row["status"] != "rejected" else 422)
