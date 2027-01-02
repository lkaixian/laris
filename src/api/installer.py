"""Signing in to LARIS from the LARIS Enterprise setup, so that nobody has to copy a key (RFC 8628, the way a television signs in):
  1. the setup asks for a code:         POST /api/cloud/signin                 (no account needed)
  2. it opens the browser at            #/installer?code=ABCD-EFGH             (sign in or register there, then Allow)
  3. meanwhile it asks for the answer:  POST /api/cloud/signin/answer          (once: the owner's name, address and licence key)
The setup never sees a password. The licence key is handed over once, to the program that holds the secret of step 1.
ponytail: what is waiting lives in this process (one worker, half an hour); a restart means pressing the button again. A table when there is more than one worker."""
import ipaddress
import secrets
import threading
import time

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .. import auth, license as lic
from ..errors import ApiError
from .cloud import _on
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, throttle, write_ctx
from .invites import _base
from .license_routes import _all_tenants, _owner_email, proven_emails

r = APIRouter(prefix="/api")
MINUTES, MOST = 30, 1000
ABC = "BCDFGHJKLMNPQRSTVWXZ"  # no vowels and no look-alikes: no words, nothing to mistype
_WAIT: dict[str, dict] = {}  # code -> {device, computer, system, ip, until, state, answer}
_LOCK = threading.Lock()


class Start(BaseModel, extra="forbid"):
    computer: str = Field("", max_length=100)
    system: str = Field("", max_length=100)


class Device(BaseModel, extra="forbid"):
    device: str = Field(max_length=60)


def _say(request: Request, d: dict):
    """JSON; for the Linux tool, which has no JSON reader before LARIS is installed, name=value lines."""
    if request.query_params.get("plain") == "1":
        return PlainTextResponse("".join(f"{k}={' '.join(str(v).split())}\n" for k, v in d.items() if v is not None), headers={"Cache-Control": "no-store"})
    return d


def _clean(s: str) -> str:
    return "".join(ch for ch in s if ch.isprintable()).strip()[:60]


@r.post("/cloud/signin")
def start(body: Start, request: Request):
    _on()
    ip = auth.client_ip(request)
    throttle(f"installer:{auth.caller(request)}", 20, 3600, "Too many tries. Wait an hour, or paste the licence key instead.")
    now, device = time.time(), secrets.token_urlsafe(32)
    with _LOCK:
        for k in [k for k, w in _WAIT.items() if w["until"] < now]:
            del _WAIT[k]
        if len(_WAIT) >= MOST:
            raise ApiError(503, "busy", "Too many people are signing in right now. Try again in a few minutes.")
        while (code := "".join(secrets.choice(ABC) for _ in range(8))) in _WAIT:
            pass
        _WAIT[code] = {"device": auth.token_hash(device), "computer": _clean(body.computer), "system": _clean(body.system), "ip": ip, "until": now + MINUTES * 60, "state": "waiting", "answer": {}}
    code = f"{code[:4]}-{code[4:]}"
    return _say(request, {"device": device, "code": code, "url": f"{_base(request)}/#/installer?code={code}", "every": 3, "seconds": MINUTES * 60})


@r.post("/cloud/signin/answer")
def answer(body: Device, request: Request):
    _on()
    throttle(f"installer-ask:{auth.caller(request)}", 120, 60, "Too many tries. Wait a minute.")
    me = auth.token_hash(body.device)
    with _LOCK:
        code = next((k for k, w in _WAIT.items() if w["device"] == me and w["until"] > time.time()), None)
        if code is None:
            return _say(request, {"state": "gone"})
        if _WAIT[code]["state"] == "waiting":
            return _say(request, {"state": "waiting"})
        w = _WAIT.pop(code)  # told once
    return _say(request, {"state": w["state"], **w["answer"]})


def _find(ctx: Ctx, code: str) -> tuple[str, dict]:
    _on()
    require_owner(ctx)
    throttle(f"installer-code:{ctx.user_id}", 60, 600, "Too many tries. Wait a few minutes.")
    code = "".join(ch for ch in code.upper() if ch in ABC)
    w = _WAIT.get(code)
    if not w or w["until"] < time.time() or w["state"] != "waiting":
        raise ApiError(404, "code_gone", "This code is not in use any more. Press Sign in again in the LARIS Enterprise setup.")
    return code, w


def _elsewhere(a: str, b: str) -> bool:
    """The setup and this browser are surely on different internet connections. IPv4 on one side and IPv6 on the other says nothing."""
    try:
        x, y = ipaddress.ip_address(a), ipaddress.ip_address(b)
    except ValueError:
        return False
    return x.version == y.version and y not in ipaddress.ip_network(f"{x}/{32 if x.version == 4 else 64}", strict=False)


def _keys(ctx: Ctx) -> list[tuple[str, dict]]:
    """(token, payload) of every key for an own server that was issued to this person's address (or one they had before) and still works, newest first."""
    mine = proven_emails(ctx)
    if not mine:
        return []
    with _all_tenants(ctx):  # the address is proven, and a key belongs to an address, whichever business asked for it
        rows = ctx.conn.execute("""select issued_token from license_requests q where status = 'issued' and issued_token is not null and lower(email) = %s
                                   and not exists (select 1 from license_revocations v where v.license_id = q.issued_license_id) order by issued_at desc limit 50""", (mine[0],)).fetchall()
    got = [(q["issued_token"], lic.inspect(q["issued_token"])[0]) for q in rows]
    return [(k, p) for k, p in got if p and p["email"] in mine and p["expires_at"] > time.time() and lic.own_server(p)]


@r.get("/license/installer/{code}")  # under /api/license: a business without a plan may do this too (lic.ALLOWED)
def look(code: str, request: Request, ctx: Ctx = Depends(read_ctx)):
    _, w = _find(ctx, code)
    email = _owner_email(ctx)
    return reply(ctx, {"computer": w["computer"], "system": w["system"], "elsewhere": _elsewhere(w["ip"], auth.client_ip(request)), "email": email,
                       "licences": [{"id": p["lid"], "name": lic.plan_name(p["plan"], p.get("custom")), "org": p["org"], "seats": lic.seats(p), "expires_at": lic.ends(p)} for _, p in _keys(ctx)]})


class Answer(BaseModel, extra="forbid"):
    allow: bool
    licence: str | None = Field(None, max_length=60)
    password: str | None = Field(None, max_length=200)
    code: str | None = Field(None, max_length=20)


@r.post("/license/installer/{code}")
def decide(code: str, body: Answer, request: Request, ctx: Ctx = Depends(write_ctx)):
    from .app_auth import recently_proved
    code, w = _find(ctx, code)
    if not body.allow:
        w["state"] = "refused"
        return reply(ctx, {"ok": True})
    email = _owner_email(ctx)
    if not email:
        raise ApiError(422, "email_needed", "Confirm your email address first: a licence belongs to an address.")
    recently_proved(ctx, request, body.password, body.code)
    key, p = next(((k, p) for k, p in _keys(ctx) if p["lid"] == body.licence), (None, None))
    if body.licence and not p:
        raise ApiError(409, "licence_gone", "That licence is not available any more. Reload this page.")
    me = ctx.conn.execute("select u.name, coalesce(t.display_name, t.name) org from users u join tenants t on t.id = u.tenant_id where u.id = %s", (ctx.user_id,)).fetchone()
    audit(ctx, "users", ctx.user_id, "LARIS Enterprise setup signed in", None, {"computer": w["computer"], "license_id": p and p["lid"]})  # never the key
    with _LOCK:
        if w["state"] != "waiting":
            raise ApiError(404, "code_gone", "This code is not in use any more. Press Sign in again in the LARIS Enterprise setup.")
        w["answer"] = {"email": p["email"] if p else email,  # the new server checks the key against its owner's address
                        "name": me["name"], "business": p["org"] if p else me["org"], "key": key, "plan": p and lic.plan_name(p["plan"], p.get("custom")), "seats": p and p["seats"],  # the number in the key: the setup tools already released print it
                       "until": p and (lic.ends(p) or "")[:10], "public_key": lic.raw_key() or None}
        w["state"] = "done"
    return reply(ctx, {"ok": True, "found": bool(p)})
