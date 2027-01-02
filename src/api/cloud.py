"""LARIS cloud, on the LARIS server only (LARIS_CLOUD=1): what a self-hosted copy asks us for, with its licence key as the only credential.
  GET  /api/cloud/license              is this key still good (or withdrawn)?
  POST /api/cloud/v1/chat/completions  AI, forwarded to our providers with our keys, counted against the plan's monthly numbers
  POST /api/cloud/v1/audio/transcriptions, GET /api/cloud/v1/models
  GET, POST /api/cloud/backups, GET, DELETE /api/cloud/backups/{box}/{name}  its encrypted backup copies, 1 GB for nothing (src/bucket.py)
  POST /api/cloud/telegram/new, /result, /bots  a Telegram bot for that own server, made by the LARIS bot (src/own_bots.py)
  GET, PUT, DELETE /api/cloud/address  an address of ours that leads to that own server from anywhere (src/tunnels.py)
The self-hosted copy needs no special code for AI: it sets ILMU_BASE_URL / RUNPOD_VISION_URL to .../api/cloud/v1 and uses the licence key as the API key.
Text it sends is already masked by its own src/ilmu.py. Nothing sent here is stored or logged; only a count."""
import hashlib
import json
import os
import time

import httpx
from fastapi import APIRouter, BackgroundTasks, File, Path, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import ai_quota, ai_services, bucket, db, ilmu, license as lic, own_bots, stores, tunnels
from ..errors import ApiError
from .deps import svc, throttle

r = APIRouter(prefix="/api/cloud")


def _on():
    if os.environ.get("LARIS_CLOUD") != "1":
        raise ApiError(404, "not_found", "not found")


def _licence(request: Request) -> tuple[dict, bool]:
    """(payload, withdrawn) of the signed licence key in the Authorization header."""
    _on()
    got = request.headers.get("authorization", "")
    with db.tx(tenant=db.ALL_TENANTS) as c:
        lic.refresh(c)
        p = lic.inspect(got[7:])[0] if got.startswith("Bearer ") else None
        if not p:
            raise ApiError(401, "bad_licence", "A LARIS licence key is needed.")
        return p, lic.revoked(c, p["lid"])


def _saved(c, p: dict, cap: int) -> int:
    """Photo reads this licence did not use in its earlier months, up to half the monthly number (as on the website, src/ai_quota.py)."""
    saved = 0
    for x in c.execute("""select coalesce(u.calls, 0) n from generate_series(date_trunc('month', to_timestamp(%s)), date_trunc('month', now()) - interval '1 month', interval '1 month') g
                          left join cloud_usage u on u.license_id=%s and u.kind='photo' and u.month=g::date order by g""", (p["issued_at"], p["lid"])).fetchall():
        saved, _ = ai_quota.close_month(cap, saved, 0, x["n"])
    return saved


def _spend(request: Request, kind: str) -> None:
    """Refuse a withdrawn or expired key, then count one call of this kind against this month. kind: ai | photo."""
    p, withdrawn = _licence(request)
    if withdrawn or p["expires_at"] <= time.time():
        raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
    if not lic.own_server(p):  # a website plan has its AI there; its key is not a second allowance
        raise ApiError(403, "not_own_server", "This licence is not for an own server.")
    throttle(f"cloud:{p['lid']}", 30, 60, "Too many requests. Slow down.")
    cap = (lic.limits(p) or {}).get("ai_month" if kind == "ai" else "photos_month", 0)
    cap = 10**9 if cap is None else cap  # a custom key without a limit
    with db.tx(tenant=db.ALL_TENANTS) as c:
        if kind == "photo":
            cap += _saved(c, p, cap)
        got = cap and c.execute("""insert into cloud_usage(license_id, month, kind, calls) values (%s, date_trunc('month', now())::date, %s, 1)
                                   on conflict (license_id, month, kind) do update set calls = cloud_usage.calls + 1 where cloud_usage.calls < %s
                                   returning calls""", (p["lid"], kind, cap)).fetchone()
    if not got:
        raise ApiError(429, "cloud_quota", "This month's cloud AI allowance for the licence is used up.")


def _service(kind: str) -> dict:
    if not (able := ai_services.use(kind)):
        raise ApiError(503, "cloud_unavailable", "This kind of AI is not switched on.")
    return able[0]


def _forward(x: dict, path: str, **kw) -> Response:
    try:
        res = httpx.post(ai_services.address(x) + path, headers=ai_services.headers(x), timeout=httpx.Timeout(150, connect=15), **kw)
    except httpx.HTTPError:
        raise ApiError(503, "cloud_unavailable", "The AI service did not answer. Try again in a minute.")
    if res.status_code >= 400:  # their error text can name our account: not passed on
        raise ApiError(503, "cloud_unavailable", "The AI service refused the request.")
    return Response(res.content, media_type="application/json")


@r.get("/license")
def license_check(request: Request, bg: BackgroundTasks):
    p, withdrawn = _licence(request)
    throttle(f"cloudlic:{p['lid']}", 30, 3600, "Too many checks.")
    if withdrawn and tunnels.on() and tunnels.mine(p["lid"]):
        bg.add_task(tunnels.take_back, p["lid"])
    return {"revoked": withdrawn, "expires_at": p["expires_at"]}


def _own_server(request: Request) -> dict:
    p, withdrawn = _licence(request)
    if not tunnels.on():
        raise ApiError(409, "addresses_off", "LARIS does not hand out addresses yet.")
    if withdrawn or p["expires_at"] <= time.time():
        raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
    if not lic.own_server(p):
        raise ApiError(403, "not_own_server", "This licence is not for an own server.")
    throttle(f"cloudaddr:{p['lid']}", 10, 3600, "Too many tries. Wait an hour and try again.")
    return p


class Address(BaseModel, extra="forbid"):
    name: str = Field(min_length=3, max_length=40)


@r.get("/address")
def address(request: Request):
    row = tunnels.mine(_own_server(request)["lid"])
    return {"address": f"{row['slug']}.{stores.domain()}" if row else None}


@r.put("/address")
def address_take(body: Address, request: Request):
    p = _own_server(request)
    return Response(json.dumps(tunnels.give(p["lid"], body.name.strip().lower(), p["org"])), media_type="application/json", headers={"Cache-Control": "no-store"})


@r.delete("/address")
def address_back(request: Request):
    p, _ = _licence(request)  # giving it back works with an expired licence too
    return {"ok": tunnels.on() and tunnels.take_back(p["lid"])}


# ---- Telegram bots for an own server
def _bots(request: Request) -> dict:
    p, withdrawn = _licence(request)
    if withdrawn or p["expires_at"] <= time.time():
        raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
    if not lic.own_server(p):
        raise ApiError(403, "not_own_server", "This licence is not for an own server.")
    return p


class Have(BaseModel, extra="forbid"):
    have: list[int] = Field(max_length=100)


@r.post("/telegram/bots")
def bots_kept(body: Have, request: Request):
    p = _bots(request)
    throttle(f"cloudbots:{p['lid']}", 60, 3600, "Too many tries. Wait an hour and try again.")
    own_bots.keep(p["lid"], body.have)
    return {"ok": True}


@r.post("/telegram/new")
def bot_new(body: Have, request: Request):
    from . import telegram_bots  # here, not at the top: it imports much of the rest
    p = _bots(request)
    throttle(f"cloudbot:{p['lid']}", 20, 3600, "Too many tries. Wait an hour and try again.")
    if not (name := telegram_bots._manager(svc(request).http)):
        raise ApiError(409, "bots_off", "The LARIS bot cannot make bots right now. Make one in BotFather and paste its token.")
    own_bots.keep(p["lid"], body.have)
    code = own_bots.begin(p["lid"], p["org"])
    return Response(json.dumps({"link": f"https://t.me/{name}?start=own_{code}", "code": code}), media_type="application/json", headers={"Cache-Control": "no-store"})


class Code(BaseModel, extra="forbid"):
    code: str = Field(min_length=6, max_length=40)


@r.post("/telegram/result")
def bot_result(body: Code, request: Request):
    p = _bots(request)
    throttle(f"cloudbotres:{p['lid']}", 900, 3600, "Too many tries. Wait an hour and try again.")
    return Response(json.dumps(own_bots.result(p["lid"], body.code, svc(request).http)), media_type="application/json", headers={"Cache-Control": "no-store"})


# ---- backup copies of an own server. They belong to the address of the licence, not to the licence: a renewal has a new number and must find the old copies.
BOX, COPY = r"^[0-9a-f]{12}$", r"^laris-\d{8}-\d{6}\.(sql\.gz|extra\.zip)\.enc$"  # box = one server's copies, named after its backup key, which we never see


def _first_email(now: str) -> str:
    """The first address this owner had: after a change of address (account.py) the next key carries the new one and must still find the old copies.
    ponytail: by address alone; if two owners ever had the same one, the older account counts."""
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        u = c.execute("""select past_emails[1] as first from users where role='owner' and past_emails <> '{}'
                         and ((lower(email)=%s and email_verified_at is not null) or %s = any(past_emails)) order by created_at limit 1""", (now, now)).fetchone()
    return u["first"] if u else now


def _keeper(request: Request, sending=False) -> str:
    """The folder of whoever holds this licence. A licence that has ended still opens and deletes what is there; it only sends nothing new."""
    p, withdrawn = _licence(request)
    if not bucket.on():
        raise ApiError(409, "backups_off", "LARIS Cloud does not keep backups yet. Choose a folder, another disk or storage you own.")
    if sending and (withdrawn or p["expires_at"] <= time.time()):
        raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
    if sending and not lic.own_server(p):
        raise ApiError(403, "not_own_server", "This licence is not for an own server.")
    who = hashlib.sha256(_first_email(p["email"].strip().lower()).encode()).hexdigest()[:32]  # no address in the names of our storage
    throttle(f"cloudcopies:{who}", 300, 3600, "Too many requests. Wait an hour and try again.")
    return f"enterprise/{who}"


class Copy(BaseModel, extra="forbid"):
    box: str = Field(pattern=BOX)
    name: str = Field(pattern=COPY)
    size: int = Field(gt=0)


@r.get("/backups")
def copies(request: Request):
    got = bucket.files(_keeper(request))
    return {"limit": bucket.limit(), "used": sum(got.values()), "files": [{"box": n.partition("/")[0], "name": n.partition("/")[2], "size": s} for n, s in sorted(got.items())]}


@r.post("/backups")
def copy_send(body: Copy, request: Request):
    me = _keeper(request, sending=True)
    throttle(f"cloudsend:{me}", 60, 3600, "Too many copies in an hour. Wait a while.")
    got, name = bucket.files(me), f"{body.box}/{body.name}"
    # ponytail: links given out in the same quarter of an hour do not see each other, so a licence can go over once; it is then refused until it is under again
    if sum(s for n, s in got.items() if n != name) + body.size > bucket.limit():
        raise ApiError(413, "cloud_full", "There is no room for this copy in LARIS Cloud.")
    return {"url": bucket.link("PUT", f"{me}/{name}", size=body.size)}


@r.get("/backups/{box}/{name}")
def copy_fetch(request: Request, box: str = Path(pattern=BOX), name: str = Path(pattern=COPY)):
    return {"url": bucket.link("GET", f"{_keeper(request)}/{box}/{name}")}


@r.delete("/backups/{box}/{name}")
def copy_delete(request: Request, box: str = Path(pattern=BOX), name: str = Path(pattern=COPY)):
    bucket.delete(f"{_keeper(request)}/{box}/{name}")
    return {"ok": True}


@r.get("/v1/models")
def models(request: Request):
    _licence(request)
    return {"data": []}


@r.post("/v1/chat/completions")
def chat(body: dict, request: Request):
    msgs = body.get("messages")
    if not isinstance(msgs, list) or not 0 < len(msgs) <= 40:
        raise ApiError(422, "bad_request", "messages is required")
    photo = any(isinstance(m, dict) and isinstance(m.get("content"), list) and any(isinstance(x, dict) and x.get("type") == "image_url" for x in m["content"]) for m in msgs)
    x = _service("photo" if photo else "text")
    _spend(request, "photo" if photo else "ai")
    asked = body.get("max_tokens")
    send = {"model": x["photo" if photo else "text"], "messages": msgs, "temperature": 0, "max_tokens": min(asked, 6000) if isinstance(asked, int) and asked > 0 else 6000}
    if body.get("response_format") == {"type": "json_object"}:
        send["response_format"] = body["response_format"]
    return _forward(x, "/chat/completions", json=send)  # only these fields: the caller picks no model and no stream


@r.post("/v1/audio/transcriptions")
def transcriptions(request: Request, file: UploadFile = File(...)):
    x = _service("voice")
    _spend(request, "ai")
    return _forward(x, os.environ.get("ILMU_ASR_PATH", ilmu.ASR_PATH), data={"model": x["voice"]},
                    files={"file": (file.filename or "audio.ogg", file.file.read(), file.content_type or "audio/ogg")})
