"""Bills to pay: what a supplier charged, when it is due, what was paid, what is still owed. Records only; LARIS never moves money.

Seeing them needs view_costs, entering and paying needs record_expenses, taking one back is the owner's. The cash forecast (finance.py) reads the same
tables: an order counts as money going out until its bill is entered, then the bill counts until it is paid."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, require_perm, write_ctx

r = APIRouter(prefix="/api")

BILLS = """
select b.id, b.party_id, p.name as supplier, b.po_id, s.doc_no as po_no, b.bill_no, b.billed_on, b.due_on, b.amount, b.note, coalesce(x.paid, 0) as paid, b.amount - coalesce(x.paid, 0) as balance,
       greatest(%(today)s::date - b.due_on, 0) as days_late, coalesce(x.rows, '[]') as payments
from supplier_bills b join parties p on p.id = b.party_id left join chain_docs s on s.id = b.po_id
left join lateral (select sum(amount) as paid, jsonb_agg(jsonb_build_object('id', id, 'amount', amount::text, 'method', method, 'reference', reference, 'paid_on', paid_on) order by paid_on, created_at) as rows
                   from supplier_payments where bill_id = b.id and tenant_id = b.tenant_id and voided_at is null) x on true
where b.tenant_id = %(t)s and b.voided_at is null
"""
# Supplier orders whose bill is not here yet. Sent is enough: many suppliers bill before the goods come.
UNBILLED = """
select s.id as po_id, s.doc_no as po_no, s.party_id, p.name as supplier, s.total, s.status, coalesce(s.supplier_date, s.expected_on) as expected_on, f.payment_days
from chain_docs s join parties p on p.id = s.party_id left join supplier_profiles f on f.supplier_id = s.party_id and f.tenant_id = s.tenant_id
where s.tenant_id = %(t)s and s.kind = 'spo' and not s.no_bill and s.status in ('sent', 'partially_received', 'received')
  and (s.currency is null or s.currency = (select currency from tenants where id = s.tenant_id))
  and not exists (select 1 from supplier_bills b where b.po_id = s.id and b.tenant_id = s.tenant_id and b.voided_at is null)
"""


class BillIn(BaseModel, extra="forbid"):
    supplier_id: UUID | None = None  # not needed with po_id
    po_id: UUID | None = None
    bill_no: str = Field(min_length=1, max_length=60)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    billed_on: date
    due_on: date | None = None  # left out: the supplier's own payment days, else the bill's date
    note: str | None = Field(None, max_length=300)


class PayIn(BaseModel, extra="forbid"):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    method: Literal["cash", "transfer", "duitnow", "cheque", "card", "other"]
    paid_on: date
    reference: str | None = Field(None, max_length=100)
    idempotency_key: str = Field(min_length=8, max_length=100)


class BackIn(BaseModel, extra="forbid"):
    reason: str = Field(min_length=3, max_length=300)


def _bill(ctx: Ctx, bill_id) -> dict:
    ctx.conn.execute("select 1 from supplier_bills where id=%s and tenant_id=%s for update", (bill_id, ctx.tenant_id))  # two payments at once cannot both pass the check
    b = ctx.conn.execute(BILLS + " and b.id = %(id)s", {"t": ctx.tenant_id, "today": pipeline.today_my(), "id": bill_id}).fetchone()
    if not b:
        raise ApiError(404, "not_found", "bill not found")
    return b


@r.get("/bills")
def bills(paid: bool = False, ctx: Ctx = Depends(read_ctx)):
    """Open bills, the latest due first in line (paid=true: the settled ones, newest first), the totals, and the supplier orders still without a bill."""
    require_perm(ctx, "view_costs")
    a = {"t": ctx.tenant_id, "today": pipeline.today_my()}
    rows = ctx.conn.execute(BILLS + " order by b.due_on, b.created_at", a).fetchall()
    due = [x for x in rows if x["balance"] > 0]
    week = a["today"] + timedelta(days=7)
    add = lambda xs: sum((x["balance"] for x in xs), Decimal("0.00"))
    return reply(ctx, {"owed": add(due), "late": add(x for x in due if x["days_late"]), "due_7_days": add(x for x in due if not x["days_late"] and x["due_on"] <= week),
                       "bills": [x for x in reversed(rows) if x["balance"] <= 0][:200] if paid else due, "unbilled": ctx.conn.execute(UNBILLED + " order by s.created_at limit 100", a).fetchall(),
                       "today": a["today"], "can_record": "record_expenses" in ctx.perms, "can_void": bool(ctx.owner)})


@r.post("/bills")
def add_bill(body: BillIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "record_expenses")
    c, no = ctx.conn, body.bill_no.strip()
    if not no:
        raise ApiError(422, "bad_bill_no", "Type the number on the supplier's bill.")
    po = None
    if body.po_id:
        po = c.execute("select id, doc_no, party_id, total, status from chain_docs where id=%s and tenant_id=%s and kind='spo' for update", (body.po_id, ctx.tenant_id)).fetchone()
        if not po or body.supplier_id not in (None, po["party_id"]):
            raise ApiError(404, "not_found", "supplier order not found")
        if po["status"] not in ("sent", "partially_received", "received"):
            raise ApiError(409, "not_sent", "This supplier order was not sent, so it has no bill.")
    party = po["party_id"] if po else body.supplier_id
    s = party and c.execute("""select p.name, f.payment_days from parties p left join supplier_profiles f on f.supplier_id = p.id and f.tenant_id = p.tenant_id
                               where p.id=%s and p.tenant_id=%s and p.role='supplier'""", (party, ctx.tenant_id)).fetchone()
    if not s:
        raise ApiError(422, "bad_supplier", "Choose a supplier from the address book.")
    if body.billed_on > pipeline.today_my():
        raise ApiError(422, "future_date", "The bill's date cannot be in the future.")
    ctx.conn.execute("update chain_docs set no_bill=false where id=%s and tenant_id=%s and no_bill", (body.po_id, ctx.tenant_id))
    due = body.due_on or body.billed_on + timedelta(days=s["payment_days"] or 0)
    if due < body.billed_on:
        raise ApiError(422, "bad_date", "The due date is before the bill's date.")
    if c.execute("select 1 from supplier_bills where tenant_id=%s and party_id=%s and lower(bill_no)=lower(%s) and voided_at is null", (ctx.tenant_id, party, no)).fetchone():
        raise ApiError(409, "duplicate_bill", "You already have this bill from this supplier.")
    bid = c.execute("insert into supplier_bills(tenant_id, party_id, po_id, bill_no, billed_on, due_on, amount, note, created_by) values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id",
                    (ctx.tenant_id, party, body.po_id, no, body.billed_on, due, body.amount, (body.note or "").strip() or None, ctx.user_id)).fetchone()["id"]
    audit(ctx, "supplier_bills", bid, f"bill {no} from {s['name']}, RM{body.amount:,.2f}, due {due}" + (f", for {po['doc_no']}" if po else ""))
    billed = c.execute("select sum(amount) as n from supplier_bills where po_id=%s and tenant_id=%s and voided_at is null", (body.po_id, ctx.tenant_id)).fetchone()["n"] if po else None
    return reply(ctx, {**_bill(ctx, bid), "more_than_ordered": max(billed - po["total"], Decimal("0.00")) if po else None}, 201)


class NoBill(BaseModel, extra="forbid"):
    needed: bool


@r.put("/bills/orders/{po_id}")
def bill_needed(po_id: UUID, body: NoBill, ctx: Ctx = Depends(write_ctx)):
    """needed=false: this supplier order gets no bill here (paid on the spot, say), so it is not money still to go out."""
    require_perm(ctx, "record_expenses")
    po = ctx.conn.execute("update chain_docs set no_bill=%s where id=%s and tenant_id=%s and kind='spo' returning doc_no", (not body.needed, po_id, ctx.tenant_id)).fetchone()
    if not po:
        raise ApiError(404, "not_found", "supplier order not found")
    audit(ctx, "chain_docs", po_id, f"{po['doc_no']}: {'waits for a bill' if body.needed else 'needs no bill'}")
    return reply(ctx, {"ok": True})


@r.post("/bills/{bill_id}/payments")
def pay_bill(bill_id: UUID, body: PayIn, ctx: Ctx = Depends(write_ctx)):
    """Record that a bill was paid, whole or in part. The same idempotency_key again is the same payment."""
    require_perm(ctx, "record_expenses")
    b = _bill(ctx, bill_id)
    if old := ctx.conn.execute("select bill_id, amount from supplier_payments where tenant_id=%s and idempotency_key=%s", (ctx.tenant_id, body.idempotency_key)).fetchone():
        if (old["bill_id"], old["amount"]) != (bill_id, body.amount):
            raise ApiError(409, "idempotency_conflict", "this idempotency_key was used for another payment")
        return reply(ctx, b)
    if body.paid_on > pipeline.today_my():
        raise ApiError(422, "future_date", "paid_on cannot be in the future")
    if body.amount > b["balance"]:
        raise ApiError(409, "too_much", f"Only RM{b['balance']:,.2f} is still owed on this bill.")
    ctx.conn.execute("insert into supplier_payments(tenant_id, bill_id, amount, method, reference, paid_on, idempotency_key, created_by) values (%s,%s,%s,%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, bill_id, body.amount, body.method, (body.reference or "").strip() or None, body.paid_on, body.idempotency_key, ctx.user_id))
    audit(ctx, "supplier_bills", bill_id, f"RM{body.amount:,.2f} paid to {b['supplier']} for bill {b['bill_no']} ({body.method})")
    return reply(ctx, _bill(ctx, bill_id), 201)


@r.post("/bills/{bill_id}/void")
def void_bill(bill_id: UUID, body: BackIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    b = _bill(ctx, bill_id)
    if b["paid"]:
        raise ApiError(409, "bill_paid", "This bill has payments. Take those back first.")
    ctx.conn.execute("update supplier_bills set voided_at=now(), void_reason=%s where id=%s and tenant_id=%s", (body.reason.strip(), bill_id, ctx.tenant_id))
    audit(ctx, "supplier_bills", bill_id, f"bill {b['bill_no']} from {b['supplier']} taken back: {body.reason.strip()}")
    return reply(ctx, {"ok": True})


@r.post("/bills/{bill_id}/payments/{payment_id}/void")
def void_payment(bill_id: UUID, payment_id: UUID, body: BackIn, ctx: Ctx = Depends(write_ctx)):
    """A payment recorded by mistake: the bill is owed again. The record stays in the activity log."""
    require_owner(ctx)
    b = _bill(ctx, bill_id)
    p = ctx.conn.execute("update supplier_payments set voided_at=now(), void_reason=%s where id=%s and bill_id=%s and tenant_id=%s and voided_at is null returning amount",
                         (body.reason.strip(), payment_id, bill_id, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "payment not found")
    audit(ctx, "supplier_bills", bill_id, f"payment of RM{p['amount']:,.2f} for bill {b['bill_no']} taken back: {body.reason.strip()}")
    return reply(ctx, _bill(ctx, bill_id))
