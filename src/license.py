"""Signed software licence: `LARIS1.<b64url(payload json)>.<b64url(ed25519 signature over those payload bytes)>`.
The app only ever holds the PUBLIC key: env LICENSE_PUBLIC_KEY (base64 of the raw 32 bytes), the file src/license_public.key, or the license_config row set from the admin page
(same text; no key is committed). No key configured = licensing is off and the app behaves as before. A deterrent, not DRM (docs/licensing.md)."""
import base64
import binascii
import hashlib
import json
import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from psycopg.rows import dict_row

from . import clock, db
from .errors import ApiError
from .own import own as on_own_server

log = logging.getLogger("laris")
PREFIX, KEYFILE = "LARIS1", Path(__file__).resolve().parent / "license_public.key"
FIELDS = {"v", "lid", "email", "org", "plan", "seats", "issued_at", "expires_at"}
MAX_TOKEN, MAX_TS, MAX_SEATS, EXPIRING_DAYS, CACHE_SECONDS = 4096, 4102444800, 10_000, 14, 60  # MAX_TS = year 2100
LINK_GRACE_DAYS = 14  # Enterprise with the licence service switched on (LARIS_CLOUD_URL): days a copy may go without an answer from it
B64 = re.compile(r"^[A-Za-z0-9_-]+$")
# ponytail: static catalog in code.
# ai_month: model calls (customer chat, assistant, document reading) per calendar month; photos_month: catalog photos read by the vision model per month.
# Both are the owner's: ai_month 800 / 3,000 / 8,000 and photos_month 300 / 1,200 / 2,700 (a photo costs about RM0.004, a page full of products up to RM0.03). The Pricing page (web/src/Pricing.tsx) repeats them.
# Unused photo reads are saved, up to half of photos_month (src/ai_quota.py).
# voice_month: minutes of customers' voice notes turned into text per calendar month (a minute costs about RM0.013). Not in Enterprise or a custom licence: no limit here.
# tools_month: lookups by the owner's own AI tools, where it is not TOOLS_TIMES the messages (src/ai_quota.py); None = no limit. They cost us next to nothing: that AI does the thinking.
# seats None: no limit on people, whatever number is inside the key (seats() below).
# quotes_month: quotes SENT to customers per calendar month (None = no limit). Only the free plan has one; the owner's number is "20 a month" (LARIS 2.0 list).
# storage_mb: what the plan includes in the database (the owner's numbers: 100 MB, 1, 3 and 5 GB). Shown under Database and storage, never enforced. None = the customer's own disk.
# forms_day: answers to all Builder forms of a business in 24 hours (src/api/forms.py); an owner may set less for a form. None, and a custom licence: no limit.
# site_pages: web pages in a shop's own uploaded website (src/api/shop_site.py). Only Free has a number: every plan can have a website, Free a small one.
PLANS = {"free": {"name": "Free", "seats": 1, "ai_month": 100, "photos_month": 10, "voice_month": 20, "quotes_month": 20, "storage_mb": 100, "forms_day": 100, "site_pages": 1},
         "starter": {"name": "Lite", "seats": 3, "ai_month": 800, "tools_month": 2000, "photos_month": 300, "voice_month": 500, "quotes_month": None, "storage_mb": 1024, "forms_day": 300},
         "standard": {"name": "Standard", "seats": 15, "ai_month": 3000, "tools_month": 10000, "photos_month": 1200, "voice_month": 1500, "quotes_month": None, "storage_mb": 3072, "forms_day": 1000},
         "pro": {"name": "Pro", "seats": None, "ai_month": 8000, "tools_month": 80000, "photos_month": 2700, "voice_month": 3000, "quotes_month": None, "storage_mb": 5120, "forms_day": 3000},
         # Enterprise: the customer runs the server, the web page and the backups themselves (docs/ENTERPRISE.md): no limit on people or lookups. REAL DATA needed:
         # the owner's AI allowance for the cloud AI route (src/api/cloud.py); 20,000 photo reads are the owner's, the 30,000 messages are a placeholder until set.
         "enterprise": {"name": "Enterprise", "seats": None, "ai_month": 30000, "tools_month": None, "photos_month": 20000, "quotes_month": None, "storage_mb": None, "forms_day": None}}
# A licence outside the catalogue: plan "custom" with its own name, badge colour, limits (None = no limit) and the parts of LARIS it leaves out
# (src/features.py). All of it is in the signed key, so nobody but the issuer can change it.
CUSTOM_SINCE = "2026.0.3"  # the first LARIS Enterprise that reads them (repeated in web/src/IssuerLicences.tsx)
CUSTOM = {"name", "color", "ai_month", "photos_month", "quotes_month", "storage_mb", "off", "own_server"}
# The badge beside the account name. The operator can change these on the Issue licences page (license_config.badges); a custom licence brings its own to start with.
# A colour is one of these, or two joined ("blue-purple") for a gradient. Both must take the same text colour (dark on LIGHT, white on the others):
# then the text keeps 4.5 to 1 along the whole blend (tests/test_badge_colors.py, which also compares the copies in PlanBadge.tsx and style.rs).
COLORS = ("none", "gray", "yellow", "red", "purple", "blue", "green", "orange", "pink", "teal", "amber")
LIGHT = {"yellow", "amber"}
BADGE = {"free": "none", "starter": "gray", "standard": "yellow", "pro": "red", "enterprise": "purple"}
# RM per period, before SST: the owner's numbers, repeated on the Pricing page (tests/test_billing.py compares the two). A year costs ten months.
PRICE = {"month": {"starter": 39, "standard": 89, "pro": 169}, "year": {"starter": 390, "standard": 890, "pro": 1690}}
# Extras a paid plan can add, sold in these units. REAL DATA needed: the owner sets each monthly price (RM) in the environment; no price = not offered.
ADDONS = {"seats": ("ADDON_SEAT_RM", 1), "storage": ("ADDON_STORAGE_RM", 1), "ai": ("ADDON_AI_RM", 1000)}  # one user; 1 GB; 1,000 AI messages a month
ADDON_MAX = 100
SEATS_IN_KEY = 1000  # a key always holds a number (every LARIS ever released checks that): this one stands in it for a plan without a limit
# Photo reads bought once, used last and kept until used. REAL DATA needed: the owner sets the price of a pack (RM) in PHOTO_PACK_RM; no price = not offered.
PHOTO_PACK, PHOTO_PACKS_MAX = 500, 20
GRACE_DAYS = 7                       # a renewal bill may be overdue this long before changes pause (src/api/billing.py)
LEAD_DAYS = {"month": 7, "year": 14}  # days before the end the next bill is made
MY = timezone(timedelta(hours=8))
BLOCKING = ("missing", "expired", "invalid", "clock_unverified", "check_required", "suspended")  # statuses that put an enforced installation into read-only mode
ALLOWED = ("/api/license", "/api/admin/tickets", "/api/admin/ticket-answers", "/api/admin/two-step-resets", "/api/me/sessions", "/api/me/password", "/api/me/email", "/api/me/confirm", "/api/me/2fa", "/api/me/app", "/api/me/passkeys", "/api/settings/devices",
           "/api/me/business/deletion")  # writes that stay open: licensing itself, and keeping one's own account safe
_CACHE: dict = {}


def _env_sen(env: str) -> int:
    """A price in RM from the environment, in sen; 0 = none set, so not offered."""
    try:
        return max(0, round(float(os.environ.get(env, "").strip() or 0) * 100))
    except ValueError:
        log.error("%s is not a number: that add-on is not offered", env)
        return 0


def photo_pack_sen() -> int:
    return _env_sen("PHOTO_PACK_RM")


def addon_prices() -> dict:
    """{key: {unit, month, year}} in sen, only the add-ons the owner has priced."""
    out = {}
    for k, (env, unit) in ADDONS.items():
        if sen := _env_sen(env):
            out[k] = {"unit": unit, "month": sen, "year": sen * 10}
    return out


def price_sen(plan: str, period: str, addons: dict) -> int:
    p = addon_prices()
    return PRICE[period][plan] * 100 + sum(p[k][period] * n for k, n in addons.items() if k in p)


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---- the public key: env / file first, else the one row of license_config (set from the platform admin page; src/api/license_routes.py)
_DB: dict = {"raw": "", "at": None, "badges": {}}  # the dashboard key, cached CACHE_SECONDS; set() and invalidate() reset it


BUILT_IN = ""  # LARIS-Enterprise.exe: enterprise/windows/build.ps1 writes our key here, then compiles this file. Beats the file, the setting and the dashboard


def _env_raw() -> str:
    """A program that carries our key (every release we make) answers only to it: a setting must not be able to put another key in its place."""
    return BUILT_IN or (KEYFILE.read_text(encoding="utf-8").strip() if KEYFILE.is_file() else "") or os.environ.get("LICENSE_PUBLIC_KEY", "").strip()


def refresh(conn) -> None:
    """Reload the dashboard key when the cached copy is older than CACHE_SECONDS. Cheap: call it wherever a connection is at hand."""
    if _DB["at"] is not None and time.monotonic() - _DB["at"] < CACHE_SECONDS:
        return
    if db.STORE.get():  # one key for the whole installation, and it is the front door's: a store's own table says nothing
        with db.tx(tenant=db.ALL_TENANTS, main=True) as main, db.within(None):
            return refresh(main)
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute("select public_key, badges from license_config").fetchone()
    _DB.update(raw=(row["public_key"] or "").strip() if row else "", badges=row["badges"] if row else {}, at=time.monotonic())


def set_key(conn, raw: str, user_id) -> None:
    conn.execute("""insert into license_config(id, public_key, set_by, set_at) values (true, %s, %s, now())
                    on conflict (id) do update set public_key = excluded.public_key, set_by = excluded.set_by, set_at = excluded.set_at""", (raw, user_id))
    invalidate()
    _DB.update(raw=raw, at=time.monotonic())


def raw_key() -> str:
    return _env_raw() or _DB["raw"]


def source() -> str | None:
    return "environment" if _env_raw() else "dashboard" if _DB["raw"] else None


def parse_key(raw: str) -> Ed25519PublicKey | None:
    try:
        return Ed25519PublicKey.from_public_bytes(base64.b64decode(raw, validate=True)) if raw else None
    except (ValueError, binascii.Error):
        return None


def fingerprint(key: Ed25519PublicKey) -> str:
    return hashlib.sha256(key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).hexdigest()[:12]


def free_tier() -> bool:
    """FREE_TIER=1: on an enforced installation a business with no licence key runs on the Free plan (1 user, 20 quotes sent a month) instead of read-only.
    Off by default, so existing installations keep today's behaviour until the owner of the product turns it on. An expired or invalid licence is never downgraded to free."""
    return os.environ.get("FREE_TIER") == "1" and not on_own_server()  # Free is for our website: an own server needs its key


def configured() -> bool:
    """Enforcement is on exactly when a public key is configured (even a broken one: that fails closed)."""
    return bool(raw_key())


def public_key() -> Ed25519PublicKey | None:
    raw = raw_key()
    key = parse_key(raw)
    if raw and key is None:
        log.error("the licence public key (env / src/license_public.key / dashboard) is not a base64 Ed25519 public key (32 bytes): no licence can verify")
    return key


def key_seats(plan: str, extra: int = 0) -> int:
    """The number of people to write into a new key for this plan."""
    n = PLANS[plan]["seats"]
    return SEATS_IN_KEY if n is None else n + extra


def seats(p: dict) -> int | None:
    """How many people a key covers; None = no limit."""
    return None if PLANS.get(p["plan"], p)["seats"] is None else p["seats"]


# ---- issue (the issuer's tool and tests; the app itself never signs)
def sign(private: Ed25519PrivateKey, email: str, plan: str, seats: int, days: int, org: str = "", now: int | None = None, lid: str | None = None,
         expires_at: int | None = None, custom: dict | None = None) -> str:
    now = int(time.time()) if now is None else now
    payload = {"v": 1, "lid": lid or str(uuid4()), "email": email.strip().lower(), "org": org, "plan": plan, "seats": seats,
               "issued_at": now, "expires_at": expires_at or now + days * 86400, **({"custom": custom} if custom else {})}
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    return f"{PREFIX}.{_b64(body)}.{_b64(private.sign(body))}"


# ---- verify
def _int(v, lo, hi) -> bool:
    return type(v) is int and lo <= v <= hi


def color_ok(c) -> bool:
    a, _, b = c.partition("-") if isinstance(c, str) else ("", "", "")
    return c in COLORS or (a in COLORS and b in COLORS and a != b and "none" not in (a, b) and (a in LIGHT) == (b in LIGHT))


def _custom_ok(c) -> bool:
    return (isinstance(c, dict) and c.keys() == CUSTOM and isinstance(c["name"], str) and 0 < len(c["name"].strip()) <= 40 and c["name"].isprintable()
            and color_ok(c["color"]) and type(c["own_server"]) is bool and all(c[k] is None or _int(c[k], 0, 10**8) for k in ("ai_month", "photos_month", "quotes_month", "storage_mb"))
            and isinstance(c["off"], list) and len(c["off"]) <= 50 and all(isinstance(k, str) and re.fullmatch(r"[a-z0-9_]{1,30}", k) for k in c["off"]))


def _valid(p) -> bool:
    """Strict shape: exactly these fields, these types and ranges. "custom" is there exactly when the plan is custom."""
    try:
        return (isinstance(p, dict) and p.keys() == (FIELDS | {"custom"} if p.get("plan") == "custom" else FIELDS) and (p["plan"] != "custom" or _custom_ok(p["custom"])) and p["v"] == 1 and type(p["v"]) is int
                and isinstance(p["lid"], str) and (u := UUID(p["lid"])).version == 4 and str(u) == p["lid"]
                and isinstance(p["email"], str) and p["email"] == p["email"].lower() and len(p["email"]) <= 254 and "@" in p["email"]
                and isinstance(p["org"], str) and len(p["org"]) <= 200
                and isinstance(p["plan"], str) and re.fullmatch(r"[a-z0-9_-]{1,30}", p["plan"]) is not None
                and _int(p["seats"], 1, MAX_SEATS) and _int(p["issued_at"], 0, MAX_TS) and _int(p["expires_at"], 1, MAX_TS)
                and p["expires_at"] > p["issued_at"])
    except (ValueError, KeyError, AttributeError):
        return False


def valid(token: str) -> bool:
    """Is what this key says well formed? For the issuer's tool, before a key goes out; the signature is not looked at."""
    return len(token) <= MAX_TOKEN and _valid(json.loads(_unb64(token.split(".")[1])))


def inspect(token, key: Ed25519PublicKey | None = None) -> tuple[dict | None, str | None]:
    """(payload, None) for a token whose signature and fields verify, else (None, reason): no_key | malformed | signature | fields.
    Expiry is NOT judged here (status() does, with trusted time). `key`: verify under this key instead of the configured one."""
    if key is None and not configured():
        return None, "no_key"
    key = key or public_key()
    if key is None:
        return None, "no_key"
    if not isinstance(token, str) or len(token) > MAX_TOKEN:
        return None, "malformed"
    parts = token.strip().split(".")
    if len(parts) != 3 or parts[0] != PREFIX or not all(B64.match(x) for x in parts[1:]):
        return None, "malformed"
    try:
        body, sig = _unb64(parts[1]), _unb64(parts[2])
        key.verify(sig, body)
        payload = json.loads(body)
    except InvalidSignature:
        return None, "signature"
    except (ValueError, binascii.Error):  # bad base64 / json / utf-8 (a signed body that is not json is also refused)
        return None, "malformed"
    return (payload, None) if _valid(payload) else (None, "fields")


# ---- status
def invalidate(tenant_id=None):
    if tenant_id:
        _CACHE.pop(tenant_id, None)
    else:
        _CACHE.clear()
        _DB.update(raw="", at=None)


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def ends(p: dict) -> str | None:
    """When a licence ends. MAX_TS is how a key says: never."""
    return None if p["expires_at"] >= MAX_TS else _iso(p["expires_at"])


def limits(x: dict) -> dict | None:
    """The limits of a status or of a key's payload: its own when custom, else the plan's. None = nothing limits it (or no such plan)."""
    return x.get("custom") or PLANS.get(x.get("plan") or "")


def plan_name(plan: str, custom: dict | None = None) -> str:
    return (custom or PLANS.get(plan) or {"name": plan})["name"]


def own_server(p: dict) -> bool:
    """Is this key for a server the customer runs, not for this website?"""
    return p["plan"] == "enterprise" or bool((p.get("custom") or {}).get("own_server"))


def look_key(plan: str, custom: dict | None = None) -> str:
    """Where a badge's look is kept in license_config.badges: the plan, or "custom:" and the licence's name."""
    return f"custom:{custom['name']}" if custom else plan


def badge(s: dict) -> dict | None:
    """{name, color} to show beside the account name, from a status; a gradient adds {to}, so an older app shows its first colour. None = show nothing (Free, or no licence)."""
    if not (own := limits(s)):
        return None
    look = _DB["badges"].get(look_key(s["plan"], s.get("custom")), {})
    color = look.get("color") or own.get("color") or BADGE[s["plan"]]
    a, _, b = color.partition("-")
    return None if a == "none" else {"name": look.get("name") or own["name"], "color": a, **({"to": b} if b else {})}


def badges() -> dict:
    return _DB["badges"]


def set_badges(conn, looks: dict, user_id) -> None:
    conn.execute("""insert into license_config(id, badges, set_by) values (true, %s, %s) on conflict (id) do update set badges = excluded.badges""", (json.dumps(looks), user_id))
    _DB.update(badges=looks)


def revoked(conn, license_id) -> bool:
    return conn.execute("select 1 from license_revocations where license_id=%s", (license_id,)).fetchone() is not None


def _link(conn, tenant_id, now) -> dict:
    """The licence service's last answer for an Enterprise copy that uses it: {last_ok, days_left (of the 14), last_error}. No row yet = nothing has failed."""
    row = conn.execute("select extract(epoch from last_ok_at)::bigint ok, last_error from license_link where tenant_id=%s", (tenant_id,)).fetchone()
    if not row:
        return {"last_ok": None, "days_left": LINK_GRACE_DAYS, "last_error": None}
    return {"last_ok": _iso(row["ok"]), "days_left": max(0, LINK_GRACE_DAYS - max(0, int((now - row["ok"]) // 86400))), "last_error": row["last_error"]}


# What waits while an account is limited: whatever goes out to people who are not in the business, and its public pages (shut()). Everything else works.
SENDS = re.compile(r"/api/(documents/[^/]+/(send|whatsapp)|deal-docs/[^/]+/(send|delivery-link)|jobs/[^/]+/deposit-link|receivables/reminders/run|rfq|inbox/[^/]+/reply|followups/[^/]+|chain/[^/]+/shipping-requests|website/publish|shop/site/live|forms/[^/]+/publish|forum|forum/[^/]+/posts)")
LIMITED = "Your LARIS account is limited, so nothing can be sent to customers now. The owner can see why, and appeal, under Licence."


def standing(conn, tenant_id) -> dict | None:
    """The step the LARIS team set for this account, {level, reason, since}; None = good."""
    x = conn.execute("select level, reason, set_at as since from account_standing where tenant_id=%s order by id desc limit 1", (tenant_id,)).fetchone()
    return None if not x or x["level"] == "good" else {**x, "since": x["since"].isoformat()}


def shut(conn, tenant_id) -> bool:
    """Its public pages (shop, forms, bookings) are closed: the account is limited or suspended."""
    return configured() and (status(conn, tenant_id).get("standing") or {}).get("level") in ("limited", "suspended")


def status(conn, tenant_id) -> dict:
    """missing | active | expiring (<=14 days; a plan paid through LARIS: when its next bill is out) | overdue (unpaid, GRACE_DAYS more) | expired | invalid | clock_unverified, with plan, seats, seats_used, expires_at, days_left,
    enforced and the clock. Cached 60 s per tenant; activation invalidates it. conn must see the tenant (RLS)."""
    refresh(conn)
    hit = _CACHE.get(tenant_id)
    if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
        return hit[1]
    enforced = configured()
    out = {"status": "missing", "plan": None, "seats": None, "seats_used": conn.execute("select count(*) n from users where tenant_id=%s and active", (tenant_id,)).fetchone()["n"],
           "expires_at": None, "days_left": None, "enforced": enforced, "clock": None, "read_only": False, "link": None, "custom": None, "addons": {}, "halts_at": None, "standing": None, "quiet": False}
    if enforced:
        clk = clock.trusted_now(conn)
        out["clock"] = {"source": clk["source"], "trusted_at": clk["trusted_at"], "rollback": clk["rollback"]}
        tok = conn.execute("select license_token, slot from tenants where id=%s", (tenant_id,)).fetchone()
        if tok and tok["license_token"]:
            p, _ = inspect(tok["license_token"])  # re-verified each time: a row edited by hand falls to 'invalid'
            if not p or revoked(conn, p["lid"]):
                out["status"] = "invalid"
            else:
                left = (p["expires_at"] - clk["now"]) / 86400
                out.update(plan=p["plan"], custom=p.get("custom"), seats=seats(p), expires_at=ends(p), days_left=int(left // 1) if ends(p) else None)
                out["status"] = ("expired" if left <= 0 else "clock_unverified" if clk["unverified"]
                                 else "expiring" if left <= EXPIRING_DAYS else "active")
                sub = conn.execute("""select period, renew, addons, extract(epoch from paid_until)::bigint until from plan_subscriptions where tenant_id=%s""", (tenant_id,)).fetchone()
                if sub and abs(sub["until"] - p["expires_at"]) < 86400:  # this licence is the one the subscription paid for
                    out["addons"] = sub["addons"]
                    if out["status"] == "expired" and sub["renew"] and left > -GRACE_DAYS:
                        out.update(status="overdue", halts_at=_iso(p["expires_at"] + GRACE_DAYS * 86400))
                    elif out["status"] == "expiring" and left > LEAD_DAYS[sub["period"]]:
                        out["status"] = "active"
                if p["plan"] in ("enterprise", "custom") and os.environ.get("LARIS_CLOUD_URL", "").strip().startswith("https://"):
                    out["link"] = _link(conn, tenant_id, clk["now"])
                    if out["link"]["days_left"] <= 0 and out["status"] in ("active", "expiring"):
                        out["status"] = "check_required"
        if out["status"] == "missing" and free_tier() and not (tok and tok["slot"] == "none"):  # none: it signed up while the Free plan was full (src/slots.py)
            out.update(status="free", plan="free", seats=PLANS["free"]["seats"])
        out["standing"] = standing(conn, tenant_id)
        if out["standing"] and out["standing"]["level"] == "suspended":
            out["status"] = "suspended"
        out["read_only"] = out["status"] in BLOCKING
        out["quiet"] = out["read_only"] or bool(out["standing"] and out["standing"]["level"] == "limited")
    _CACHE[tenant_id] = (time.monotonic(), out)
    return out


def locked(ctx) -> list[str]:
    """Parts of LARIS (src/features.py) this business's licence leaves out."""
    refresh(ctx.conn)
    return ((status(ctx.conn, ctx.tenant_id)["custom"] or {}).get("off") or []) if configured() else []


def gate(path: str, ctx):
    """Called for every write that goes through write_ctx: 402 while an enforced installation has no usable licence."""
    refresh(ctx.conn)
    if not configured() or path.startswith(ALLOWED):
        return
    s = status(ctx.conn, ctx.tenant_id)
    if s.get("status") == "suspended":
        raise ApiError(402, "license_required", "Your LARIS account is suspended: you can read and download everything, but not change it. The owner can see why, and appeal, under Licence.")
    if s.get("quiet") and not s["read_only"] and SENDS.fullmatch(path):
        raise ApiError(403, "account_limited", LIMITED)
    if s["read_only"]:
        raise ApiError(402, "license_required", f"Licence {s['status'].replace('_', ' ')}: changes are paused and the app is read-only. "
                       "The owner can activate or request a licence under Licence.")


MONTH = "date_trunc('month', now() at time zone 'Asia/Kuala_Lumpur') at time zone 'Asia/Kuala_Lumpur'"


def quote_usage(conn, tid) -> dict:
    """{plan, limit, used, resets_at}: quotes sent to customers this calendar month (Kuala Lumpur). limit None = unlimited (every paid plan, and any
    installation that does not enforce a licence)."""
    s = status(conn, tid) if configured() else {"plan": None}
    own = limits(s) or {}
    limit = own.get("quotes_month")
    used = conn.execute(f"select count(*) n from documents where tenant_id=%s and direction='out' and sent_at >= {MONTH}", (tid,)).fetchone()["n"]
    resets = conn.execute(f"select (({MONTH}) + interval '1 month') t").fetchone()["t"]
    return {"plan": s["plan"], "name": own.get("name"), "limit": limit, "used": used, "resets_at": resets.isoformat()}


def check_quote_quota(conn, tid) -> None:
    """402 quote_limit when sending one more quote would pass the plan's monthly number (the Free plan's 20). Resends of an already-sent quote do not count."""
    u = quote_usage(conn, tid)
    if u["limit"] is not None and u["used"] >= u["limit"]:
        raise ApiError(402, "quote_limit", f"The {u['name']} plan includes {u['limit']} quotes a month and you have sent {u['used']}. It resets on the 1st"
                       + ("; a paid plan has no limit." if u["plan"] == "free" else ". Ask LARIS for a higher limit."))


def check_seat(ctx):
    """409 seat_limit when adding one more active user would pass the licensed seats (enforced and licensed only)."""
    s = status(ctx.conn, ctx.tenant_id)
    if s["enforced"] and s["seats"] is not None:
        used = ctx.conn.execute("select count(*) n from users where tenant_id=%s and active", (ctx.tenant_id,)).fetchone()["n"]  # live, not cached
        if used >= s["seats"]:
            raise ApiError(409, "seat_limit", f"Your licence covers {s['seats']} users and all of them are in use.")
