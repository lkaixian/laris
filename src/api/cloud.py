"""LARIS cloud, on the LARIS server only (LARIS_CLOUD=1): what a self-hosted copy asks us for, with its licence key as the only credential.
  GET  /api/cloud/license              is this key still good (or withdrawn)?
  POST /api/cloud/v1/chat/completions  AI, forwarded to our providers with our keys, counted against the plan's monthly numbers
  POST /api/cloud/v1/audio/transcriptions, GET /api/cloud/v1/models
  GET, PUT, DELETE /api/cloud/address  an address of ours that leads to that own server from anywhere (src/tunnels.py)
The self-hosted copy needs no special code for AI: it sets ILMU_BASE_URL / RUNPOD_VISION_URL to .../api/cloud/v1 and uses the licence key as the API key.
Text it sends is already masked by its own src/ilmu.py. Nothing sent here is stored or logged; only a count."""
import json
import os
import time

import httpx
from fastapi import APIRouter, BackgroundTasks, File, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import db, ilmu, license as lic, stores, tunnels
from ..errors import ApiError
from .deps import throttle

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


def _spend(request: Request, kind: str) -> None:
    """Refuse a withdrawn or expired key, then count one call of this kind against this month. kind: ai | photo."""
    p, withdrawn = _licence(request)
    if withdrawn or p["expires_at"] <= time.time():
        raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
    throttle(f"cloud:{p['lid']}", 30, 60, "Too many requests. Slow down.")
    cap = (lic.limits(p) or {}).get("ai_month" if kind == "ai" else "photos_month", 0)
    cap = 10**9 if cap is None else cap  # a custom key without a limit
    with db.tx(tenant=db.ALL_TENANTS) as c:
        got = cap and c.execute("""insert into cloud_usage(license_id, month, kind, calls) values (%s, date_trunc('month', now())::date, %s, 1)
                                   on conflict (license_id, month, kind) do update set calls = cloud_usage.calls + 1 where cloud_usage.calls < %s
                                   returning calls""", (p["lid"], kind, cap)).fetchone()
    if not got:
        raise ApiError(429, "cloud_quota", "This month's cloud AI allowance for the licence is used up.")


def _forward(url: str, key: str, **kw) -> Response:
    try:
        res = httpx.post(url, headers={"Authorization": f"Bearer {key}"}, timeout=httpx.Timeout(150, connect=15), **kw)
    except httpx.HTTPError:
        raise ApiError(502, "cloud_unavailable", "The AI service did not answer. Try again in a minute.")
    if res.status_code >= 400:  # their error text can name our account: not passed on
        raise ApiError(502, "cloud_unavailable", "The AI service refused the request.")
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
    if photo:
        base, key = os.environ.get("RUNPOD_VISION_URL", "").rstrip("/"), os.environ.get("RUNPOD_API_KEY", "")
        model = os.environ.get("RUNPOD_VISION_MODEL")
        from ..vision import DEFAULT_MODEL
        model = model or DEFAULT_MODEL
    else:
        base, key, model = ilmu._base(), os.environ.get("ILMU_API_KEY", ""), os.environ.get("ILMU_MODEL") or ilmu.LLM_MODEL
    if not base or not key:
        raise ApiError(503, "cloud_unavailable", "This kind of AI is not switched on.")
    _spend(request, "photo" if photo else "ai")
    asked = body.get("max_tokens")
    send = {"model": model, "messages": msgs, "temperature": 0, "max_tokens": min(asked, 6000) if isinstance(asked, int) and asked > 0 else 6000}
    if body.get("response_format") == {"type": "json_object"}:
        send["response_format"] = body["response_format"]
    return _forward(base + "/chat/completions", key, json=send)  # only these fields: the caller picks no model and no stream


@r.post("/v1/audio/transcriptions")
def transcriptions(request: Request, file: UploadFile = File(...)):
    key = os.environ.get("ILMU_API_KEY", "")
    if not key:
        raise ApiError(503, "cloud_unavailable", "This kind of AI is not switched on.")
    _spend(request, "ai")
    return _forward(ilmu._base() + os.environ.get("ILMU_ASR_PATH", ilmu.ASR_PATH), key, data={"model": os.environ.get("ILMU_ASR_MODEL") or ilmu.ASR_MODEL},
                    files={"file": (file.filename or "audio.ogg", file.file.read(), file.content_type or "audio/ogg")})
