"""Government compliance hub (owner only): check a TIN + registration number pair with LHDN MyInvois, prepare the SST return worksheet, and one status page for
every official connection. Nothing here files anything: LHDN is asked only when the owner presses a button, and the SST worksheet is for the owner to key into MySST.
LARIS asks LHDN as an intermediary on behalf of the business (api/einvoice.py's client and settings); an answer is stored in tin_checks and a repeat of the same
pair within 24 hours returns the stored answer without calling LHDN."""
import logging
import os
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

from .. import myinvois as mi
from .. import pipeline, sst_return
from .. import tin_checks as tc
from ..errors import ApiError
from . import einvoice
from ..flags import need
from .accounting import INVOICES
from .deps import Ctx, audit, read_ctx, reply, require_owner, throttle, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")
CACHE_HOURS = 24


def connected() -> bool:
    return bool(os.environ.get("MYINVOIS_CLIENT_ID") and os.environ.get("MYINVOIS_CLIENT_SECRET"))


def _view(ctx: Ctx, party_id, tin, brn) -> dict:
    """What the screen needs about one pair: the newest check of exactly these numbers (in the environment the business now uses), and whether LHDN can be asked."""
    cfg = einvoice._settings(ctx.conn, ctx.tenant_id)
    env = "production" if cfg["production"] else "sandbox"
    row = tc.latest(ctx.conn, ctx.tenant_id, party_id, tin, brn, env=env)
    state = "not_checked" if not row else row["result"]
    can = bool(tin and brn)
    return {"connected": connected(), "can_check": can, "missing": [] if can else [k for k, v in (("tin", tin), ("brn", brn)) if not v],
            "environment": env, "state": state, "check": tc.out(row)}


def _check(ctx: Ctx, request: Request, party_id, tin: str, brn: str) -> dict:
    cfg = einvoice._settings(ctx.conn, ctx.tenant_id)
    env = "production" if cfg["production"] else "sandbox"
    brn = brn.strip().upper()
    hit = tc.latest(ctx.conn, ctx.tenant_id, party_id, tin, brn, env=env, within_hours=CACHE_HOURS)
    if hit:
        return tc.out(hit, cached=True)  # the same pair was asked about in the last 24 hours: no second call to LHDN
    if not cfg["tin"]:
        raise ApiError(409, "einvoice_not_set_up", "Save your own e-invoice details (your TIN) first: LHDN is asked on behalf of your business.")
    client = einvoice._client(request, cfg["production"])
    throttle(f"tin-check:{ctx.tenant_id}", 30, 3600, "Too many LHDN checks in an hour. Wait a while.")
    try:
        res = client.validate_tin(tin, "BRN", brn, on_behalf_of=cfg["tin"])
    except mi.EInvoiceError as e:
        log.info("tin check for %s not answered: %s", mi.mask(tin), e.code)
        einvoice._fail(e)
    row = ctx.conn.execute("""insert into tin_checks(tenant_id, party_id, tin, id_type, id_value, result, environment, checked_by) values (%s,%s,%s,'BRN',%s,%s,%s,%s) returning *""",
                           (ctx.tenant_id, party_id, tin, brn, res["result"], env, ctx.user_id)).fetchone()
    log.info("tin check %s / %s -> %s (%s)", mi.mask(tin), mi.mask(brn), res["result"], env)
    audit(ctx, "tin_checks", row["id"], f"LHDN check of TIN {mi.mask(tin)} and registration number {mi.mask(brn)}: {res['result']} ({env})")
    return tc.out(row)


def _self(ctx: Ctx) -> tuple[str | None, str | None]:
    t = ctx.conn.execute("select einvoice_tin as tin, ssm_no as brn from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    return t["tin"], (t["brn"] or "").strip().upper() or None


def _customer(ctx: Ctx, pid: UUID) -> tuple[str | None, str | None]:
    p = ctx.conn.execute("select tin, ssm_no as brn from parties where id=%s and tenant_id=%s and role='customer'", (pid, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "customer not found")
    return p["tin"], (p["brn"] or "").strip().upper() or None


@r.get("/einvoice/verify/self", dependencies=[need("VERIFY")])
def verify_self_state(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    tin, brn = _self(ctx)
    return reply(ctx, _view(ctx, None, tin, brn))


@r.post("/einvoice/verify/self", dependencies=[need("VERIFY")])
def verify_self(request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask LHDN whether the business's own TIN belongs to its SSM number (owner; only on this button)."""
    require_owner(ctx)
    tin, brn = _self(ctx)
    if not (tin and brn):
        raise ApiError(409, "missing_numbers", "Save your TIN (e-invoice settings) and your SSM number (business details) first.")
    return _answer(ctx, None, tin, brn, _check(ctx, request, None, tin, brn))


@r.get("/contacts/{pid}/einvoice/verify", dependencies=[need("VERIFY")])
def verify_customer_state(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    tin, brn = _customer(ctx, pid)
    return reply(ctx, _view(ctx, pid, tin, brn))


@r.post("/contacts/{pid}/einvoice/verify", dependencies=[need("VERIFY")])
def verify_customer(pid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask LHDN whether this customer's TIN belongs to their SSM number (owner; only on this button)."""
    require_owner(ctx)
    tin, brn = _customer(ctx, pid)
    if not (tin and brn):
        raise ApiError(409, "missing_numbers", "Save the customer's TIN and SSM number first.")
    return _answer(ctx, pid, tin, brn, _check(ctx, request, pid, tin, brn))


def _answer(ctx, party_id, tin, brn, check) -> dict:
    return reply(ctx, {**_view(ctx, party_id, tin, brn), "state": check["state"], "check": check})


# ---------------------------------------------------------------- SST return worksheet (prepare, never file)
class SstIn(BaseModel, extra="forbid"):
    parity: Literal[1, 2]


def _sst_row(ctx: Ctx) -> dict:
    return ctx.conn.execute("select sst_registered, sst_period_parity as parity, einvoice_tax_type as tax_type, sst_worksheet_at, coalesce(display_name, name) as business from tenants where id=%s", (ctx.tenant_id,)).fetchone()


def _sst_period(ctx: Ctx, start: date | None) -> tuple[dict, date, date]:
    t = _sst_row(ctx)
    if not t["parity"]:
        raise ApiError(409, "sst_period_not_set", "Choose your SST taxable period first (January-February or February-March cycle).")
    today = pipeline.today_my()
    if start is None:
        start = next(p["start"] for p in sst_return.recent_periods(t["parity"], today) if p["ended"])
    s, e = sst_return.period_of(start, t["parity"])
    if s != start:
        raise ApiError(422, "not_a_period_start", f"A taxable period starts on {s}, not {start}.")
    return t, s, e


def _sst_sheet(ctx: Ctx, start: date | None) -> tuple[dict, dict]:
    t, s, e = _sst_period(ctx, start)
    rows = ctx.conn.execute(INVOICES, (ctx.tenant_id, s, e)).fetchall()
    return t, sst_return.worksheet(rows, s, e, t["tax_type"])


@r.get("/gov/sst")
def sst_state(ctx: Ctx = Depends(read_ctx)):
    """The owner's SST period choice, recent taxable periods with their filing deadlines, and the worksheet's last preparation."""
    require_owner(ctx)
    t, today = _sst_row(ctx), pipeline.today_my()
    per = sst_return.recent_periods(t["parity"], today) if t["parity"] else []
    nxt = sst_return.next_deadline(t["parity"], today) if t["parity"] else None
    return reply(ctx, {"registered": t["sst_registered"], "parity": t["parity"], "periods": per, "next_deadline": nxt, "last_prepared": t["sst_worksheet_at"],
                       "remind_days": sst_return.REMIND_DAYS, "layout": sst_return.LAYOUT_STATUS, "label": sst_return.LABEL})


@r.put("/gov/sst")
def sst_choose(body: SstIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set sst_period_parity=%s, sst_reminded_for=null where id=%s", (body.parity, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"SST taxable period cycle set to {body.parity}")
    return sst_state(ctx)


@r.get("/gov/sst/worksheet")
def sst_worksheet(start: date | None = None, ctx: Ctx = Depends(read_ctx)):
    """The worksheet as figures, each traceable to its invoices. Nothing is filed and nothing is recorded."""
    require_owner(ctx)
    return reply(ctx, _sst_sheet(ctx, start)[1])


def _prepared(ctx: Ctx, w: dict, kind: str) -> None:
    ctx.conn.execute("update tenants set sst_worksheet_at=now() where id=%s", (ctx.tenant_id,))
    audit(ctx, "tenants", ctx.tenant_id, f"SST worksheet {w['period']['from']} to {w['period']['to']} exported as {kind}")


@r.get("/gov/sst/worksheet.csv")
def sst_csv(start: date | None = None, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _, w = _sst_sheet(ctx, start)
    _prepared(ctx, w, "CSV")
    return Response(sst_return.csv_text(w), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="sst-worksheet-{w["period"]["from"]}-{w["period"]["to"]}.csv"'})


@r.get("/gov/sst/worksheet.pdf")
def sst_pdf(start: date | None = None, lang: Literal["en", "ms", "zh", "ta"] = Query("en"), ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    t, w = _sst_sheet(ctx, start)
    _prepared(ctx, w, "PDF")
    return Response(sst_return.pdf(w, t["business"], lang), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="sst-worksheet-{w["period"]["from"]}-{w["period"]["to"]}.pdf"'})


NOT_CONNECTED = [  # (key, why): shown as plain words on the Government page
    ("ssm", "SSM direct lookup: SSM sells company data to approved parties only, and charges per search."),
    ("kwsp", "KWSP (EPF): employer contributions go through KWSP i-Akaun Majikan, which has no open API for small software."),
    ("perkeso", "PERKESO (SOCSO): the employer portal has no open API; filing needs approval as a partner."),
    ("mydigital_id", "MyDigital ID: sign-in with it needs the government's approval as a relying party."),
]


@r.get("/gov/status")
def status(ctx: Ctx = Depends(read_ctx)):
    """One page for every official connection. Read-only: it asks LHDN nothing, it only reads what LARIS already holds."""
    require_owner(ctx)
    t = ctx.conn.execute("""select einvoice_tin as tin, ssm_no as brn, einvoice_production as production, sst_registered, sst_period_parity as parity, sst_worksheet_at,
                                   duitnow_proxy_type, duitnow_proxy_value, duitnow_merchant_city, duitnow_mcc from tenants where id=%s""", (ctx.tenant_id,)).fetchone()
    p = ctx.conn.execute("select dpo_name, dpo_email, dpo_phone from tenant_privacy where tenant_id=%s", (ctx.tenant_id,)).fetchone() or {}
    brn = (t["brn"] or "").strip().upper()
    verified = tc.verified_on(ctx.conn, ctx.tenant_id, t["tin"], brn) if t["tin"] and brn else None
    mi_state = "not_connected" if not connected() else "connected" if t["production"] else "sandbox"
    return reply(ctx, {
        "myinvois": {"state": mi_state},
        "tin_verified_on": verified,
        "sst": {"registered": t["sst_registered"], "period_chosen": bool(t["parity"]), "last_prepared": t["sst_worksheet_at"]},
        "duitnow_set": bool(t["duitnow_proxy_type"] and t["duitnow_proxy_value"] and t["duitnow_merchant_city"] and t["duitnow_mcc"]),
        "pdpa_dpo_named": bool(p.get("dpo_name") and (p.get("dpo_email") or p.get("dpo_phone"))),
        "not_connected": [{"key": k, "why": w} for k, w in NOT_CONNECTED]})
