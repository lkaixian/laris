"""What a customer says they paid (bank transfer, DuitNow QR, Touch 'n Go, cash, cheque), from the secret link of their order, and what the business does with it.
A claim changes no balance and issues no receipt. The business looks at its own account first, then records the payment (POST /jobs/{id}/payments with claim_id)
or says it did not arrive, with a reason the customer reads."""
from datetime import date
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import Response
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field

from .. import pipeline, push
from ..errors import ApiError
from .customer import _public, order_pay
from .deps import JR, Ctx, Depends, audit, read_ctx, reply, require_perm, write_ctx
from .ops import MAX_PHOTO, PHOTO_SIGS
from .routes import read_capped

r = APIRouter(prefix="/api")
MAX_BODY = MAX_PHOTO + 10_000


@r.post("/public/order/{token}/paid")
def say_paid(token: str, request: Request, amount: Decimal = Form(gt=0, lt=Decimal(10) ** 10, decimal_places=2),
             method: Literal["cash", "transfer", "duitnow", "ewallet", "cheque"] = Form(), paid_on: date = Form(),
             reference: str = Form("", max_length=100), slip: UploadFile | None = File(None)):
    """"I have paid", by the customer, with a picture of the slip if they have one. The shop is told; nothing counts as paid until the shop says so."""
    if paid_on > pipeline.today_my():
        raise ApiError(422, "future_date", "The date cannot be in the future.")
    data = read_capped(slip, MAX_PHOTO, "The picture is over 3 MB.") if slip else None
    mime = next((m for sig, m in PHOTO_SIGS.items() if data and data.startswith(sig)), None)  # from the bytes, never from what the browser says
    if data is not None and not mime:
        raise ApiError(415, "unsupported_media", "The picture must be a JPEG or PNG.")
    with _public(request, token, "job_id", write=True) as (c, link):
        tid, job = link["tenant_id"], link["ref"]
        due = order_pay(c, tid, job) if link["with_documents"] else None
        if not due:
            raise ApiError(409, "nothing_due", "Nothing is due on this order now.")
        try:
            c.execute("""insert into payment_claims(tenant_id, job_id, what, amount, method, reference, paid_on, slip, mime) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                      (tid, job, due["what"], amount, method, " ".join(reference.split()) or None, paid_on, data, mime))
        except UniqueViolation:
            raise ApiError(409, "already_told", "You already told the shop. It is checking the payment.") from None
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'customer:link','jobs',%s,'the customer says they have paid')", (tid, job))
    push.notify(tid, "payment_claim", job_id=job)
    return JR({"ok": True}, status_code=201)


def last_claim(c, tenant_id, job_id) -> dict | None:
    """The customer's own words back to them: still being checked, or not received and why."""
    x = c.execute("select status, amount, method, reason, created_at from payment_claims where job_id=%s and tenant_id=%s order by created_at desc limit 1", (job_id, tenant_id)).fetchone()
    return x if x and x["status"] != "accepted" else None


@r.get("/payment-claims")
def waiting(ctx: Ctx = Depends(read_ctx)):
    """Payments customers say they made that nobody has checked yet, oldest first."""
    require_perm(ctx, "record_payments")
    return reply(ctx, ctx.conn.execute("""select k.id, k.job_id, k.what, k.amount, k.method, k.reference, k.paid_on, k.created_at, k.slip is not null as has_slip,
                                                 coalesce(d.doc_no, j.title) as label, p.name as customer
                                           from payment_claims k join jobs j on j.id=k.job_id left join documents d on d.id=j.quote_id
                                           left join parties p on p.id=coalesce(d.party_id, j.party_id)
                                           where k.tenant_id=%s and k.status='waiting' order by k.created_at limit 100""", (ctx.tenant_id,)).fetchall())


def _claim(ctx: Ctx, cid: UUID, cols: str, lock: bool = False) -> dict:
    require_perm(ctx, "record_payments")
    x = ctx.conn.execute(f"select {cols} from payment_claims where id=%s and tenant_id=%s" + (" for update" if lock else ""), (cid, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "not found")
    return x


@r.get("/payment-claims/{cid}/slip")
def slip_picture(cid: UUID, ctx: Ctx = Depends(read_ctx)):
    x = _claim(ctx, cid, "slip, mime")
    if not x["slip"]:
        raise ApiError(404, "not_found", "no picture was sent")
    return Response(bytes(x["slip"]), media_type=x["mime"], headers={"Content-Disposition": "inline"})


class RefuseIn(BaseModel, extra="forbid"):
    reason: str = Field(min_length=3, max_length=300)


@r.post("/payment-claims/{cid}/refuse")
def refuse(cid: UUID, body: RefuseIn, ctx: Ctx = Depends(write_ctx)):
    """The money is not there. The customer sees the reason on their order page and can send it again."""
    x = _claim(ctx, cid, "job_id, status", lock=True)
    if x["status"] != "waiting":
        raise ApiError(409, "already_decided", "This one was already answered.")
    if len(body.reason.strip()) < 3:
        raise ApiError(422, "bad_param", "Say why, so the customer knows what to do.")
    ctx.conn.execute("update payment_claims set status='refused', reason=%s, decided_by=%s, decided_at=now() where id=%s", (body.reason.strip(), ctx.user_id, cid))
    audit(ctx, "jobs", x["job_id"], "payment the customer told us about was not received")
    return reply(ctx, {"ok": True})
