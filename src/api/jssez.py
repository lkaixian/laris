"""The Supplier Passport (formerly the buyer profile) a business can send to a Singapore or JS-SEZ buyer: one secret, revocable, read-only link. It shows what the owner
wrote about the business and figures worked out by fixed rules (src/readiness.py). Never costs, margins, customer names or prices.
The link follows the other public links: only the token's SHA-256 is stored, it expires, one generic 404, rate limited."""
import csv
import io
import secrets
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal
from uuid import UUID
from xml.sax.saxutils import escape

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import auth, db, duitnow, mailer, passport, passport_pdf, pipeline
from ..flags import all_flags, need, on
from . import chat_check
from ..errors import ApiError
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_owner, throttle, write_ctx

r = APIRouter(prefix="/api")
LINK_DAYS = 180


def _revoke(ctx: Ctx) -> int:
    return ctx.conn.execute("update buyer_links set revoked_at=now() where tenant_id=%s and revoked_at is null", (ctx.tenant_id,)).rowcount


@r.get("/settings/buyer-link")
def link_status(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    x = ctx.conn.execute("""select created_at, expires_at, last_used_at from buyer_links where tenant_id=%s and revoked_at is null and expires_at > now()
                            order by created_at desc limit 1""", (ctx.tenant_id,)).fetchone()
    about = ctx.conn.execute("select buyer_about from tenants where id=%s", (ctx.tenant_id,)).fetchone()["buyer_about"]
    return reply(ctx, {"link": x, "about": about})


@r.get("/settings/passport/preview")
def passport_preview(ctx: Ctx = Depends(read_ctx)):
    """Owner only: exactly what a buyer sees, built by the same function as the public page."""
    require_owner(ctx)
    return reply(ctx, passport.build(ctx.conn, ctx.tenant_id, pipeline.today_my()))


class About(BaseModel, extra="forbid"):
    about: str = Field(max_length=1000)


@r.put("/settings/buyer-link/about")
def put_about(body: About, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set buyer_about=%s where id=%s", (body.about.strip() or None, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "supplier passport description changed")
    return reply(ctx, {"ok": True})


@r.post("/settings/buyer-link")
def new_link(request: Request, ctx: Ctx = Depends(write_ctx)):
    """A new link (owner); the old one stops working. The address is shown once: only its hash is stored. LARIS sends nothing."""
    require_owner(ctx)
    _revoke(ctx)
    tok = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)
    ctx.conn.execute("insert into buyer_links(tenant_id,token_hash,expires_at,created_by) values (%s,%s,%s,%s)",
                     (ctx.tenant_id, auth.token_hash(tok), expires, ctx.user_id))
    audit(ctx, "tenants", ctx.tenant_id, "supplier passport link created")
    return reply(ctx, {"path": f"/#/p/{tok}", "expires_at": expires, "qr": duitnow.svg(f"{mailer.base_url() or str(request.base_url).rstrip('/')}/#/p/{tok}")}, 201)


@r.delete("/settings/buyer-link")
def revoke_link(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if _revoke(ctx):
        audit(ctx, "tenants", ctx.tenant_id, "supplier passport link revoked")
    return reply(ctx, {"ok": True})


# ---------- ESG starter report: recorded waste plus what the owner types. A carbon figure is quantity times the owner's own factor: an estimate. ----------
ESG_DAYS = 365
# An official factor is only OFFERED, with its source: it is used only when the owner ticks it (the entry then records factor_source). LARIS supplies no other factors.
GEF = {"id": "gef-2024-peninsular", "factor": Decimal("0.740"), "unit": "kg CO2e per kWh", "year": 2024, "region": "Peninsular Malaysia",
       "source": "Energy Commission (Suruhanjaya Tenaga), Grid Emission Factor in Malaysia 2022-2024 (Provisional), published 23 Feb 2026", "status": "provisional, TO VERIFY at the publisher"}
# The Simplified ESG Disclosure Guide (SEDG) for SMEs in Supply Chains, Basic level (Capital Markets Malaysia). Item codes are not confirmed: "TO VERIFY", never guessed.
SEDG = [("electricity", "Electricity use"), ("waste", "Waste"), ("material", "Materials used"), ("carbon", "Greenhouse gas estimate")]


class Entry(BaseModel, extra="forbid"):
    month: str = Field(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")
    kind: Literal["electricity", "material"]
    label: str = Field(min_length=1, max_length=80)
    qty: Decimal = Field(gt=0, lt=Decimal(10) ** 9, decimal_places=3)
    unit: str = Field(min_length=1, max_length=12)
    factor: Decimal | None = Field(None, ge=0, lt=Decimal(10) ** 6, decimal_places=6)
    use_official_factor: bool = False  # the owner ticked "use this factor": the server fills in the official one and records it


def _report(c, tenant_id, today: date) -> dict:
    since = today - timedelta(days=ESG_DAYS)
    entries = c.execute("""select id, to_char(month, 'YYYY-MM') as month, kind, label, qty, unit, factor, factor_source from esg_entries
                           where tenant_id=%s and month > %s order by month desc, kind, label""", (tenant_id, since)).fetchall()
    for x in entries:
        x["estimate_kg"] = None if x["factor"] is None else (x["qty"] * x["factor"]).quantize(Decimal("0.1"), ROUND_HALF_UP)
    waste = c.execute("""select reason, uom, sum(qty) as qty, count(*) as entries from waste_log where tenant_id=%s and wasted_on > %s
                         group by reason, uom order by reason, uom""", (tenant_id, since)).fetchall()
    known = [x["estimate_kg"] for x in entries if x["estimate_kg"] is not None]
    answered = {"electricity": any(x["kind"] == "electricity" for x in entries), "material": any(x["kind"] == "material" for x in entries), "waste": bool(waste), "carbon": bool(known)}
    return {"from": since + timedelta(days=1), "to": today, "entries": entries, "waste": waste, "suggested_factor": {**GEF, "factor": str(GEF["factor"])},
            "sedg": [{"key": k, "label": lbl, "code": "TO VERIFY", "answered": answered[k]} for k, lbl in SEDG],
            "estimate_kg": sum(known) if known else None, "without_factor": len(entries) - len(known)}


@r.get("/esg")
def esg(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _report(ctx.conn, ctx.tenant_id, pipeline.today_my()))


@r.post("/esg")
def add_entry(body: Entry, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    month = date.fromisoformat(body.month + "-01")
    if month > pipeline.today_my():
        raise ApiError(422, "future_date", "That month has not started yet.")
    factor, src = body.factor, None
    if body.use_official_factor:
        if body.kind != "electricity" or body.unit.strip().lower() != "kwh":
            raise ApiError(422, "factor_not_for_this", f"The official factor is {GEF['unit']}: it fits electricity entered in kWh only.")
        factor, src = GEF["factor"], GEF["id"]
    x = ctx.conn.execute("""insert into esg_entries(tenant_id,month,kind,label,qty,unit,factor,factor_source,created_by) values (%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                         (ctx.tenant_id, month, body.kind, body.label.strip(), body.qty, body.unit.strip(), factor, src, ctx.user_id)).fetchone()
    return reply(ctx, {"id": x["id"]}, 201)


@r.delete("/esg/{eid}")
def delete_entry(eid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("delete from esg_entries where id=%s and tenant_id=%s returning id", (eid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    return reply(ctx, {"ok": True})


def _rows(rep: dict) -> list[list[str]]:
    rows = [["Section", "Month or reason", "Item", "Quantity", "Unit", "Factor (kg CO2e per unit)", "Carbon estimate (kg CO2e)"]]
    for x in rep["entries"]:
        rows.append([x["kind"], x["month"], x["label"], f"{x['qty']:f}", x["unit"], "" if x["factor"] is None else f"{x['factor']:f}" + (" (official: Energy Commission GEF 2024, provisional)" if x["factor_source"] else ""),
                     "" if x["estimate_kg"] is None else f"{x['estimate_kg']:f}"])
    for w in rep["waste"]:
        rows.append(["waste", w["reason"], f"{w['entries']} log entries", f"{w['qty']:f}", w["uom"], "", ""])
    rows += [["SEDG Basic item (code TO VERIFY)", x["label"], "answered" if x["answered"] else "empty", "", "", "", ""] for x in rep["sedg"]]
    return rows


ESG_NOTE = ("Figures are recorded or typed by the business and are not audited. A carbon figure is an estimate: the quantity multiplied by an "
            "emission factor typed by the business. Rows without a factor have no carbon figure.")


@r.get("/esg/export")
def export(format: Literal["csv", "pdf"] = "csv", ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    rep = _report(ctx.conn, ctx.tenant_id, pipeline.today_my())
    name = ctx.conn.execute("select coalesce(display_name, name) as n from tenants where id=%s", (ctx.tenant_id,)).fetchone()["n"]
    title = f"ESG starter report: {name}, {rep['from']} to {rep['to']}"
    if format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        # a typed label must never run as a formula in a spreadsheet
        w.writerows([[title], [ESG_NOTE], *[["'" + v if v[:1] in ("=", "+", "-", "@") else v for v in row] for row in _rows(rep)]])
        data, mime = buf.getvalue().encode("utf-8-sig"), "text/csv"
    else:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        s, out = getSampleStyleSheet(), io.BytesIO()
        cell = lambda v: Paragraph(escape(v), s["BodyText"])
        t = Table([[cell(v) for v in row] for row in _rows(rep)], repeatRows=1)
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        total = "" if rep["estimate_kg"] is None else f"Carbon estimate for rows with a factor: {rep['estimate_kg']:f} kg CO2e."
        SimpleDocTemplate(out, pagesize=landscape(A4), title=title).build(
            [Paragraph(escape(title), s["Title"]), t, Spacer(1, 12), Paragraph(total, s["BodyText"]), Paragraph(escape(ESG_NOTE), s["BodyText"])])
        data, mime = out.getvalue(), "application/pdf"
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="esg-report.{format}"'})


@r.get("/jssez/flags")
def flags():
    """Which JS-SEZ 2.0 modules are switched on: the web app hides the screens of the others. Public: it holds nothing about any business."""
    return JR(all_flags())


@contextmanager
def _open_link(token: str, request: Request):
    """Throttle, then find the live link; yields (connection, tenant id) with row-level security set to that business. One generic 404 for any bad link."""
    throttle(f"profile:{auth.client_ip(request)}", 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "buyer:link", tenant=db.ALL_TENANTS) as c:
        link = c.execute("select id, tenant_id from buyer_links where token_hash=%s and revoked_at is null and expires_at > now()",
                         (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
        if not link:
            raise ApiError(404, "not_found", "This link is not valid.")
        c.execute("select set_config('laris.tenant', %s, true)", (str(link["tenant_id"]),))
        c.execute("update buyer_links set last_used_at=now() where id=%s", (link["id"],))
        yield c, link["tenant_id"]


@r.get("/public/passport/{token}")
@r.get("/public/profile/{token}")  # the address issued links used before the rename: kept so no sent link breaks
def public_passport(token: str, request: Request):
    with _open_link(token, request) as (c, tid):
        d = passport.build(c, tid, pipeline.today_my())
    return JR(d)  # the fixed lines of src/passport.py: nothing else about the business, its customers or its money leaves through this page


@r.get("/public/passport/{token}/pdf")
def public_passport_pdf(token: str, request: Request, lang: Literal["en", "ms"] = "en"):
    with _open_link(token, request) as (c, tid):
        d = passport.build(c, tid, pipeline.today_my())
        org = c.execute("select logo_data_url, letterhead_data_url from tenants where id=%s", (tid,)).fetchone()
    url = f"{mailer.base_url() or str(request.base_url).rstrip('/')}/#/p/{token}"
    return Response(passport_pdf.pdf(d, org, lang, url), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="supplier-passport.pdf"', "Cache-Control": "no-store"})


@r.get("/jssez/chat-checks/summary", dependencies=[need("CHATCHECK")])
def chat_checks_summary(ctx: Ctx = Depends(read_ctx)):
    """Owner only. What the anonymous Telegram readiness checks of this business add up to: counts, averages and shares, never one check's answers."""
    require_owner(ctx)
    q = ctx.conn.execute
    n, avg = q("select count(*) n, round(avg(score), 1) a from chat_readiness_checks where tenant_id=%s", (ctx.tenant_id,)).fetchone().values()
    no = {k: None for k in chat_check.KEYS}
    if n:
        no = {k: round(100 * x["c"] / n) for k in chat_check.KEYS for x in [q("select count(*) filter (where answers->>%s = 'no') c from chat_readiness_checks where tenant_id=%s", (k, ctx.tenant_id)).fetchone()]}
    # a group of fewer than 5 checks shows "<5" and no average: with one or two respondents a district would point at a person
    group = lambda by: [{"key": x["k"], "count": x["n"] if x["n"] >= 5 else "<5", "avg_score": float(x["a"]) if x["n"] >= 5 else None} for x in q(
        f"""select {by} k, count(*) n, round(avg(score), 1) a from chat_readiness_checks where tenant_id=%s group by 1 order by n desc, k""", (ctx.tenant_id,)).fetchall()]
    return reply(ctx, {"count": n, "avg_score": None if avg is None else float(avg), "no_share_pct": no,
                       "by_district": group("coalesce(district, 'skipped')"),
                       "by_month": sorted(group("to_char(created_at at time zone 'Asia/Kuala_Lumpur', 'YYYY-MM')"), key=lambda x: x["key"])})


@r.get("/jssez/financing-pack", dependencies=[need("FINPACK")])
def financing_pack(format: Literal["pdf", "json"] = "pdf", lang: Literal["en", "ms", "zh", "ta"] = "en", ctx: Ctx = Depends(write_ctx)):
    """Owner only. The business's own figures laid out for a lender or programme officer (src/finpack.py). Every download is recorded in the activity log."""
    from .. import finpack
    from .accounting import INVOICES
    from .receivables import open_invoices
    require_owner(ctx)
    today = pipeline.today_my()
    first = finpack._month_starts(today)[0]
    d = finpack.gather(ctx.conn, ctx.tenant_id, today, ctx.conn.execute(INVOICES, (ctx.tenant_id, first, today)).fetchall(), open_invoices(ctx.conn, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"financing pack downloaded ({format})")
    if format == "json":
        return reply(ctx, d)
    org = ctx.conn.execute("select logo_data_url, chop_data_url, letterhead_data_url from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return Response(finpack.pdf(d, org, lang), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="financing-pack.pdf"', "Cache-Control": "no-store"})
