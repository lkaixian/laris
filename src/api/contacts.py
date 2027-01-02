"""Contact book: customers, suppliers and contractors with their details and document history."""
from datetime import timedelta
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from .. import pipeline, readiness
from ..errors import ApiError
from ..safe import safe
from .deps import Depends, Ctx, audit, guarded, read_ctx, reply, require_perm, write_ctx
from .routes import SUMMARY, summary

r = APIRouter(prefix="/api")
ROLE = Literal["customer", "supplier", "contractor"]
FIELDS = ("name", "contact", "email", "attention", "ssm_no", "sst_no", "address", "notes", "referred_by")

# The same text the search bar matches on.
MATCH = """(p.name ilike %(q)s or p.contact ilike %(q)s or p.email ilike %(q)s or p.attention ilike %(q)s
            or p.ssm_no ilike %(q)s or p.address ilike %(q)s or p.notes ilike %(q)s)"""


def like(q: str) -> str:
    return "%" + q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def list_contacts(ctx: Ctx, q: str = "", role: str | None = None, limit: int = 200):
    value = """(select coalesce(sum(round(l.qty * l.unit_price * (1 - coalesce(l.discount_pct, 0) / 100), 2)), 0)
                from documents d join document_lines l on l.document_id = d.id and not l.is_header
                where d.party_id = p.id and d.status not in ('cancelled', 'superseded', 'rejected'))""" if ctx.costs else "null"
    return ctx.conn.execute(
        f"""select p.id, p.role, p.name, p.contact, p.phone, p.tg_username, p.email, p.attention, p.ssm_no, p.address, p.notes,
                   (select count(*) from documents d where d.party_id = p.id) as documents,
                   (select max(d.created_at) from documents d where d.party_id = p.id) as last_activity,
                   {value} as value
            from parties p where p.tenant_id = %(t)s and (%(role)s::text is null or p.role::text = %(role)s)
              and (not %(has_q)s or {MATCH})
            order by p.role, p.name limit %(n)s""",
        {"t": ctx.tenant_id, "role": role, "has_q": bool(q.strip()), "q": like(q), "n": limit}).fetchall()


@r.get("/contacts")
def contacts(q: str = Query("", max_length=100), role: ROLE | None = None, ctx: Ctx = Depends(read_ctx)):
    return reply(ctx, list_contacts(ctx, q, role))


@r.get("/contacts/{pid}")
def contact(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    row = next(iter(x for x in list_contacts(ctx, limit=100000) if x["id"] == pid), None)
    if not row:
        raise ApiError(404, "not_found", "contact not found")
    p = ctx.conn.execute("select sst_no, tin, postcode, city, state_code, referred_by from parties where id=%s", (pid,)).fetchone()
    docs = ctx.conn.execute(SUMMARY + " where d.party_id=%s and d.tenant_id=%s order by d.created_at desc limit 50",
                            (pid, ctx.tenant_id)).fetchall()
    out = {**row, **p, "recent_documents": [summary(ctx, d) for d in docs]}
    if ctx.costs and row["role"] == "supplier":  # what this supplier currently charges us
        out["current_costs"] = ctx.conn.execute(
            """select item_key, uom, unit_cost, effective_date from cost_items
               where tenant_id=%s and supplier_id=%s and superseded_by is null order by item_key""", (ctx.tenant_id, pid)).fetchall()
    return reply(ctx, out)


class ContactIn(BaseModel, extra="forbid"):
    role: ROLE
    name: str = Field(min_length=1, max_length=120)
    contact: str | None = Field(None, max_length=60)  # chat number or id (WhatsApp / Telegram)
    email: str | None = Field(None, max_length=120)
    attention: str | None = Field(None, max_length=120)
    ssm_no: str | None = Field(None, max_length=40)
    sst_no: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    notes: str | None = Field(None, max_length=2000)
    referred_by: str | None = Field(None, max_length=120)


class ContactEdit(BaseModel, extra="forbid"):
    name: str | None = Field(None, min_length=1, max_length=120)
    contact: str | None = Field(None, max_length=60)
    email: str | None = Field(None, max_length=120)
    attention: str | None = Field(None, max_length=120)
    ssm_no: str | None = Field(None, max_length=40)
    sst_no: str | None = Field(None, max_length=40)
    address: str | None = Field(None, max_length=400)
    notes: str | None = Field(None, max_length=2000)
    referred_by: str | None = Field(None, max_length=120)


@r.post("/contacts")
def create_contact(body: ContactIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if body.role == "supplier":
        require_perm(ctx, "edit_supplier_contacts")  # a new supplier sets where its chat is routed
    d = body.model_dump()
    try:
        pid = ctx.conn.execute(
            "insert into parties(tenant_id, role, name, contact, email, attention, ssm_no, sst_no, address, notes, referred_by) "
            "values (%(t)s, %(role)s, %(name)s, %(contact)s, %(email)s, %(attention)s, %(ssm_no)s, %(sst_no)s, %(address)s, %(notes)s, %(referred_by)s) returning id",
            {**d, "t": ctx.tenant_id}).fetchone()["id"]
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "duplicate", f"you already have a {body.role} called {body.name}")
    audit(ctx, "parties", pid, f"contact added ({body.role})")
    return reply(ctx, {"id": pid}, 201)


@r.post("/contacts/{pid}")
def edit_contact(pid: UUID, body: ContactEdit, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    sets = body.model_dump(exclude_unset=True)
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    if "name" in sets and sets["name"] is None:
        raise ApiError(422, "bad_name", "a contact needs a name")
    old = ctx.conn.execute("select role, name, contact from parties where id=%s and tenant_id=%s for update", (pid, ctx.tenant_id)).fetchone()
    if not old:
        raise ApiError(404, "not_found", "contact not found")
    if old["role"] == "supplier" and "edit_supplier_contacts" not in ctx.perms and sets.keys() & {"name", "contact"}:  # where a supplier's chat is routed
        raise ApiError(403, "owner_only", "your role may not change a supplier's name or number")  # code kept for existing clients
    with guarded():
        ctx.conn.execute("update parties set " + ", ".join(f"{k}=%({k})s" for k in sets)
                         + " where id=%(id)s and tenant_id=%(t)s", {**sets, "id": pid, "t": ctx.tenant_id})
    moved = "contact" in sets and sets["contact"] != old["contact"]
    audit(ctx, "parties", pid, "contact changed: " + ",".join(sorted(sets)), {"contact": old["contact"]} if moved else None,
          {"contact": sets["contact"]} if moved else None)
    return reply(ctx, {"id": pid})


@r.get("/search")
def search(q: str = Query(..., min_length=2, max_length=100), ctx: Ctx = Depends(read_ctx)):
    """One box for contacts, documents (number, party, line text) and, for the owner, cost items."""
    pat = like(q)
    docs = ctx.conn.execute(
        SUMMARY + """ where d.tenant_id = %(t)s and (d.doc_no ilike %(q)s or p.name ilike %(q)s or exists (
                        select 1 from document_lines l where l.document_id = d.id and (l.description ilike %(q)s or l.item_key ilike %(q)s)))
                      order by d.created_at desc limit 10""", {"t": ctx.tenant_id, "q": pat}).fetchall()
    out = {"query": q, "contacts": list_contacts(ctx, q, limit=8), "documents": [summary(ctx, d) for d in docs]}
    if ctx.costs:
        out["cost_items"] = ctx.conn.execute(
            """select ci.id, ci.item_key, ci.uom, ci.unit_cost, p.name as supplier, p.id as supplier_id, ci.effective_date
               from cost_items ci join parties p on p.id = ci.supplier_id
               where ci.tenant_id = %(t)s and ci.superseded_by is null and (ci.item_key ilike %(q)s or p.name ilike %(q)s)
               order by ci.item_key limit 10""", {"t": ctx.tenant_id, "q": pat}).fetchall()
    return reply(ctx, out)


@r.get("/dashboard")
def dashboard(ctx: Ctx = Depends(read_ctx)):
    """Home page numbers: contact book, what needs a person, jobs, and the latest movement."""
    c, t = ctx.conn, ctx.tenant_id
    by_role = {x["role"]: x["n"] for x in c.execute("select role::text, count(*) n from parties where tenant_id=%s group by role", (t,))}
    review = c.execute("""select count(distinct d.id) n from documents d join document_lines l on l.document_id=d.id
                          where d.tenant_id=%s and l.needs_review and d.status in ('received','parsed','draft')""", (t,)).fetchone()["n"]
    open_quotes = c.execute("select count(*) n from documents where tenant_id=%s and direction='out' and status in ('draft','approved','sent','read')", (t,)).fetchone()["n"]
    jobs = {x["status"]: x["n"] for x in c.execute("select status, count(*) n from jobs where tenant_id=%s group by status", (t,))}
    due = c.execute("""select count(*) filter (where due_on < %(d)s) overdue, count(*) filter (where due_on = %(d)s) today
                       from jobs where tenant_id=%(t)s and status <> 'done'""", {"d": pipeline.today_my(), "t": t}).fetchone()
    new_orders = c.execute("""select count(*) n from jobs j join documents d on d.id = j.quote_id where j.tenant_id=%s and j.status='todo'
                              and d.status in ('accepted','job_created') and j.created_at >= now() - interval '3 days'""", (t,)).fetchone()["n"]
    asking = c.execute(  # customers nobody has answered yet, as the Enquiries page counts them, without those already in a quote; also who wrote again to a person
        """select count(*) n from enquiries e where e.tenant_id=%s and e.status <> 'closed' and e.created_at >= now() - interval '30 days'
             and not exists (select 1 from documents d where d.enquiry_id=e.id and d.direction='out')
             and case when e.person_at > now() - interval '1 day' then (select m.direction from messages m where m.enquiry_id=e.id order by m.created_at desc, m.id desc limit 1) = 'in'
                      else e.responded_at is null and exists (select 1 from messages m where m.enquiry_id=e.id)
                           and not exists (select 1 from messages m where m.enquiry_id=e.id and m.direction='out') end""", (t,)).fetchone()["n"] if "manage_contacts" in ctx.perms else 0
    drafts = c.execute(  # quotes a colleague or the bot prepared, for somebody who may approve them
        """select count(*) n from documents d where d.tenant_id=%s and d.direction='out' and d.status='draft' and d.created_by is distinct from %s and d.created_at >= now() - interval '30 days'
             and not exists (select 1 from document_lines l where l.document_id=d.id and l.needs_review)""", (t, ctx.user_id)).fetchone()["n"] if "approve_quotes" in ctx.perms else 0
    # plural keys: "supplier" is a staff-scrubbed key name
    out = {"contacts": {k + "s": by_role.get(k, 0) for k in ("customer", "supplier", "contractor")}, "needs_review": review,
           "open_quotes": open_quotes, "new_orders": new_orders, "enquiries_waiting": asking, "drafts_waiting": drafts, "jobs": {k: jobs.get(k, 0) for k in ("todo", "doing", "done")},
           "jobs_overdue": due["overdue"], "jobs_due_today": due["today"],
           "recent_contacts": c.execute(
               """select p.id, p.name, p.role::text as role, max(d.created_at) as last_activity from parties p
                  join documents d on d.party_id = p.id where p.tenant_id=%s group by p.id order by last_activity desc limit 5""", (t,)).fetchall(),
           "recent_documents": [summary(ctx, d) for d in c.execute(SUMMARY + " where d.tenant_id=%s order by d.created_at desc limit 8", (t,)).fetchall()]}
    # customers who answered a sent quote: the owner still records accept or decline
    out["customer_replies"] = [{**x, "kind": pipeline.classify_reply(x["text"])} for x in c.execute(
        """select m.document_id, d.doc_no, p.name as customer, left(m.body, 200) as text, m.created_at as at
           from messages m join documents d on d.id = m.document_id join parties p on p.id = d.party_id
           where d.tenant_id=%s and d.direction='out' and d.status in ('sent','read') and m.direction='in'
             and m.created_at >= now() - interval '7 days' order by m.created_at desc limit 5""", (t,)).fetchall()]
    # customers LARIS asked for a missing size who have not answered yet: the owner may want to chase them by hand
    out["waiting_for_info"] = [{**x, "text": x["text"] or ""} for x in c.execute(
        """select p.id as party_id, p.name as customer, left(p.pending_info->>'text', 200) as text, p.pending_info_at as at
           from parties p where p.tenant_id=%s and p.pending_info is not null and p.pending_info_at >= now() - interval '3 days'
           order by p.pending_info_at desc limit 5""", (t,)).fetchall()]
    if ctx.costs:
        st = c.execute("select count(distinct quote_id) n, coalesce(sum(margin_delta), 0) lost from v_stale_alerts where tenant_id=%s", (t,)).fetchone()
        out["stale_quotes"], out["stale_margin_lost"] = st["n"], st["lost"]
        out["bills_due"] = c.execute("""select count(*) n from supplier_bills b where tenant_id=%s and voided_at is null and due_on <= %s and amount >
                                        (select coalesce(sum(amount), 0) from supplier_payments where bill_id = b.id and voided_at is null)""", (t, pipeline.today_my() + timedelta(days=7))).fetchone()["n"]
        qs = c.execute("""select count(*) n, round((percentile_cont(0.5) within group (order by extract(epoch from sent_at - created_at) / 60))::numeric, 1)::float8 m
                          from documents where tenant_id=%s and direction='out' and sent_at >= now() - interval '30 days'""", (t,)).fetchone()
        out["quote_speed"] = {"median_minutes": qs["m"], "quotes": qs["n"], "days": 30}
    if "record_payments" in ctx.perms:
        out["payments_to_check"] = c.execute("select count(*) n from payment_claims where tenant_id=%s and status='waiting'", (t,)).fetchone()["n"]
    if "manage_followups" in ctx.perms:
        out["followups_pending"] = c.execute("""select count(*) n from followups f join documents d on d.id=f.document_id
                                                where d.tenant_id=%s and f.state='pending' and d.direction='out'""", (t,)).fetchone()["n"]
    if ctx.owner:  # the Home "needs you" strip: JS-SEZ readiness checks still open
        rep = readiness.checks(readiness.facts(c, t, pipeline.today_my()))
        out["readiness_open"] = rep["total"] - rep["done"]
    from .track import dashboard_track  # local: track imports this module
    out["track"] = dashboard_track(ctx)  # None when it fails
    return reply(ctx, out)


@r.get("/export/contacts.csv")
def export_contacts(ctx: Ctx = Depends(read_ctx)):
    """Download of the whole contact book (names and numbers are personal data, so export_contacts only)."""
    import csv
    import io

    from fastapi.responses import Response
    require_perm(ctx, "export_contacts")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["type", "name", "chat_number", "email", "contact_person", "ssm_no", "address", "notes"])
    for x in list_contacts(ctx, limit=100000):
        w.writerow([safe(v) for v in (x["role"], x["name"], x["contact"], x["email"], x["attention"], x["ssm_no"], x["address"], x["notes"])])
    audit(ctx, "parties", ctx.tenant_id, "contact book exported")
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="contacts.csv"'})
