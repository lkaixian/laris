"""Sign-in approved on a paired phone (the LARIS Android app).

Pairing: a signed-in person asks for a one-time code (password needed), types it into the app, and the app sends the public half of a key it
made in the phone's secure store, with a signature proving it holds the private half. From then on the phone proves itself by signing each
request; nothing secret is stored here but that public key.

Signing in: after the password, the server makes a challenge and answers 401 app_approval_required with a number. The sign-in screen shows
the number and polls with the challenge's secret. The phone lists the waiting challenges, the person types the number they see on the screen
and confirms with their fingerprint or screen lock. The phone is never told the number (choosing it from a list can be guessed, NIST SP 800-63B-4
section 3.1.3), and a wrong one denies the sign-in, so a request they did not start cannot be approved by habit.

The app can also sign in by itself, once a person has connected it: the app opens #/connect on the website with the fingerprint of its key, the
person signs in there as usual and gives their password, and the page hands the phone a one-time code that only that key can use (so another app
that catches the code gains nothing). Each sign-in after that is one request signed by the key behind the phone's fingerprint; the phone keeps
no password and no long-lived token. A phone paired with the 9-digit code approves sign-ins only.

With a QR code nothing is typed at all: the sign-in screen shows one, the phone's camera opens it (#/scan on the website, which hands the code to the
app), the app shows which computer it is and the person confirms with their fingerprint. Only for a phone that can sign in by itself. A picture of
the code sent by somebody else would sign that person's computer in, so the app says which computer it is and when it is on another internet connection.

A lost phone: every method gives recovery codes, and one of them signs in instead of the phone."""
import base64
import hashlib
import re
import secrets
import time
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from .. import auth, db, fcm, mailer, stores
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, svc, throttle, write_ctx

r = APIRouter(prefix="/api")
PAIR_MINUTES, CHALLENGE_SECONDS, SKEW_SECONDS = 10, 120, 60


def _b64(s: str, what: str) -> bytes:
    try:
        return base64.b64decode(s, validate=True)
    except ValueError:
        raise ApiError(422, "bad_" + what, f"{what} is not valid base64") from None


def _public(der: bytes):
    try:
        key = serialization.load_der_public_key(der)
    except ValueError:
        raise ApiError(422, "bad_key", "That is not a public key.") from None
    if not isinstance(key, ec.EllipticCurvePublicKey) or not isinstance(key.curve, ec.SECP256R1):
        raise ApiError(422, "bad_key", "Only P-256 keys are accepted.")
    return key


def _check(key, message: str, sig: str) -> bool:
    try:
        key.verify(_b64(sig, "signature"), message.encode(), ec.ECDSA(hashes.SHA256()))
        return True
    except (InvalidSignature, ApiError):
        return False


def _fresh(ts: int):
    if abs(time.time() - ts) > SKEW_SECONDS:
        raise ApiError(401, "bad_time", "The phone's clock is wrong. Set it to automatic time.")


def _model(request: Request) -> str | None:
    """'Samsung SM-S911B, Android 16' from the app's User-Agent. There and not in the body, because servers of before this refuse unknown fields."""
    m = re.fullmatch(r"LARIS-Android \(([ -'*-~]{1,100})\)", request.headers.get("user-agent", ""))
    return m and m[1].strip() or None


def _phone(request: Request) -> str | None:
    """Which phone the app is on (0053): the same after it is installed again. A header for the same reason as the model."""
    m = re.fullmatch(r"[0-9a-f]{64}", request.headers.get("x-laris-phone", ""))
    return m and m[0]


def _device(c, device_id: UUID, message: str, ts: int, sig: str, approving: bool = False, model: str | None = None, phone: str | None = None) -> dict:
    """The device row if `sig` is its signature of `message`; one 401 for every kind of failure, so a probe learns nothing.
    An answer must be signed with the approval key (the one behind the fingerprint) when the phone has one."""
    _fresh(ts)
    d = c.execute("select id, user_id, tenant_id, public_key, approval_key, signs_in from app_devices where id=%s", (device_id,)).fetchone()
    der = bytes(d["approval_key"] if approving and d and d["approval_key"] else d["public_key"]) if d else b""
    if not d or not _check(_public(der), message, sig):
        raise ApiError(401, "bad_device", "This phone is not recognised. Pair it again.")
    c.execute("""update app_devices set last_seen_at=now(), model=coalesce(%(m)s, model), phone_sha256=coalesce(%(p)s, phone_sha256) where id=%(d)s  -- an open app asks every few seconds: written once a minute
                 and (last_seen_at is null or last_seen_at < now() - interval '1 minute' or model is distinct from coalesce(%(m)s, model)
                      or phone_sha256 is distinct from coalesce(%(p)s, phone_sha256))""", {"m": model, "p": phone, "d": device_id})
    return d


def _scan(request: Request, what: str = "") -> str | None:
    """A QR code for the phone's own camera: this LARIS's page #/scan, which opens the app. None when the app could not talk to this address anyway."""
    from .invites import _base, page_qr
    try:
        return page_qr(request, f"/#/scan{what}") if _base(request).startswith("https://") else None
    except ApiError:
        return None


# ---- the signed-in person: devices and the switch
class Password(BaseModel, extra="forbid"):
    password: str = Field(min_length=1, max_length=200)


class Proof(Password):
    code: str | None = Field(None, max_length=20)  # a recovery code, when the sign-in is older than a few minutes (prove_again)


def prove(ctx: Ctx, body: "Proof", request: Request):
    from .auth_routes import _check_password, prove_again
    _check_password(ctx, body.password)
    prove_again(ctx, request, body.code)


def recently_proved(ctx: Ctx, request: Request, password: str | None, code: str | None):
    """For pages another program sent the person to, to sign in: having done that in this browser in the last minutes is the proof; an older
    session needs the password."""
    from .auth_routes import _bearer_hash
    if not ctx.conn.execute("select 1 from sessions where token_sha256=%s and user_id=%s and device_id is null and created_at > now() - interval '5 minutes'",
                            (_bearer_hash(request), ctx.user_id)).fetchone():
        if not password:
            raise ApiError(403, "password_needed", "Type your password to continue.")
        prove(ctx, Proof(password=password, code=code), request)


@r.get("/me/app")
def state(ctx: Ctx = Depends(read_ctx)):
    on = ctx.conn.execute("select app_2fa from users where id=%s", (ctx.user_id,)).fetchone()["app_2fa"]
    devices = ctx.conn.execute("select id, name, model, signs_in, created_at, last_seen_at from app_devices where user_id=%s order by created_at", (ctx.user_id,)).fetchall()
    return reply(ctx, {"enabled": on, "devices": devices})


@r.post("/me/app/pair")
def pair_code(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    prove(ctx, body, request)
    throttle(f"app-pair:{ctx.user_id}", 5, 900, "Too many codes asked for. Wait a few minutes and try again.")
    code = f"{secrets.randbelow(10 ** 9):09d}"
    ctx.conn.execute("update app_pairings set used_at=now() where user_id=%s and used_at is null", (ctx.user_id,))  # one live code per person
    ctx.conn.execute("insert into app_pairings(tenant_id, user_id, code_hash, expires_at) values (%s,%s,%s, now() + %s * interval '1 minute')",
                     (ctx.tenant_id, ctx.user_id, auth.token_hash(code), PAIR_MINUTES))
    return reply(ctx, {"code": code, "minutes": PAIR_MINUTES, "qr": _scan(request, f"?p={code}")})


@r.get("/me/app/qr")
def open_on_phone(request: Request, ctx: Ctx = Depends(read_ctx)):
    """Opens this LARIS in the app on a phone. It only holds the address; the person signs in on the phone."""
    qr = _scan(request)
    if not qr:
        raise ApiError(409, "no_https", "The phone app needs this LARIS to have an https address.")
    return reply(ctx, {"qr": qr})


class Connect(BaseModel, extra="forbid"):
    password: str | None = Field(None, max_length=200)
    code: str | None = Field(None, max_length=20)
    key: str = Field(pattern=r"^[0-9a-f]{64}$")  # SHA-256 of the phone's public key, from the address the app opened


@r.post("/me/app/connect")
def connect(body: Connect, request: Request, ctx: Ctx = Depends(write_ctx)):
    """The website's Connect this phone button. The answer goes to the app on the same phone, through its own address."""
    recently_proved(ctx, request, body.password, body.code)
    throttle(f"app-pair:{ctx.user_id}", 5, 900, "Too many codes asked for. Wait a few minutes and try again.")
    code = secrets.token_urlsafe(32)
    ctx.conn.execute("update app_pairings set used_at=now() where user_id=%s and used_at is null", (ctx.user_id,))
    ctx.conn.execute("insert into app_pairings(tenant_id, user_id, code_hash, key_sha256, expires_at) values (%s,%s,%s,%s, now() + interval '2 minutes')",
                     (ctx.tenant_id, ctx.user_id, auth.token_hash(code), body.key))
    return reply(ctx, {"code": code})


@r.post("/me/app/devices/{did}/remove")
def remove_device(did: UUID, body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    prove(ctx, body, request)
    mine = [x["id"] for x in ctx.conn.execute("select id from app_devices where user_id=%s for update", (ctx.user_id,)).fetchall()]
    if did not in mine:
        raise ApiError(404, "not_found", "phone not found")
    if len(mine) == 1 and ctx.conn.execute("select app_2fa from users where id=%s", (ctx.user_id,)).fetchone()["app_2fa"]:
        raise ApiError(409, "last_phone", "This is the only phone that can approve your sign-ins. Switch phone approval off first.")
    ctx.conn.execute("delete from app_devices where id=%s", (did,))
    audit(ctx, "users", ctx.user_id, "phone removed")
    return reply(ctx, {"ok": True})


@r.post("/me/app/enable")
def enable(body: Password, request: Request, ctx: Ctx = Depends(write_ctx)):
    from .auth_routes import _bearer_hash, _check_password, new_recovery
    u = _check_password(ctx, body.password)
    if u["totp_secret_enc"] or ctx.conn.execute("select email_2fa from users where id=%s", (ctx.user_id,)).fetchone()["email_2fa"]:
        raise ApiError(409, "other_method_on", "Switch off the other two-step method first.")
    if not ctx.conn.execute("select 1 from app_devices where user_id=%s", (ctx.user_id,)).fetchone():
        raise ApiError(409, "no_phone", "Pair a phone first.")
    ctx.conn.execute("update users set app_2fa=true where id=%s", (ctx.user_id,))
    auth.revoke_credentials(ctx.conn, ctx.user_id, _bearer_hash(request))
    audit(ctx, "users", ctx.user_id, "two-step sign-in by phone app switched on")
    return reply(ctx, {"enabled": True, "recovery_codes": new_recovery(ctx.conn, ctx.user_id)})


@r.post("/me/app/disable")
def disable(body: Proof, request: Request, ctx: Ctx = Depends(write_ctx)):
    prove(ctx, body, request)
    ctx.conn.execute("update users set app_2fa=false, totp_recovery=null where id=%s", (ctx.user_id,))
    audit(ctx, "users", ctx.user_id, "two-step sign-in by phone app switched off")
    return reply(ctx, {"enabled": False})


# ---- the phone
class Pair(BaseModel, extra="forbid"):
    code: str = Field(pattern=r"^([0-9]{9}|[A-Za-z0-9_-]{43})$")  # typed from the website, or handed over by its Connect page
    name: str = Field(min_length=1, max_length=60)
    public_key: str = Field(max_length=400)  # base64 of the key's DER (SubjectPublicKeyInfo): the key that asks what is waiting
    approval_key: str = Field(max_length=400)  # the key behind the fingerprint, which signs answers
    ts: int
    sig: str = Field(max_length=200)  # over "pair\n<code>\n<ts>": the phone proves it holds the private key
    approval_sig: str = Field(max_length=200)  # the approval key's signature of "pair-approval\n<code>\n<ts>"


@r.post("/app/pair")
def pair(body: Pair, request: Request, bg: BackgroundTasks):
    ip = auth.client_ip(request)
    throttle(f"app-pairing:{ip}", 10, 3600, "Too many tries. Wait and ask for a new code.")
    _fresh(body.ts)
    key = _public(_b64(body.public_key, "key"))
    if not _check(key, f"pair\n{body.code}\n{body.ts}", body.sig):
        raise ApiError(401, "bad_proof", "The phone could not prove its key.")
    akey = _public(_b64(body.approval_key, "key"))
    if not _check(akey, f"pair-approval\n{body.code}\n{body.ts}", body.approval_sig):
        raise ApiError(401, "bad_proof", "The phone could not prove its approval key.")
    approval = akey.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    der = key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    model = _model(request)
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        p = c.execute("select id, user_id, tenant_id, key_sha256 from app_pairings where code_hash=%s and used_at is null and expires_at > now() for update", (auth.token_hash(body.code),)).fetchone()
        if not p or (p["key_sha256"] and not secrets.compare_digest(p["key_sha256"], hashlib.sha256(der).hexdigest())):  # connected for another key
            raise ApiError(404, "bad_code", "That code is not right or has expired.")
        c.execute("update app_pairings set used_at=now() where id=%s", (p["id"],))
        did = c.execute("insert into app_devices(tenant_id, user_id, name, public_key, approval_key, model, signs_in, phone_sha256) values (%s,%s,%s,%s,%s,%s,%s,%s) returning id",
                        (p["tenant_id"], p["user_id"], body.name.strip()[:60] or "Phone", der, approval, model, bool(p["key_sha256"]), _phone(request))).fetchone()["id"]
        # the app was installed again: the earlier copy's keys went with it. The new pairing exists by now, so the person is never without a phone.
        gone = c.execute("delete from app_devices where user_id=%s and phone_sha256=%s and id<>%s", (p["user_id"], _phone(request), did)).rowcount
        c.execute("select set_config('laris.tenant', %s, true)", (str(p["tenant_id"]),))
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,%s,'users',%s,%s)",
                  (p["tenant_id"], str(p["user_id"]), p["user_id"], ("phone connected for sign-in" if p["key_sha256"] else "phone paired") + (", replacing its earlier copy" if gone else "")))
        u = c.execute("select u.name, u.email, u.language, u.email_verified_at, t.name business from users u join tenants t on t.id=u.tenant_id where u.id=%s", (p["user_id"],)).fetchone()
    if u["email"] and u["email_verified_at"]:
        bg.add_task(svc(request).mail, u["email"], *mailer.phone_paired_mail(body.name.strip()[:60] + (f" ({model})" if model else ""), bool(p["key_sha256"]), u["language"]), category="security")
    return {"device_id": str(did), "name": u["name"], "business": u["business"]}  # so a phone with several accounts can tell them apart


class Signed(BaseModel, extra="forbid"):
    device_id: UUID
    ts: int
    sig: str = Field(max_length=200)  # by the approval key (fingerprint), over "session\n<device_id>\n<ts>" or "leave\n<device_id>\n<ts>"


@r.post("/app/session")
def phone_session(body: Signed, request: Request):
    """The app signs in: a session like any other, listed under Account and ended with the phone."""
    throttle(f"app-session:{body.device_id}", 20, 600, "Too many sign-ins. Wait a few minutes and try again.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = _device(c, body.device_id, f"session\n{body.device_id}\n{body.ts}", body.ts, body.sig, approving=True, model=_model(request), phone=_phone(request))
        if not d["signs_in"]:
            raise ApiError(403, "not_connected", "This phone can approve sign-ins but not sign in. Connect it from the app first.")
        u = c.execute("select id, name, role from users where id=%s and active", (d["user_id"],)).fetchone()
        if not u or not c.execute("update app_devices set last_sign_in_ts=%s where id=%s and coalesce(last_sign_in_ts, 0) < %s returning id", (body.ts, d["id"], body.ts)).fetchone():
            raise ApiError(401, "bad_device", "This phone is not recognised. Pair it again.")
        c.execute("delete from sessions where device_id=%s", (d["id"],))  # one per phone: every unlock comes here, and past MAX_SESSIONS it would sign the person's computer out
        tok, exp = auth.new_session(c, u["id"], request.headers.get("user-agent", ""))
        c.execute("update sessions set device_id=%s where token_sha256=%s", (d["id"], auth.token_hash(tok)))
    return {"token": tok, "expires_at": exp.isoformat(), "user": {"id": str(u["id"]), "name": u["name"], "role": u["role"]}}


@r.post("/app/leave")
def leave(body: Signed):
    """Sign out for good, asked for on the phone itself. Not while it is the only phone that can approve sign-ins: that would lock its owner out."""
    throttle(f"app-leave:{body.device_id}", 10, 600, "Slow down.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = _device(c, body.device_id, f"leave\n{body.device_id}\n{body.ts}", body.ts, body.sig, approving=True)
        on = c.execute("select app_2fa from users where id=%s for update", (d["user_id"],)).fetchone()["app_2fa"]
        if on and c.execute("select count(*) n from app_devices where user_id=%s", (d["user_id"],)).fetchone()["n"] == 1:
            raise ApiError(409, "last_phone", "This is the only phone that can approve your sign-ins. Switch phone approval off on the website first.")
        c.execute("delete from app_devices where id=%s", (d["id"],))
        c.execute("select set_config('laris.tenant', %s, true)", (str(d["tenant_id"]),))
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,%s,'users',%s,'phone removed')", (d["tenant_id"], str(d["user_id"]), d["user_id"]))
    return {"ok": True}


class Listing(BaseModel, extra="forbid"):
    device_id: UUID
    ts: int
    sig: str = Field(max_length=200)  # over "list\n<device_id>\n<ts>"


@r.post("/app/challenges")
def waiting(body: Listing, request: Request):
    throttle(f"app-list:{body.device_id}", 60, 60, "Slow down.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = _device(c, body.device_id, f"list\n{body.device_id}\n{body.ts}", body.ts, body.sig, model=_model(request), phone=_phone(request))
        rows = c.execute("""select id, ip, agent, extract(epoch from expires_at - now())::int as seconds from app_challenges
                            where user_id=%s and status='pending' and expires_at > now() order by created_at desc limit 5""", (d["user_id"],)).fetchall()
    return {"challenges": [{"id": str(x["id"]), "ip": x["ip"], "agent": x["agent"], "seconds": x["seconds"]} for x in rows]}


class PushToken(BaseModel, extra="forbid"):
    device_id: UUID
    token: str = Field(min_length=20, max_length=4096)
    ts: int
    sig: str = Field(max_length=200)  # over "push\n<device_id>\n<token>\n<ts>"


@r.post("/app/push-token")
def push_token(body: PushToken):
    """The phone says where to send a push (its Firebase token). Signed, so nobody else can point a person's pushes elsewhere."""
    throttle(f"app-push:{body.device_id}", 10, 600, "Slow down.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        _device(c, body.device_id, f"push\n{body.device_id}\n{body.token}\n{body.ts}", body.ts, body.sig)
        c.execute("update app_devices set push_token=%s where id=%s", (body.token, body.device_id))
    return {"ok": True, "push": fcm.enabled()}


class Answer(BaseModel, extra="forbid"):
    device_id: UUID
    challenge_id: UUID
    choice: int = Field(ge=0, le=99)
    approve: bool
    ts: int
    sig: str = Field(max_length=200)  # over "answer\n<challenge_id>\n<choice>\n<approve>\n<ts>"


@r.post("/app/challenges/answer")
def answer(body: Answer):
    throttle(f"app-answer:{body.device_id}", 30, 60, "Slow down.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = _device(c, body.device_id, f"answer\n{body.challenge_id}\n{body.choice}\n{str(body.approve).lower()}\n{body.ts}", body.ts, body.sig, approving=True)
        ch = c.execute("select id, number from app_challenges where id=%s and user_id=%s and status='pending' and expires_at > now() for update",
                       (body.challenge_id, d["user_id"])).fetchone()
        if not ch:
            raise ApiError(404, "not_found", "That sign-in is no longer waiting.")
        ok = body.approve and body.choice == ch["number"]  # the wrong number counts as no
        c.execute("update app_challenges set status=%s, decided_by=%s where id=%s", ("approved" if ok else "denied", d["id"], ch["id"]))
    return {"status": "approved" if ok else "denied"}


class Scan(BaseModel, extra="forbid"):
    device_id: UUID
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{22}$")
    approve: bool | None = None  # None: only look
    ts: int
    sig: str = Field(max_length=200)  # look: over "qr\n<device_id>\n<code>\n<ts>"; answer: by the approval key, over "qr-answer\n<code>\n<approve>\n<ts>"


@r.post("/app/qr")
def scanned(body: Scan, request: Request):
    """The phone scanned a sign-in screen: which computer is it (approve left out), and then the person's answer."""
    from .installer import _elsewhere
    throttle(f"app-qr:{body.device_id}", 20, 600, "Slow down.")
    look = body.approve is None
    message = f"qr\n{body.device_id}\n{body.code}\n{body.ts}" if look else f"qr-answer\n{body.code}\n{str(body.approve).lower()}\n{body.ts}"
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = _device(c, body.device_id, message, body.ts, body.sig, approving=not look, model=_model(request), phone=_phone(request))
        if not d["signs_in"]:
            raise ApiError(403, "not_connected", "This phone can approve sign-ins but not sign in. Connect it from the app first.")
        ch = c.execute("""select id, ip, agent, extract(epoch from expires_at - now())::int as seconds from app_challenges
                          where code_hash=%s and user_id is null and status='pending' and expires_at > now() for update""", (auth.token_hash(body.code),)).fetchone()
        if not ch or not c.execute("select 1 from users where id=%s and active", (d["user_id"],)).fetchone():
            raise ApiError(404, "not_found", "That QR code is used up. Show a new one on the computer and scan it again.")
        if look:
            return {"ip": ch["ip"], "agent": ch["agent"], "seconds": ch["seconds"], "elsewhere": _elsewhere(ch["ip"] or "", auth.client_ip(request))}
        c.execute("update app_challenges set status=%s, user_id=%s, tenant_id=%s, decided_by=%s where id=%s",
                  ("approved" if body.approve else "denied", d["user_id"], d["tenant_id"], d["id"], ch["id"]))
    return {"status": "approved" if body.approve else "denied"}


# ---- the sign-in screen
@r.post("/login/qr")
def qr_start(request: Request):
    """A QR code to sign in with. The screen then asks /login/approval, as after a password."""
    ip = auth.client_ip(request)
    throttle(f"login-qr:{ip}", 60, 600, "Too many sign-in attempts. Wait a few minutes and try again.")
    code, secret = secrets.token_urlsafe(16), secrets.token_urlsafe(24)
    qr = _scan(request, f"?s={code}")
    if not qr:
        raise ApiError(409, "no_https", "The phone app needs this LARIS to have an https address.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        c.execute("delete from app_challenges where user_id is null and expires_at < now() - interval '1 hour'")
        cid = c.execute("""insert into app_challenges(secret_hash, code_hash, ip, agent, expires_at) values (%s,%s,%s,%s, now() + %s * interval '1 second') returning id""",
                        (auth.token_hash(secret), auth.token_hash(code), ip, request.headers.get("user-agent", "")[:200], CHALLENGE_SECONDS)).fetchone()["id"]
    return {"challenge": str(cid), "secret": secret, "seconds": CHALLENGE_SECONDS, "qr": qr}


def _push(tokens: list[str]) -> None:
    for tok in tokens:
        if fcm.send(tok, "LARIS", "A sign-in is waiting. Open the app to approve or refuse it.", {"kind": "signin"}) == "gone":
            try:
                with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
                    c.execute("update app_devices set push_token=null where push_token=%s", (tok,))
            except Exception:  # best effort
                pass


def app_step(c, user_id, request: Request, code: str | None, key: str, ip: str, account: str | None = None) -> dict | None:
    """After the password: for an account with phone approval (and no authenticator app), a challenge to wait for, or a recovery code instead of
    the phone. Same shape as email_step."""
    u = c.execute("select app_2fa, tenant_id, totp_secret_enc from users where id=%s", (user_id,)).fetchone()
    if u["totp_secret_enc"] or not u["app_2fa"]:
        return None
    if (code or "").strip():
        from .auth_routes import use_recovery
        if use_recovery(c, user_id, code):
            return None
        auth.failed(key, ip, account)
        return {"error": ApiError(401, "bad_code", "That recovery code is not right.")}
    throttle(f"app-challenge:{user_id}", 6, 600, "Too many sign-in requests. Wait a few minutes and try again.")
    secret, number = secrets.token_urlsafe(24), secrets.randbelow(90) + 10
    cid = c.execute("""insert into app_challenges(tenant_id, user_id, secret_hash, number, ip, agent, expires_at)
                       values (%s,%s,%s,%s,%s,%s, now() + %s * interval '1 second') returning id""",
                    (u["tenant_id"], user_id, auth.token_hash(secret), number, auth.client_ip(request), request.headers.get("user-agent", "")[:200], CHALLENGE_SECONDS)).fetchone()["id"]
    tokens = [x["push_token"] for x in c.execute("select push_token from app_devices where user_id=%s and push_token is not null", (user_id,)).fetchall()]
    if tokens and fcm.enabled():
        stores.thread(_push, tokens)  # after this answer, never holding up the sign-in
    return {"error": ApiError(401, "app_approval_required", f"Open the LARIS app on your phone and type {number}.",
                              challenge=str(cid), secret=secret, number=number, seconds=CHALLENGE_SECONDS)}


class Poll(BaseModel, extra="forbid"):
    challenge: UUID
    secret: str = Field(min_length=10, max_length=100)


@r.post("/login/approval")
def poll(body: Poll, request: Request):
    """The sign-in screen asks whether the phone has answered. A session is made once, for whoever holds the secret."""
    throttle(f"app-poll:{body.challenge}", 90, 120, "Slow down.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        ch = c.execute("""select c.id, c.status, c.expires_at < now() as expired, u.id as user_id, u.name, u.username, u.role from app_challenges c left join users u on u.id = c.user_id
                          where c.id=%s and c.secret_hash=%s and (u.active or c.user_id is null) for update of c""", (body.challenge, auth.token_hash(body.secret))).fetchone()
        if not ch or ch["status"] == "used":
            raise ApiError(404, "not_found", "That sign-in request is gone. Sign in again.")
        if ch["status"] == "denied":
            raise ApiError(403, "denied", "The sign-in was refused on the phone.")
        if ch["expired"]:
            raise ApiError(410, "expired", "The request ran out of time. Sign in again.")
        if ch["status"] == "pending":
            return {"status": "pending"}
        c.execute("update app_challenges set status='used' where id=%s", (ch["id"],))
        tok, exp = auth.new_session(c, ch["user_id"], request.headers.get("user-agent", ""))
    return {"status": "approved", "token": tok, "expires_at": exp.isoformat(), "username": ch["username"], "user": {"id": str(ch["user_id"]), "name": ch["name"], "role": ch["role"]}}
