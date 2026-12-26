"""The shop's own words in what its customers get with a paper: one short text per kind, added under LARIS's opening line. The facts (number, amount, link) stay LARIS's."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from .. import doc_mail, mailer, quote_doc
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, write_ctx

r = APIRouter(prefix="/api/settings/mail-words")
Kind = Literal["quote", "proforma", "invoice", "receipt", "delivery_order"]


class Words(BaseModel, extra="forbid"):
    kind: Kind
    text: str = Field(max_length=500)

    @field_validator("text")
    @classmethod
    def tidy(cls, v):
        return "\n".join(x.strip() for x in v.replace("\x00", "").splitlines() if x.strip())


def _all(ctx: Ctx) -> dict:
    return ctx.conn.execute("select mail_own as words, doc_language as language from tenants where id=%s", (ctx.tenant_id,)).fetchone()


@r.get("")
def words(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _all(ctx))


@r.put("")
def save(body: Words, ctx: Ctx = Depends(write_ctx)):
    """An empty text takes the shop's words away again."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set mail_own = case when %s = '' then mail_own - %s else mail_own || %s end where id=%s",
                     (body.text, body.kind, Jsonb({body.kind: body.text}), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"own words for the {body.kind} email changed")
    return reply(ctx, _all(ctx))


@r.post("/preview")
def preview(body: Words, ctx: Ctx = Depends(read_ctx)):
    """The email as a customer would see it, with a made-up customer and amounts. Nothing is sent or saved."""
    require_owner(ctx)
    t = ctx.conn.execute("select doc_language as lang, white_label from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    day, cost = date.today() + timedelta(days=14), Decimal(450)
    line = {"line_no": 1, "description": "Sample item", "qty": Decimal(1), "uom": None, "unit_price": cost, "discount_pct": None, "tax_rate": None, "is_header": False}
    m = quote_doc.compose(quote_doc.org(ctx.conn, ctx.tenant_id), {"doc_no": "SAMPLE-001", "issued_on": date.today(), "created_at": None, "valid_until": day, "currency": "MYR"}, "Sample Customer", [line])
    logo = mailer.shop_logo(m["issuer"]["logo_url"])
    url = f"{mailer.base_url() or 'https://example.com'}/"
    if body.kind == "quote":
        subject, _, html = mailer.quote_mail(m, None, url, t["lang"], logo, t["white_label"], own=body.text)
    else:
        m |= {"deposit": {"amount": cost / 2}, "balance_due": Decimal(0) if body.kind == "receipt" else cost, "due_on": str(day)}
        subject, _, html = doc_mail.mail(body.kind, m, t["lang"], url, False, logo, t["white_label"], own=body.text)
    return reply(ctx, {"subject": subject, "html": html.replace("cid:logo", m["issuer"]["logo_url"] or "")})
