"""Pay-by-QR for an order (src/duitnow.py draws it). The owner sets the business's DuitNow ID once; any order with an amount to collect can then show a
QR with the amount and the invoice number already filled in. LARIS never receives the money: the customer pays the business's own account, and the owner
records the payment (with the bank slip or its reference) in the ledger as usual. Reading and making a code needs record_payments; the setting is the owner's."""
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from .. import duitnow
from ..errors import ApiError
from . import chain
from .deps import Ctx, audit, read_ctx, reply, require_owner, require_perm, write_ctx

r = APIRouter(prefix="/api")


class DuitNowIn(BaseModel, extra="forbid"):
    proxy_type: str = Field(max_length=10)
    proxy_value: str = Field(min_length=3, max_length=30)
    city: str | None = Field(None, max_length=15)
    mcc: str | None = Field(None, pattern=r"^\d{4}$")


def _conf(conn, tenant_id) -> dict | None:
    t = conn.execute("select name, duitnow_proxy_type as t, duitnow_proxy_value as v, duitnow_merchant_city as city, duitnow_mcc as mcc from tenants where id=%s", (tenant_id,)).fetchone()
    return t if t and t["t"] and t["v"] else None


@r.get("/settings/duitnow")
def get_duitnow(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    c = _conf(ctx.conn, ctx.tenant_id)
    return reply(ctx, {"configured": bool(c), **({"proxy_type": c["t"], "proxy_value": c["v"], "city": c["city"], "mcc": c["mcc"]} if c else {}), "proxy_types": list(duitnow.PROXY_TYPES)})


@r.put("/settings/duitnow")
def put_duitnow(body: DuitNowIn, ctx: Ctx = Depends(write_ctx)):
    """Save the business's DuitNow ID (owner). It is checked and stored in the form banks expect."""
    require_owner(ctx)
    try:
        value = duitnow.normalise_proxy(body.proxy_type, body.proxy_value)
    except duitnow.QrError as e:
        raise ApiError(422, "bad_duitnow_id", str(e)) from e
    ctx.conn.execute("update tenants set duitnow_proxy_type=%s, duitnow_proxy_value=%s, duitnow_merchant_city=%s, duitnow_mcc=%s where id=%s",
                     (body.proxy_type, value, (body.city or "").strip() or None, body.mcc, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"DuitNow ID set ({body.proxy_type})")
    return reply(ctx, {"configured": True, "proxy_type": body.proxy_type, "proxy_value": value, "city": body.city, "mcc": body.mcc})


@r.get("/jobs/{job_id}/pay-qr")
def pay_qr(job_id: UUID, amount: Decimal | None = Query(None, gt=0, lt=Decimal(10) ** 9, decimal_places=2), ctx: Ctx = Depends(read_ctx)):
    """A DuitNow QR for this order: the whole balance, or `amount` (a deposit, or part of it). Never more than is still owed."""
    require_perm(ctx, "record_payments")
    c = ctx.conn
    conf = _conf(c, ctx.tenant_id)
    if not conf:
        raise ApiError(409, "duitnow_off", "DuitNow is not set up. The owner can add the business's DuitNow ID under Settings.")
    j = chain._job(ctx, job_id)
    total = chain._total(ctx, j)
    if total is None:
        raise ApiError(409, "no_amount", "this order has no amount yet")
    balance = (total - chain._net(c, job_id)[0]).quantize(Decimal("0.01"), ROUND_HALF_UP)
    if balance <= 0:
        raise ApiError(409, "nothing_due", "this order is already paid")
    pay = balance if amount is None else amount
    if pay > balance:
        raise ApiError(422, "too_much", f"only RM{balance:,.2f} is still owed on this order")
    ref = c.execute("select doc_no from deal_docs where job_id=%s and kind in ('invoice','proforma') and status <> 'void' order by (kind='invoice') desc limit 1", (job_id,)).fetchone()
    reference = ref["doc_no"] if ref else str(job_id).split("-")[0].upper()
    try:
        payload = duitnow.build(proxy_type=conf["t"], proxy_value=conf["v"], merchant_name=conf["name"], city=conf["city"] or "Malaysia", amount=pay, reference=reference, mcc=conf["mcc"] or duitnow.DEFAULT_MCC)
    except duitnow.QrError as e:
        raise ApiError(422, "qr_failed", str(e)) from e
    return reply(ctx, {"payload": payload, "svg": duitnow.svg(payload), "amount": pay, "balance": balance, "reference": reference, "merchant": conf["name"][:25],
                       "note": "The customer pays the business's own account. Record the payment here once it arrives."})
