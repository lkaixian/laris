"""LARIS's own plans, paid through LARIS's Billplz account (LARIS keeps a business's customers' deposits out of this: src/api/deposits.py).
Billplz has no subscriptions, so LARIS makes a bill per month or year, reminds the owner, and signs a new licence when it is paid:
bill (14 days ahead for a year, 7 for a month) -> 3 days -> last day -> overdue, everything still works for GRACE_DAYS -> read-only until paid. Nothing is deleted.
Needs env BILLPLZ_API_KEY, BILLPLZ_X_SIGNATURE, BILLPLZ_COLLECTION_ID, LICENSE_PRIVATE_KEY and an https APP_PUBLIC_URL. With BILLPLZ_SANDBOX=1 only the
LARIS team's own business can pay, because a sandbox payment is pretend money. Prices: PRICE and ADDONS in src/license.py.
Extra photo reads are bought once, with a bill of their own (kind photos) beside the plan's; it changes no licence and no date."""
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import ai_quota, billplz, clock, db, license as lic, mailer
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, throttle, write_ctx
from .license_pay import private_key

log = logging.getLogger("laris")
r = APIRouter()
MIN_SEN = 100       # a change that costs less than RM1 is billed as RM1
QUIET_AFTER = 30    # days after the end: stop making bills nobody pays; the owner can still pay from the Licence page


def _conf() -> dict | None:
    e = {k: os.environ.get(f"BILLPLZ_{k}", "").strip() for k in ("API_KEY", "X_SIGNATURE", "COLLECTION_ID")}
    if not all(e.values()) or not os.environ.get("LICENSE_PRIVATE_KEY") or not (mailer.base_url() or "").startswith("https://"):
        return None
    return {"secret": e["API_KEY"], "xsign": e["X_SIGNATURE"], "collection": e["COLLECTION_ID"], "sandbox": os.environ.get("BILLPLZ_SANDBOX") == "1"}


def _lang(c, mail: str) -> str | None:
    x = c.execute("select language from users where lower(email)=%s and language is not null limit 1", (mail.lower(),)).fetchone()
    return x["language"] if x else None


def _owner(c, tid) -> str | None:
    """The verified owner address a licence is bound to: the one on the current licence while it is still an owner's, else the first."""
    x = c.execute("""select lower(u.email) e from users u join tenants t on t.id=u.tenant_id where t.id=%s and u.role='owner' and u.active and u.email_verified_at is not null
                     order by lower(u.email)=t.license_email desc nulls last, u.email_verified_at limit 1""", (tid,)).fetchone()
    return x["e"] if x else None


def available(c, tid) -> bool:
    conf = _conf()  # a custom licence is arranged with the LARIS team: paying for a plan here would replace it
    return bool(conf and lic.configured() and (not conf["sandbox"] or _owner(c, tid) == os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower())
                and lic.status(c, tid)["plan"] != "custom")


def _now(c) -> datetime:
    return datetime.fromtimestamp(clock.trusted_now(c)["now"], timezone.utc)


def _plus(c, at: datetime, period: str, n: int = 1) -> datetime:
    return c.execute("select ((%s::timestamptz at time zone 'Asia/Kuala_Lumpur') + %s * %s::interval) at time zone 'Asia/Kuala_Lumpur' t", (at, n, f"1 {period}")).fetchone()["t"]


def _sub(c, tid, lock=False):
    return c.execute("select * from plan_subscriptions where tenant_id=%s" + (" for update" if lock else ""), (tid,)).fetchone()


def _open_bill(c, tid, photos=False):
    return c.execute("select * from plan_bills where tenant_id=%s and status='open' and (kind='photos')=%s", (tid, photos)).fetchone()


def _void_open(c, tid, conf, photos=False) -> None:
    for b in c.execute("update plan_bills set status='void' where tenant_id=%s and status='open' and (kind='photos')=%s returning bill_id", (tid, photos)).fetchall():
        billplz.drop_bill(conf, b["bill_id"])


def no(b) -> str:
    return f"LARIS-{b['created_at'].year}-{b['seq']:05d}"


def work_out(c, tid, want: dict) -> dict:
    """What choosing `want` {plan, period, addons} costs now: {kind, value_sen, credit_sen, amount_sen, covers_from, covers_to}.
    kind start = a new period; renew = the next one, on time or late; change = pay the difference (same end date, or a new year less the unused days);
    later = a smaller plan, nothing to pay, it starts when the paid time ends; same = already on it."""
    now, s, value = _now(c), _sub(c, tid), lic.price_sen(want["plan"], want["period"], want["addons"])
    out = lambda kind, amount, frm, to, credit=0: {"kind": kind, "value_sen": value, "credit_sen": credit, "amount_sen": amount, "covers_from": frm, "covers_to": to}  # noqa: E731
    if not s:
        t = c.execute("select license_plan p, license_expires_at x from tenants where id=%s", (tid,)).fetchone()
        frm = t["x"] if t["x"] and t["x"] > now and t["p"] == want["plan"] else now  # a key we gave for the same plan is used up first
        return out("start", value, frm, _plus(c, frm, want["period"]))
    end = s["paid_until"]
    if now > end + timedelta(days=lic.GRACE_DAYS):
        return out("start", value, now, _plus(c, now, want["period"]))
    lead = timedelta(days=lic.LEAD_DAYS[s["period"]])
    same = all(want[k] == s[k] for k in ("plan", "period", "addons"))
    if now >= end or (same and now >= end - lead):
        return out("renew", value, end, _plus(c, end, want["period"]))
    if same:
        return out("same", 0, end, end)
    left = (end - now) / (end - _plus(c, end, s["period"], -1))  # the unused share of what was paid
    if want["period"] == s["period"]:
        diff = round((value - s["value_sen"]) * left)
        return out("change", max(diff, MIN_SEN), now, end) if value > s["value_sen"] else out("later", 0, end, _plus(c, end, want["period"]))
    credit = round(s["value_sen"] * left)
    if want["period"] == "year" and value - credit >= MIN_SEN:
        return out("change", value - credit, now, _plus(c, now, "year"), credit)
    return out("later", 0, end, _plus(c, end, want["period"]))


PLAN_NAME = {"starter": "Lite", "standard": "Standard", "pro": "Pro"}  # as on the Pricing page


def _bill(c, tid, want: dict, q: dict) -> dict:
    """Make the bill at Billplz and keep it. The open bill of the same sort (plan, or photo reads) is taken back."""
    conf, mail = _conf(), _owner(c, tid)
    if not mail:
        raise ApiError(422, "email_needed", "Your account needs a verified email: the licence is bound to it.")
    photos = q["kind"] == "photos"
    _void_open(c, tid, conf, photos)
    org = c.execute("select coalesce(display_name, name) n from tenants where id=%s", (tid,)).fetchone()["n"]
    b, day = mailer.base_url(), lambda d: f"{d.astimezone(lic.MY):%d %b %Y}"  # noqa: E731
    about = f"LARIS, {want['addons']['photos']:,} photo reads" if photos else f"LARIS {PLAN_NAME[want['plan']]}, {day(q['covers_from'])} to {day(q['covers_to'])}"
    made = billplz.new_bill(conf, sen=q["amount_sen"], name=org, contact=mail, fallback_email=None, due=q["covers_from"].astimezone(lic.MY).date(),
                            about=about, callback=f"{b}/webhooks/billplz", back=f"{b}/billplz/return/licence")
    return c.execute("""insert into plan_bills(tenant_id, kind, plan, period, addons, value_sen, amount_sen, covers_from, covers_to, due_at, bill_id, url, created_at)
                        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning *""",
                     (tid, q["kind"], want["plan"], want["period"], Jsonb(want["addons"]), q["value_sen"], q["amount_sen"], q["covers_from"], q["covers_to"], q["covers_from"], made["id"], made["url"], _now(c))).fetchone()


# ---------------------------------------------------------------- a bill was paid
def settle(c, bill: dict) -> str:
    """`bill` as Billplz reports it (a verified notice, or read back from the API). Once per bill: 'paid', 'already', 'open', 'unknown' or 'mismatch'."""
    b = c.execute("select * from plan_bills where bill_id=%s for update", (str(bill.get("id") or ""),)).fetchone()
    if not b:
        return "unknown"
    if b["status"] == "paid":
        return "already"
    sen = billplz.paid_sen(bill)
    if sen is None:
        return "open"
    if sen != b["amount_sen"]:
        log.warning("plan bill %s: the amount paid does not match; not applied", no(b))
        return "mismatch"
    if b["kind"] == "photos":
        return _settle_photos(c, b)
    tid, now, s = b["tenant_id"], _now(c), _sub(c, b["tenant_id"], lock=True)
    want = {k: b[k] for k in ("plan", "period", "addons")}
    end = b["covers_to"]
    if b["kind"] == "start" or b["kind"] == "renew" and now > b["covers_from"] + timedelta(days=lic.GRACE_DAYS):
        end = _plus(c, max(now, b["covers_from"]), b["period"])  # the time before paying, or while halted, is not charged
    elif s and b["kind"] == "renew" and s["paid_until"] > b["covers_from"]:
        end = _plus(c, s["paid_until"], b["period"])  # a second renewal was paid as well: it is added on, never lost
    end = max(end, s["paid_until"]) if s else end
    mail = _owner(c, tid)
    if not mail:
        raise RuntimeError("no verified owner to sign the licence for")
    org = c.execute("select coalesce(display_name, name) n from tenants where id=%s", (tid,)).fetchone()["n"]
    seats, lid = lic.PLANS[b["plan"]]["seats"] + b["addons"].get("seats", 0), str(uuid4())
    token = lic.sign(private_key(), mail, b["plan"], seats, 0, org[:200], lid=lid, expires_at=int(end.timestamp()))
    c.execute("update plan_bills set status='paid', paid_at=now() where id=%s", (b["id"],))
    c.execute("""insert into plan_subscriptions(tenant_id, plan, period, addons, value_sen, paid_until) values (%s,%s,%s,%s,%s,%s)
                 on conflict (tenant_id) do update set plan=excluded.plan, period=excluded.period, addons=excluded.addons, value_sen=excluded.value_sen,
                 paid_until=excluded.paid_until, renew=true, next=null, reminded=null, updated_at=now()""",
              (tid, want["plan"], want["period"], Jsonb(want["addons"]), b["value_sen"], end))
    c.execute("""update tenants set license_token=%s, license_id=%s, license_email=%s, license_plan=%s, license_seats=%s, license_expires_at=%s, license_activated_at=now() where id=%s""",
              (token, lid, mail, b["plan"], seats, end, tid))
    c.execute("insert into audit_log(tenant_id, actor, entity, entity_id, event, after) values (%s,'system:billplz','plan_bills',%s,%s,%s)",
              (tid, b["id"], f"plan bill {no(b)} paid", json.dumps({"license_id": lid, "plan": b["plan"], "seats": seats, "until": end.isoformat()})))  # never the token
    lic.invalidate(tid)
    try:
        mailer.send(mail, *mailer.plan_mail("paid", PLAN_NAME[b["plan"]], b["amount_sen"], end.astimezone(lic.MY).date(), b["url"], no(b), _lang(c, mail)), category="billing")
    except Exception as e:
        log.warning("billing mail failed: %s", type(e).__name__)
    return "paid"


def _settle_photos(c, b: dict) -> str:
    tid, n, mail = b["tenant_id"], b["addons"]["photos"], _owner(c, b["tenant_id"])
    c.execute("update plan_bills set status='paid', paid_at=now() where id=%s", (b["id"],))
    ai_quota.add_photos(c, tid, n)
    c.execute("insert into audit_log(tenant_id, actor, entity, entity_id, event, after) values (%s,'system:billplz','plan_bills',%s,%s,%s)",
              (tid, b["id"], f"photo reads bill {no(b)} paid", json.dumps({"photos": n})))
    try:
        if mail:
            mailer.send(mail, *mailer.plan_mail("photos", f"{n:,}", b["amount_sen"], _now(c).astimezone(lic.MY).date(), b["url"], no(b), _lang(c, mail)), category="billing")
    except Exception as e:
        log.warning("billing mail failed: %s", type(e).__name__)
    return "paid"


@r.post("/webhooks/billplz")
async def notice(request: Request):
    conf = _conf()
    if not conf or int(request.headers.get("content-length") or billplz.MAX_BODY + 1) > billplz.MAX_BODY:
        return PlainTextResponse("bad request", status_code=400)
    form = {k: v for k, v in (await request.form()).items() if isinstance(v, str)}
    if not billplz.signed(form, conf["xsign"]):
        log.warning("plan bill notice refused: X Signature does not match BILLPLZ_X_SIGNATURE")
        return PlainTextResponse("bad signature", status_code=400)

    def work():
        with db.tx("owner", "system:billplz", tenant=db.ALL_TENANTS) as c:
            settle(c, form)
    await run_in_threadpool(work)
    return PlainTextResponse("OK")


@r.get("/billplz/return/licence")
def back_from_billplz(request: Request):
    """Chooses the page only; the page then asks POST /api/license/billing/check, which asks Billplz."""
    return RedirectResponse(f"/#/licence?paid={int(request.query_params.get('billplz[paid]') == 'true')}", status_code=303)


# ---------------------------------------------------------------- the owner's page (all under /api/license: open while read-only)
class Want(BaseModel, extra="forbid"):
    plan: str = Field(pattern="^(starter|standard|pro)$")
    period: str = Field("month", pattern="^(month|year)$")
    addons: dict[str, int] = {}


def _want(body: Want) -> dict:
    offered = lic.addon_prices()
    if any(k not in offered or not 0 <= n <= lic.ADDON_MAX for k, n in body.addons.items()):
        raise ApiError(422, "bad_addon", f"Choose add-ons from the list, up to {lic.ADDON_MAX} of each.")
    return {"plan": body.plan, "period": body.period, "addons": {k: n for k, n in body.addons.items() if n}}


def _ready(ctx: Ctx) -> None:
    require_owner(ctx)
    if not available(ctx.conn, ctx.tenant_id):
        raise ApiError(409, "payment_off", "Online payment is not set up. Use Request a licence instead.")
    if _withdrawn(ctx.conn, ctx.tenant_id):
        raise ApiError(409, "licence_withdrawn", "LARIS withdrew this licence. Contact us before paying.")


def _withdrawn(c, tid) -> bool:
    return c.execute("select 1 from tenants t join license_revocations v on v.license_id=t.license_id where t.id=%s", (tid,)).fetchone() is not None


def _q_out(q: dict) -> dict:
    return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in q.items()}


def _fits(ctx: Ctx, want: dict) -> None:
    used = ctx.conn.execute("select count(*) n from users where tenant_id=%s and active", (ctx.tenant_id,)).fetchone()["n"]
    seats = lic.PLANS[want["plan"]]["seats"] + want["addons"].get("seats", 0)
    if used > seats:
        raise ApiError(409, "too_many_users", f"That plan covers {seats} users but {used} accounts are active. Deactivate some, add seats or choose a larger plan.")


@r.get("/api/license/billing")
def billing(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    c, tid = ctx.conn, ctx.tenant_id
    s = _sub(c, tid)
    bills = c.execute("select * from plan_bills where tenant_id=%s and status <> 'void' order by created_at desc limit 24", (tid,)).fetchall()
    on, pack = available(c, tid), lic.photo_pack_sen()
    left = ai_quota.usage(c, tid)["photos"] if on and pack else {"limit": None}
    return reply(ctx, {
        "photos": None if left["limit"] is None else {"unit": lic.PHOTO_PACK, "max": lic.PHOTO_PACKS_MAX, "sen": pack, "bought": left["bought"]},
        "available": on, "sandbox": bool((_conf() or {}).get("sandbox")), "prices": lic.PRICE, "addons": lic.addon_prices(), "grace_days": lic.GRACE_DAYS,
        "subscription": s and {**{k: s[k] for k in ("plan", "period", "addons", "renew", "next")}, "paid_until": s["paid_until"].isoformat(), "bills_from": (s["paid_until"] - timedelta(days=lic.LEAD_DAYS[s["period"]])).isoformat(),
                               "next_sen": lic.price_sen(**(s["next"] or {k: s[k] for k in ("plan", "period", "addons")}))},
        "bills": [{"no": no(b), "status": b["status"], "kind": b["kind"], "plan": b["plan"], "period": b["period"], "addons": b["addons"], "amount_sen": b["amount_sen"], "url": b["url"],
                   "due_at": b["due_at"].isoformat(), "covers_from": b["covers_from"].isoformat(), "covers_to": b["covers_to"].isoformat(), "paid_at": b["paid_at"] and b["paid_at"].isoformat()} for b in bills]})


@r.post("/api/license/quote")
def quote(body: Want, ctx: Ctx = Depends(write_ctx)):
    """What this choice costs today. Changes nothing."""
    _ready(ctx)
    return reply(ctx, _q_out(work_out(ctx.conn, ctx.tenant_id, _want(body))))


@r.post("/api/license/checkout")
def checkout(body: Want, ctx: Ctx = Depends(write_ctx)):
    """Choose or change the plan: {url} to pay at, or {later: date} when a smaller plan simply starts with the next bill."""
    _ready(ctx)
    c, tid, want = ctx.conn, ctx.tenant_id, _want(body)
    _fits(ctx, want)
    throttle(f"licpay:{tid}", 10, 3600, "Too many checkout attempts. Wait a while.")
    c.execute("select 1 from tenants where id=%s for update", (tid,))  # two taps make one bill
    q = work_out(c, tid, want)
    if q["kind"] == "same":
        raise ApiError(409, "same_plan", "You are already on this plan.")
    if q["kind"] == "later":
        c.execute("update plan_subscriptions set next=%s, renew=true, updated_at=now() where tenant_id=%s", (Jsonb(want), tid))
        _void_open(c, tid, _conf())  # a bill for the old choice; the scheduler makes the next one
        audit(ctx, "plan_subscriptions", tid, f"plan changes to {want['plan']} ({want['period']}) at the next bill")
        return reply(ctx, {"later": q["covers_from"].isoformat()})
    b = _open_bill(c, tid)
    fresh = b and all(b[k] == want[k] for k in want) and b["kind"] == q["kind"] and (b["kind"] == "renew" or b["created_at"] > _now(c) - timedelta(hours=12))
    if not fresh:
        b = _bill(c, tid, want, q)
        audit(ctx, "plan_bills", b["id"], f"plan bill {no(b)} made: {want['plan']} ({want['period']})")
    return reply(ctx, {"url": b["url"]})


class Photos(BaseModel, extra="forbid"):
    packs: int = Field(1, ge=1, le=lic.PHOTO_PACKS_MAX)


@r.post("/api/license/photos")
def photos(body: Photos, ctx: Ctx = Depends(write_ctx)):
    """Buy photo reads once: {url} to pay at. They are used after the plan's number and the saved ones, and do not expire."""
    _ready(ctx)
    c, tid, price = ctx.conn, ctx.tenant_id, lic.photo_pack_sen()
    if not price:
        raise ApiError(409, "photos_off", "Extra photo reads are not for sale yet.")
    s = lic.status(c, tid)
    if s["read_only"] or ai_quota.usage(c, tid)["photos"]["limit"] is None:
        raise ApiError(409, "photos_off", "Extra photo reads need an active plan.")
    throttle(f"licpay:{tid}", 10, 3600, "Too many checkout attempts. Wait a while.")
    c.execute("select 1 from tenants where id=%s for update", (tid,))  # two taps make one bill
    now, sen, addons = _now(c), body.packs * price, {"photos": body.packs * lic.PHOTO_PACK}
    b = _open_bill(c, tid, photos=True)
    if not (b and b["addons"] == addons and b["amount_sen"] == sen and b["created_at"] > now - timedelta(hours=12)):
        b = _bill(c, tid, {"plan": s["plan"], "period": "month", "addons": addons}, {"kind": "photos", "value_sen": sen, "amount_sen": sen, "covers_from": now, "covers_to": now})
        audit(ctx, "plan_bills", b["id"], f"photo reads bill {no(b)} made")
    return reply(ctx, {"url": b["url"]})


class Renew(BaseModel, extra="forbid"):
    on: bool


@r.post("/api/license/renewal")
def renewal(body: Renew, ctx: Ctx = Depends(write_ctx)):
    """Cancel (no more bills; everything works until the paid time ends) or take the cancellation back."""
    require_owner(ctx)
    if not _sub(ctx.conn, ctx.tenant_id, lock=True):
        raise ApiError(409, "no_subscription", "There is no paid plan to change.")
    ctx.conn.execute("update plan_subscriptions set renew=%s, next=null, updated_at=now() where tenant_id=%s", (body.on, ctx.tenant_id))
    if not body.on and (conf := _conf()):
        _void_open(ctx.conn, ctx.tenant_id, conf)
    audit(ctx, "plan_subscriptions", ctx.tenant_id, "plan renewal on" if body.on else "plan cancelled: ends with the paid time")
    lic.invalidate(ctx.tenant_id)
    return reply(ctx, {"renew": body.on})


@r.post("/api/license/billing/check")
def check(ctx: Ctx = Depends(write_ctx)):
    """Ask Billplz about the open bills, for the moment the owner comes back from paying and for a notice that did not arrive."""
    require_owner(ctx)
    bills, conf = [b for b in (_open_bill(ctx.conn, ctx.tenant_id, x) for x in (False, True)) if b], _conf()
    if not bills or not conf:
        return reply(ctx, {"result": "none"})
    throttle(f"plancheck:{ctx.tenant_id}", 40, 3600, "Too many checks in an hour. Wait a while.")
    got = [settle(ctx.conn, billplz.get_bill(conf, b["bill_id"])) for b in bills]
    return reply(ctx, {"result": "paid" if "paid" in got else got[0]})


# ---------------------------------------------------------------- the scheduler: bills and reminders
def stage_of(left: float, lead: int) -> str | None:
    """Which reminder is due with `left` days of paid time to go."""
    return ("halted" if left <= -lic.GRACE_DAYS else "overdue" if left <= 0 else "last" if left <= 1 else "soon" if left <= 3 else "bill" if left <= lead else None)


def run_renewals(c, tid) -> int:
    """Make the next bill when it is time and send each reminder once. Returns the emails sent."""
    s = _sub(c, tid, lock=True)
    if not s or not s["renew"] or not available(c, tid) or _withdrawn(c, tid):
        return 0
    now = _now(c)
    x = c.execute("select license_expires_at x from tenants where id=%s", (tid,)).fetchone()["x"]
    if x and x > s["paid_until"] + timedelta(days=1):
        return 0  # we gave this business a longer key by hand
    left = (s["paid_until"] - now) / timedelta(days=1)
    stage = stage_of(left, lic.LEAD_DAYS[s["period"]])
    if not stage or left < -QUIET_AFTER:
        return 0
    b = _open_bill(c, tid)
    if b and b["kind"] == "change" and b["created_at"] > now - timedelta(days=1):
        return 0  # the owner is in the middle of paying for a change
    if not b or b["kind"] == "change" or b["created_at"] < now - timedelta(days=28):  # Billplz closes a bill after 30 days
        want = s["next"] or {k: s[k] for k in ("plan", "period", "addons")}
        want["addons"] = {k: n for k, n in want["addons"].items() if k in lic.addon_prices()}
        end, value = s["paid_until"], lic.price_sen(**want)
        frm = now if stage == "halted" else end
        b = _bill(c, tid, want, {"kind": "start" if stage == "halted" else "renew", "value_sen": value, "amount_sen": value, "covers_from": frm, "covers_to": _plus(c, frm, want["period"])})
    if s["reminded"] == stage:
        return 0
    c.execute("update plan_subscriptions set reminded=%s where tenant_id=%s", (stage, tid))
    day = (s["paid_until"] + timedelta(days=lic.GRACE_DAYS if stage in ("overdue", "halted") else 0)).astimezone(lic.MY).date()
    to = _owner(c, tid)
    return int(bool(to and mailer.send(to, *mailer.plan_mail(stage, PLAN_NAME[b["plan"]], b["amount_sen"], day, b["url"], no(b), _lang(c, to)), category="billing")))
