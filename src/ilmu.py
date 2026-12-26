import base64
import json
import os
import time
from datetime import datetime, timedelta, timezone

import httpx

from . import ai_log, ai_services
from .ai_services import LLM_MODEL  # noqa: F401  used by callers
from .parse_util import Mask

ASR_PATH = "/audio/transcriptions"  # unverified; override with ILMU_ASR_PATH


class IlmuError(RuntimeError):
    """An AI service did not give what was asked, or none is set up. The name is from when ILMU was the only one."""


def _client(client):
    return client or httpx.Client(timeout=httpx.Timeout(60, connect=10))


def _post(client, service, path, **kw):
    url = ai_services.address(service) + path
    try:
        r = _client(client).post(url, headers=ai_services.headers(service), **kw)
        if r.status_code == 400 and "response_format" in kw.get("json", {}):  # some local services do not know this way of asking for JSON; the text asks for it too
            r = _client(client).post(url, headers=ai_services.headers(service), json={k: v for k, v in kw["json"].items() if k != "response_format"})
    except httpx.HTTPError as e:
        raise IlmuError(f"{service['name']} request failed: {e!r}") from e
    if r.status_code >= 400:
        raise ai_services.failed(IlmuError(f"{service['name']} {r.status_code} at {url}: {r.text[:300]}"), r.status_code)
    try:
        return r.json()
    except ValueError:
        raise IlmuError(f"{service['name']} did not answer with JSON") from None


def transcribe(audio_bytes: bytes, mime: str = "audio/ogg", *, client=None, language: str | None = None) -> str:
    ext = {"mpeg": "mp3", "x-m4a": "m4a", "x-wav": "wav", "wave": "wav", "opus": "ogg"}.get(e := mime.split("/")[-1].split(";")[0].strip(), e) or "ogg"  # ILMU reads the format from the file name
    client = client or httpx.Client(timeout=httpx.Timeout(180, connect=10))  # ILMU: a transcript can take up to 120 s


    def ask(x):
        j = _post(client, x, os.environ.get("ILMU_ASR_PATH", ASR_PATH), data={"model": x["voice"], **({"language": language} if language else {})},
                  files={"file": (f"audio.{ext}", audio_bytes, mime)})
        if not isinstance(j.get("text") if isinstance(j, dict) else None, str):
            raise IlmuError(f"{x['name']} did not answer with JSON that has a text")
        return j["text"]
    return ai_services.each("voice", ask, IlmuError)


def extract_json(text: str, json_schema: dict, few_shot=(), *, client=None, names=()) -> dict:
    """Chat completion asking for JSON matching schema; one retry on invalid JSON."""
    msgs = [{
        "role": "system",
        "content": "Extract data from the user's text. Reply with ONLY a JSON object "
                   "matching this JSON schema:\n" + json.dumps(json_schema)
                   # without this the model guesses the year of "valid until 31 Oct", and a guess in the past makes a fresh price look expired
                   + f"\nToday is {datetime.now(timezone(timedelta(hours=8))):%Y-%m-%d}. A date written without a year is in the year that puts it closest to today. A date the text does not give stays null.",
    }]
    for u, a in few_shot:
        msgs += [{"role": "user", "content": u}, {"role": "assistant", "content": json.dumps(a)}]
    mask = Mask(names)  # every model call is masked here, so no caller can forget; the reply is unmasked before it is returned
    msgs.append({"role": "user", "content": mask(text)})
    started, ok, who = time.perf_counter(), False, "ilmu"

    def ask(x):
        nonlocal who
        who = x["name"][:60] if ai_services.own() else "ilmu"
        return _extract_loop(x, list(msgs), mask, client)
    try:
        out = ai_services.each("text", ask, IlmuError)
        ok = True
        return out
    finally:
        ai_log.note(who, ok, started, mask)  # one row however many services were asked: it is what the plan counts


def _extract_loop(service, msgs, mask, client):
    err = None
    for _ in range(2):
        j = _post(client, service, "/chat/completions", json={
            "model": service["text"], "messages": msgs, "temperature": 0,
            "response_format": {"type": "json_object"},
        })
        content = ""
        try:
            content = j["choices"][0]["message"]["content"].strip()
            if content.startswith("```"):
                content = content.strip("`").removeprefix("json").strip()
            out = json.loads(content)
            if isinstance(out, dict):
                return mask.unmask(out)
            err = "not a JSON object"
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as e:
            err = repr(e)
        msgs += [
            {"role": "assistant", "content": content},
            {"role": "user", "content": "Invalid JSON. Reply with ONLY the JSON object."},
        ]
    raise IlmuError(f"{service['name']} returned invalid JSON twice: {err}")


def transcribe_runpod(audio_bytes: bytes, mime: str = "audio/ogg", *, client=None) -> dict:
    """RunPod runsync fallback. Input shape depends on the deployed worker (unverified)."""
    url, key = os.environ.get("RUNPOD_ENDPOINT_URL"), os.environ.get("RUNPOD_API_KEY")
    if not url or not key:
        raise IlmuError("RUNPOD_ENDPOINT_URL / RUNPOD_API_KEY not set")
    url = url.rstrip("/")
    if not url.endswith("/runsync"):
        url += "/runsync"
    try:
        r = _client(client).post(
            url, headers={"Authorization": f"Bearer {key}"}, timeout=120,
            json={"input": {"audio_base64": base64.b64encode(audio_bytes).decode(), "mime": mime}},
        )
    except httpx.HTTPError as e:
        raise IlmuError(f"RunPod request failed: {e!r}") from e
    if r.status_code >= 400:
        raise IlmuError(f"RunPod {r.status_code}: {r.text[:300]}")
    return r.json()
