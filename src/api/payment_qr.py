"""Payment QRs (src/duitnow.py): up to 5 of the business's own, from any of its banks or e-wallets, and up to 5 with the bank details for each supplier it pays.
An order with an amount to collect shows a DuitNow one with the amount and invoice number filled in. LARIS never receives or sends money: the customer pays the business's
own account and the owner records the payment in the ledger as usual. Reading needs record_payments. Only the owner changes a QR or bank details, and each change is audited."""
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

import psycopg
from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from pydantic import BaseModel, Field

from .. import duitnow
from ..errors import ApiError
from . import chain
from .auth_routes import must_confirm
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, write_ctx
from .listings import MAX_IMAGE
from .routes import read_capped

r = APIRouter(prefix="/api")
OFF = "No payment QR is saved. The owner can add one under Settings, Getting paid."
MAX = 5


class CodeIn(BaseModel, extra="forbid"):
    label: str | None = Field(None, max_length=40)
    as_is: bool | None = None


class BankIn(BaseModel, extra="forbid"):
    bank_details: str | None = Field(max_length=400)


def _view(c: dict) -> dict:
    k = duitnow.describe(c["qr"])
    return {"id": c["id"], "label": c["label"] or k["bank"] or k["merchant"] or "QR", "merchant": k["merchant"], "bank": k["bank"], "duitnow": k["duitnow"],
            "fixed": k["fixed"], "as_is": c["as_is"] or k["fixed"], "text": None if k["duitnow"] else c["qr"], "svg": duitnow.svg(c["qr"])}


def _codes(ctx: Ctx, party=None) -> list[dict]:
    return ctx.conn.execute("select id, label, qr, as_is from pay_codes where tenant_id=%s and party_id is not distinct from %s::uuid order by created_at, id",
                            (ctx.tenant_id, party)).fetchall()


def _own(ctx: Ctx) -> dict:
    codes = [_view(c) for c in _codes(ctx)]
    return {"configured": bool(codes), "max": MAX, "codes": codes}


def _supplier(ctx: Ctx, sid) -> dict:
    p = ctx.conn.execute("select name, bank_details from parties where id=%s and tenant_id=%s and role='supplier'", (sid, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "supplier not found")
    return p


def _supplier_view(ctx: Ctx, sid) -> dict:
    return {"bank_details": _supplier(ctx, sid)["bank_details"], "max": MAX, "codes": [_view(c) for c in _codes(ctx, sid)]}


def _add(ctx: Ctx, photo: UploadFile, label: str | None, party=None, whose="your business"):
    try:
        qr = duitnow.read_picture(read_capped(photo, MAX_IMAGE, "photo over 8 MB"))
    except duitnow.QrError as e:
        raise ApiError(422, "bad_duitnow_qr", str(e)) from e
    ctx.conn.execute("select 1 from tenants where id=%s for update", (ctx.tenant_id,))   # two uploads at once cannot pass the limit
    if len(_codes(ctx, party)) >= MAX:
        raise ApiError(409, "too_many", f"{MAX} QR codes are saved already. Remove one first")
    try:
        with ctx.conn.transaction():
            cid = ctx.conn.execute("insert into pay_codes(tenant_id, party_id, label, qr) values (%s,%s,%s,%s) returning id",
                                   (ctx.tenant_id, party, (label or "").strip() or None, qr)).fetchone()["id"]
    except psycopg.errors.UniqueViolation as e:
        raise ApiError(409, "duplicate", "this QR is saved already") from e
    k = duitnow.describe(qr)
    audit(ctx, "pay_codes", cid, f"payment QR added for {whose} ({', '.join(x for x in (k['bank'], k['merchant']) if x) or 'not DuitNow'})")


def _remove(ctx: Ctx, cid, party=None, whose="your business"):
    if not ctx.conn.execute("delete from pay_codes where id=%s and tenant_id=%s and party_id is not distinct from %s::uuid", (cid, ctx.tenant_id, party)).rowcount:
        raise ApiError(404, "not_found", "QR not found")
    audit(ctx, "pay_codes", cid, f"payment QR removed for {whose}")


@r.get("/settings/duitnow")
def get_duitnow(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "record_payments")
    return reply(ctx, _own(ctx))


@r.post("/settings/duitnow")
def add_duitnow(request: Request, photo: UploadFile = File(...), label: str | None = Form(None, max_length=40), ctx: Ctx = Depends(write_ctx)):
    """The owner's picture of a payment QR from a bank or e-wallet. Only the text in the QR is kept, not the picture."""
    require_owner(ctx)
    must_confirm(ctx, request)
    _add(ctx, photo, label)
    return reply(ctx, _own(ctx), 201)


@r.put("/settings/duitnow/{cid}")
def put_duitnow(cid: UUID, body: CodeIn, ctx: Ctx = Depends(write_ctx)):
    """as_is: show the bank's QR unchanged (the customer types the amount), for a bank that refuses one with the amount in it."""
    require_owner(ctx)
    sets = {k: v for k, v in body.model_dump(exclude_unset=True).items() if k == "label" or v is not None}
    if not sets:
        raise ApiError(422, "empty", "nothing to change")
    if "label" in sets:
        sets["label"] = (sets["label"] or "").strip() or None
    if not ctx.conn.execute("update pay_codes set " + ", ".join(f"{k}=%({k})s" for k in sets) + " where id=%(id)s and tenant_id=%(t)s and party_id is null",
                            {**sets, "id": cid, "t": ctx.tenant_id}).rowcount:
        raise ApiError(404, "not_found", "QR not found")
    audit(ctx, "pay_codes", cid, "payment QR changed: " + ",".join(sorted(sets)))
    return reply(ctx, _own(ctx))


@r.delete("/settings/duitnow/{cid}")
def delete_duitnow(cid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    must_confirm(ctx, request)
    _remove(ctx, cid)
    return reply(ctx, _own(ctx))


@r.get("/suppliers/{sid}/payment")
def supplier_payment(sid: UUID, ctx: Ctx = Depends(read_ctx)):
    """Where this supplier is paid: its bank details and QRs. For the person who pays; LARIS sends no money."""
    require_perm(ctx, "record_payments")
    return reply(ctx, _supplier_view(ctx, sid))


@r.put("/suppliers/{sid}/payment")
def put_supplier_payment(sid: UUID, body: BankIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    p, new = _supplier(ctx, sid), (body.bank_details or "").strip() or None
    ctx.conn.execute("update parties set bank_details=%s where id=%s and tenant_id=%s", (new, sid, ctx.tenant_id))
    audit(ctx, "parties", sid, f"bank details changed for {p['name']}", {"bank_details": p["bank_details"]}, {"bank_details": new})
    return reply(ctx, _supplier_view(ctx, sid))


@r.post("/suppliers/{sid}/payment/codes")
def add_supplier_code(sid: UUID, photo: UploadFile = File(...), label: str | None = Form(None, max_length=40), ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _add(ctx, photo, label, sid, _supplier(ctx, sid)["name"])
    return reply(ctx, _supplier_view(ctx, sid), 201)


@r.delete("/suppliers/{sid}/payment/codes/{cid}")
def delete_supplier_code(sid: UUID, cid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _remove(ctx, cid, sid, _supplier(ctx, sid)["name"])
    return reply(ctx, _supplier_view(ctx, sid))


def order_qr(ctx, job_id: UUID, amount: Decimal | None = None, code: UUID | None = None) -> dict:
    """The QR for an order, for the shop's screen and the customer's own page. ApiError when there is nothing to pay or no QR to show."""
    c = ctx.conn
    codes = _codes(ctx)
    if not codes:
        raise ApiError(409, "duitnow_off", OFF)
    conf = next((x for x in codes if code in (None, x["id"])), None)
    if not conf:
        raise ApiError(404, "not_found", "QR not found")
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
    k = _view(conf)
    as_is = k["as_is"]
    try:
        payload = conf["qr"] if as_is else duitnow.for_order(conf["qr"], pay, reference)
    except duitnow.QrError as e:
        raise ApiError(422, "qr_failed", str(e)) from e
    return {"payload": payload, "svg": duitnow.svg(payload), "amount": pay, "amount_in_qr": not as_is, "balance": balance, "reference": reference, "merchant": k["merchant"], "bank": k["bank"] or k["label"]}


@r.get("/jobs/{job_id}/pay-qr")
def pay_qr(job_id: UUID, amount: Decimal | None = Query(None, gt=0, lt=Decimal(10) ** 9, decimal_places=2),
           code: UUID | None = None, ctx: Ctx = Depends(read_ctx)):
    """A QR for this order: the whole balance, or `amount` (a deposit, or part of it), never more than is still owed. `code` picks one of the saved QRs (default: the first)."""
    require_perm(ctx, "record_payments")
    return reply(ctx, {**order_qr(ctx, job_id, amount, code), "note": "The customer pays the business's own account. Record the payment here once it arrives."})
