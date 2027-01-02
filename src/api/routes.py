"""/api/* per docs/api-contract.md. Plain def endpoints (psycopg is sync; FastAPI runs them in a threadpool)."""
import base64
import csv
from datetime import date, datetime, timezone
import io
import logging
import os
import re
from decimal import Decimal
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from openpyxl import Workbook
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import db, doc_mail, features, flags, fx, license as lic
from .. import numbering, pipeline, quote_doc, quote_pdf, quote_send, tgbots
from .. import track_rules as tr, version
from ..errors import ApiError
from ..safe import safe
from ..tabular import MAGIC, sniff  # noqa: F401  (rfq.py imports MAGIC from here)
from .auth_routes import must_confirm
from .license_routes import is_admin
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_owner, require_perm, svc, throttle, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")

STATUSES = Literal["received", "draft", "parsed", "reviewed", "accepted", "in_cost_book", "approved", "sent", "read",
                   "job_created", "expired", "rejected", "cancelled", "superseded"]
MAX_UPLOAD = 10_000_000  # app.py also refuses bigger Content-Length before the body is read
REVIEWABLE = ("received", "parsed")  # 'in' statuses where lines may still be edited

SUMMARY = """
select d.id, d.direction, d.kind, d.doc_no, d.party_id, p.name as party_name, d.status, d.issued_on, d.valid_until,
  d.currency, d.created_at,
  coalesce(d.stated_total, (select sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2))
                            from document_lines l where l.document_id = d.id and not l.is_header)) as total,
  coalesce((select max(a.at) from audit_log a where a.entity = 'documents' and a.entity_id = d.id), d.created_at) as updated_at,
  exists(select 1 from v_stale_alerts s where s.quote_id = d.id) as cost_is_stale,
  (exists(select 1 from document_lines l where l.document_id = d.id and l.needs_review)
   or (d.status in ('received','parsed') and coalesce(jsonb_array_length(d.extraction->'doc_flags'), 0) > 0)) as needs_review
from documents d join parties p on p.id = d.party_id
"""


def read_capped(up: UploadFile, cap: int, msg: str) -> bytes:
    """Read an upload in chunks and stop with 413 the moment it passes cap (does not trust the spooled size)."""
    buf = bytearray()
    while chunk := up.file.read(65536):
        buf += chunk
        if len(buf) > cap:
            raise ApiError(413, "too_large", msg)
    return bytes(buf)


def summary(ctx: Ctx, d: dict) -> dict:
    flags = {"needs_review": d["needs_review"]}
    if ctx.costs:
        flags["cost_is_stale"] = d["cost_is_stale"]
    return {"id": d["id"], "direction": d["direction"], "kind": d["kind"], "doc_no": d["doc_no"],
            "party": {"id": d["party_id"], "name": d["party_name"]}, "status": d["status"],
            "issued_on": d["issued_on"], "valid_until": d["valid_until"],
            "total": None if (d["direction"] == "in" and not ctx.costs) else d["total"],  # supplier prices: view_costs only
            "currency": d["currency"], "updated_at": d["updated_at"], "flags": flags}


def get_doc(ctx: Ctx, doc_id: UUID, lock=False) -> dict:
    d = ctx.conn.execute(SUMMARY + " where d.id = %s and d.tenant_id = %s" + (" for update of d" if lock else ""),
                         (doc_id, ctx.tenant_id)).fetchone()
    if not d:
        raise ApiError(404, "not_found", "document not found")
    return d


def hidden_attr_keys(ctx: Ctx) -> set:
    if ctx.costs:
        return set()
    return {x["key"] for x in ctx.conn.execute("select key from tenant_fields where tenant_id=%s and owner_only",
                                               (ctx.tenant_id,))}


def line_json(ctx: Ctx, l: dict, doc: dict, hide: set) -> dict:
    show_price = ctx.costs or doc["direction"] == "out"  # supplier prices: view_costs only, under review too
    return {"id": l["id"], "line_no": l["line_no"], "item_key": l["item_key"], "description": l["description"],
            "qty": l["qty"], "uom": l["uom"], "unit_price": l["unit_price"] if show_price else None,
            "discount_pct": l["discount_pct"] if show_price else None, "tax_rate": l["tax_rate"],
            "section": l["section"], "is_header": l["is_header"], "needs_review": l["needs_review"],
            "ocr_confidence": l["ocr_confidence"],
            "min_qty": l["min_qty"] if ctx.costs else None, "supplier_sku": l["supplier_sku"] if ctx.costs else None,
            "review_reason": l["review_reason"] if ctx.costs else None,
            "attrs": {k: v for k, v in l["attrs"].items() if k not in hide},
            "attrs_unmapped": {k: v for k, v in l["attrs_unmapped"].items() if k not in hide} if ctx.costs else {}}


@r.get("/me")
def me(ctx: Ctx = Depends(read_ctx)):
    t = ctx.conn.execute("select coalesce(display_name, name) as name, brand_color, app_backdrop, app_glass, logo_data_url, trade_template, white_label, features_off from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    ro = ctx.conn.execute("select r.key, r.name, coalesce(u.channel_handle,'') ~* '^\\s*(tg|telegram):' and (u.telegram_until is null or u.telegram_until > now()) as tg, u.language, u.photo from users u left join roles r on r.id = u.role_id where u.id=%s", (ctx.user_id,)).fetchone()
    ai = ctx.conn.execute("select mode from tenant_ai where tenant_id=%s", (ctx.tenant_id,)).fetchone()  # the guide chat shows only when the owner switched it on
    # role = the class (owner|staff) for older UI code; role_key / role_name / permissions drive the new UI. logo_url is a data URL
    # (usable as <img src>), else the ORG_LOGO_URL env, else null (UI shows initials)
    gone = features.hidden_screens([*t["features_off"], *lic.locked(ctx)]) + ([] if flags.on("CROSSBORDER_SHIPPING") else ["shipping"])
    off = {"hidden_screens": gone} if gone else {}  # only said when something is off
    if lic.configured() and (b := lic.badge(lic.status(ctx.conn, ctx.tenant_id))):
        off["plan_badge"] = b  # beside the account name
    if is_admin(ctx):
        off["desk"] = True  # the LARIS team's own account: its pages show in the menu
    if ctx.set_up_first:
        off["two_step_needed"] = True  # nothing else opens until it is set up
    return reply(ctx, {**off, "role": ctx.role, "role_key": ro["key"] or ctx.role, "role_name": ro["name"] or ctx.role.title(),
                       "permissions": sorted(ctx.perms), "name": ctx.name, "photo": ro["photo"], "trade": t["trade_template"], "id": ctx.user_id, "language": ro["language"], "telegram_linked": bool(ro["tg"]), "ai_guide": bool(ai and ai["mode"] != "off"), "version": version.name(),
                       "org": {"name": t["name"], "brand_color": t["brand_color"], **({"white_label": True} if t["white_label"] else {}),  # only said when on
                               **db.abroad(),
                               **{k: t[k] for k in ("app_backdrop", "app_glass") if t[k]},
                               "logo_url": t["logo_data_url"] or os.environ.get("ORG_LOGO_URL") or None}})


@r.get("/tracker")
def tracker(ctx: Ctx = Depends(read_ctx)):
    rows = ctx.conn.execute(SUMMARY + " where d.tenant_id = %s order by updated_at desc limit 500", (ctx.tenant_id,)).fetchall()  # newest 500; search finds older ones
    have = {d["id"] for d in rows}  # and every quote still to be approved or sent, however old: this list is also the Approvals page
    rows += [d for d in ctx.conn.execute(SUMMARY + " where d.tenant_id = %s and d.direction = 'out' and d.status in ('draft', 'approved') order by d.created_at desc limit 300", (ctx.tenant_id,)).fetchall() if d["id"] not in have]
    return reply(ctx, {"received": [summary(ctx, d) for d in rows if d["direction"] == "in"],
                       "sent": [summary(ctx, d) for d in rows if d["direction"] == "out"]})


def form_answers(c, tid, enquiries: list) -> dict:
    """What customers filled in on a form (src/api/forms.py), by enquiry: flat lists, so that every app can show them as they are."""
    out = {}
    for a in c.execute("""select a.enquiry_id, a.answers, coalesce(f.draft->>'title', '') as title from form_answers a join forms f on f.id=a.form_id
                          where a.tenant_id=%s and a.enquiry_id = any(%s::uuid[]) order by a.at""", (tid, enquiries)).fetchall():
        out.setdefault(a["enquiry_id"], {"form": a["title"], "form_items": [{"label": i["label"], "value": i["value"]} for i in a["answers"] if i["type"] != "photo" and i["id"] not in ("phone", "email")],  # the contact stands beside it already
                                         "form_photos": [{"id": x, "label": i["label"]} for i in a["answers"] for x in i["files"]]})
    return out


@r.get("/documents/{doc_id}")
def document(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    d = get_doc(ctx, doc_id)
    full = ctx.conn.execute(
        """select payment_terms, lead_time_days, deposit_pct, terms_text, customer_ref, tax_inclusive, tax_total,
                  sent_at, read_at, decided_at, decision_reason, approved_at, parent_id, options, fx_currency, fx_rate from documents where id=%s""",
        (doc_id,)).fetchone()
    full["fx_rate"] = fx.plain(full["fx_rate"])
    if not ctx.costs:
        full.pop("tax_total")
    hide = hidden_attr_keys(ctx)
    lines = ctx.conn.execute("select * from document_lines where document_id=%s order by line_no", (doc_id,)).fetchall()
    out = {"doc": {**summary(ctx, d), **full},
           "lines": [line_json(ctx, l, d, hide) for l in lines],
           "messages": ctx.conn.execute(  # supplier chat text carries their prices: owner only
               "select direction, channel, body, created_at as at from messages where document_id=%s order by created_at, id",
               (doc_id,)).fetchall() if ctx.costs or d["direction"] == "out" else []}
    if d["direction"] == "out":
        # a live accept link records the customer's answer by itself (db/accept.sql), so nobody needs to record it by hand
        out["doc"]["accept_link"] = ctx.conn.execute(
            """select created_at, first_viewed_at, expires_at from quote_accept_links
               where quote_id=%s and tenant_id=%s and revoked_at is null and decided_at is null and expires_at > now() order by created_at desc limit 1""",
            (doc_id, ctx.tenant_id)).fetchone()
    if d["direction"] == "out" and "manage_contacts" in ctx.perms:  # beside the quote, so that whoever checks it sees what was asked for
        e = ctx.conn.execute("select enquiry_id from documents where id=%s", (doc_id,)).fetchone()["enquiry_id"]
        out.update(form_answers(ctx.conn, ctx.tenant_id, [e]).get(e, {}) if e else {})
    if d["direction"] == "out" and "record_payments" in ctx.perms:  # who may open the order page
        out["job_id"] = (ctx.conn.execute("select id from jobs where quote_id=%s and tenant_id=%s limit 1", (doc_id, ctx.tenant_id)).fetchone() or {}).get("id")
    if ctx.costs and d["direction"] == "out":
        out["provenance"] = ctx.conn.execute(
            """select line_id, cost_item_id, supplier, source_doc_id, source_doc_no, source_line_id, cost_date, unit_cost,
                      cost_snapshot, current_unit_cost, cost_is_stale, line_margin, item_key
               from v_quote_provenance where quote_id=%s order by line_id, source_doc_no""", (doc_id,)).fetchall()
    return reply(ctx, out)


def _out_doc(ctx: Ctx, doc_id: UUID, lock=False) -> dict:
    d = get_doc(ctx, doc_id, lock)
    if d["direction"] != "out":
        raise ApiError(404, "not_found", "only customer quotes have a PDF")
    return d


def _fname(no) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", no or "quote")


def _channels(p: dict) -> list[dict]:
    """Per channel: can this customer be reached, and a masked hint of where (never the full address or number)."""
    out = []
    for ch in ("email", "whatsapp", "telegram"):
        to = pipeline.recipient(p, ch)
        hint = (to[:1] + "***@" + to.rsplit("@", 1)[-1] if "@" in to else "***" + to[-3:]) if to else None
        out.append({"channel": ch, "to_hint": hint, "available": bool(to), **({} if to else {"reason": "no_email" if ch == "email" else "no_contact"})})
    return out


@r.get("/documents/{doc_id}/preview")
def document_preview(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """The quotation exactly as the PDF and the customer exports show it (same model), plus which channels can send it. Selling prices only."""
    d = _out_doc(ctx, doc_id)
    p = ctx.conn.execute("select email, contact from parties where id=%s", (d["party_id"],)).fetchone()
    return reply(ctx, {**quote_doc.load(ctx.conn, doc_id, convert=True), "party_id": d["party_id"], "channels": _channels(p),
                       "whatsapp_on": bool(os.environ.get("WHATSAPP_TOKEN") or tgbots.has_number(ctx.conn, ctx.tenant_id)), "own_whatsapp": bool(_own_phone(ctx, doc_id))})


def _own_phone(ctx: Ctx, doc_id) -> str | None:
    """The customer's phone number, for a message the shop sends from its own WhatsApp."""
    p = ctx.conn.execute("select p.phone, p.contact, e.channel from documents d join parties p on p.id=d.party_id left join enquiries e on e.id=d.enquiry_id where d.id=%s", (doc_id,)).fetchone()
    return p and quote_send.phone_of(p)


@r.post("/documents/{doc_id}/whatsapp")
def whatsapp_quote(doc_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Owner: a ready message with the customer's page, to send from the shop's own WhatsApp: {phone, text}. Nothing is sent and the status stays."""
    require_perm(ctx, "approve_quotes")
    d = _out_doc(ctx, doc_id)
    if d["status"] not in ("approved", "sent", "read"):
        raise ApiError(409, "not_sendable", f"quote is {d['status']}; approve it first")
    to = _own_phone(ctx, doc_id)
    if not to:
        raise ApiError(422, "no_contact", "this customer has no phone number on file")
    throttle(f"send:{ctx.tenant_id}", 20, 3600, "Too many quotes sent in an hour. Wait a while.")
    t = ctx.conn.execute("select doc_language, mail_own ->> 'quote' as own from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    text = doc_mail.quote_line(quote_doc.load(ctx.conn, doc_id, convert=True), t["doc_language"], pipeline.new_link(ctx.conn, doc_id, ctx.user_id)[0], t["own"])
    audit(ctx, "documents", doc_id, "quote message written for the shop's own WhatsApp")
    return reply(ctx, {"phone": to, "text": text})


MIMES = {"pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv; charset=utf-8"}


@r.get("/documents/{doc_id}/export")
def document_export(doc_id: UUID, format: str = Query("pdf"), variant: str = Query("customer"), ctx: Ctx = Depends(read_ctx)):
    """Quotation as PDF, XLSX or CSV. customer = what the customer sees (any role that can read the quote). internal = adds cost, margin
    and the stale-cost flag: export_documents and view_costs, audited, any status (XLSX or CSV only)."""
    if format not in MIMES or variant not in ("customer", "internal"):
        raise ApiError(400, "bad_param", "format is pdf, xlsx or csv; variant is customer or internal")
    internal = variant == "internal"
    if internal:
        require_perm(ctx, "export_documents")
        require_perm(ctx, "view_costs")
    _out_doc(ctx, doc_id)
    if internal and format == "pdf":
        raise ApiError(415, "unsupported_media", "the internal export is XLSX or CSV; the PDF is the customer copy")
    m = quote_doc.load(ctx.conn, doc_id, convert=not internal)  # the internal file stays in the business currency, beside the costs
    cost = quote_doc.costs(ctx.conn, doc_id) if internal else None
    data = {"pdf": lambda: quote_pdf.render_model(m), "xlsx": lambda: quote_doc.xlsx(m, cost), "csv": lambda: quote_doc.csv_bytes(m, cost)}[format]()
    if internal:
        audit(ctx, "documents", doc_id, f"quote exported (internal {format})")
    return Response(data, media_type=MIMES[format], headers={
        "Content-Disposition": f'attachment; filename="{_fname(m["doc_no"])}{"-internal" if internal else ""}.{format}"'})


@r.get("/documents/{doc_id}/pdf")
def document_pdf(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """Quotation PDF for the customer (selling prices only, so staff may download it too). Alias of export?format=pdf."""
    return document_export(doc_id, "pdf", "customer", ctx)


class Transition(BaseModel, extra="forbid"):
    to: STATUSES
    reason: str | None = Field(None, max_length=500)
    deliver: bool = True  # to=sent only: false = the owner sent it themselves, so LARIS must not message the customer as well


def move(ctx: Ctx, doc_id: UUID, d: dict, to: str, reason: str | None = None):
    """One status change: /transition and /send both go through here, so sent_at, the audit trail and the DB guard behave the same."""
    c = ctx.conn
    with guarded():  # the DB guard decides legality and role; we only map its errors to 409 / 403
        if to == "in_cost_book" and d["direction"] == "in":
            if d["status"] == "reviewed":  # receipts shortcut: accept (owner) then promote
                c.execute("update documents set status='accepted', decided_at=now() where id=%s", (doc_id,))
            c.execute("select promote_document(%s)", (doc_id,))
        else:
            extra = {"approved": "approved_by=%(u)s, approved_at=now()", "sent": "sent_at=now()",
                     "read": "read_at=coalesce(read_at, now())",
                     "accepted": "decided_at=now(), decision_reason=%(r)s",
                     "rejected": "decided_at=now(), decision_reason=%(r)s"}.get(to, "")
            c.execute("update documents set status=%(to)s::doc_status" + (", " + extra if extra else "") + " where id=%(id)s",
                      {"to": to, "u": ctx.user_id, "r": reason, "id": doc_id})
            if to == "accepted" and d["direction"] == "out" or to == "job_created":  # the job exists from acceptance; job_created stays a valid owner step
                c.execute("insert into jobs(tenant_id, quote_id, created_by) values (%s, %s, %s) on conflict (quote_id) do nothing",
                          (ctx.tenant_id, doc_id, ctx.user_id))


@r.post("/documents/{doc_id}/transition")
def transition(doc_id: UUID, body: Transition, request: Request, ctx: Ctx = Depends(write_ctx)):
    # staff-class moves (parsed, reviewed, read ...) are document work; the owner-class ones need the power, which the DB guard checks again
    if not ctx.perms & {"approve_quotes", "promote_to_cost_book"}:
        require_perm(ctx, "upload_documents")
    d = get_doc(ctx, doc_id, lock=True)
    if ("approve_quotes" if d["direction"] == "out" else "promote_to_cost_book") not in ctx.perms:
        require_perm(ctx, "upload_documents")
    c, to = ctx.conn, body.to
    if to == d["status"]:  # the DB guard treats same-status as a no-op; we must not re-send / re-stamp
        raise ApiError(409, "conflict", f"document is already {to}")
    if to == "sent" and d["direction"] == "out":
        if body.deliver and lic.configured() and lic.status(c, ctx.tenant_id)["quiet"]:
            raise ApiError(403, "account_limited", lic.LIMITED)
        lic.check_quote_quota(c, ctx.tenant_id)  # the Free plan's quotes a month; a paid plan or an unenforced installation has no limit
    move(ctx, doc_id, d, to, body.reason)
    out = summary(ctx, get_doc(ctx, doc_id))
    if to == "sent" and body.deliver:
        try:  # the customer gets the SELLING price only; a send failure must not undo the owner's decision
            with c.transaction():  # a savepoint: a database error after the message went out must not roll back the `sent` status
                out["delivery"] = "delivered" if pipeline.send_quote(c, svc(request), doc_id, pipeline.new_link(c, doc_id, ctx.user_id)[0]) else "not_sent"
        except Exception:
            log.exception("could not send quote %s", doc_id)
            out["delivery"] = "failed"  # surfaced so the owner can resend by hand
    return reply(ctx, out)


class SendQuote(BaseModel, extra="forbid"):
    channel: Literal["email", "whatsapp", "telegram"]
    message: str | None = Field(None, max_length=500)


@r.post("/documents/{doc_id}/send")
def send_quote(doc_id: UUID, body: SendQuote, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Owner action: send the customer PDF on one channel. From approved it also moves the quote to sent (only once the send worked);
    from sent / read it is a resend and the status stays."""
    require_perm(ctx, "approve_quotes")
    d = _out_doc(ctx, doc_id, lock=True)
    if d["status"] not in ("approved", "sent", "read"):
        raise ApiError(409, "not_sendable", f"quote is {d['status']}; approve it first")
    from .opportunities import reveal_email
    delivery = {"channel": body.channel, "status": "delivered"}
    try:
        # savepoint: a database error while recording a delivered message must not poison the request, and a failed send also
        # takes back the opportunity-board buyer's email (released only by an email quote that actually went out)
        with ctx.conn.transaction():
            if body.channel == "email":
                reveal_email(ctx.conn, d["party_id"])
            p = ctx.conn.execute("select email, contact from parties where id=%s", (d["party_id"],)).fetchone()
            to = pipeline.recipient(p, body.channel)
            if not to:
                raise ApiError(422, "no_email" if body.channel == "email" else "no_contact", f"this customer has no {body.channel} address on file")
            throttle(f"send:{ctx.tenant_id}", 20, 3600, "Too many quotes sent in an hour. Wait a while.")
            pipeline.deliver_quote(ctx.conn, svc(request), doc_id, body.channel, to, body.message, pipeline.new_link(ctx.conn, doc_id, ctx.user_id)[0])
    except ApiError:
        raise
    except Exception as e:  # the owner sees a plain reason; the address and provider text stay out of it
        log.warning("quote %s not sent on %s: %s", doc_id, body.channel, type(e).__name__)
        delivery = {"channel": body.channel, "status": "failed",
                    "error": f"the provider refused it (HTTP {e.response.status_code})" if isinstance(e, httpx.HTTPStatusError)
                    else str(e) if isinstance(e, RuntimeError) else "could not reach the provider"}
    if delivery["status"] == "delivered" and d["status"] == "approved":
        lic.check_quote_quota(ctx.conn, ctx.tenant_id)
        move(ctx, doc_id, d, "sent")
    audit(ctx, "documents", doc_id, f"quote send by {body.channel}: {delivery['status']}")
    return reply(ctx, {"delivery": delivery, "status": get_doc(ctx, doc_id)["status"]})


class LineEdit(BaseModel, extra="forbid"):
    item_key: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,60}$")
    qty: Decimal | None = Field(None, gt=0, lt=Decimal(10) ** 10)
    unit_price: Decimal | None = Field(None, ge=0, lt=Decimal(10) ** 10)
    uom: str | None = Field(None, max_length=20)  # the unit the price is per ("100g", "kg", "pcs"); fixes a price that was read against the wrong unit
    needs_review: bool | None = None


@r.post("/documents/{doc_id}/lines/{line_id}")
def edit_line(doc_id: UUID, line_id: UUID, body: LineEdit, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "upload_documents")
    d = get_doc(ctx, doc_id, lock=True)
    sets = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    if "uom" in sets:
        sets["uom"] = " ".join(sets["uom"].split())
        if not sets["uom"]:
            raise ApiError(422, "bad_uom", "the unit cannot be empty (for example kg, 100g or pcs)")
    if "unit_price" in sets or "uom" in sets:
        require_perm(ctx, "view_costs")  # a role that cannot see costs must not change them blindly (a different unit changes what the price means)
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    if d["direction"] == "out":
        # Only the owner, and only until the quote is approved: a final price typed by hand is recorded as owner_override (a person's price, never AI).
        if not ctx.owner or not set(sets) <= {"needs_review", "unit_price"}:
            raise ApiError(403, "rules_only", "out lines are rules-engine output; only the owner may set the final price or clear needs_review")
        if "unit_price" in sets:
            if d["status"] != "draft":
                raise ApiError(409, "locked", f"quote is {d['status']}; the price can only be set while it is a draft")
            sets["price_source"] = "owner_override"
    elif d["status"] not in REVIEWABLE:
        raise ApiError(409, "locked", f"document is {d['status']}; lines can only be edited while received/parsed")
    old = ctx.conn.execute("select * from document_lines where id=%s and document_id=%s for update", (line_id, doc_id)).fetchone()
    if not old:
        raise ApiError(404, "not_found", "line not found")
    with guarded():
        new = ctx.conn.execute(
            "update document_lines set " + ", ".join(f"{k}=%({k})s" for k in sets) + " where id=%(id)s returning *",
            {**sets, "id": line_id}).fetchone()
    price = f" (price {old['unit_price']} -> {new['unit_price']})" if "unit_price" in sets else ""  # supplier price: the feed shows it to the owner only
    audit(ctx, "document_lines", line_id, "review edit: " + ",".join(sorted(sets)) + price,
          {k: old[k] for k in sets}, {k: new[k] for k in sets})
    return reply(ctx, line_json(ctx, new, d, hidden_attr_keys(ctx)))


@r.get("/alerts/stale-costs")
def stale_costs(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "view_costs")
    return reply(ctx, ctx.conn.execute(
        """select quote_id, quote_no, customer, item_key, old_cost, current_cost, margin_delta, status
           from v_stale_alerts where tenant_id=%s order by margin_delta, quote_no""", (ctx.tenant_id,)).fetchall())


@r.get("/reports/margin")
def margin_report(days: int = Query(7, ge=1, le=366), ctx: Ctx = Depends(read_ctx)):
    """Owner summary of quotes created in the last N days: money quoted, cost, margin, outcomes, margin lost to stale costs."""
    require_perm(ctx, "view_reports")
    c = ctx.conn
    t = c.execute(
        """select count(distinct m.quote_id) quotes, coalesce(sum(m.line_total), 0) revenue, coalesce(sum(m.line_cost), 0) cost
           from v_quote_margin m join documents d on d.id = m.quote_id
           where m.tenant_id=%s and d.created_at >= now() - %s * interval '1 day'
             and d.status not in ('cancelled', 'superseded')""", (ctx.tenant_id, days)).fetchone()
    outcome = {x["status"]: x["n"] for x in c.execute(
        """select status::text, count(*) n from documents where tenant_id=%s and direction='out'
             and created_at >= now() - %s * interval '1 day' group by status""", (ctx.tenant_id, days))}
    low = c.execute(
        """select m.quote_id, m.quote_no, sum(m.line_total) revenue, sum(m.line_total - m.line_cost) margin,
                  round(sum(m.line_total - m.line_cost) / nullif(sum(m.line_total), 0) * 100, 2) margin_pct
           from v_quote_margin m join documents d on d.id = m.quote_id
           where m.tenant_id=%s and d.created_at >= now() - %s * interval '1 day' and d.status not in ('cancelled', 'superseded')
           group by m.quote_id, m.quote_no order by margin_pct nulls last, m.quote_no limit 3""", (ctx.tenant_id, days)).fetchall()
    stale = c.execute("select count(distinct quote_id) n, coalesce(sum(margin_delta), 0) lost from v_stale_alerts where tenant_id=%s",
                      (ctx.tenant_id,)).fetchone()
    won, lost = (sum(outcome.get(k, 0) for k in ks) for ks in (("accepted", "job_created"), ("rejected", "expired")))
    out = {"days": days, "quotes": t["quotes"], "revenue": t["revenue"], "cost": t["cost"],
           "margin": t["revenue"] - t["cost"],
           "margin_pct": round((t["revenue"] - t["cost"]) / t["revenue"] * 100, 2) if t["revenue"] else None,
           "outcomes": outcome, "won": won, "lost": lost,
           "lowest_margin": low, "stale_quotes": stale["n"], "stale_margin_lost": stale["lost"]}
    return reply(ctx, out if ctx.costs else {k: v for k, v in out.items() if k not in ("lowest_margin", "stale_quotes")})  # margins and cost movement need view_costs; reply() drops cost, margin, margin_pct, stale_margin_lost


@r.get("/cost-items")
def cost_items(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "view_costs")
    return reply(ctx, ctx.conn.execute(
        """select ci.id, ci.item_key, ci.uom, ci.unit_cost, p.name as supplier, d.doc_no as source_doc_no, ci.effective_date
           from cost_items ci join parties p on p.id=ci.supplier_id
           join document_lines l on l.id=ci.source_line_id join documents d on d.id=l.document_id
           where ci.tenant_id=%s and ci.superseded_by is null order by ci.item_key, ci.effective_date desc""",
        (ctx.tenant_id,)).fetchall())


SETTINGS = ("min_margin_pct", "ssm_no", "address", "bank_details", "sst_registered", "sst_no", "display_name", "brand_color", "app_backdrop", "app_glass", "logo_data_url",
            "quote_validity_days", "quote_payment_terms", "quote_terms_text", "quote_prefix", "issuer_email", "issuer_phone",
            "doc_language", "proforma_prefix", "delivery_order_prefix", "invoice_prefix", "receipt_prefix", "white_label",
            "chop_data_url", "letterhead_data_url", "time_zone")
SEL = ", ".join("coalesce(display_name, name) as display_name" if k == "display_name" else k for k in SETTINGS)  # name = the fallback
WHO_IS_PAID = ("display_name", "ssm_no", "address", "bank_details", "sst_registered", "sst_no", "issuer_email", "issuer_phone")  # who a customer deals with and where the money goes
MAX_LOGO = 200_000  # decoded bytes
IMAGES = {"logo_data_url": (MAX_LOGO, "logo"), "chop_data_url": (MAX_LOGO, "company chop"), "letterhead_data_url": (600_000, "letterhead")}


def logo_ok(v: str, limit: int = MAX_LOGO, what: str = "logo") -> str:
    """A data URL for a real PNG, JPEG or WebP of at most `limit` bytes, rebuilt from what the bytes are (not what the client says)."""
    if len(v) > limit * 4 // 3 + 100:
        raise ApiError(413, "too_large", f"{what} over {limit // 1000} KB")
    m = re.fullmatch(r"data:image/(?:png|jpeg|webp);base64,([A-Za-z0-9+/]+={0,2})", v)
    try:
        data = base64.b64decode(m.group(1), validate=True) if m else b""
    except ValueError:
        data = b""
    mime = next((m for sig, m in MAGIC if data.startswith(sig)), None)
    if mime not in ("image/png", "image/jpeg", "image/webp") or (mime == "image/webp" and data[8:12] != b"WEBP"):  # also refuses svg, which can carry script
        raise ApiError(415, "unsupported_media", f"{what} must be a PNG, JPEG or WebP image")
    if len(data) > limit:
        raise ApiError(413, "too_large", f"{what} over {limit // 1000} KB")
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


@r.get("/settings")
def settings(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute(f"select {SEL} from tenants where id=%s", (ctx.tenant_id,)).fetchone())


class SettingsEdit(BaseModel, extra="forbid"):
    min_margin_pct: Decimal | None = Field(None, ge=0, lt=100)
    ssm_no: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    bank_details: str | None = Field(None, max_length=400)
    sst_registered: bool | None = None
    sst_no: str | None = Field(None, max_length=40)
    display_name: str | None = Field(None, min_length=1, max_length=120)  # shown name; the legal/key name is not editable
    brand_color: str | None = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    app_backdrop: Literal["ocean", "aurora", "graphite", "sand", "sunset", "brand"] | None = None  # what everybody starts with; null = the standard look
    app_glass: Literal["clear", "white", "grey", "smoke", "champagne", "ice", "rose"] | None = None
    logo_data_url: str | None = None
    chop_data_url: str | None = None
    letterhead_data_url: str | None = None
    quote_validity_days: int | None = Field(None, ge=1, le=365)  # null = back to 30
    quote_payment_terms: str | None = Field(None, max_length=500)
    quote_terms_text: str | None = Field(None, max_length=2000)
    quote_prefix: str | None = Field(None, pattern=r"^[A-Z0-9-]{1,8}$")  # null = back to QT
    issuer_email: str | None = Field(None, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    issuer_phone: str | None = Field(None, max_length=40)
    doc_language: Literal["en", "ms", "zh", "ta"] | None = None  # the one language of every customer document; null = en
    proforma_prefix: str | None = Field(None, pattern=r"^[A-Z0-9-]{1,8}$")  # null = back to PF; likewise the three below
    delivery_order_prefix: str | None = Field(None, pattern=r"^[A-Z0-9-]{1,8}$")  # DO
    invoice_prefix: str | None = Field(None, pattern=r"^[A-Z0-9-]{1,8}$")  # INV
    receipt_prefix: str | None = Field(None, pattern=r"^[A-Z0-9-]{1,8}$")  # RC
    white_label: bool | None = None  # null = off
    time_zone: str | None = Field(None, max_length=60)  # the business's own clock, as Area/City; null = Malaysia


@r.post("/settings")
def edit_settings(body: SettingsEdit, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Margin floor, the issuer details printed on the quote PDF, and branding (name, colour, logo). Owner only; the change is audited."""
    require_owner(ctx)
    sets = body.model_dump(exclude_unset=True)
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    for k, v in (("quote_validity_days", 30), ("quote_prefix", "QT"), ("doc_language", "en"), ("proforma_prefix", "PF"),
                 ("delivery_order_prefix", "DO"), ("invoice_prefix", "INV"), ("receipt_prefix", "RC"), ("white_label", False), ("time_zone", db.HOME_NAME)):
        if k in sets and sets[k] is None:  # NOT NULL columns: null puts the default back
            sets[k] = v
    if "time_zone" in sets and not db.known_zone(ctx.conn, sets["time_zone"]):
        raise ApiError(422, "unknown_time_zone", "Choose a time zone from the list.")
    if sets.get("brand_color"):
        sets["brand_color"] = sets["brand_color"].lower()
    for k, (limit, what) in IMAGES.items():
        if sets.get(k):
            sets[k] = logo_ok(sets[k], limit, what)
    old = ctx.conn.execute(f"select {SEL} from tenants where id=%s for update", (ctx.tenant_id,)).fetchone()
    own = numbering.own(ctx.conn, ctx.tenant_id)
    if any(col in sets and sets[col] != old[col] and kind in own for kind, (_, col, _t) in numbering.KINDS.items()):
        raise ApiError(409, "own_numbers", "This paper has its own number format. Change it under Settings, Quotes, Numbers.")
    if (sets.get("sst_registered") or (old["sst_registered"] and "sst_registered" not in sets)) and not (sets.get("sst_no") or old["sst_no"]):
        raise ApiError(422, "sst_no_needed", "an SST-registered business must give its SST number")
    # a form sends all its fields, so only a real change asks; filling in what was empty does not, except where the money goes
    if any(k in sets and (sets[k] or None) != (old[k] or None) and (old[k] or k == "bank_details") for k in WHO_IS_PAID):
        must_confirm(ctx, request)
    new = ctx.conn.execute("update tenants set " + ", ".join(f"{k}=%({k})s" for k in sets) + " where id=%(t)s returning " + SEL,
                           {**sets, "t": ctx.tenant_id}).fetchone()
    mask = lambda d: {k: "[image]" if k in IMAGES and v else v for k, v in d.items()}  # the audit log is append-only: no image bytes in it
    audit(ctx, "tenants", ctx.tenant_id, "settings changed: " + ",".join(sorted(sets)), mask({k: old[k] for k in sets}), mask({k: new[k] for k in sets}))
    return reply(ctx, new)


@r.get("/settings/numbers")
def numbers(ctx: Ctx = Depends(read_ctx)):
    """The number format of every paper, the next number, and what it will look like."""
    require_owner(ctx)
    return reply(ctx, numbering.listed(ctx.conn, ctx.tenant_id))


Paper = Literal["quote", "proforma", "delivery_order", "invoice", "receipt", "credit_note", "cpo", "so", "spo", "grn"]


class NumbersEdit(BaseModel, extra="forbid"):
    format: str | None = Field(None, max_length=60)  # empty = the standard one; the three below: left out = as it is
    restart: Literal["year", "month", "never"] | None = None
    next_number: int | None = Field(None, ge=1, le=99_999_999)


@r.put("/settings/numbers/{kind}")
def edit_numbers(kind: Paper, body: NumbersEdit, ctx: Ctx = Depends(write_ctx)):
    """How one paper is numbered from now on. Papers already made keep their number. Owner only; the change is audited."""
    require_owner(ctx)
    pick = lambda: next({k: x[k] for k in ("kind", "format", "restart", "next_number")} for x in numbering.listed(ctx.conn, ctx.tenant_id) if x["kind"] == kind)
    old = pick()
    numbering.save(ctx.conn, ctx.tenant_id, kind, body.format, body.restart, body.next_number)
    audit(ctx, "tenants", ctx.tenant_id, "settings changed: numbers", old, pick())
    return reply(ctx, numbering.listed(ctx.conn, ctx.tenant_id))


@r.get("/followups")
def followups(ctx: Ctx = Depends(read_ctx)):
    """Quotes with no answer after the template's follow-up window, each with the suggested chase message."""
    require_perm(ctx, "manage_followups")
    rows = ctx.conn.execute(
        """select f.id, f.document_id, d.doc_no, p.name as customer, d.status, f.due_at, f.reason, d.sent_at
           from followups f join documents d on d.id=f.document_id join parties p on p.id=d.party_id
           where d.tenant_id=%s and f.state='pending' and d.direction='out' order by f.due_at, f.id""", (ctx.tenant_id,)).fetchall()
    now = datetime.now(timezone.utc)

    def age(x):  # calendar days since the quote was sent (the business's own time), the same heat bands as the tracker
        days = tr.days_in_stage(x["sent_at"] or x["due_at"], now)
        return {"days_waiting": days, "heat": tr.heat("sent", days)}
    return reply(ctx, sorted(({**x, **age(x), "suggested_text": pipeline.followup_text(ctx.conn, x["document_id"])} for x in rows),
                             key=lambda x: (-x["days_waiting"], x["due_at"], str(x["id"]))))


class FollowupAct(BaseModel, extra="forbid"):
    action: Literal["send", "skip"]


@r.post("/followups/{fid}")
def followup_act(fid: UUID, body: FollowupAct, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_followups")
    c = ctx.conn
    f = c.execute("""select f.id, f.document_id from followups f join documents d on d.id=f.document_id
                     where f.id=%s and d.tenant_id=%s and f.state='pending' for update of f""", (fid, ctx.tenant_id)).fetchone()
    if not f:
        raise ApiError(404, "not_found", "no pending follow-up with that id")
    if body.action == "send":
        try:
            ok = pipeline.send_followup(c, svc(request).send, f["document_id"])
        except Exception:
            log.exception("follow-up %s not delivered", fid)
            raise ApiError(503, "delivery_failed", "could not reach the customer; follow-up stays pending")
        if not ok:
            raise ApiError(409, "no_contact", "no chat contact on file for this customer; skip it or call them")
    state = "sent" if body.action == "send" else "skipped"
    c.execute("update followups set state=%s where id=%s", (state, fid))
    audit(ctx, "followups", fid, f"follow-up {state}")
    return reply(ctx, {"id": fid, "state": state})


@r.get("/fields")
def fields(ctx: Ctx = Depends(read_ctx)):
    return reply(ctx, ctx.conn.execute(
        """select key, label, type, unit, options, show_in_grid, sort_order from tenant_fields
           where tenant_id=%s and (%s or not owner_only) order by sort_order, key""", (ctx.tenant_id, ctx.costs)).fetchall())


@r.get("/field-proposals")
def field_proposals(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "decide_field_proposals")
    return reply(ctx, ctx.conn.execute(
        "select id, key, sample_values, status from field_proposals where tenant_id=%s order by status, key",
        (ctx.tenant_id,)).fetchall())


class Decision(BaseModel, extra="forbid"):
    decision: Literal["approve", "ignore"]
    type: Literal["text", "number", "integer", "date", "select", "boolean"] = "text"
    label: str | None = Field(None, min_length=1, max_length=80)


@r.post("/field-proposals/{pid}/decide")
def decide_proposal(pid: UUID, body: Decision, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "decide_field_proposals")
    c = ctx.conn
    p = c.execute("select * from field_proposals where id=%s and tenant_id=%s for update", (pid, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "proposal not found")
    if p["status"] != "pending":
        raise ApiError(409, "decided", f"proposal already {p['status']}")
    filled = 0
    if body.decision == "approve":
        c.execute("""insert into tenant_fields(tenant_id,key,label,type,approved_by) values (%s,%s,%s,%s,%s)
                     on conflict (tenant_id,key) do nothing""",
                  (ctx.tenant_id, p["key"], body.label or p["key"].replace("_", " ").capitalize(), body.type, ctx.user_id))
        # back-fill: move the value from attrs_unmapped to attrs on every line that carried it
        # ponytail: values copied as seen (no type coercion); owner fixes odd ones in review
        filled = c.execute(
            """update document_lines l set attrs = l.attrs || jsonb_build_object(%(k)s::text, l.attrs_unmapped -> %(k)s),
                      attrs_unmapped = l.attrs_unmapped - %(k)s
               from documents d where d.id = l.document_id and d.tenant_id = %(t)s and jsonb_exists(l.attrs_unmapped, %(k)s)""",
            {"k": p["key"], "t": ctx.tenant_id}).rowcount
    c.execute("update field_proposals set status=%s, decided_by=%s, decided_at=now() where id=%s",
              ("approved" if body.decision == "approve" else "ignored", ctx.user_id, pid))
    audit(ctx, "field_proposals", pid, f"field {body.decision}: {p['key']}", None, {"lines_backfilled": filled})
    return reply(ctx, c.execute("select id, key, sample_values, status from field_proposals where id=%s", (pid,)).fetchone())


class Enquiry(BaseModel, extra="forbid"):
    channel: Literal["telegram", "whatsapp", "web", "upload"]
    text: str = Field(min_length=1, max_length=4000)
    customer: str | None = Field(None, min_length=1, max_length=120)


@r.post("/enquiries/simulate")
def simulate(body: Enquiry, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    throttle(f"ai:{ctx.tenant_id}", 30, 600, "Too many requests in 10 minutes. Wait a while.")  # each one costs a model call
    cust = pipeline.party(ctx.conn, ctx.tenant_id, "customer", body.customer or "Walk-in customer")
    res = pipeline.handle_enquiry(ctx.conn, ctx.tenant_id, cust, body.channel, body.text, actor=ctx.user_id,
                                  ilmu_client=svc(request).ilmu)
    return reply(ctx, summary(ctx, get_doc(ctx, res["doc_id"])), 201)


@r.post("/documents/ingest")
def ingest(request: Request, file: UploadFile | None = File(None), text: str | None = Form(None, max_length=100_000),
           supplier: str | None = Form(None), kind: Literal["quotation", "receipt", "invoice"] = Form("quotation"),
           ctx: Ctx = Depends(write_ctx)):
    """Extra (not in the contract): upload a supplier PDF/photo/XLSX/DOCX/CSV or paste its text."""
    require_perm(ctx, "upload_documents")
    throttle(f"ai:{ctx.tenant_id}", 30, 600, "Too many requests in 10 minutes. Wait a while.")  # shared with simulate: both cost a model call
    data = read_capped(file, MAX_UPLOAD, "file over 10 MB") if file else None
    if not data and not text:
        raise ApiError(422, "empty", "send a file or text")
    mime = None
    if data:
        mime = sniff(data, file.filename, file.content_type)
        if not mime:
            raise ApiError(415, "unsupported_media", "upload a PDF, photo (JPEG, PNG, WebP), XLSX, DOCX or CSV; old .xls/.doc are not supported")
    res = pipeline.ingest_supplier_document(
        ctx.conn, ctx.tenant_id, data=data, mime=mime, text=text,
        supplier_name=supplier, kind=kind, actor=ctx.user_id, ilmu_client=svc(request).ilmu, ocr=svc(request).ocr)
    return reply(ctx, summary(ctx, get_doc(ctx, res["doc_id"])), 201)


@r.post("/documents/import-sent")
def import_sent(request: Request, file: UploadFile | None = File(None), text: str | None = Form(None, max_length=100_000),
                customer: str = Form(..., min_length=1, max_length=120), sent_on: date | None = Form(None), ctx: Ctx = Depends(write_ctx)):
    """Owner only: add a quotation you already made and sent yourself (PDF, photo, XLSX, DOCX, CSV or pasted text) so LARIS tracks and chases it.
    Added as 'sent', approved by you; prices are the paper's own."""
    require_owner(ctx)
    throttle(f"ai:{ctx.tenant_id}", 30, 600, "Too many requests in 10 minutes. Wait a while.")
    data = read_capped(file, MAX_UPLOAD, "file over 10 MB") if file else None
    if not data and not text:
        raise ApiError(422, "empty", "send a file or text")
    mime = None
    if data:
        mime = sniff(data, file.filename, file.content_type)
        if not mime:
            raise ApiError(415, "unsupported_media", "upload a PDF, photo (JPEG, PNG, WebP), XLSX, DOCX or CSV; old .xls/.doc are not supported")
    res = pipeline.import_own_quote(ctx.conn, ctx.tenant_id, customer_name=customer.strip(), data=data, mime=mime, text=text, sent_on=sent_on,
                                    actor=ctx.user_id, ilmu_client=svc(request).ilmu, ocr=svc(request).ocr)
    audit(ctx, "documents", res["doc_id"], "own quotation added as sent", None, {"lines": res["lines"], "needs_review": res["review"]})
    return reply(ctx, summary(ctx, get_doc(ctx, res["doc_id"])), 201)


@r.post("/parties/{party_id}/erase")
def erase_party(party_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """PDPA erasure request for a customer: identity and chat text go, the quote rows stay (financial record)."""
    require_perm(ctx, "erase_party")
    c = ctx.conn
    p = c.execute("select id, role, contact from parties where id=%s and tenant_id=%s for update", (party_id, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "party not found")
    if p["role"] != "customer":
        raise ApiError(409, "not_customer", "only customer records can be erased here")
    c.execute("""update parties set name = 'Erased customer ' || left(id::text, 8), contact = null, phone = null, tg_username = null, address = null, email = null, notes = null,
                   pending_enquiry = null, pending_info = null, pending_info_at = null, bank_details = null,
                   attention = null, ssm_no = null, sst_no = null, tin = null, postcode = null, city = null, state_code = null, referred_by = null, price_list = null, price_tier = null where id=%s""", (party_id,))
    n = c.execute("""update messages set body = '[erased]', transcript = null, media_key = null
                     where enquiry_id in (select id from enquiries where party_id=%s)
                        or document_id in (select id from documents where party_id=%s)""", (party_id, party_id)).rowcount
    c.execute("update documents set extraction = null, source_object_key = null where party_id=%s", (party_id,))  # raw AI / OCR output can repeat the name and number
    k = c.execute("update rfq_replies set message_text = null where send_id in (select id from rfq_sends where supplier_id=%s)", (party_id,)).rowcount
    c.execute("""update customer_links set revoked_at=now() where revoked_at is null and (party_id=%s or job_id in
                   (select j.id from jobs j left join documents d on d.id=j.quote_id where coalesce(d.party_id, j.party_id)=%s))""", (party_id, party_id))
    c.execute("""update payment_claims set slip=null, mime=null, reference=null where tenant_id=%s and job_id in
                   (select j.id from jobs j left join documents d on d.id=j.quote_id where coalesce(d.party_id, j.party_id)=%s)""", (ctx.tenant_id, party_id))  # a slip carries their name and account
    c.execute("update recurring_invoices set active=false, auto=false where party_id=%s", (party_id,))  # no more invoices to an erased customer
    c.execute("delete from form_answers where enquiry_id in (select id from enquiries where party_id=%s)", (party_id,))  # their pictures go with them
    c.execute("delete from same_person where keep_id=%s or other_id=%s", (party_id, party_id))  # it holds the details of a customer who was joined into this one
    c.execute("delete from telegram_chat_bots where tenant_id=%s and chat=regexp_replace(%s, '^\\s*(tg|telegram):|\\s+$', '', 'gi')", (ctx.tenant_id, p["contact"] or ""))
    c.execute("delete from tin_checks where tenant_id=%s and party_id=%s", (ctx.tenant_id, party_id))  # the TIN and registration number LHDN was asked about
    audit(ctx, "parties", party_id, "personal data erased on request", None, {"messages_erased": n, "replies_erased": k})
    return reply(ctx, {"id": party_id, "messages_erased": n, "replies_erased": k})


class ManualLine(BaseModel, extra="forbid"):
    description: str = Field(min_length=1, max_length=500)
    qty: Decimal = Field(gt=0, lt=Decimal(10) ** 10)
    uom: str = Field(min_length=1, max_length=20)
    unit_price: Decimal = Field(ge=0, lt=Decimal(10) ** 10)
    item_key: str | None = Field(None, pattern=r"^[a-z][a-z0-9_]{0,60}$")


class ManualDoc(BaseModel, extra="forbid"):
    supplier: str = Field(min_length=1, max_length=120)
    kind: Literal["quotation", "receipt", "invoice"] = "quotation"
    doc_no: str | None = Field(None, min_length=1, max_length=100)
    issued_on: date | None = None
    lines: list[ManualLine] = Field(min_length=1, max_length=200)


@r.post("/documents/manual")
def ingest_manual(body: ManualDoc, ctx: Ctx = Depends(write_ctx)):
    """Fallback when OCR or the model cannot read a document: key it in. Goes through the same review as an extracted one."""
    require_perm(ctx, "upload_documents")
    raw = {"supplier_name": body.supplier, "doc_no": body.doc_no,
           "issued_on": body.issued_on.isoformat() if body.issued_on else None,
           "lines": [{"description": l.description, "qty": str(l.qty), "uom": l.uom, "unit_price": str(l.unit_price),
                      "amount": str(l.qty * l.unit_price), "item_key": l.item_key} for l in body.lines]}
    with guarded():
        res = pipeline.ingest_supplier_document(ctx.conn, ctx.tenant_id, raw=raw, supplier_name=body.supplier, kind=body.kind,
                                                channel="upload", actor=ctx.user_id)
    return reply(ctx, summary(ctx, get_doc(ctx, res["doc_id"])), 201)


# ---- exports (owner: they carry supplier cost)
def _bom_rows(ctx: Ctx, quote_id: UUID):
    q = ctx.conn.execute("select doc_no, status from documents where id=%s and tenant_id=%s and direction='out'",
                         (quote_id, ctx.tenant_id)).fetchone()
    if not q:
        raise ApiError(404, "not_found", "quote not found")
    if q["status"] not in ("accepted", "sent", "read", "job_created"):
        raise ApiError(409, "not_exportable", f"quote is {q['status']}; export needs a sent or accepted quote")
    rows = ctx.conn.execute(
        """select ql.line_no, ql.description as line, ql.qty as line_qty, ci.item_key, ci.uom, sp.name as supplier,
                  sd.doc_no as source_doc_no, ql.qty * b.qty_consumed as need_qty, b.cost_snapshot as unit_cost,
                  ql.qty * b.qty_consumed * b.cost_snapshot as amount
           from document_lines ql join line_cost_basis b on b.out_line_id = ql.id
           join cost_items ci on ci.id = b.cost_item_id join parties sp on sp.id = ci.supplier_id
           join document_lines sl on sl.id = ci.source_line_id join documents sd on sd.id = sl.document_id
           where ql.document_id = %s order by sp.name, ci.item_key, ql.line_no""", (quote_id,)).fetchall()
    return q["doc_no"], rows


@r.get("/export/bom.xlsx")
def export_bom(quote_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "export_documents")
    require_perm(ctx, "view_costs")  # the file carries supplier cost
    no, rows = _bom_rows(ctx, quote_id)
    wb = Workbook()
    ws = wb.active
    ws.title = "BOM"
    ws.append(["Quote", "Line", "Sold item", "Material", "Qty needed", "UOM", "Supplier", "Source doc",
               "Unit cost", "Amount"])
    for x in rows:
        ws.append([safe(v) if isinstance(v, str) else (float(v) if isinstance(v, Decimal) else v) for v in (
            no, x["line_no"], x["line"], x["item_key"], x["need_qty"], x["uom"], x["supplier"], x["source_doc_no"],
            x["unit_cost"], x["amount"])])
    ws.append(["", "", "", "", "", "", "", "Total", "", float(sum((x["amount"] for x in rows), Decimal(0)))])
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="bom-{re.sub(r"[^A-Za-z0-9_-]", "_", no or "quote")}.xlsx"'})


@r.get("/export/po.csv")
def export_po(quote_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "export_documents")
    require_perm(ctx, "view_costs")
    no, rows = _bom_rows(ctx, quote_id)
    agg: dict = {}
    for x in rows:  # one PO line per supplier + material + price
        k = (x["supplier"], x["item_key"], x["uom"], x["unit_cost"])
        agg[k] = agg.get(k, Decimal(0)) + x["need_qty"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["quote_no", "supplier", "item_key", "uom", "qty", "unit_cost", "amount"])
    for (sup, key, uom, uc), qty in sorted(agg.items()):
        w.writerow([safe(no), safe(sup), safe(key), safe(uom), f"{qty:.3f}", f"{uc:.4f}", f"{qty * uc:.4f}"])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="po-{re.sub(r"[^A-Za-z0-9_-]", "_", no or "quote")}.csv"'})
