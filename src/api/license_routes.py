"""Licence status, activation (owner), and "request a licence" (owner). Verification and time: src/license.py, src/clock.py."""
import base64
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import AfterValidator, BaseModel, Field

from .. import ai_services, db, features, clock, cloud, license as lic, mailer, slots
from ..error_words import say
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, svc, throttle, write_ctx

r = APIRouter(prefix="/api")
BAD = "That licence key is not valid."


def _bad(hint: str = ""):
    raise ApiError(422, "invalid_license", f"{BAD} ({hint})" if hint else BAD)


@r.get("/license/plans")  # public: the sign-in / signup pages show it too
def plans():
    left = {}
    if slots.caps():
        with db.tx("staff", "plans", tenant=db.ALL_TENANTS, main=True) as c:
            left = slots.places(c)
    return {"plans": [{"key": k, "name": v["name"], "seats": v["seats"], "quotes_month": v["quotes_month"], **({"slots": left[k]} if k in left else {}),
                       "price": say("Free" if k == "free" else f"RM {lic.PRICE['month'][k]} / month" if k in lic.PRICE["month"] else "Contact us", mailer.LANG.get())} for k, v in lic.PLANS.items()]}


@r.get("/license")
def get_license(ctx: Ctx = Depends(read_ctx)):
    o = _offer(ctx) if ctx.owner else None  # not cached with the status: it changes the moment the issuer sends a licence
    offer = {"plan": o[1]["plan"], "seats": lic.seats(o[1]), "expires_at": lic.ends(o[1]), "name": lic.plan_name(o[1]["plan"], o[1].get("custom"))} if o else None
    prof = ctx.conn.execute("select profile from tenants where id=%s", (ctx.tenant_id,)).fetchone()["profile"] if ctx.owner else None
    picked = {} if prof is None else {"chosen_plan": prof.get("chosen") or ""}  # "" = the plan finder was skipped
    s = lic.status(ctx.conn, ctx.tenant_id)
    if s["standing"] and not ctx.owner:  # why is between us and the owner
        s = {**s, "standing": {**s["standing"], "reason": None}}
    return reply(ctx, {**picked, **s, "offer": offer, "quotes": lic.quote_usage(ctx.conn, ctx.tenant_id)})  # staff see the same status; the key and its holder stay in the database


@r.post("/license/check")
def check_now(ctx: Ctx = Depends(write_ctx)):
    """Enterprise: ask the LARIS licence service now instead of waiting for the next scheduled check (the owner pressed Check now)."""
    require_owner(ctx)
    throttle(f"liccheck:{ctx.tenant_id}", 6, 3600, "You can check 6 times an hour. The server also checks by itself every 15 minutes.")
    cloud.check_licences()
    return reply(ctx, lic.status(ctx.conn, ctx.tenant_id))


class Activate(BaseModel, extra="forbid"):
    key: str = Field(min_length=1, max_length=lic.MAX_TOKEN)


def _owner_email(ctx: Ctx) -> str | None:
    """The activating owner's VERIFIED email (users.email + email_verified_at), lowercase; None when the account has none."""
    u = ctx.conn.execute("select lower(email) e from users where id=%s and email_verified_at is not null", (ctx.user_id,)).fetchone()
    return u["e"] if u else None


def proven_emails(ctx: Ctx) -> list[str]:
    """Every address this account has proven: the one it has now, then earlier ones (src/api/account.py). A key issued to any of them is this person's."""
    u = ctx.conn.execute("select lower(email) e, past_emails from users where id=%s and email_verified_at is not null", (ctx.user_id,)).fetchone()
    return [u["e"], *u["past_emails"]] if u and u["e"] else []


def issuer_email() -> str:
    return os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()


@r.post("/license")
def activate(body: Activate, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return _activate(ctx, body.key)


def _activate(ctx: Ctx, key: str):
    """The one activation path: POST /api/license {key} and POST /api/license/accept-offer both end here."""
    throttle(f"license:{ctx.tenant_id}", 10, 3600, "Too many licence attempts. Try again later.")
    lic.refresh(ctx.conn)
    if not lic.configured():
        raise ApiError(409, "licensing_off", "This installation does not enforce licences.")
    p, why = lic.inspect(key)
    if why == "fields":  # signed by us, with something this version has never heard of (a custom licence on an older Enterprise copy)
        raise ApiError(422, "update_needed", "This licence key is genuine, but it was made for a newer version of LARIS than this server runs. Update LARIS on this server, then enter the key again.")
    if not p:
        _bad()  # signature / format: nothing about which check failed
    mine = proven_emails(ctx)
    if not mine:
        _bad("your account needs a verified email")
    if p["email"] not in mine:
        _bad("not for this email")
    if lic.revoked(ctx.conn, p["lid"]):
        _bad("withdrawn")
    if lic.on_own_server() and not lic.own_server(p):
        raise ApiError(422, "website_license", "This licence key is for LARIS on our website. A server of your own needs a LARIS Enterprise key.")
    clk = clock.trusted_now(ctx.conn)
    if p["expires_at"] <= clk["now"]:
        _bad("expired")
    # Offline too long (UDP/123 blocked) is not a reason to refuse a valid key: the expiry above is judged against max(system clock, watermark),
    # so a clock that is not behind the watermark cannot make a key look valid for longer. The status stays clock_unverified (read-only) until NTP answers.
    if clk["unverified"] and clk["behind"]:
        raise ApiError(409, "clock_unverified", "The server cannot confirm today's date. Connect it to the internet and try again.")
    used = ctx.conn.execute("select count(*) n from users where tenant_id=%s and active", (ctx.tenant_id,)).fetchone()["n"]
    if (lic.seats(p) or used) < used:
        raise ApiError(409, "too_many_users", f"This licence covers {p['seats']} users but {used} accounts are active. Deactivate some or get a larger licence.")
    try:
        ctx.conn.execute("""update tenants set license_token=%s, license_id=%s, license_email=%s, license_plan=%s, license_seats=%s,
                            license_expires_at=to_timestamp(%s), license_activated_at=now() where id=%s""",
                         (key.strip(), p["lid"], mine[0], p["plan"], p["seats"], p["expires_at"], ctx.tenant_id))
    except psycopg.errors.UniqueViolation:  # RLS hides other tenants' rows, the unique index does not
        raise ApiError(409, "license_in_use", "That licence is already used by another organisation.")
    audit(ctx, "tenants", ctx.tenant_id, "license activated", None,
          {"license_id": p["lid"], "plan": p["plan"], "seats": p["seats"], "expires_at": datetime.fromtimestamp(p["expires_at"], timezone.utc).isoformat()})  # never the token
    lic.invalidate(ctx.tenant_id)
    ai_services.set_licence(key.strip())  # what opens LARIS Cloud, on an own server that uses it
    return reply(ctx, lic.status(ctx.conn, ctx.tenant_id))


class Request_(BaseModel, extra="forbid"):
    plan: str = Field(pattern="^(" + "|".join(lic.PLANS) + ")$")
    seats: int = Field(ge=1, le=1000)
    note: str | None = Field(None, max_length=1000)


@r.post("/license/request", status_code=202)  # allowed while unlicensed (lic.ALLOWED)
def request_license(body: Request_, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    u = ctx.conn.execute("select lower(email) e, name, language from users where id=%s", (ctx.user_id,)).fetchone()
    if not u["e"]:
        raise ApiError(422, "email_needed", "Your account needs an email address so we can reply.")
    slots.need(ctx.conn, ctx.tenant_id, body.plan)
    throttle(f"licreq:{ctx.tenant_id}", 3, 86400, "You can send 3 licence requests a day. We have your earlier ones.")
    org = ctx.conn.execute("select coalesce(display_name, name) n from tenants where id=%s", (ctx.tenant_id,)).fetchone()["n"]
    # one waiting request per business: asking again changes it (a checkout row is left alone, its plan is what gets paid for)
    old = ctx.conn.execute("""update license_requests set requested_by=%s, email=%s, plan=%s, seats=%s, note=%s where id = (select id from license_requests
                              where tenant_id=%s and status='new' and coalesce(note,'') not in ('checkout started','paid online') order by created_at desc limit 1) returning id""",
                           (ctx.user_id, u["e"], body.plan, body.seats, body.note, ctx.tenant_id)).fetchone()
    rid = (old or ctx.conn.execute("insert into license_requests(tenant_id, requested_by, email, plan, seats, note) values (%s,%s,%s,%s,%s,%s) returning id",
                                   (ctx.tenant_id, ctx.user_id, u["e"], body.plan, body.seats, body.note)).fetchone())["id"]
    audit(ctx, "license_requests", rid, f"license requested: {body.plan} x{body.seats}")
    text = f"Organisation: {org}\nAccount: {u['name']} <{u['e']}>\nPlan: {body.plan}, seats: {body.seats}\nNote: {body.note or '-'}\nRequest id: {rid}"
    if issuer := os.environ.get("LICENSE_ISSUER_EMAIL", "").strip():
        bg.add_task(svc(request).mail, issuer, f"LARIS licence request: {org}", text, category="license-request")
    bg.add_task(svc(request).mail, u["e"], *mailer.licence_asked_mail(u["name"], body.plan, lic.seats({"plan": body.plan, "seats": body.seats}), rid, u["language"]), category="license-request")  # mail() never raises and is a no-op when email is off
    return reply(ctx, {"ok": True, "id": rid}, 202)


@r.post("/license/free")
def take_free(ctx: Ctx = Depends(write_ctx)):
    """A business that signed up while the Free plan was full takes a place on it once there is one."""
    require_owner(ctx)
    lic.invalidate(ctx.tenant_id)
    if not lic.free_tier() or lic.status(ctx.conn, ctx.tenant_id)["status"] != "missing":
        raise ApiError(409, "not_for_free", "This business cannot change to the Free plan here. Write to us.")
    slots.need(ctx.conn, ctx.tenant_id, "free")
    ctx.conn.execute("update tenants set slot='free' where id=%s", (ctx.tenant_id,))
    audit(ctx, "tenants", ctx.tenant_id, "Free plan taken")
    lic.invalidate(ctx.tenant_id)
    return reply(ctx, lic.status(ctx.conn, ctx.tenant_id))


# ---- the platform operator's web page: the browser signs, the server only verifies (docs/licensing.md "Issuing from the web page")
def _offer(ctx: Ctx):
    """(request row, payload) of the newest issued, unexpired, not yet activated licence for this tenant's owner email, else None."""
    mine = proven_emails(ctx)
    if not mine:
        return None
    for q in ctx.conn.execute("""select id, issued_token from license_requests q where status = 'issued' and issued_token is not null and lower(email) = %s
                                 and not exists (select 1 from license_revocations v where v.license_id = q.issued_license_id)
                                 and issued_token is distinct from (select license_token from tenants where id = q.tenant_id) order by issued_at desc""", (mine[0],)).fetchall():
        p, _ = lic.inspect(q["issued_token"])
        if p and p["email"] in mine and p["expires_at"] > time.time() and not lic.own_server(p):
            return q, p
    return None


@r.post("/license/accept-offer")
def accept_offer(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    lic.refresh(ctx.conn)
    o = _offer(ctx)
    if not o:
        raise ApiError(404, "no_offer", "There is no licence waiting for you.")
    out = _activate(ctx, o[0]["issued_token"])
    ctx.conn.execute("update license_requests set issued_token = null where id = %s", (o[0]["id"],))
    return out


def is_admin(ctx: Ctx) -> bool:
    """Platform admin = a signed-in owner whose verified email is LICENSE_ISSUER_EMAIL."""
    return bool(not db.STORE.get() and ctx.owner and issuer_email() and _owner_email(ctx) == issuer_email())


def _admin(ctx: Ctx):
    """Anyone but the platform admin gets 404, so the page does not advertise itself. The website asks only when /api/me says `desk`."""
    if not is_admin(ctx):
        raise ApiError(404, "not_found", "Not found.")
    lic.refresh(ctx.conn)


@contextmanager
def _all_tenants(ctx: Ctx):
    """Cross-tenant reads and writes for the admin endpoints only (after _admin): scope '*' for a moment, then back to this tenant."""
    ctx.conn.execute("select set_config('laris.tenant', '*', true)")
    try:
        yield
    finally:
        ctx.conn.execute("select set_config('laris.tenant', %s, true)", (str(ctx.tenant_id),))


def _customs(ctx: Ctx) -> dict:
    """The badges of the custom licences in use or waiting on this website, as signed: {"custom:<name>": {color, name}}."""
    with _all_tenants(ctx):
        held = ctx.conn.execute("""select license_token k from tenants where license_plan = 'custom' and license_token is not null
                                   union select issued_token from license_requests q where plan = 'custom' and status = 'issued' and issued_token is not null
                                     and not exists (select 1 from license_revocations v where v.license_id = q.issued_license_id)""").fetchall()
    own = [p["custom"] for t in held if (p := lic.inspect(t["k"])[0]) and p.get("custom") and not lic.own_server(p)]
    return {lic.look_key("custom", c): {"color": c["color"], "name": c["name"]} for c in sorted(own, key=lambda c: c["name"].lower())}


@r.get("/license/admin/config")
def admin_config(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    looks = {k: {"color": c, "name": lic.PLANS[k]["name"]} for k, c in lic.BADGE.items()} | _customs(ctx)
    return reply(ctx, {"public_key": lic.raw_key() or None, "source": lic.source(), "enforced": lic.configured(), "features": list(features.FEATURES),
                       "badges": {k: {**v, **lic.badges().get(k, {})} for k, v in looks.items()}})


def _color(c: str) -> str:
    if not lic.color_ok(c):
        raise ValueError("not a badge colour")
    return c


class Look(BaseModel, extra="forbid"):
    color: Annotated[str, AfterValidator(_color)] = Field(max_length=20)
    name: str = Field("", max_length=40)


@r.put("/license/admin/badges")
def admin_badges(body: dict[str, Look], ctx: Ctx = Depends(write_ctx)):
    """The badge of each plan and each custom licence beside the account name, for everyone on this server. An empty name is its own."""
    _admin(ctx)
    own = {k: lic.PLANS[k]["name"] for k in lic.BADGE} | {k: v["name"] for k, v in _customs(ctx).items()}
    if set(body) - set(own):
        raise ApiError(422, "unknown_plan", "No such plan.")
    looks = {k: {"color": v.color, **({"name": v.name.strip()} if v.name.strip() not in ("", own[k]) else {})} for k, v in body.items()}
    lic.set_badges(ctx.conn, looks, ctx.user_id)
    audit(ctx, "license_config", ctx.tenant_id, "plan badges changed", None, looks)
    return reply(ctx, {"ok": True})


class PublicKey(BaseModel, extra="forbid"):
    public_key: str = Field(min_length=1, max_length=200)
    confirm: bool = False


@r.post("/license/admin/public-key")
def admin_public_key(body: PublicKey, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    if lic.source() == "environment":
        raise ApiError(409, "key_from_environment", "The public key is set by the server environment; change it there.")
    key = lic.parse_key(body.public_key.strip())
    if key is None:
        raise ApiError(422, "bad_key", "That is not a base64 Ed25519 public key (32 bytes).")
    with _all_tenants(ctx):
        held = [t["license_token"] for t in ctx.conn.execute("select license_token from tenants where license_token is not null").fetchall()]
    n = sum(lic.inspect(t, key)[0] is None for t in held)  # licences this key would stop verifying
    if n and not body.confirm:
        raise ApiError(409, "would_invalidate", f"{n} organisation(s) hold a licence that this key does not verify.", licences=n)
    lic.set_key(ctx.conn, base64.b64encode(key.public_bytes_raw()).decode(), ctx.user_id)
    audit(ctx, "license_config", ctx.tenant_id, "license public key set", None, {"fingerprint": lic.fingerprint(key), "licences_invalidated": n})
    return reply(ctx, {"public_key": lic.raw_key(), "source": lic.source(), "enforced": lic.configured()})


@r.get("/license/admin/requests")
def admin_requests(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute("""select q.id, coalesce(t.display_name, t.name) org, q.email, q.plan, q.seats, q.note, q.created_at, q.status, q.issued_token
                                   from license_requests q join tenants t on t.id = q.tenant_id where (q.status = 'issued' or (q.status = 'new' and q.plan <> 'custom'))  -- a custom one is made and signed in one go, further down the page
                                   and not (q.status = 'new' and exists (select 1 from license_requests i where i.tenant_id = q.tenant_id and i.status = 'issued' and i.issued_at >= q.created_at))
                                   order by q.created_at desc""").fetchall()
    out = []
    for q in rows:
        p = lic.inspect(q["issued_token"])[0] if q["issued_token"] else None
        out.append({"id": q["id"], "org": q["org"], "email": q["email"], "plan": q["plan"], "seats": q["seats"], **({"note": q["note"]} if q["note"] else {}),
                    "requested_at": q["created_at"], "status": "issued" if q["status"] == "issued" else "pending",
                    "offer_expires_at": lic.ends(p) if p else None})
    return reply(ctx, out)


class Issue(BaseModel, extra="forbid"):
    request_id: str = Field(min_length=1, max_length=64)
    token: str = Field(min_length=1, max_length=lic.MAX_TOKEN)


@r.post("/license/admin/issue")
def admin_issue(body: Issue, request: Request, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    try:
        rid = str(UUID(body.request_id))
    except ValueError:
        raise ApiError(404, "request_not_found", "No such licence request.")
    with _all_tenants(ctx):
        q = ctx.conn.execute("select id, email, plan, seats from license_requests where id = %s and status in ('new', 'issued')", (rid,)).fetchone()
    if not q:
        raise ApiError(404, "request_not_found", "No such licence request.")
    p, _ = lic.inspect(body.token)  # the same strict verification as activation, under the configured public key
    if not p:
        _bad()
    order = list(lic.PLANS)
    same = p["plan"] == q["plan"]  # custom is only ever issued as custom
    if (p["email"] != q["email"].lower() or p["seats"] > q["seats"]
            or not (same or (p["plan"] in order and q["plan"] in order and order.index(p["plan"]) <= order.index(q["plan"])))):
        raise ApiError(422, "token_mismatch", "The signed licence does not match the request (email, plan or seats).")
    token = body.token.strip()
    with _all_tenants(ctx):
        ctx.conn.execute("update license_requests set status = 'issued', issued_token = %s, issued_at = now(), issued_license_id = %s where id = %s",
                         (token, p["lid"], rid))
    if (c := p.get("custom")) and (k := lic.look_key("custom", c)) in lic.badges():
        lic.set_badges(ctx.conn, {**lic.badges(), k: {**lic.badges()[k], "color": c["color"]}}, ctx.user_id)  # the colour just chosen wins over the saved one
    audit(ctx, "license_requests", rid, f"license issued: {p['plan']} x{p['seats']}", None, {"license_id": p["lid"], "email": p["email"]})  # never the token
    emailed = bool(svc(request).mail(p["email"], *mailer.license_mail(lic.plan_name(p["plan"], p.get("custom")), lic.seats(p), token, lic.own_server(p), "custom" in p), category="license"))  # best effort: mail() never raises
    return reply(ctx, {"ok": True, "emailed": emailed})


# ---- the licence desk: every business on this server, change / renew, revoke, restore
_OWNER_MAIL = """(select lower(u.email) from users u where u.tenant_id = t.id and u.role = 'owner' and u.active and u.email_verified_at is not null
                  order by lower(u.email) = t.license_email desc nulls last, u.email_verified_at limit 1)"""


def _business(ctx: Ctx, tenant_id: str) -> dict:
    """One business by id (call inside _all_tenants); 404 when there is none."""
    try:
        tid = str(UUID(tenant_id))
    except ValueError:
        tid = None
    t = tid and ctx.conn.execute(f"select t.id, coalesce(t.display_name, t.name) org, t.license_id, {_OWNER_MAIL} email from tenants t where t.id = %s", (tid,)).fetchone()
    if not t:
        raise ApiError(404, "business_not_found", "No such business.")
    return t


@r.get("/license/admin/licences")
def admin_licences(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute(f"""select t.id, coalesce(t.display_name, t.name) org, t.license_token, {_OWNER_MAIL} email,
                                    (select count(*) from users u where u.tenant_id = t.id and u.active) seats_used,
                                    (select q.issued_token from license_requests q where q.tenant_id = t.id and q.status = 'issued' and q.issued_license_id is distinct from t.license_id
                                      and (q.plan in ('enterprise', 'custom') or q.issued_at > coalesce(t.license_activated_at, '-infinity')) and not exists (select 1 from license_revocations v where v.license_id = q.issued_license_id)
                                      order by q.issued_at desc limit 1) sent,
                                    (select v.reason from license_revocations v where v.tenant_id = t.id order by v.revoked_at desc limit 1) reason,
                                    exists (select 1 from license_revocations v where v.license_id = t.license_id) revoked,
                                    (select count(*) from account_standing s where s.tenant_id = t.id and s.level <> 'good') notices,
                                    (select greatest(0, extract(day from now() - b.due_at))::int from plan_bills b where b.tenant_id = t.id and b.status = 'open') unpaid_days
                                    from tenants t order by 2""").fetchall()
        steps = {t["id"]: lic.standing(ctx.conn, t["id"]) for t in rows if t["notices"]}
    now, out = time.time(), []
    for t in rows:
        p = lic.inspect(t["license_token"])[0] if t["license_token"] else None
        left = (p["expires_at"] - now) / 86400 if p else 0
        c = p.get("custom") if p else None
        state = ("revoked" if t["revoked"] else "none" if not t["license_token"] else "invalid" if not p else "expired" if left <= 0
                 else "expiring" if left <= lic.EXPIRING_DAYS else "active")
        out.append({"id": t["id"], "org": t["org"], "email": t["email"], "seats_used": t["seats_used"], "status": state,
                    "plan": p["plan"] if p else None, "seats": lic.seats(p) if p else None, "expires_at": lic.ends(p) if p else None, "custom": c and {**c, "color": lic.badges().get(lic.look_key("custom", c), c)["color"]},
                    "sent_plan": t["sent"] and {"name": lic.plan_name(k["plan"], k.get("custom")), "own_server": lic.own_server(k)} if (k := lic.inspect(t["sent"])[0]) else None, "revoke_reason": t["reason"],
                    "standing": steps.get(t["id"]), "notices": t["notices"], "unpaid_days": t["unpaid_days"] or 0})  # sent: signed and not used here, as an Enterprise key never is
    return reply(ctx, out)


class Grant(BaseModel, extra="forbid"):
    plan: str = Field(pattern="^(starter|standard|pro|enterprise|custom)$")
    seats: int = Field(ge=1, le=1000)


@r.post("/license/admin/licences/{tenant_id}/request")
def admin_grant(tenant_id: str, body: Grant, ctx: Ctx = Depends(write_ctx)):
    """Open a request for a business that did not ask (upgrade, renewal, replacement); the browser then signs it and calls /license/admin/issue."""
    _admin(ctx)
    with _all_tenants(ctx):
        t = _business(ctx, tenant_id)
        if not t["email"]:
            raise ApiError(422, "email_needed", "This business has no owner with a verified email.")
        args = (t["email"], body.plan, body.seats, t["id"])
        q = ctx.conn.execute("""update license_requests set email=%s, plan=%s, seats=%s, created_at=now()
                                where tenant_id=%s and status='new' and note='from the licence desk' returning id""", args).fetchone()
        q = q or ctx.conn.execute("insert into license_requests(email, plan, seats, tenant_id, note) values (%s,%s,%s,%s,'from the licence desk') returning id", args).fetchone()
    return reply(ctx, {"id": q["id"], "email": t["email"], "org": t["org"]})


class Revoke(BaseModel, extra="forbid"):
    reason: str = Field(min_length=1, max_length=300)


@r.post("/license/admin/licences/{tenant_id}/revoke")
def admin_revoke(tenant_id: str, body: Revoke, ctx: Ctx = Depends(write_ctx)):
    """Withdraw every licence this business holds or has waiting."""
    _admin(ctx)
    with _all_tenants(ctx):
        t = _business(ctx, tenant_id)
        ctx.conn.execute("""insert into license_revocations(license_id, tenant_id, reason)
                            select lid, %(t)s, %(why)s from (select license_id lid from tenants where id = %(t)s
                              union select issued_license_id from license_requests where tenant_id = %(t)s and status = 'issued') x
                            where lid is not null on conflict (license_id) do nothing""", {"t": t["id"], "why": body.reason})
        if not ctx.conn.execute("select 1 from license_revocations where tenant_id=%s", (t["id"],)).fetchone():
            raise ApiError(409, "nothing_to_revoke", "This business has no licence to revoke.")
    lic.invalidate(t["id"])
    audit(ctx, "tenants", t["id"], "license revoked", None, {"business": t["org"], "reason": body.reason})
    return reply(ctx, {"ok": True})


@r.post("/license/admin/licences/{tenant_id}/restore")
def admin_restore(tenant_id: str, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        t = _business(ctx, tenant_id)
        ctx.conn.execute("delete from license_revocations where tenant_id=%s", (t["id"],))
    lic.invalidate(t["id"])
    audit(ctx, "tenants", t["id"], "license restored", None, {"business": t["org"]})
    return reply(ctx, {"ok": True})


class Standing(BaseModel, extra="forbid"):
    level: str = Field(pattern="^(good|warning|limited|suspended)$")
    reason: str = Field(min_length=3, max_length=500)
    urgent: bool = False


WARN_DAYS = 7  # /terms, "When we suspend or end access"


@r.put("/license/admin/licences/{tenant_id}/standing")
def admin_standing(tenant_id: str, body: Standing, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Good, warning, limited (nothing goes out to customers) or suspended (read-only). Always a person's decision with a reason, which the owner gets by email and reads under Licence.
    The two that take something away need a warning that has stood for 7 days, or `urgent`."""
    _admin(ctx)
    reason = " ".join(body.reason.split())
    if len(reason) < 3:
        raise ApiError(422, "reason_needed", "Write the reason: the owner reads it.")
    with _all_tenants(ctx):
        t = _business(ctx, tenant_id)
        if t["id"] == ctx.tenant_id:
            raise ApiError(409, "own_account", "This is your own business. You would lock yourself out.")
        ctx.conn.execute("select 1 from tenants where id=%s for update", (t["id"],))  # two people at once: the second sees what the first did
        was = lic.standing(ctx.conn, t["id"])
        warned = ctx.conn.execute("""select min(set_at) <= now() - %s * interval '1 day' ok from account_standing
                                     where tenant_id=%s and id > coalesce((select max(id) from account_standing where tenant_id=%s and level='good'), 0)""",
                                  (WARN_DAYS, t["id"], t["id"])).fetchone()["ok"]
        if body.level == "good" and not was:
            raise ApiError(409, "already_good", "This account is in good standing already.")
        if body.level in ("limited", "suspended") and not warned and not body.urgent:
            raise ApiError(409, "warn_first", f"Warn the owner first and give {WARN_DAYS} days to put it right, as our terms say. If people are in danger or the law requires it now, tick Urgent.")
        ctx.conn.execute("insert into account_standing(tenant_id, level, reason, urgent) values (%s,%s,%s,%s)", (t["id"], body.level, reason, body.urgent and not warned))
        x = t["email"] and ctx.conn.execute("select language from users where lower(email)=%s and language is not null limit 1", (t["email"],)).fetchone()
    lic.invalidate(t["id"])
    audit(ctx, "tenants", t["id"], "account standing set", {"level": (was or {}).get("level", "good")}, {"business": t["org"], "level": body.level, "reason": reason, "urgent": body.urgent})
    emailed = bool(t["email"] and svc(request).mail(t["email"], *mailer.standing_mail(body.level, t["org"], reason, x["language"] if x else None), category="license"))
    return reply(ctx, {"ok": True, "emailed": emailed})
