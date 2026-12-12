"""Government compliance hub (owner only): check a TIN + registration number pair with LHDN MyInvois, prepare the SST return worksheet, and one status page for
every official connection. Nothing here files anything: LHDN is asked only when the owner presses a button, and the SST worksheet is for the owner to key into MySST.
LARIS asks LHDN as an intermediary on behalf of the business (api/einvoice.py's client and settings); an answer is stored in tin_checks and a repeat of the same
pair within 24 hours returns the stored answer without calling LHDN."""
import logging
import os
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from .. import myinvois as mi
from .. import tin_checks as tc
from ..errors import ApiError
from . import einvoice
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


@r.get("/einvoice/verify/self")
def verify_self_state(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    tin, brn = _self(ctx)
    return reply(ctx, _view(ctx, None, tin, brn))


@r.post("/einvoice/verify/self")
def verify_self(request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask LHDN whether the business's own TIN belongs to its SSM number (owner; only on this button)."""
    require_owner(ctx)
    tin, brn = _self(ctx)
    if not (tin and brn):
        raise ApiError(409, "missing_numbers", "Save your TIN (e-invoice settings) and your SSM number (business details) first.")
    return _answer(ctx, None, tin, brn, _check(ctx, request, None, tin, brn))


@r.get("/contacts/{pid}/einvoice/verify")
def verify_customer_state(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    tin, brn = _customer(ctx, pid)
    return reply(ctx, _view(ctx, pid, tin, brn))


@r.post("/contacts/{pid}/einvoice/verify")
def verify_customer(pid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask LHDN whether this customer's TIN belongs to their SSM number (owner; only on this button)."""
    require_owner(ctx)
    tin, brn = _customer(ctx, pid)
    if not (tin and brn):
        raise ApiError(409, "missing_numbers", "Save the customer's TIN and SSM number first.")
    return _answer(ctx, pid, tin, brn, _check(ctx, request, pid, tin, brn))


def _answer(ctx, party_id, tin, brn, check) -> dict:
    return reply(ctx, {**_view(ctx, party_id, tin, brn), "state": check["state"], "check": check})
