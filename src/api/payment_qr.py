"""Pay-by-QR for an order (src/duitnow.py draws it). The owner uploads the DuitNow QR the shop's bank gave it, once; any order with an amount to collect can then show a
QR with the amount and the invoice number already filled in. LARIS never receives the money: the customer pays the business's own account, and the owner
records the payment (with the bank slip or its reference) in the ledger as usual. Reading and making a code needs record_payments; the setting is the owner's."""
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel

from .. import duitnow
from ..errors import ApiError
from . import chain
from .deps import Ctx, audit, read_ctx, reply, require_owner, require_perm, write_ctx
from .listings import MAX_IMAGE
from .routes import read_capped

r = APIRouter(prefix="/api")
OFF = "DuitNow is not set up. The owner can upload the shop's DuitNow QR under Settings, Channels."


class DuitNowIn(BaseModel, extra="forbid"):
    as_is: bool


def _conf(conn, tenant_id) -> dict | None:
    t = conn.execute("select duitnow_qr as qr, duitnow_as_is as as_is from tenants where id=%s", (tenant_id,)).fetchone()
    return t if t and t["qr"] else None


def _view(c: dict | None) -> dict:
    if not c:
        return {"configured": False}
    k = duitnow.check(c["qr"])
    return {"configured": True, "merchant": k["merchant"], "bank": k["bank"], "as_is": c["as_is"] or k["fixed"], "fixed": k["fixed"]}


@r.get("/settings/duitnow")
def get_duitnow(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    return reply(ctx, _view(_conf(ctx.conn, ctx.tenant_id)))


@r.post("/settings/duitnow")
def upload_duitnow(photo: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """The owner's picture of the shop's DuitNow QR from its bank. Only the text in the QR is kept, not the picture."""
    require_owner(ctx)
    try:
        qr = duitnow.read_picture(read_capped(photo, MAX_IMAGE, "photo over 8 MB"))
    except duitnow.QrError as e:
        raise ApiError(422, "bad_duitnow_qr", str(e)) from e
    ctx.conn.execute("update tenants set duitnow_qr=%s, duitnow_as_is=false where id=%s", (qr, ctx.tenant_id))
    c = _view({"qr": qr, "as_is": False})
    audit(ctx, "tenants", ctx.tenant_id, f"DuitNow QR set ({c['bank']}, {c['merchant']})")
    return reply(ctx, c)


@r.put("/settings/duitnow")
def put_duitnow(body: DuitNowIn, ctx: Ctx = Depends(write_ctx)):
    """as_is: show the bank's QR unchanged (the customer types the amount), for a bank that refuses one with the amount in it."""
    require_owner(ctx)
    if not _conf(ctx.conn, ctx.tenant_id):
        raise ApiError(409, "duitnow_off", OFF)
    ctx.conn.execute("update tenants set duitnow_as_is=%s where id=%s", (body.as_is, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "DuitNow QR shown as the bank made it" if body.as_is else "DuitNow QR shown with the amount")
    return reply(ctx, _view(_conf(ctx.conn, ctx.tenant_id)))


@r.delete("/settings/duitnow")
def delete_duitnow(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set duitnow_qr=null, duitnow_as_is=false where id=%s", (ctx.tenant_id,))
    audit(ctx, "tenants", ctx.tenant_id, "DuitNow QR removed")
    return reply(ctx, {"configured": False})


@r.get("/jobs/{job_id}/pay-qr")
def pay_qr(job_id: UUID, amount: Decimal | None = Query(None, gt=0, lt=Decimal(10) ** 9, decimal_places=2), ctx: Ctx = Depends(read_ctx)):
    """A DuitNow QR for this order: the whole balance, or `amount` (a deposit, or part of it). Never more than is still owed."""
    require_perm(ctx, "record_payments")
    c = ctx.conn
    conf = _conf(c, ctx.tenant_id)
    if not conf:
        raise ApiError(409, "duitnow_off", OFF)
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
    k = duitnow.check(conf["qr"])
    as_is = conf["as_is"] or k["fixed"]
    try:
        payload = conf["qr"] if as_is else duitnow.for_order(conf["qr"], pay, reference)
    except duitnow.QrError as e:
        raise ApiError(422, "qr_failed", str(e)) from e
    return reply(ctx, {"payload": payload, "svg": duitnow.svg(payload), "amount": pay, "amount_in_qr": not as_is, "balance": balance, "reference": reference, "merchant": k["merchant"], "bank": k["bank"],
                       "note": "The customer pays the business's own account. Record the payment here once it arrives."})
