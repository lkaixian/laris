"""Customer pages behind a secret link (LARIS 2.0 batch C). Same rules as the supplier portal: only the token's SHA-256 is stored, links
expire and can be revoked, one generic 404, rate limited, small bodies, and only what is the customer's own (never costs, margins,
internal notes, who is assigned, or anyone else's records)."""
import io
import logging
import re
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import ROUND_DOWN, Decimal
from types import SimpleNamespace
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import auth, db, duitnow, mailer, numbering, pipeline, quote_doc, quote_pdf, shop_design
from ..email_layout import contrast
from ..errors import ApiError
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .inbox import EMAIL, PHONE
from .invites import page_qr
from .routes import logo_ok, read_capped

r = APIRouter(prefix="/api")
log = logging.getLogger("laris")
LINK_DAYS = 90
MAX_BODY = 4096


# ---------- the business's side ----------
def _target(ctx: Ctx, col: str, rid: UUID) -> None:
    sql = {"job_id": "select 1 from jobs where id=%s and tenant_id=%s", "party_id": "select 1 from parties where id=%s and tenant_id=%s and role='customer'"}[col]
    if not ctx.conn.execute(sql, (rid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")


def _link_status(ctx: Ctx, col: str, rid: UUID):
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    return reply(ctx, {"link": ctx.conn.execute(f"""select created_at, expires_at, last_used_at from customer_links where {col}=%s and tenant_id=%s
                                                    and revoked_at is null and expires_at > now() order by created_at desc limit 1""", (rid, ctx.tenant_id)).fetchone()})


def _revoke(ctx: Ctx, col: str, rid: UUID, made_here: bool = False) -> int:
    """made_here: only the links somebody here made, not the one the customer has from accepting their quotation."""
    return ctx.conn.execute(f"update customer_links set revoked_at=now() where {col}=%s and tenant_id=%s and revoked_at is null" + (" and created_by is not null" if made_here else ""),
                            (rid, ctx.tenant_id)).rowcount


def _new_link(ctx: Ctx, request: Request, col: str, rid: UUID, page: str, entity: str, documents: bool = False):
    """A new link; the one made before stops working (the customer's own, from accepting, does not). The address is shown once: only its hash is stored. LARIS sends nothing."""
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    _revoke(ctx, col, rid, made_here=True)
    tok = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)
    ctx.conn.execute(f"insert into customer_links(tenant_id,{col},token_hash,expires_at,created_by,with_documents) values (%s,%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, rid, auth.token_hash(tok), expires, ctx.user_id, documents))
    audit(ctx, entity, rid, "customer link created" + (" (with prices and documents)" if documents else ""))
    return reply(ctx, {"path": f"/#/{page}/{tok}", "expires_at": expires, "qr": page_qr(request, f"/#/{page}/{tok}")}, 201)


def _drop_link(ctx: Ctx, col: str, rid: UUID, entity: str):
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    if _revoke(ctx, col, rid):
        audit(ctx, entity, rid, "customer link revoked")
    return reply(ctx, {"ok": True})


@r.get("/jobs/{job_id}/track-link")
def track_link(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    return _link_status(ctx, "job_id", job_id)


@r.post("/jobs/{job_id}/track-link")
def new_track_link(job_id: UUID, request: Request, documents: bool = False, ctx: Ctx = Depends(write_ctx)):
    if documents:
        require_perm(ctx, "record_payments")  # it shows money
    return _new_link(ctx, request, "job_id", job_id, "o", "jobs", documents)


@r.delete("/jobs/{job_id}/track-link")
def drop_track_link(job_id: UUID, ctx: Ctx = Depends(write_ctx)):
    return _drop_link(ctx, "job_id", job_id, "jobs")


# ---------- the customer's side: no account; the secret in the address is the credential ----------
@contextmanager
def _public(request: Request, token: str, col: str, write: bool = False):
    ip = auth.client_ip(request)
    throttle(f"cust{'w' if write else ''}:{ip}", 20 if write else 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "customer:link", tenant=db.ALL_TENANTS) as c:
        link = c.execute(f"""select l.id, l.tenant_id, l.{col} as ref, l.with_documents, coalesce(t.display_name, t.name) as business
                             from customer_links l join tenants t on t.id=l.tenant_id
                             where l.token_hash=%s and l.{col} is not null and l.revoked_at is null and l.expires_at > now()""",
                         (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
        if not link:
            raise ApiError(404, "not_found", "This link is not valid.")
        db.enter(c, link["tenant_id"])
        if write:
            throttle(f"custlink:{link['id']}", 20, 3600, "Too many changes in an hour. Try again later.")
        c.execute("update customer_links set last_used_at=now() where id=%s", (link["id"],))
        yield c, link


def order_view(c, tenant_id, job_id) -> dict:
    """What a customer may know about their own order: what it is, how far along, and what was delivered."""
    j = c.execute("""select j.status, j.due_on, j.quote_id, (j.created_at at time zone current_setting('TimeZone'))::date as ordered_on, coalesce(d.doc_no, j.title) as label from jobs j left join documents d on d.id=j.quote_id
                     where j.id=%s and j.tenant_id=%s""", (job_id, tenant_id)).fetchone()
    return {"label": j["label"], "status": j["status"], "due_on": j["due_on"], "ordered_on": j["ordered_on"],
            "lines": c.execute("""select description, qty, uom from document_lines where document_id=%s and not is_header order by line_no""",
                               (j["quote_id"],)).fetchall(),
            "stages": c.execute("select name, status from job_stages where job_id=%s and tenant_id=%s order by seq", (job_id, tenant_id)).fetchall(),
            "deliveries": c.execute("""select doc_no, status, (issued_at at time zone current_setting('TimeZone'))::date as issued_on from deal_docs
                                       where job_id=%s and tenant_id=%s and kind='delivery_order' and status <> 'void' order by issued_at""",
                                    (job_id, tenant_id)).fetchall()}


@r.get("/public/order/{token}")
def public_order(token: str, request: Request):
    with _public(request, token, "job_id") as (c, link):
        out = {"business": link["business"], "shop": shop_face(c, link["tenant_id"]), **order_view(c, link["tenant_id"], link["ref"])}
        if link["with_documents"]:
            from .payment_claims import last_claim  # local: it imports this module
            out.update(order_money(c, link["tenant_id"], link["ref"]), pay=order_pay(c, link["tenant_id"], link["ref"]), claim=last_claim(c, link["tenant_id"], link["ref"]))
        return JR(out)


def shop_face(c, tenant_id) -> dict:
    """What every customer page shows of the business: the name, logo, colour and contact it prints on its quotations."""
    o = quote_doc.org(c, tenant_id)
    return {"name": o["name"], "logo_url": o["logo_data_url"], "color": o["brand_color"], "email": o["issuer_email"], "phone": o["issuer_phone"], **db.abroad()}


def order_link(c, link: dict, token_hash: str) -> bool:
    """The customer's quotation link also opens their order once they accept, so they keep one address. True while that works; a revoked one stays revoked."""
    if link["decision"] == "accepted":
        c.execute("""insert into customer_links(tenant_id, job_id, token_hash, expires_at, with_documents)
                     select tenant_id, id, %s, %s::timestamptz + interval '180 days', true from jobs where quote_id=%s and tenant_id=%s
                     on conflict (token_hash) do nothing""", (token_hash, link["decided_at"], link["quote_id"], link["tenant_id"]))
    return bool(c.execute("select 1 from customer_links where token_hash=%s and revoked_at is null and expires_at > now()", (token_hash,)).fetchone())


def order_url(c, tenant_id, job_id) -> str | None:
    """A fresh address of the customer's order page, to go out with a paper. It is the customer's own (no maker), so a link the shop makes later leaves it working."""
    base, tok = mailer.base_url(), secrets.token_urlsafe(24)
    if base:
        c.execute("insert into customer_links(tenant_id, job_id, token_hash, expires_at, with_documents) values (%s,%s,%s, now() + interval '180 days', true)", (tenant_id, job_id, auth.token_hash(tok)))
    return f"{base}/#/o/{tok}" if base else None


def order_pay(c, tenant_id, job_id) -> dict | None:
    """What is due now and how to pay it: the deposit until it is paid, then the rest once there is an invoice. None = nothing is asked for."""
    from . import chain, payment_qr  # local: large modules this one otherwise does not need
    ctx = SimpleNamespace(conn=c, tenant_id=tenant_id)
    total, paid = chain._total(ctx, chain._job(ctx, job_id)), chain._net(c, job_id)[0]
    docs = {d["kind"]: d for d in c.execute("select kind, extra from deal_docs where job_id=%s and tenant_id=%s and kind in ('proforma','invoice') and status <> 'void'", (job_id, tenant_id)).fetchall()}
    if total is None or not docs:
        return None
    what = "balance" if "invoice" in docs else "deposit"
    due = total - paid if what == "balance" else min(total, Decimal(str(docs["proforma"]["extra"].get("deposit_amount") or 0))) - paid
    if due <= 0:
        return None
    try:
        q = payment_qr.order_qr(ctx, job_id, due)
        qr = {k: q[k] for k in ("svg", "amount_in_qr", "merchant", "bank")}
    except ApiError:
        qr = None  # no QR saved, or one that cannot carry the amount: the bank details are still there
    ref = c.execute("select doc_no from deal_docs where job_id=%s and tenant_id=%s and kind=%s and status <> 'void'", (job_id, tenant_id, "invoice" if what == "balance" else "proforma")).fetchone()["doc_no"]
    online = c.execute("select url from deposit_links where job_id=%s and tenant_id=%s and status='open' and amount=%s order by created_at desc limit 1", (job_id, tenant_id, due)).fetchone()
    return {"what": what, "amount": due, "reference": ref, "qr": qr, "online": online and online["url"], "bank_details": quote_doc.org(c, tenant_id)["bank_details"]}


def order_money(c, tenant_id, job_id) -> dict:
    """Only for a link made with documents: the quote and the issued documents (totals are the customer's own), and what is left to pay."""
    from . import chain  # local: chain is a large module this one otherwise does not need
    ctx = SimpleNamespace(conn=c, tenant_id=tenant_id)
    j = c.execute("""select j.quote_id, d.doc_no as quote_no from jobs j left join documents d on d.id=j.quote_id
                     where j.id=%s and j.tenant_id=%s""", (job_id, tenant_id)).fetchone()
    total, paid = chain._total(ctx, chain._job(ctx, job_id)), chain._net(c, job_id)[0]
    docs = [{"id": j["quote_id"], "kind": "quotation", "doc_no": j["quote_no"], "total": None}] if j["quote_id"] else []
    docs += c.execute("select id, kind, doc_no, total from deal_docs where job_id=%s and tenant_id=%s and status <> 'void' order by issued_at",
                      (job_id, tenant_id)).fetchall()
    return {"documents": docs, "total": total, "paid": paid, "balance": None if total is None else total - paid}


@r.get("/public/order/{token}/documents/{doc_id}/pdf")
def public_order_pdf(token: str, doc_id: UUID, request: Request):
    from .chain import deal_doc_model  # local: chain is a large module this one otherwise does not need
    with _public(request, token, "job_id") as (c, link):
        if not link["with_documents"]:
            raise ApiError(404, "not_found", "This link is not valid.")
        tid = link["tenant_id"]
        d = c.execute("select * from deal_docs where id=%s and job_id=%s and tenant_id=%s and status <> 'void'", (doc_id, link["ref"], tid)).fetchone()
        if d:
            lang = c.execute("select doc_language from tenants where id=%s", (tid,)).fetchone()["doc_language"]
            pdf, no = quote_pdf.render(d["kind"], deal_doc_model(SimpleNamespace(conn=c, tenant_id=tid), d), d["layout_snapshot"], lang), d["doc_no"]
        elif c.execute("select 1 from jobs where id=%s and quote_id=%s and tenant_id=%s", (link["ref"], doc_id, tid)).fetchone():
            m = quote_doc.load(c, doc_id, convert=True)
            pdf, no = quote_pdf.render_model(m), m["doc_no"]
        else:
            raise ApiError(404, "not_found", "document not found")
    name = re.sub(r"[^A-Za-z0-9_-]", "_", no or "document")
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'})


@r.get("/contacts/{pid}/account-link")
def account_link(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    return _link_status(ctx, "party_id", pid)


@r.post("/contacts/{pid}/account-link")
def new_account_link(pid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    return _new_link(ctx, request, "party_id", pid, "c", "parties")


@r.delete("/contacts/{pid}/account-link")
def drop_account_link(pid: UUID, ctx: Ctx = Depends(write_ctx)):
    return _drop_link(ctx, "party_id", pid, "parties")


@r.get("/reorder-requests")
def reorder_requests(ctx: Ctx = Depends(read_ctx)):
    """Drafts customers asked for that nobody has acted on yet."""
    require_perm(ctx, "manage_contacts")
    return reply(ctx, ctx.conn.execute("""select d.id, d.doc_no, d.created_at, p.name as customer, o.doc_no as copy_of from documents d
                                          join parties p on p.id=d.party_id join documents o on o.id=d.reorder_of
                                          where d.tenant_id=%s and d.status='draft' order by d.created_at limit 100""", (ctx.tenant_id,)).fetchall())


# an order of this customer: the quote's party, or the one typed on a hand-made job
THEIRS = """from jobs j left join documents d on d.id=j.quote_id
            where j.tenant_id=%(t)s and coalesce(d.party_id, j.party_id)=%(p)s"""


@r.get("/public/account/{token}")
def public_account(token: str, request: Request):
    with _public(request, token, "party_id") as (c, link):
        who = {"t": link["tenant_id"], "p": link["ref"]}
        name = c.execute("select name from parties where id=%s and tenant_id=%s", (link["ref"], link["tenant_id"])).fetchone()["name"]
        orders = c.execute(f"""select j.id, coalesce(d.doc_no, j.title) as label, j.status, (j.created_at at time zone current_setting('TimeZone'))::date as ordered_on,
                                 j.quote_id is not null as can_reorder,
                                 exists (select 1 from documents n where n.reorder_of=j.quote_id and n.status='draft') as requested,
                                 (select string_agg(l.description, ', ' order by l.line_no) from document_lines l where l.document_id=j.quote_id and not l.is_header) as items
                               {THEIRS} order by j.created_at desc limit 50""", who).fetchall()
        invoices = c.execute(f"""select i.doc_no, i.total, (i.issued_at at time zone current_setting('TimeZone'))::date as issued_on from deal_docs i
                                 where i.tenant_id=%(t)s and i.kind='invoice' and i.status <> 'void' and i.job_id in (select j.id {THEIRS})
                                 order by i.issued_at desc limit 50""", who).fetchall()
        rules, n = _rules(c, link["tenant_id"]), balance(c, link["tenant_id"], link["ref"])
        level, face = _level(c, link["tenant_id"], link["ref"], rules), shop_face(c, link["tenant_id"])
    return JR({"business": link["business"], "shop": face, "name": name, "orders": orders, "invoices": invoices,
               "points": {"balance": n, "worth": _worth(n, rules), "min_redeem": rules["min_redeem"],  # the rest only when the business set it
                          **({"level": level} if level else {}), **({"rewards": rules["rewards"]} if rules["rewards"] else {}),
                          **({"expiry_months": rules["expiry_months"]} if rules["expiry_months"] else {})} if rules["enabled"] else None})


@r.post("/public/account/{token}/orders/{job_id}/reorder")
def reorder(token: str, job_id: UUID, request: Request):
    """"The same again": a draft copy of that quote at the prices agreed then (cost basis copied, so the stale-cost check still works).
    Nothing is priced by a model, approved or sent; the owner decides."""
    with _public(request, token, "party_id", write=True) as (c, link):
        tid = link["tenant_id"]
        c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"reorder:{job_id}",))  # two taps make one draft
        old = c.execute(f"select j.quote_id {THEIRS} and j.id=%(j)s and j.quote_id is not null", {"t": tid, "p": link["ref"], "j": job_id}).fetchone()
        if not old:
            raise ApiError(404, "not_found", "no such order")
        old = old["quote_id"]
        if c.execute("select 1 from documents where reorder_of=%s and tenant_id=%s and status='draft'", (old, tid)).fetchone():
            return JR({"ok": True})
        t = c.execute("select quote_validity_days from tenants where id=%s", (tid,)).fetchone()
        new = c.execute("""insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,source_channel,
                                                 payment_terms,terms_text,lead_time_days,deposit_pct,tax_inclusive,reorder_of)
                           select tenant_id,direction,kind,party_id,%s,'draft',%s,currency,'web',payment_terms,terms_text,lead_time_days,deposit_pct,tax_inclusive,id
                           from documents where id=%s returning id""",
                        (numbering.next_no(c, tid, "quote"), pipeline.today_my() + timedelta(days=t["quote_validity_days"]), old)).fetchone()["id"]
        for line in c.execute("select id from document_lines where document_id=%s order by line_no", (old,)).fetchall():
            lid = c.execute("""insert into document_lines(document_id,line_no,description,item_key,qty,uom,unit_price,price_source,discount_pct,tax_rate,
                                                          section,is_header,is_provisional,attrs,other_cost_per_unit)
                               select %s,line_no,description,item_key,qty,uom,unit_price,price_source,discount_pct,tax_rate,section,is_header,is_provisional,
                                      attrs,other_cost_per_unit from document_lines where id=%s returning id""", (new, line["id"])).fetchone()["id"]
            c.execute("""insert into line_cost_basis(out_line_id,cost_item_id,qty_consumed,cost_snapshot)
                         select %s,cost_item_id,qty_consumed,cost_snapshot from line_cost_basis where out_line_id=%s""", (lid, line["id"]))
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'customer:link','documents',%s,'reorder asked for by the customer')", (tid, new))
    return JR({"ok": True}, status_code=201)


# ---------- appointments ----------
def _booking(ctx: Ctx) -> dict:
    token = ctx.conn.execute("select booking_token from tenants where id=%s", (ctx.tenant_id,)).fetchone()["booking_token"]
    slots = ctx.conn.execute("""select id, starts_at, minutes, name, phone, email, note, booked_at from booking_slots
                                where tenant_id=%s and starts_at > now() - interval '1 day' order by starts_at limit 500""", (ctx.tenant_id,)).fetchall()
    return {"enabled": bool(token), "path": f"/#/b/{token}" if token else None, "slots": slots}


@r.get("/booking")
def booking(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    return reply(ctx, _booking(ctx))


class Switch(BaseModel, extra="forbid"):
    enabled: bool


@r.put("/settings/booking")
def set_booking(body: Switch, ctx: Ctx = Depends(write_ctx)):
    """Off clears the address; on again makes a new one."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set booking_token = case when %s then coalesce(booking_token, %s) end where id=%s",
                     (body.enabled, secrets.token_urlsafe(16), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"online booking switched {'on' if body.enabled else 'off'}")
    return reply(ctx, _booking(ctx))


class SlotsIn(BaseModel, extra="forbid"):
    starts_at: datetime  # the business's own time when no offset is given
    minutes: int = Field(ge=5, le=480)
    weeks: int = Field(1, ge=1, le=12)  # the same time every week


@r.post("/booking/slots")
def add_slots(body: SlotsIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    first = body.starts_at if body.starts_at.tzinfo else body.starts_at.replace(tzinfo=db.tz())
    now = datetime.now(timezone.utc)
    if not now < first < now + timedelta(days=365):
        raise ApiError(422, "bad_time", "pick a time within the next year")
    added = 0
    for n in range(body.weeks):
        added += ctx.conn.execute("insert into booking_slots(tenant_id,starts_at,minutes) values (%s,%s,%s) on conflict (tenant_id,starts_at) do nothing",
                                  (ctx.tenant_id, first + timedelta(weeks=n), body.minutes)).rowcount
    audit(ctx, "tenants", ctx.tenant_id, f"{added} booking time(s) opened")
    return reply(ctx, {"added": added}, 201)


@r.post("/booking/slots/{slot_id}/free")
def free_slot(slot_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Cancel the booking; the time is open again. Nobody is told by LARIS."""
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("update booking_slots set name=null, phone=null, email=null, note=null, booked_at=null where id=%s and tenant_id=%s returning id",
                            (slot_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "tenants", ctx.tenant_id, "a booking was cancelled")
    return reply(ctx, {"ok": True})


@r.delete("/booking/slots/{slot_id}")
def remove_slot(slot_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("delete from booking_slots where id=%s and tenant_id=%s returning id", (slot_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    return reply(ctx, {"removed": True})


@contextmanager
def _by_slug(request: Request, col: str, token: str, write: bool = False):
    """A business's own public address (booking, storefront): nothing behind it belongs to any one customer."""
    ip = auth.client_ip(request)
    throttle(f"slug{'w' if write else ''}:{ip}", 10 if write else 60, 3600 if write else 600, "Too many requests. Try again later.")
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        find = "select id, coalesce(display_name, name) as business, web_form_token from tenants where "
        t = c.execute(find + f"{col}=%s", (token,)).fetchone() if len(token) <= 64 else None
        if not t and col == "shop_token" and len(token) <= 64:  # the chosen address works only while the storefront is on
            t = c.execute(find + "shop_slug=%s and shop_token is not null", (token,)).fetchone()
        if not t:
            raise ApiError(404, "not_found", "This page is not available.")
        db.enter(c, t["id"])
        yield c, t


FREE = "select id, starts_at, minutes from booking_slots where tenant_id=%s and booked_at is null and starts_at > now() order by starts_at limit 200"


@r.get("/public/book/{token}")
def public_slots(token: str, request: Request):
    with _by_slug(request, "booking_token", token) as (c, t):
        return JR({"business": t["business"], **db.abroad(), "slots": c.execute(FREE, (t["id"],)).fetchall()})


class Book(BaseModel, extra="forbid"):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field("", max_length=20)
    email: str = Field("", max_length=254)
    note: str = Field("", max_length=500)


@r.post("/public/book/{token}/{slot_id}")
def public_book(token: str, slot_id: UUID, body: Book, request: Request):
    name, phone, email = " ".join(body.name.split()), body.phone.strip(), body.email.strip().lower()
    if len(name) < 2:
        raise ApiError(422, "bad_name", "Type your name.")
    if not (phone or email) or phone and not PHONE.fullmatch(phone) or email and not EMAIL.fullmatch(email):
        raise ApiError(422, "bad_contact", "Give a phone number or an email address we can reach you on.")
    with _by_slug(request, "booking_token", token, write=True) as (c, t):
        throttle(f"bookshop:{t['id']}", 100, 86400, "Booking is busy today. Please contact the business directly.")
        c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"book:{t['id']}",))
        if c.execute("""select count(*) as n from booking_slots where tenant_id=%s and starts_at > now()
                        and (phone=nullif(%s,'') or email=nullif(%s,''))""", (t["id"], phone, email)).fetchone()["n"] >= 2:
            raise ApiError(409, "already_booked", "You already have bookings coming up. Contact the business to change them.")
        if not c.execute("""update booking_slots set name=%s, phone=nullif(%s,''), email=nullif(%s,''), note=nullif(%s,''), booked_at=now()
                            where id=%s and tenant_id=%s and booked_at is null and starts_at > now() returning id""",
                         (name, phone, email, body.note.strip(), slot_id, t["id"])).fetchone():
            raise ApiError(409, "taken", "That time has just been taken. Pick another.")
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'public:web','tenants',%s,'an appointment was booked online')", (t["id"], t["id"]))
    return JR({"ok": True}, status_code=201)


# ---------- review request after delivery: sent once per order, only while the owner's switch is on ----------
ASK = {"en": "Thank you for your order from {b}. If you have a minute, please leave us a review: {u}",
       "ms": "Terima kasih atas pesanan anda daripada {b}. Jika ada masa, sila tinggalkan ulasan: {u}",
       "zh": "感谢您向 {b} 下单。如有空，请给我们留个评价：{u}",
       "ta": "{b} இல் ஆர்டர் செய்ததற்கு நன்றி. நேரமிருந்தால் ஒரு மதிப்புரை எழுதுங்கள்: {u}"}


def _review(ctx: Ctx) -> dict:
    t = ctx.conn.execute("select review_url as url, review_since is not null as enabled from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    n = ctx.conn.execute("""select count(*) filter (where status='sent') as sent, count(*) filter (where status<>'sent') as missed,
                                   max(created_at) filter (where status='sent') as last_at from review_requests where tenant_id=%s""", (ctx.tenant_id,)).fetchone()
    b = ctx.conn.execute("select coalesce(display_name, name) as b, doc_language as l from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return {**t, **n, "message": ASK.get(b["l"], ASK["en"]).format(b=b["b"], u="{u}")}  # what the customer reads; {u} is where the address goes


@r.get("/settings/review-request")
def get_review(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _review(ctx))


class ReviewIn(BaseModel, extra="forbid"):
    enabled: bool
    url: str | None = Field(None, max_length=300, pattern=r"^https://\S+$")


@r.put("/settings/review-request")
def put_review(body: ReviewIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if body.enabled and not body.url:
        raise ApiError(422, "url_needed", "give the address of your review page first")
    ctx.conn.execute("update tenants set review_url=%s, review_since = case when %s then coalesce(review_since, now()) end where id=%s",
                     (body.url, body.enabled, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"review requests turned {'on' if body.enabled else 'off'}")
    return reply(ctx, _review(ctx))


def ask_reviews(c, tid, svc=None) -> int:
    """Scheduler step. Orders that are done, with a delivery signed since the switch went on and no problem reported on any: Telegram, else email.
    A customer is asked once, not after every order. A failed send is not repeated (better no request than two). Returns the number sent."""
    from .. import scheduler, tgbots
    from .. import license as lic
    from .deposits import _target
    from .deps import Services
    t = c.execute("select coalesce(display_name, name) as b, review_url, review_since, doc_language from tenants where id=%s", (tid,)).fetchone()
    if not t or not t["review_since"] or not t["review_url"] or lic.status(c, tid)["read_only"]:
        return 0
    if not scheduler.followup_hours_ok(datetime.now(db.tz())):
        return 0
    jobs = c.execute("""select j.id, p.id as party, p.email from jobs j left join documents q on q.id=j.quote_id left join parties p on p.id=coalesce(q.party_id, j.party_id)
                        where j.tenant_id=%s and j.status='done' and not exists (select 1 from review_requests x where x.job_id=j.id)
                          and exists (select 1 from deal_docs d join delivery_signatures s on s.deal_doc_id=d.id
                                      where d.job_id=j.id and s.signed_at >= %s)
                          and not exists (select 1 from deal_docs d join delivery_signatures s on s.deal_doc_id=d.id where d.job_id=j.id and s.problems_note is not null)
                          and not exists (select 1 from review_requests x join jobs o on o.id=x.job_id left join documents oq on oq.id=o.quote_id
                                          where x.tenant_id=j.tenant_id and x.status='sent' and coalesce(oq.party_id, o.party_id)=p.id)
                        order by j.id limit 20""", (tid, t["review_since"])).fetchall()
    svc, sent, asked = svc or Services(), 0, set()
    text = ASK.get(t["doc_language"], ASK["en"]).format(b=t["b"], u=t["review_url"])
    for j in jobs:
        if j["party"] in asked:  # two orders of one customer in this round
            continue
        tgt, channel, ok = _target(c, j["id"]), None, False
        try:
            if tgt["telegram"]:
                channel = "telegram"
                svc.send("telegram", tgt["telegram"], text, tgbots.via(c, tid, "telegram", tgt["pn"]))
                ok = True
            elif j["email"]:
                channel = "email"
                ok = bool(scheduler.send_mail(j["email"], t["b"], text, category="review_request"))
        except Exception as e:  # never the exception text: it can carry a URL with a token
            log.warning("review request not sent: %s", type(e).__name__)
        c.execute("insert into review_requests(job_id,tenant_id,channel,status) values (%s,%s,%s,%s) on conflict (job_id) do nothing",
                  (j["id"], tid, channel, "sent" if ok else "failed" if channel else "skipped"))
        sent += ok
        if ok:
            asked.add(j["party"])
    return sent


# ---------- loyalty points: earned by the database on payments (db/batch_c.sql), redeemed and corrected here ----------
RULES = ("loyalty_on as enabled, loyalty_points_per_rm as points_per_rm, loyalty_rm_per_point as rm_per_point, loyalty_min_redeem as min_redeem,"
         " loyalty_points_per_order as points_per_order, loyalty_expiry_months as expiry_months, loyalty_bonus as bonus, loyalty_levels as levels, loyalty_rewards as rewards")


def _rules(c, tid) -> dict:
    return c.execute(f"select {RULES} from tenants where id=%s", (tid,)).fetchone()


def _expire(c, tid, pid) -> None:
    """Write off what is left of each earning past its expiry, soonest first: points spent or already expired count against the oldest.
    ponytail: after the owner changes the expiry period this can only err in the customer's favour; per-lot tracking of every spend if that matters."""
    lots = """select m.id, m.points + coalesce(rv.points, 0) as net, exists(select 1 from loyalty_moves x where x.lot_id = m.id) as done
              from loyalty_moves m
              cross join lateral (select sum(x.points) as points from payments p join loyalty_moves x on x.payment_id = p.id
                                  where p.reverses_payment_id = m.payment_id and p.tenant_id = m.tenant_id) rv  -- undone, or given back in parts
              where m.tenant_id=%s and m.party_id=%s and m.kind='earn' and m.expires_at <= now() order by m.expires_at, m.created_at, m.id"""
    if all(x["done"] for x in c.execute(lots, (tid, pid)).fetchall()):
        return
    c.execute("select 1 from parties where id=%s and tenant_id=%s for update", (pid, tid))
    used = -int(c.execute("""select coalesce(sum(points), 0) as n from loyalty_moves where tenant_id=%s and party_id=%s
                             and (kind in ('redeem','expire') or kind='adjust' and points < 0)""", (tid, pid)).fetchone()["n"])
    expired = 0
    for lot in c.execute(lots, (tid, pid)).fetchall():
        expired += int(lot["net"])
        gone = 0 if lot["done"] else min(int(lot["net"]), expired - used)
        if gone > 0:
            c.execute("""insert into loyalty_moves(tenant_id,party_id,points,kind,lot_id) values (%s,%s,%s,'expire',%s)
                         on conflict (lot_id) where lot_id is not null do nothing""", (tid, pid, -gone, lot["id"]))
            used += gone


def _level(c, tid, pid, rules: dict) -> str | None:
    n = c.execute("select loyalty_lifetime(%s,%s) as n", (tid, pid)).fetchone()["n"]
    return max((x for x in rules["levels"] if x["from_points"] <= n), key=lambda x: x["from_points"], default={}).get("name")


def balance(c, tid, pid) -> int:
    _expire(c, tid, pid)
    return int(c.execute("select coalesce(sum(points), 0) as n from loyalty_moves where tenant_id=%s and party_id=%s", (tid, pid)).fetchone()["n"])


def _worth(points: int, rules: dict) -> Decimal:
    return (max(points, 0) * rules["rm_per_point"]).quantize(Decimal("0.01"), ROUND_DOWN)


@r.get("/settings/loyalty")
def get_loyalty_rules(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _rules(ctx.conn, ctx.tenant_id))


class Bonus(BaseModel, extra="forbid"):
    item_key: str = Field(min_length=1, max_length=120)
    points: int = Field(ge=1, le=10**6)


class Level(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=40)
    from_points: int = Field(ge=0, le=10**9)  # points earned all along
    multiplier: Decimal = Field(ge=1, le=10, max_digits=4, decimal_places=2)


class Reward(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=120)
    points: int = Field(ge=1, le=10**9)


class RulesIn(BaseModel, extra="forbid"):
    enabled: bool
    points_per_rm: Decimal = Field(ge=0, le=1000, max_digits=8, decimal_places=2)
    # left out = unchanged
    points_per_order: int = Field(0, ge=0, le=10**6)
    expiry_months: int | None = Field(None, ge=1, le=120)  # null = points never expire
    bonus: list[Bonus] = Field(default_factory=list, max_length=50)
    levels: list[Level] = Field(default_factory=list, max_length=10)
    rewards: list[Reward] = Field(default_factory=list, max_length=50)
    rm_per_point: Decimal = Field(gt=0, le=100, max_digits=8, decimal_places=4)
    min_redeem: int = Field(ge=1, le=10**9)


@r.put("/settings/loyalty")
def put_loyalty_rules(body: RulesIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    sent = body.model_fields_set
    for name, keys in (("bonus", [x.item_key.strip().lower() for x in body.bonus]), ("levels", [x.from_points for x in body.levels]),
                       ("rewards", [x.name.strip().lower() for x in body.rewards])):
        if len(set(keys)) != len(keys):
            raise ApiError(422, "repeated_row", f"{name}: the same row is listed twice")
    sets = {"loyalty_on": body.enabled, "loyalty_points_per_rm": body.points_per_rm, "loyalty_rm_per_point": body.rm_per_point,
            "loyalty_min_redeem": body.min_redeem}
    for k in ("points_per_order", "expiry_months"):
        if k in sent:
            sets[f"loyalty_{k}"] = getattr(body, k)
    for k in ("bonus", "levels", "rewards"):
        if k in sent:
            sets[f"loyalty_{k}"] = Jsonb([x.model_dump(mode="json") for x in getattr(body, k)])  # Decimal goes in as text
    ctx.conn.execute("update tenants set " + ", ".join(f"{k}=%({k})s" for k in sets) + " where id=%(t)s", {**sets, "t": ctx.tenant_id})
    audit(ctx, "tenants", ctx.tenant_id, f"loyalty points turned {'on' if body.enabled else 'off'} or rules changed")
    return reply(ctx, _rules(ctx.conn, ctx.tenant_id))


@r.get("/contacts/{pid}/loyalty")
def loyalty(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    _target(ctx, "party_id", pid)
    rules, n = _rules(ctx.conn, ctx.tenant_id), balance(ctx.conn, ctx.tenant_id, pid)
    level = _level(ctx.conn, ctx.tenant_id, pid, rules)
    moves = ctx.conn.execute("""select points, kind, note, created_at, expires_at from loyalty_moves where tenant_id=%s and party_id=%s
                                order by created_at desc limit 100""", (ctx.tenant_id, pid)).fetchall()
    return reply(ctx, {**rules, "balance": n, "worth": _worth(n, rules), "level": level, "moves": moves})


class PointsIn(BaseModel, extra="forbid"):
    points: int = Field(ge=-10**9, le=10**9)
    note: str = Field(min_length=1, max_length=200)


def _move(ctx: Ctx, pid: UUID, points: int, kind: str, note: str) -> int:
    """Lock the customer first, so two redemptions cannot spend the same points."""
    if not ctx.conn.execute("select 1 from parties where id=%s and tenant_id=%s and role='customer' for update", (pid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    n = balance(ctx.conn, ctx.tenant_id, pid) + points
    if n < 0:
        raise ApiError(409, "not_enough", "the customer does not have that many points")
    ctx.conn.execute("insert into loyalty_moves(tenant_id,party_id,points,kind,note,created_by) values (%s,%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, pid, points, kind, note.strip(), ctx.user_id))
    audit(ctx, "parties", pid, f"loyalty points {kind}: {points}")
    return n


class RedeemIn(BaseModel, extra="forbid"):
    points: int | None = Field(None, ge=1, le=10**9)  # an amount of points, or
    reward: str | None = Field(None, max_length=120)  # one from the rewards list, at its own price
    note: str = Field("", max_length=200)


@r.post("/contacts/{pid}/loyalty/redeem")
def redeem(pid: UUID, body: RedeemIn, ctx: Ctx = Depends(write_ctx)):
    """Takes the points and says what they are worth. The discount itself is given by a person on the quote or a credit note."""
    require_perm(ctx, "record_payments")
    rules = _rules(ctx.conn, ctx.tenant_id)
    if not rules["enabled"]:
        raise ApiError(409, "loyalty_off", "loyalty points are switched off")
    note = body.note.strip()
    if (body.points is None) == (body.reward is None):
        raise ApiError(422, "points_or_reward", "give either the points or a reward")
    if body.reward is not None:
        reward = next((x for x in rules["rewards"] if x["name"] == body.reward), None)
        if not reward:
            raise ApiError(404, "no_reward", "that reward is not on the list")
        points, note = reward["points"], f"{reward['name']} {note}".strip()[:200]  # the name stays in the ledger even if the list changes
    else:
        points = body.points
        if points < rules["min_redeem"]:
            raise ApiError(422, "below_minimum", f"redeem at least {rules['min_redeem']} points")
        if not note:
            raise ApiError(422, "note_needed", "say what the points were redeemed for")
    return reply(ctx, {"balance": _move(ctx, pid, -points, "redeem", note), "worth": _worth(points, rules)}, 201)


@r.post("/contacts/{pid}/loyalty/adjust")
def adjust(pid: UUID, body: PointsIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not body.points:
        raise ApiError(422, "no_points", "type the points to add or take away")
    return reply(ctx, {"balance": _move(ctx, pid, body.points, "adjust", body.note)}, 201)


# ---------- storefront: only products the owner opted in; never a price (a catalog price is often the supplier's), labels or SKU ----------
SHOWN = "i.in_shop and i.status='confirmed'"


SHOP_ITEMS = f"""select i.id, i.listing_id, i.description, i.sizes, i.category, (i.cutout is not null or length(i.crop) > 0) as picture, i.cutout is not null as cut
                 from listing_items i where i.tenant_id=%s and {SHOWN} order by i.category nulls last, i.description limit 200"""


def _shop(ctx: Ctx) -> dict:
    t = ctx.conn.execute("""select shop_token, shop_slug, shop_banner, shop_page, web_form_token is not null as web_form, coalesce(display_name, name) as business,
                            logo_data_url, issuer_phone, issuer_email, address from tenants where id=%s""", (ctx.tenant_id,)).fetchone()
    n = ctx.conn.execute(f"select count(*) as n from listing_items i where i.tenant_id=%s and {SHOWN}", (ctx.tenant_id,)).fetchone()["n"]
    items = ctx.conn.execute(SHOP_ITEMS, (ctx.tenant_id,)).fetchall()
    cats = sorted({x["category"] for x in items if x["category"]})
    contact = {"phone": t["issuer_phone"] or "", "email": t["issuer_email"] or "", "address": (t["address"] or "")[:300], "hours": ""}
    if not re.fullmatch(SHOP_PHONE, contact["phone"]):  # the settings take any text; the page builds links from this one
        contact["phone"] = ""
    path = f"/#/shop/{t['shop_slug'] or t['shop_token']}" if t["shop_token"] else None
    return {"enabled": bool(t["shop_token"]), "path": path, "items": n, "web_form": t["web_form"],
            "slug": t["shop_slug"], "banner": t["shop_banner"], "page": {**NO_PAGE, **(t["shop_page"] or {})}, "categories": cats,
            "business": t["business"], "logo_url": t["logo_data_url"], "contact": contact,
            "designs": shop_design.DESIGNS, "templates": shop_design.templates(contact),
            "qr": duitnow.svg(f"{mailer.base_url()}{path}") if path and mailer.base_url() else None,
            "products": [{"id": x["id"], "description": x["description"], "sizes": x["sizes"], "category": x["category"],
                          "image": f"/api/listings/{x['listing_id']}/items/{x['id']}/{'cutout' if x['cut'] else 'crop'}" if x["picture"] else None} for x in items]}


@r.get("/shop")
def shop(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _shop(ctx))


@r.put("/settings/shop")
def set_shop(body: Switch, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set shop_token = case when %s then coalesce(shop_token, %s) end where id=%s",
                     (body.enabled, secrets.token_urlsafe(16), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"public storefront switched {'on' if body.enabled else 'off'}")
    return reply(ctx, _shop(ctx))


# ---- the page builder: data only. Text is shown as text, block types and colour format are fixed, the picture is sniffed and capped ----
NO_PAGE = {"show_logo": False, "colors": None, "blocks": [], "tagline": "", "notice": "", "search": True, "look": shop_design.LOOK}
MAX_BANNER = 500_000
MAX_PICTURE, PICTURE_SIDE, MAX_PICTURES = 6_000_000, 1600, 60
SHOP_PHONE = r"^(\+?[0-9 ()-]{6,30})?$"
Colour = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


class Colours(BaseModel, extra="forbid"):
    background: Colour
    text: Colour
    accent: Colour  # buttons: this colour behind background-coloured words


class Heading(BaseModel, extra="forbid"):
    type: Literal["heading"]
    text: str = Field(min_length=1, max_length=120)


class Para(BaseModel, extra="forbid"):
    type: Literal["text"]
    text: str = Field(min_length=1, max_length=2000)


class BannerBlock(BaseModel, extra="forbid"):
    type: Literal["banner"]


class Products(BaseModel, extra="forbid"):
    type: Literal["products"]
    title: str = Field("", max_length=120)
    category: str | None = Field(None, max_length=200)  # null = every product shown on the storefront
    items: list[UUID] = Field(default_factory=list, max_length=24)  # hand-picked, in this order; empty = by category


class Picture(BaseModel, extra="forbid"):
    """One picture, alone or beside a text."""
    type: Literal["image"]
    picture: UUID
    title: str = Field("", max_length=120)
    text: str = Field("", max_length=1000)
    side: Literal["left", "right", "full"] = "left"


class Gallery(BaseModel, extra="forbid"):
    type: Literal["gallery"]
    title: str = Field("", max_length=120)
    pictures: list[UUID] = Field(min_length=1, max_length=12)


class Question(BaseModel, extra="forbid"):
    q: str = Field(min_length=1, max_length=200)
    a: str = Field(min_length=1, max_length=1000)


class Faq(BaseModel, extra="forbid"):
    type: Literal["faq"]
    title: str = Field("", max_length=120)
    items: list[Question] = Field(min_length=1, max_length=12)


class Button(BaseModel, extra="forbid"):
    """Where it goes is picked from a list; the page makes the link itself. An owner cannot type an address here."""
    type: Literal["button"]
    text: str = Field(min_length=1, max_length=60)
    action: Literal["enquire", "whatsapp", "products"]


class Contact(BaseModel, extra="forbid"):
    """How to reach the business. Only these fields; the page builds tel:, WhatsApp and mail links from them itself."""
    type: Literal["contact"]
    phone: str = Field("", max_length=30, pattern=SHOP_PHONE)
    email: str = Field("", max_length=120, pattern=r"^([^@\s?&]+@[^@\s?&]+\.[^@\s?&]+)?$")
    address: str = Field("", max_length=300)
    hours: str = Field("", max_length=120)


class Look(BaseModel, extra="forbid"):
    font: Literal["modern", "classic"] = "modern"
    corners: Literal["square", "soft", "round"] = "soft"
    products: Literal["grid", "list", "large"] = "grid"
    header: Literal["left", "centre", "cover"] = "left"


class ShopPageIn(BaseModel, extra="forbid"):
    slug: str | None = Field(pattern=r"^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$")
    show_logo: bool
    colors: Colours | None
    blocks: list[Annotated[Heading | Para | BannerBlock | Products | Contact | Picture | Gallery | Faq | Button, Field(discriminator="type")]] = Field(max_length=20)
    banner: str | None = None  # left out = keep the picture; null = remove it
    # left out = keep what is saved, so that an older app does not wipe what it does not know
    look: Look = Look()
    tagline: str = Field("", max_length=160)
    notice: str = Field("", max_length=200)
    search: bool = True


def _pictures(blocks: list) -> set[str]:
    """The ids of the uploaded pictures a page uses (blocks as saved)."""
    return {str(x) for b in blocks for x in (b.get("pictures") or [b.get("picture")]) if x}


@r.put("/settings/shop-page")
def set_shop_page(body: ShopPageIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if body.colors and min(contrast(body.colors.text, body.colors.background), contrast(body.colors.accent, body.colors.background)) < 4.5:
        raise ApiError(422, "low_contrast", "the text and button colours must each stand out from the background (contrast at least 4.5 to 1)")
    old = ctx.conn.execute("select shop_banner, shop_page from tenants where id=%s for update", (ctx.tenant_id,)).fetchone()
    banner = old["shop_banner"]
    if "banner" in body.model_fields_set:
        banner = logo_ok(body.banner, MAX_BANNER, "banner") if body.banner else None
    n = sum(b.type == "banner" for b in body.blocks)
    if n > 1 or (n and not banner):
        raise ApiError(422, "bad_banner", "add a banner picture first, and place it only once")
    if any(b.type == "button" and b.action == "whatsapp" for b in body.blocks) and not any(b.type == "contact" and b.phone for b in body.blocks):
        raise ApiError(422, "no_phone", "a WhatsApp button needs a phone number: add contact details with a phone first")
    page = {**(old["shop_page"] or {}), **body.model_dump(mode="json", exclude={"slug", "banner"} | ({"look", "tagline", "notice", "search"} - body.model_fields_set))}
    used = _pictures(page["blocks"])
    if used and ctx.conn.execute("select count(*) as n from shop_pictures where tenant_id=%s and id=any(%s::uuid[])", (ctx.tenant_id, list(used))).fetchone()["n"] != len(used):
        raise ApiError(422, "bad_picture", "a picture on the page is no longer there: add it again")
    try:
        ctx.conn.execute("update tenants set shop_slug=%s, shop_banner=%s, shop_page=%s where id=%s", (body.slug, banner, Jsonb(page), ctx.tenant_id))
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "slug_taken", "That address is already taken. Choose another.")
    # a day of grace: another device may be holding pictures for a page it has not saved yet
    ctx.conn.execute("delete from shop_pictures where tenant_id=%s and created_at < now() - interval '1 day' and not id=any(%s::uuid[])", (ctx.tenant_id, list(used)))
    audit(ctx, "tenants", ctx.tenant_id, "storefront page changed")
    return reply(ctx, _shop(ctx))


@r.post("/shop/pictures")
def add_shop_picture(file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """A picture for the page, made smaller and written again by the server: whatever else was in the file (a phone's location) is gone."""
    from PIL import Image, ImageOps
    require_owner(ctx)
    data = read_capped(file, MAX_PICTURE, "picture over 6 MB")
    if ctx.conn.execute("select count(*) as n from shop_pictures where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] >= MAX_PICTURES:
        raise ApiError(422, "too_many", f"at most {MAX_PICTURES} pictures: save the page to clear the ones you no longer use, or try again tomorrow")
    try:
        im = Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP"))
        if im.width * im.height > 40_000_000:
            raise OSError
        im = ImageOps.exif_transpose(im)
        im.thumbnail((PICTURE_SIDE, PICTURE_SIDE))
        out = io.BytesIO()
        im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(out, "WEBP", quality=80)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ApiError(415, "unsupported_media", "send a PNG, JPEG or WebP picture") from None
    if out.tell() > 1_000_000:
        raise ApiError(413, "too_large", "this picture has too much detail to keep: try a smaller one")
    row = ctx.conn.execute("insert into shop_pictures(tenant_id, data) values (%s, %s) returning id", (ctx.tenant_id, out.getvalue())).fetchone()
    audit(ctx, "shop_pictures", row["id"], "storefront picture added")
    return reply(ctx, {"id": row["id"]})


@r.get("/shop/pictures/{pic_id}")
def shop_picture(pic_id: UUID, plain: bool = False, ctx: Ctx = Depends(read_ctx)):
    """plain=1: a smaller PNG or JPEG, for the desktop app, which does not read WebP."""
    require_owner(ctx)
    x = ctx.conn.execute("select data from shop_pictures where id=%s and tenant_id=%s", (pic_id, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "no picture")
    if not plain:
        return Response(bytes(x["data"]), media_type="image/webp")
    from PIL import Image
    im, out = Image.open(io.BytesIO(x["data"])), io.BytesIO()  # written by add_shop_picture
    im.thumbnail((800, 800))
    kind = "PNG" if "A" in im.getbands() else "JPEG"
    im.save(out, kind, quality=85)
    return Response(out.getvalue(), media_type=f"image/{kind.lower()}")


class InShop(BaseModel, extra="forbid"):
    shown: bool


@r.put("/catalog/items/{item_id}/shop")
def set_in_shop(item_id: UUID, body: InShop, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("update listing_items set in_shop=%s where id=%s and tenant_id=%s and (not %s or status='confirmed') returning id",
                            (body.shown, item_id, ctx.tenant_id, body.shown)).fetchone():
        raise ApiError(404, "not_found", "no confirmed product with that id")
    audit(ctx, "listing_items", item_id, f"product {'shown on' if body.shown else 'removed from'} the storefront")
    return reply(ctx, {"in_shop": body.shown})


@r.get("/public/shop/{token}")
def public_shop(token: str, request: Request):
    with _by_slug(request, "shop_token", token) as (c, t):
        if c.execute("select 1 from shop_sites where tenant_id=%s and live", (t["id"],)).fetchone():
            return JR({"site": f"/shop/{token}/"})  # its own website is shown instead; printed QR codes keep the old address
        items = [{k: x[k] for k in ("id", "description", "sizes", "category", "picture")} for x in c.execute(SHOP_ITEMS, (t["id"],))]
        s = c.execute("select shop_page, shop_banner, logo_data_url from tenants where id=%s", (t["id"],)).fetchone()
    page = {**NO_PAGE, **(s["shop_page"] or {})}
    return JR({"business": t["business"], "items": items, "colors": page["colors"], "blocks": page["blocks"],
               **{k: page[k] for k in ("look", "tagline", "notice", "search")},
               "logo_url": s["logo_data_url"] if page["show_logo"] else None,
               "banner": s["shop_banner"] if page["look"]["header"] == "cover" or any(b["type"] == "banner" for b in page["blocks"]) else None,
               "enquiry_url": f"/api/public/enquire/{t['web_form_token']}" if t["web_form_token"] else None})


@r.get("/public/shop/{token}/picture/{pic_id}")
def public_shop_picture(token: str, pic_id: UUID, request: Request):
    """Only a picture the saved page shows, and only while the shop is open."""
    throttle(f"shopimg:{auth.client_ip(request)}", 600, 600, "Too many requests. Try again later.")
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        x = c.execute("""select p.data, t.shop_page from shop_pictures p join tenants t on t.id=p.tenant_id
                         where t.shop_token is not null and (t.shop_token=%s or t.shop_slug=%s) and p.id=%s""", (token, token, pic_id)).fetchone() if len(token) <= 64 else None
    if not x or str(pic_id) not in _pictures((x["shop_page"] or {}).get("blocks", [])):
        raise ApiError(404, "not_found", "no picture")
    return Response(bytes(x["data"]), media_type="image/webp", headers={"Cache-Control": "public, max-age=3600"})


@r.get("/public/shop/{token}/image/{item_id}")
def public_shop_image(token: str, item_id: UUID, request: Request):
    throttle(f"shopimg:{auth.client_ip(request)}", 600, 600, "Too many requests. Try again later.")
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        x = c.execute(f"""select i.cutout, i.crop, i.crop_mime from listing_items i join tenants t on t.id=i.tenant_id
                          where t.shop_token is not null and (t.shop_token=%s or t.shop_slug=%s) and i.id=%s and {SHOWN}""", (token, token, item_id)).fetchone() if len(token) <= 64 else None
    if not x or not (x["cutout"] or x["crop"]):
        raise ApiError(404, "not_found", "no picture")
    return Response(bytes(x["cutout"] or x["crop"]), media_type="image/png" if x["cutout"] else x["crop_mime"])
