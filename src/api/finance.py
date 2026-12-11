"""Money tools (batch D): customer credit and order hold, recurring invoices, bank statement matching, cash flow forecast, job profitability and
receipt-photo expenses. Amounts are Decimal and come from the ledger or from the person; no model sets a price."""
from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, require_owner, require_perm, write_ctx

r = APIRouter(prefix="/api")

# ---------------------------------------------------------------- credit limits and order hold
# Everything one customer still owes: each order's total (frozen, else typed, else the quote's lines before SST) less what was paid.
EXPOSURE = """
select coalesce(sum(o.open), 0) as owed, coalesce(sum(o.open) filter (where o.due_on < %(today)s), 0) as overdue
from (select coalesce(j.order_total, j.amount, l.sales, 0) - coalesce(pay.paid, 0) as open, nullif(i.extra->>'due_on', '')::date as due_on
      from jobs j
      left join documents q on q.id = j.quote_id
      left join lateral (select sum(qty * unit_price * (1 - coalesce(discount_pct, 0) / 100)) as sales from document_lines where document_id = j.quote_id and not is_header) l on true
      left join lateral (select sum(case when reverses_payment_id is null then amount else -amount end) as paid from payments where job_id = j.id and tenant_id = %(t)s) pay on true
      left join deal_docs i on i.job_id = j.id and i.kind = 'invoice' and i.status <> 'void'
      where j.tenant_id = %(t)s and coalesce(q.party_id, j.party_id) = %(p)s) o
where o.open > 0
"""


def credit_of(conn, tenant_id, party_id) -> dict | None:
    p = conn.execute("select credit_limit, payment_terms_days from parties where id=%s and tenant_id=%s and role='customer'", (party_id, tenant_id)).fetchone()
    if not p:
        return None
    x = conn.execute(EXPOSURE, {"t": tenant_id, "p": party_id, "today": pipeline.today_my()}).fetchone()
    return {**p, "owed": x["owed"].quantize(Decimal("0.01")), "overdue": x["overdue"].quantize(Decimal("0.01"))}


def job_credit(conn, tenant_id, job_id) -> dict:
    """held = this order's customer has a credit limit, and is over it (this order included) or has an overdue invoice, and the owner has not released it."""
    j = conn.execute("""select coalesce(q.party_id, j.party_id) as party_id, j.credit_released_at from jobs j
                        left join documents q on q.id = j.quote_id where j.id=%s and j.tenant_id=%s""", (job_id, tenant_id)).fetchone()
    if not j:
        raise ApiError(404, "not_found", "order not found")
    c = credit_of(conn, tenant_id, j["party_id"]) if j["party_id"] else None
    over = bool(c and c["credit_limit"] is not None and (c["owed"] > c["credit_limit"] or c["overdue"] > 0))
    return {"held": over and not j["credit_released_at"], "released": bool(j["credit_released_at"]), **(c or {"credit_limit": None})}


def require_not_held(conn, tenant_id, job_id):
    if job_credit(conn, tenant_id, job_id)["held"]:
        raise ApiError(409, "credit_hold", "this order is on credit hold: the customer is over their limit or has an overdue invoice; the owner can release it")


class CreditIn(BaseModel, extra="forbid"):
    credit_limit: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    payment_terms_days: int | None = Field(None, ge=0, le=365)


@r.get("/contacts/{contact_id}/credit")
def get_credit(contact_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    c = credit_of(ctx.conn, ctx.tenant_id, contact_id)
    if not c:
        raise ApiError(404, "not_found", "no such customer")
    return reply(ctx, c)


@r.put("/contacts/{contact_id}/credit")
def put_credit(contact_id: UUID, body: CreditIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("update parties set credit_limit=%s, payment_terms_days=%s where id=%s and tenant_id=%s and role='customer' returning id",
                            (body.credit_limit, body.payment_terms_days, contact_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such customer")
    audit(ctx, "parties", contact_id, "credit limit and payment terms changed", None, body.model_dump())
    return reply(ctx, body.model_dump())


@r.get("/jobs/{job_id}/credit")
def get_job_credit(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    c = job_credit(ctx.conn, ctx.tenant_id, job_id)
    return reply(ctx, c if "record_payments" in ctx.perms else {"held": c["held"], "released": c["released"]})


@r.post("/jobs/{job_id}/credit-release")
def release_credit(job_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("update jobs set credit_released_at=now() where id=%s and tenant_id=%s returning id", (job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "order not found")
    audit(ctx, "jobs", job_id, "credit hold released")
    return reply(ctx, {"released": True})
