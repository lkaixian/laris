"""Request context (one transaction per request), JSON rendering, staff scrubbing, injectable services."""
import hmac
import json
import logging
import os
import re
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import partial
from uuid import UUID

import httpx
import psycopg
from psycopg.types.json import Jsonb
from fastapi import Depends as _Depends, Request
from fastapi.responses import JSONResponse

from .. import features, ai_log, db, mailer, ocr, perms, stores
from .. import license as lic
from .. import auth
from ..auth import header_mode_allowed, token_hash
from ..channels import telegram, whatsapp
from ..errors import ApiError

log = logging.getLogger("laris")
Q4 = Decimal("0.0001")


def _enc(o):
    if isinstance(o, Decimal):
        return str(o.quantize(Q4) if o.as_tuple().exponent < -4 else o)  # money stays a string, max 4 decimals
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, UUID):
        return str(o)
    raise TypeError(type(o))


class JR(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(content, default=_enc, ensure_ascii=False, separators=(",", ":")).encode()


# Keys a staff response must never carry, at any depth (belt and braces: builders also omit them).
STAFF_HIDE = {"cost", "unit_cost", "old_cost", "current_cost", "current_unit_cost", "cost_snapshot", "cost_item_id",
              "cost_date", "cost_is_stale", "margin", "margin_delta", "margin_pct", "line_margin", "line_cost",
              "supplier", "provenance", "source_doc_id", "source_doc_no", "source_line_id", "stale", "extraction",
              "stale_margin_lost"}


def scrub(x):
    if isinstance(x, dict):
        return {k: scrub(v) for k, v in x.items() if k not in STAFF_HIDE}
    if isinstance(x, list):
        return [scrub(v) for v in x]
    return x


@dataclass
class Ctx:
    conn: psycopg.Connection
    role: str
    user_id: UUID | None
    tenant_id: UUID
    name: str
    perms: frozenset = frozenset()  # what this user's role grants (src/perms.py); owner = all
    set_up_first: bool = False  # the owner asks everybody for two-step sign-in and this person has none

    @property
    def owner(self) -> bool:  # the class, which the DB guard keys on
        return self.role == "owner"

    @property
    def costs(self) -> bool:
        return "view_costs" in self.perms


def reply(ctx: Ctx, data, status: int = 200) -> JR:
    """EVERY API response goes through here: anyone without view_costs gets scrub()."""
    return JR(data if ctx.costs else scrub(data), status_code=status)


def require_owner(ctx: Ctx):
    if not ctx.owner:
        raise ApiError(403, "owner_only", "owner role required")


def require_perm(ctx: Ctx, key: str):
    if key not in ctx.perms:
        raise ApiError(403, "permission_required", f"your role lacks the '{key}' permission")


# What a person without two-step sign-in may still open when the owner asks everybody for it: enough to set it up. (A paired phone and a personal
# API token are let through: the phone's key is a second thing already, and a token never signed in.)
SET_UP = re.compile(r"/api/me(/(2fa|app|passkeys|sessions)(/.*)?|/password|/language|/email(/confirm)?|/confirm(/.*)?)?")


def _open(request: Request, write: bool, seen: list | None = None):
    """Identity, strongest first:
    1. a per-user API token (`Authorization: Bearer <token>`, stored only as SHA-256): user, role and tenant come from the DB row,
       X-Role / X-User are ignored;
    2. the shared APP_TOKEN: demo mode only (auth.header_mode_allowed), the caller names its user with X-Role / X-User,
       and that user must belong to the first tenant (never cross-tenant);
    3. no token: demo mode too, only when auth.header_mode_allowed. Otherwise 401."""
    got = request.headers.get("authorization", "")
    tok = got[7:] if got.startswith("Bearer ") else None
    shared = os.environ.get("APP_TOKEN")
    shared_ok = bool(shared) and tok is not None and hmac.compare_digest(tok.encode(), shared.encode())
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as conn:
        if seen is not None:
            seen.append(ai_log.defer_failures(conn))
        u = conn.execute("""select u.id, u.tenant_id, u.name, u.role, r.permissions,
                                   t.two_step_required and s.device_id is null and s.token_sha256 is not null
                                     and not (u.app_2fa or u.email_2fa or u.totp_secret_enc is not null) as set_up_first
                            from users u join tenants t on t.id = u.tenant_id left join roles r on r.id = u.role_id
                            left join sessions s on s.user_id = u.id and s.token_sha256 = %(h)s and s.expires_at > now()
                            where u.active and (s.token_sha256 is not null
                                  or (u.token_sha256 = %(h)s and (u.token_expires_at is null or u.token_expires_at > now())))""",
                         {"h": token_hash(tok)}).fetchone() if tok and not shared_ok else None
        if u:
            stores.hold_token(tok)
            role = u["role"]
            conn.execute("""update sessions set last_seen_at = now() where id in (select id from sessions where token_sha256 = %s
                            and (last_seen_at is null or last_seen_at < now() - interval '1 minute') for update skip locked)""",
                         (token_hash(tok),))  # at most one write a minute per session; a row another request holds is skipped, never waited for
        else:
            if (shared and not shared_ok) or (tok and not shared_ok) or not header_mode_allowed(conn):  # a token that matches nothing is never ignored
                raise ApiError(401, "bad_token", "missing or invalid bearer token")
            home = conn.execute("select id from tenants order by name, id limit 1").fetchone()["id"] if shared_ok else None
            role = (request.headers.get("x-role") or "staff").lower()
            if role not in ("owner", "staff"):
                raise ApiError(400, "bad_role", "X-Role must be owner or staff")
            uid = request.headers.get("x-user")
            if write and not uid:
                raise ApiError(401, "no_user", "X-User header required for writes")
            if uid:
                try:
                    uid = str(UUID(uid))
                except ValueError:
                    raise ApiError(401, "bad_user", "X-User is not a uuid")
                u = conn.execute("select u.id, u.tenant_id, u.name, u.role, r.permissions from users u left join roles r on r.id = u.role_id where u.id=%s and u.active", (uid,)).fetchone()
                if u and home and u["tenant_id"] != home:
                    u = None
            elif request.url.path == "/api/me":  # bootstrap only: the UI learns its id here, then sends X-User
                u = conn.execute("select u.id, u.tenant_id, u.name, u.role, r.permissions from users u left join roles r on r.id = u.role_id where u.role=%s and u.active and (%s::uuid is null or u.tenant_id=%s) order by u.name, u.id limit 1",
                                 (role, home, home)).fetchone()
            else:
                raise ApiError(401, "no_user", "X-User header required")
            if not u:
                raise ApiError(401, "unknown_user", "unknown user")
            if role == "owner" and u["role"] != "owner":
                raise ApiError(403, "not_owner", "this user is not an owner")
        conn.execute("select set_config('laris.role', %s, true), set_config('laris.actor', %s, true)", (role, str(u["id"])))
        db.enter(conn, u["tenant_id"])
        check_ip(conn, u["tenant_id"], request)
        if u.get("set_up_first") and not SET_UP.fullmatch(request.url.path):  # the owner asks everybody for two-step sign-in, and this person has none
            raise ApiError(403, "two_step_needed", "Your business asks for two-step sign-in. Set it up first, under Account.")
        # demo header "staff" on an owner's id acts with the staff defaults, never the owner's everything
        granted = perms.ALL if role == "owner" else perms.grant(u["permissions"]) if u["role"] == "staff" else perms.DEFAULT_STAFF
        ctx = Ctx(conn, role, u["id"], u["tenant_id"], u["name"], granted, bool(u.get("set_up_first")))
        request.state.tenant_id, request.state.user_id = u["tenant_id"], u["id"]  # only for the error log line
        if write:
            lic.gate(request.url.path, ctx)  # 402 while an enforced installation has no usable licence (reads stay open)
            off = conn.execute("select features_off from tenants where id=%s", (ctx.tenant_id,)).fetchone()["features_off"]
            if (locked := lic.locked(ctx)) and features.blocked(request.url.path, locked):
                raise ApiError(403, "feature_locked", "This part of LARIS is not in your licence. Ask the LARIS team to add it.")
            if off and features.blocked(request.url.path, off):
                raise ApiError(403, "feature_off", "This part of LARIS is switched off for your business. The owner can switch it on under Settings, Advanced.")
        yield ctx


def check_ip(conn, tenant_id, request: Request):
    """403 when the business limits access to listed addresses and this is not one. IP_ALLOWLIST_OFF=1 is the server operator's way out."""
    allow = conn.execute("select ip_allowlist from tenants where id=%s", (tenant_id,)).fetchone()["ip_allowlist"]
    if allow and os.environ.get("IP_ALLOWLIST_OFF") != "1" and not auth.ip_allowed(auth.client_ip(request), allow):
        raise ApiError(403, "ip_blocked", "This business only allows sign-in from approved network addresses.")


def _with_failed_ai_calls(opened):
    """Runs the request, and once its transaction has ended writes the model calls that failed during it (src/ai_log.py)."""
    seen = []
    try:
        for ctx in opened(seen):
            yield ctx
    finally:
        for mine in seen:
            ai_log.flush_failures(mine)


def read_ctx(request: Request):
    yield from _with_failed_ai_calls(lambda seen: _open(request, False, seen))


def write_ctx(request: Request):
    yield from _with_failed_ai_calls(lambda seen: _open(request, True, seen))


# The database work ends before the answer leaves. FastAPI's default ends it after, so "saved" could arrive before the save was there.
Depends = partial(_Depends, scope="function")


GENERIC = "the change conflicts with existing data"
GUARD_MSGS = re.compile(r"illegal transition|audit_log is append-only|no inbound document|document \S+ is |\d+ line\(s\) need review|payment: |deal_docs: |delivery: |stock: ")  # db/*.sql guards: safe to show


@contextmanager
def guarded():
    """Map DB guard / constraint errors to 403 / 409 (the statement must be the last thing before raising)."""
    try:
        yield
    except psycopg.errors.RaiseException as e:
        m = e.diag.message_primary or str(e)
        denied = m.startswith("role ") or m.startswith("approval needs")
        raise ApiError(403 if denied else 409, "forbidden" if denied else "conflict", m if denied or GUARD_MSGS.match(m) else GENERIC)
    except (psycopg.errors.IntegrityError, psycopg.errors.DataError) as e:
        log.warning("constraint violation: %s", e.diag.message_primary)
        raise ApiError(409, "conflict", GENERIC)  # constraint / column names stay in the server log, not the response


# ponytail: in-memory per process (single worker); a restart clears it. Tests clear HITS.
HITS = defaultdict(deque)


def hit(key: str, limit: int, window: int, hits=HITS) -> bool:
    """Sliding window: True and counted if `key` has fewer than `limit` calls in the last `window` seconds, else False.
    Keys made from attacker-chosen text would pile up, so past 5000 keys the idle ones (nothing in a day) are dropped: looked for once
    per 1000 new keys, because going through all of them on every request would be slow exactly when there are many."""
    now = time.monotonic()
    if len(hits) >= 5000 and len(hits) % 1000 == 0 and key not in hits:
        for k, v in list(hits.items()):  # a copy: other requests add to it at the same time
            if not v or now - v[-1] > 86400:
                hits.pop(k, None)
    q = hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


def throttle(key: str, limit: int, window: int, msg: str, hits=HITS):
    """At most `limit` calls per `key` in `window` seconds, else 429 (the existing error shape)."""
    if not hit(key, limit, window, hits):
        raise ApiError(429, "slow_down", msg)


def audit(ctx: Ctx, entity: str, entity_id, event: str, before=None, after=None):
    j = Jsonb
    ctx.conn.execute(
        "insert into audit_log(tenant_id,actor,entity,entity_id,event,before,after) values (%s,%s,%s,%s,%s,%s,%s)",
        (ctx.tenant_id, str(ctx.user_id), entity, entity_id, event,
         j(before, dumps=lambda o: json.dumps(o, default=_enc)) if before is not None else None,
         j(after, dumps=lambda o: json.dumps(o, default=_enc)) if after is not None else None))


class Services:
    """Everything that touches the network. Tests replace these attributes with fakes."""

    def __init__(self):
        self.ilmu = None  # httpx.Client for ILMU (None = real)
        self.http = None  # httpx.Client for WhatsApp / Telegram (None = real)
        self.ocr = ocr
        self.myinvois = None  # a myinvois.Client; None = built from MYINVOIS_CLIENT_ID / MYINVOIS_CLIENT_SECRET when needed
        self.mail = mailer.send_retry  # (to, subject, text, html=None, category=None, attachments=None) -> bool, never raises

    def send(self, channel: str, to: str, text: str, phone_id: str | None = None) -> str:
        """phone_id: the tenant's own WhatsApp business number; None falls back to WHATSAPP_PHONE_NUMBER_ID.
        On Telegram it is the business's own bot token (src/tgbots.via); None = the env bot."""
        if channel == "whatsapp":
            try:
                return whatsapp.send_text(to, text, client=self.http, phone_id=phone_id)
            except httpx.HTTPStatusError as e:  # 24h window closed: only an approved template can open the chat
                tpl = os.environ.get("WHATSAPP_FOLLOWUP_TEMPLATE")
                if not tpl or not whatsapp.is_outside_window(e):
                    raise
                return whatsapp.send_template(to, tpl, os.environ.get("WHATSAPP_TEMPLATE_LANG", "en"),
                                              [" ".join(text.split())[:1000]], client=self.http, phone_id=phone_id)
        if channel == "telegram":
            return telegram.send_message(to, text, client=self.http, token=phone_id)
        raise ValueError(f"cannot send on {channel}")

    def upload_media(self, data: bytes, mime: str, phone_id: str | None = None) -> str:
        return whatsapp.upload_media(data, mime, client=self.http, phone_id=phone_id)

    def send_image(self, to: str, media_id: str, note: str, phone_id: str | None = None) -> str:
        """Photo + note to a supplier. Outside the 24h window only an approved template (image header) can open the chat."""
        try:
            return whatsapp.send_image(to, media_id, note, client=self.http, phone_id=phone_id)
        except httpx.HTTPStatusError as e:
            if not whatsapp.is_outside_window(e):
                raise
            tpl = os.environ.get("WHATSAPP_RFQ_TEMPLATE")
            if not tpl:
                raise RuntimeError("outside WhatsApp's 24h window and no WHATSAPP_RFQ_TEMPLATE is set; the supplier has to write to you first") from e
            return whatsapp.send_template(to, tpl, os.environ.get("WHATSAPP_TEMPLATE_LANG", "en"), [" ".join(note.split())[:1000]],
                                          header_image=media_id, client=self.http, phone_id=phone_id)

    def send_photo(self, chat_id: str, data: bytes, mime: str, note: str, token: str | None = None) -> str:
        return telegram.send_photo(chat_id, data, mime, note, client=self.http, token=token)

    def send_document(self, channel: str, to: str, data: bytes, filename: str, caption: str, phone_id: str | None = None) -> str:
        """A PDF to a customer. WhatsApp outside the 24h window: only an approved template opens the chat, and it carries the caption
        text only (no file); with no WHATSAPP_FOLLOWUP_TEMPLATE the send fails with a plain reason."""
        if channel == "telegram":
            return telegram.send_document(to, data, "application/pdf", filename, caption, client=self.http, token=phone_id)
        try:
            return whatsapp.send_document(to, data, "application/pdf", filename, caption, client=self.http, phone_id=phone_id)
        except httpx.HTTPStatusError as e:
            if not whatsapp.is_outside_window(e):
                raise
            tpl = os.environ.get("WHATSAPP_FOLLOWUP_TEMPLATE")
            if not tpl:
                raise RuntimeError("outside WhatsApp's 24h window and no WHATSAPP_FOLLOWUP_TEMPLATE is set; the customer has to write to you first") from e
            return whatsapp.send_template(to, tpl, os.environ.get("WHATSAPP_TEMPLATE_LANG", "en"), [" ".join(caption.split())[:1000]],
                                          client=self.http, phone_id=phone_id)

    def download(self, channel: str, ref: str, kind: str, token: str | None = None) -> tuple[bytes, str]:
        if channel == "whatsapp":
            return whatsapp.download_media(ref, client=self.http, phone_id=token)
        data = telegram.get_file(ref, client=self.http, token=token)  # telegram gives no mime: sniff
        return data, "application/pdf" if data[:4] == b"%PDF" else {"audio": "audio/ogg"}.get(kind, "image/jpeg")


def svc(request: Request) -> Services:
    return request.app.state.svc
