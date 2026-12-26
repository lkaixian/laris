"""Passkeys (WebAuthn, https://www.w3.org/TR/webauthn-3/): sign in with a fingerprint, face or screen lock, no password.

The device keeps the private key and signs a random question from here, together with the web address the person is really on, so a copied site
gets nothing it can use. The device must check the person (the UV flag), which makes one passkey both steps: something held, and who they are.

No WebAuthn library: the browser already hands over the public key in the ordinary form (getPublicKey), so what is left is comparing bytes and one
signature check by `cryptography`. Attestation (which brand of device) is not asked for, because nothing here depends on it."""
import base64
import hashlib
import hmac
import ipaddress
import json
import secrets
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from .. import auth, db, mailer
from ..errors import ApiError
from .app_auth import Proof, prove
from .deps import Depends, Ctx, audit, read_ctx, reply, svc, throttle, write_ctx

r = APIRouter(prefix="/api")
MINUTES, MOST = 5, 10
PRESENT, CHECKED, HAS_KEY = 0x01, 0x04, 0x40  # flags in the authenticator data
BAD = (401, "bad_passkey", "That passkey could not be checked. Try again, or sign in with your password.")


def site(request: Request) -> tuple[str, str]:
    """(origin, rp id): the address people open LARIS at. A passkey belongs to that name for good."""
    u = urlsplit((mailer.base_url() or str(request.base_url)).lower())
    host = u.hostname or ""
    try:
        ipaddress.ip_address(host)
        named = False
    except ValueError:
        named = bool(host)
    if not named or (u.scheme != "https" and host != "localhost"):
        raise ApiError(409, "no_passkeys", "Passkeys need LARIS to have its own web address with https.")
    return f"{u.scheme}://{u.netloc}", host


def unb64(s: str) -> bytes:
    try:
        return base64.b64decode(s + "=" * (-len(s) % 4), altchars=b"-_", validate=True)
    except ValueError:
        raise ApiError(422, "bad_passkey", "The browser sent something that is not a passkey answer.") from None


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _ask(c, tenant_id=None, user_id=None) -> str:
    c.execute("delete from passkey_challenges where expires_at < now()")
    q = secrets.token_bytes(32)
    c.execute("insert into passkey_challenges(sha256, tenant_id, user_id, expires_at) values (%s, %s, %s, now() + %s * interval '1 minute')",
              (hashlib.sha256(q).hexdigest(), tenant_id, user_id, MINUTES))
    return b64(q)


def _answered(c, client: bytes, kind: str, origin: str, user_id=None) -> None:
    """The browser's own words: what was done, for which question, on which address."""
    try:
        d = json.loads(client)
        q = unb64(d["challenge"])
        ok = d["type"] == kind and d["origin"] == origin and d.get("crossOrigin") is not True
    except (ValueError, KeyError, TypeError, AttributeError):
        ok = False
    if not ok or not c.execute("delete from passkey_challenges where sha256=%s and user_id is not distinct from %s and expires_at > now()",
                               (hashlib.sha256(q).hexdigest(), user_id)).rowcount:
        raise ApiError(*BAD)


def _flags(data: bytes, rp: str) -> int:
    if len(data) < 37 or not hmac.compare_digest(data[:32], hashlib.sha256(rp.encode()).digest()) or data[32] & (PRESENT | CHECKED) != PRESENT | CHECKED:
        raise ApiError(*BAD)
    return data[32]


def _key(der: bytes):
    """(the key, the byte strings that must also be in the authenticator data)"""
    try:
        k = serialization.load_der_public_key(der)
    except (ValueError, TypeError):
        k = None
    if isinstance(k, ec.EllipticCurvePublicKey) and isinstance(k.curve, ec.SECP256R1):
        n = k.public_numbers()
        return k, [n.x.to_bytes(32, "big"), n.y.to_bytes(32, "big")]
    if isinstance(k, rsa.RSAPublicKey) and 2048 <= k.key_size <= 4096:
        return k, [k.public_numbers().n.to_bytes(k.key_size // 8, "big")]
    if isinstance(k, ed25519.Ed25519PublicKey):
        return k, [k.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)]
    raise ApiError(422, "bad_key", "This kind of passkey is not supported.")


def _signed(k, sig: bytes, msg: bytes) -> bool:
    try:
        if isinstance(k, ec.EllipticCurvePublicKey):
            k.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
        elif isinstance(k, rsa.RSAPublicKey):
            k.verify(sig, msg, padding.PKCS1v15(), hashes.SHA256())
        else:
            k.verify(sig, msg)
        return True
    except InvalidSignature:
        return False


# ---- your own passkeys

@r.get("/me/passkeys")
def mine(request: Request, ctx: Ctx = Depends(read_ctx)):
    rows = ctx.conn.execute("select id, name, created_at, last_used_at from passkeys where user_id=%s order by created_at", (ctx.user_id,)).fetchall()
    try:
        site(request)
        ok = True
    except ApiError:
        ok = False
    return reply(ctx, {"available": ok, "rows": rows})


@r.post("/me/passkeys/options")
def new_options(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    """A passkey signs in alone, so adding one is as guarded as switching two-step sign-in off."""
    prove(ctx, body, request)
    _, rp = site(request)
    u = ctx.conn.execute("""select u.name, coalesce(u.username, u.email, u.name) login, coalesce(t.display_name, t.name) business
                            from users u join tenants t on t.id = u.tenant_id where u.id=%s""", (ctx.user_id,)).fetchone()
    have = [x["credential_id"] for x in ctx.conn.execute("select credential_id from passkeys where user_id=%s", (ctx.user_id,)).fetchall()]
    if len(have) >= MOST:
        raise ApiError(409, "too_many", f"{MOST} passkeys is the most. Remove one first.")
    return reply(ctx, {"challenge": _ask(ctx.conn, ctx.tenant_id, ctx.user_id), "rp": {"id": rp, "name": "LARIS"}, "exclude": [b64(x) for x in have],
                       "user": {"id": b64(UUID(str(ctx.user_id)).bytes), "name": f"{u['login']} ({u['business']})", "displayName": u["name"]}})


class New(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=60)
    id: str = Field(max_length=1400)
    client: str = Field(max_length=4000)
    data: str = Field(max_length=8000)
    key: str = Field(max_length=1700)


@r.post("/me/passkeys", status_code=201)
def add(body: New, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    origin, rp = site(request)
    cred, data, der = unb64(body.id), unb64(body.data), unb64(body.key)
    _answered(ctx.conn, unb64(body.client), "webauthn.create", origin, ctx.user_id)
    n = int.from_bytes(data[53:55], "big")
    if not _flags(data, rp) & HAS_KEY or not cred or data[55:55 + n] != cred or not all(part in data[55 + n:] for part in _key(der)[1]):
        raise ApiError(*BAD)
    name = body.name.strip() or "Passkey"
    try:
        with ctx.conn.transaction():
            pid = ctx.conn.execute("insert into passkeys(tenant_id, user_id, credential_id, public_key, uses, name) values (%s,%s,%s,%s,%s,%s) returning id",
                                   (ctx.tenant_id, ctx.user_id, cred, der, int.from_bytes(data[33:37], "big"), name)).fetchone()["id"]
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "already_added", "This passkey is already in use.") from None
    audit(ctx, "users", ctx.user_id, "passkey added")
    u = ctx.conn.execute("select email, language from users where id=%s and email_verified_at is not null", (ctx.user_id,)).fetchone()
    if u and u["email"]:
        bg.add_task(svc(request).mail, u["email"], *mailer.passkey_added_mail(name, u["language"]), category="security")
    return reply(ctx, {"id": pid}, 201)


@r.post("/me/passkeys/{pid}/remove")
def remove(pid: UUID, body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    prove(ctx, body, request)
    if not ctx.conn.execute("delete from passkeys where id=%s and user_id=%s", (pid, ctx.user_id)).rowcount:
        raise ApiError(404, "not_found", "passkey not found")
    audit(ctx, "users", ctx.user_id, "passkey removed")
    return reply(ctx, {"ok": True})


# ---- signing in

@r.post("/login/passkey/options")
def login_options(request: Request):
    _, rp = site(request)
    throttle(f"passkey:{auth.client_ip(request)}", 60, 900, "Too many tries. Wait a few minutes and try again.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        return {"challenge": _ask(c), "rp_id": rp}


class Answer(BaseModel, extra="forbid"):
    id: str = Field(max_length=1400)
    client: str = Field(max_length=4000)
    data: str = Field(max_length=2000)
    sig: str = Field(max_length=1400)


@r.post("/login/passkey")
def login(body: Answer, request: Request):
    """The passkey says who it is. The device has checked the person, so no second step is asked for."""
    origin, rp = site(request)
    ip = auth.client_ip(request)
    key = f"passkey|{ip}"
    if auth.throttled(key, ip):
        raise ApiError(429, "too_many_attempts", "Too many failed sign-ins. Wait a few minutes and try again.")
    client, data = unb64(body.client), unb64(body.data)
    try:
        with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
            _answered(c, client, "webauthn.get", origin)
            _flags(data, rp)
            p = c.execute("""select p.id as pid, p.public_key, p.uses, u.id, u.name, u.role, coalesce(u.username, u.email, u.name) login
                             from passkeys p join users u on u.id = p.user_id where p.credential_id=%s and u.active for update of p""", (unb64(body.id),)).fetchone()
            if not p:
                raise ApiError(401, "unknown_passkey", "LARIS does not know this passkey. It may have been removed. Sign in with your password.")
            uses = int.from_bytes(data[33:37], "big")
            if not _signed(_key(bytes(p["public_key"]))[0], unb64(body.sig), data + hashlib.sha256(client).digest()) or (p["uses"] and uses <= p["uses"]):
                raise ApiError(*BAD)  # a counter that goes back means a second copy of the key
            c.execute("update passkeys set uses=%s, last_used_at=now() where id=%s", (uses, p["pid"]))
            tok, exp = auth.new_session(c, p["id"], request.headers.get("user-agent", ""))
    except ApiError as e:
        if e.status == 401:
            auth.failed(key, ip)
        raise
    auth.cleared(key)
    return {"token": tok, "expires_at": exp.isoformat(), "username": p["login"], "user": {"id": str(p["id"]), "name": p["name"], "role": p["role"]}}
