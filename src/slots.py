"""How many businesses each plan takes on this server: PLAN_SLOTS=free:16,starter:16,standard:4,pro:4. Unset, or a plan left out: no limit.
Enterprise and custom licences are never limited. ponytail: counts the main database only; with STORE_DOMAIN on, STORES_MAX limits the stores instead."""
import logging
import os
from contextlib import contextmanager

from . import clock, license as lic
from .errors import ApiError

log = logging.getLogger("laris")
PLANS = ("free", "starter", "standard", "pro")
KEEP_DAYS = 30   # a plan that ended keeps its place this long: as long as we still send its bill (billing.QUIET_AFTER)
HOLD_MIN = 60    # a bill just made holds a place. Paid later than this it still counts: the plan then goes one over, money taken is never refused
HELD = f"""
with t as (select * from tenants where slot <> 'internal' and id is distinct from %(me)s),
held as (
  select id, 'free' as plan from t where license_token is null and slot = 'free' and exists (select 1 from users u where u.tenant_id = t.id and u.active)
  union select id, license_plan from t where license_token is not null and license_expires_at > to_timestamp(%(now)s) - interval '{KEEP_DAYS} days'
    and not exists (select 1 from license_revocations v where v.license_id = t.license_id)
  union select t.id, b.plan from plan_bills b join t on t.id = b.tenant_id where b.status = 'open' and b.kind in ('start', 'change') and b.created_at > to_timestamp(%(now)s) - interval '{HOLD_MIN} minutes'
  union select t.id, s.next->>'plan' from plan_subscriptions s join t on t.id = s.tenant_id where s.next is not null and s.renew and s.paid_until > to_timestamp(%(now)s))
select plan, count(*) n from held group by plan"""


def caps() -> dict:
    out = {}
    for part in filter(None, (x.strip() for x in os.environ.get("PLAN_SLOTS", "").split(","))):
        k, _, n = (x.strip() for x in part.partition(":"))
        if k in PLANS and n.isdecimal():
            out[k] = int(n)
        else:
            log.error("PLAN_SLOTS: %r is not <plan>:<number>; that plan has no limit", part)
    if not lic.free_tier():
        out.pop("free", None)
    return out


@contextmanager
def _all(c):
    was = c.execute("select current_setting('laris.tenant', true) v").fetchone()["v"]
    c.execute("select set_config('laris.tenant', '*', true)")
    try:
        yield
    finally:
        c.execute("select set_config('laris.tenant', %s, true)", (was or "",))


def places(c, me=None) -> dict:
    """{plan: {left, of}} of the limited plans. `me`: a business that asks for itself, whose own place is not counted against it."""
    cap = caps()
    if not cap:
        return {}
    now = clock.trusted_now(c)["now"]
    with _all(c):
        used = {r["plan"]: r["n"] for r in c.execute(HELD, {"me": me, "now": now}).fetchall()}
    return {k: {"left": max(0, n - used.get(k, 0)), "of": n} for k, n in cap.items()}


def lock(c) -> None:
    c.execute("select pg_advisory_xact_lock(7412340004)")  # the last place goes to one business


def need(c, tid, plan: str) -> None:
    """409 plan_full unless `tid` can have a place on `plan`, or has one already."""
    if plan not in caps():
        return
    t = c.execute("select slot, license_plan p, extract(epoch from license_expires_at)::bigint x from tenants where id=%s", (tid,)).fetchone()
    if t["slot"] == "internal" or t["p"] == plan and (t["x"] or 0) > clock.trusted_now(c)["now"] - KEEP_DAYS * 86400:
        return
    lock(c)
    if (p := places(c, tid)[plan])["left"] < 1:
        raise ApiError(409, "plan_full", f"All {p['of']} places on the {lic.PLANS[plan]['name']} plan are taken. Choose another plan, or write to us.")


def full(c) -> bool:
    """No place left on any plan: nobody new can start here."""
    p = places(c)
    return len(p) == len(PLANS) and not any(x["left"] for x in p.values())
