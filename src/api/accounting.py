"""Accounting hand-off over the API (src/accounting_export.py): invoices (credit notes as negatives) and payments for a period as CSV for the accountant.
Selling side only, never a cost. Needs record_payments. This is a file export; no live link to any accounting package exists."""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from .. import accounting_export as ax
from .. import revenue
from ..errors import ApiError
from .deps import Ctx, read_ctx, reply, require_perm

r = APIRouter(prefix="/api")

INVOICES = """
select d.doc_no, d.kind, (d.issued_at at time zone 'Asia/Kuala_Lumpur')::date as issued_on, nullif(d.extra->>'due_on', '')::date as due_on,
       coalesce(p.name, j.title) as customer, p.email, p.address, p.ssm_no, p.tin, d.lines, d.tax_total, d.total, d.extra->>'invoice_no' as against
from deal_docs d join jobs j on j.id = d.job_id and j.tenant_id = d.tenant_id
left join documents q on q.id = j.quote_id left join parties p on p.id = coalesce(q.party_id, j.party_id)
where d.tenant_id = %s and d.kind in ('invoice', 'credit_note') and d.status <> 'void'
  and (d.issued_at at time zone 'Asia/Kuala_Lumpur')::date between %s and %s order by d.issued_at, d.doc_no
"""
PAYMENTS = """
select p.paid_on, (select i.doc_no from deal_docs i where i.job_id = p.job_id and i.kind = 'invoice' and i.status <> 'void' limit 1) as invoice_no,
       coalesce(pt.name, j.title) as customer, p.amount, p.method, p.reference, p.purpose, p.reverses_payment_id as reverses
from payments p join jobs j on j.id = p.job_id and j.tenant_id = p.tenant_id
left join documents q on q.id = j.quote_id left join parties pt on pt.id = coalesce(q.party_id, j.party_id)
where p.tenant_id = %s and p.paid_on between %s and %s order by p.paid_on, p.created_at
"""


@r.get("/accounting/formats")
def formats(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    return reply(ctx, [{"key": k, **v} for k, v in ax.FORMATS.items()])


@r.get("/accounting/export")
def export(kind: Literal["invoices", "payments"] = "invoices", fmt: str = Query("generic", alias="format"), start: date = Query(alias="from"), end: date = Query(alias="to"),
           account_code: str = Query("200", max_length=20, pattern=r"^[A-Za-z0-9._-]+$"), tax_label: str = Query("SST", max_length=20, pattern=r"^[A-Za-z0-9 ._%-]+$"),
           ctx: Ctx = Depends(read_ctx)):
    """The CSV of invoices (and credit notes, as negatives) or payments issued or received from..to. account_code and tax_label fill the columns
    Xero and QuickBooks want; check them against the accountant's chart of accounts."""
    require_perm(ctx, "record_payments")
    if fmt not in ax.FORMATS:
        raise ApiError(422, "bad_format", f"format must be one of {', '.join(ax.FORMATS)}")
    try:
        revenue.check_period(start, end)
    except revenue.PeriodError as e:
        raise ApiError(422, e.code, str(e)) from e
    rows = ctx.conn.execute(INVOICES if kind == "invoices" else PAYMENTS, (ctx.tenant_id, start, end)).fetchall()
    body = ax.invoices_csv(rows, fmt, account_code=account_code, tax_label=tax_label) if kind == "invoices" else ax.payments_csv(rows)
    name = f"{kind}-{fmt if kind == 'invoices' else 'all'}-{start}-{end}.csv"
    return Response(body, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@r.get("/accounting/sst")
def sst(start: date = Query(alias="from"), end: date = Query(alias="to"), ctx: Ctx = Depends(read_ctx)):
    """SST charged on the invoices (less credit notes) issued from..to, month by month, for the SST return."""
    require_perm(ctx, "record_payments")
    try:
        revenue.check_period(start, end)
    except revenue.PeriodError as e:
        raise ApiError(422, e.code, str(e)) from e
    return reply(ctx, {"from": start, "to": end, **ax.sst_summary(ctx.conn.execute(INVOICES, (ctx.tenant_id, start, end)).fetchall())})
