"""The AI services of this server, in the order its owner wants them asked: the next one is asked when one fails or its monthly limit is reached.
An own server keeps the list in AI_SERVICES_KEYS (base64 of JSON, because it holds the keys), written by `laris ai` (scripts/ai.py). Without it the older
ILMU_* and RUNPOD_* settings are read as a list of one or two. Any service that speaks the OpenAI way will do, also one on the owner's own computer."""
import base64
import contextvars
import ipaddress
import json
import logging
import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

log = logging.getLogger("laris")
ILMU = "https://api.ilmu.ai/v1"
LLM_MODEL, VISION_MODEL, ASR_MODEL = "ilmu-mini-v3.3", "ilmu-vision-v1.3", "ilmu-asr-v4.2"
KINDS = {"text": "messages", "photo": "photos", "voice": "voice notes"}
LICENCE = "@licence"  # the key of LARIS Cloud: whatever licence this server has at the moment
REST = 300  # seconds a service that failed is asked last
MONTH = "date_trunc('month', now() at time zone 'Asia/Kuala_Lumpur')::date"

BLANK = {"key": "", "text": "", "photo": "", "voice": "", "on": True, "limit": 0, "warn": 0}

_seen: dict[tuple, dict] = {}  # (service id, kind) -> this month's row of ai_service_use. ponytail: in memory, right for our one process per LARIS
_month = ""
_licence = ""
_lock = threading.Lock()
answered = contextvars.ContextVar("ai_model", default=LLM_MODEL)  # the model that gave the last answer here, for ai_actions


def own() -> bool:
    return bool(os.environ.get("AI_SERVICES_KEYS", "").strip())


def pack(services: list[dict]) -> str:
    return base64.b64encode(json.dumps(services).encode()).decode()


def listed() -> list[dict]:
    return [{**BLANK, **x} for x in _listed()]


def _listed() -> list[dict]:
    if own():
        try:
            return json.loads(base64.b64decode(os.environ["AI_SERVICES_KEYS"]))
        except ValueError:
            log.error("AI_SERVICES_KEYS cannot be read; set the AI services again")
            return []
    env = lambda n: (os.environ.get(n) or "").strip()  # noqa: E731
    base, key, photos, photo_key = (env("ILMU_BASE_URL") or ILMU).rstrip("/"), env("ILMU_API_KEY"), env("RUNPOD_VISION_URL").rstrip("/"), env("RUNPOD_API_KEY")
    out, other, cloud = [], bool(photos and photo_key), base.endswith("/api/cloud/v1")
    if key:
        reads = not other and (cloud or base == ILMU or env("ILMU_VISION_MODEL"))
        out.append({"id": "ilmu", "name": "LARIS Cloud" if cloud else "ILMU", "url": base, "key": key, "text": env("ILMU_MODEL") or LLM_MODEL,
                    "voice": env("ILMU_ASR_MODEL") or ASR_MODEL, "photo": (env("ILMU_VISION_MODEL") or VISION_MODEL) if reads else ""})
    if other:
        from .vision import DEFAULT_MODEL
        out.append({"id": "photos", "name": "Photo reader", "url": photos, "key": photo_key, "photo": env("RUNPOD_VISION_MODEL") or DEFAULT_MODEL})
    return out


def _now_month() -> str:
    return time.strftime("%Y-%m", time.gmtime(time.time() + 8 * 3600))


def _rows() -> dict[tuple, dict]:
    global _month
    if _month != _now_month():
        _seen.clear()
        _month = _now_month()
    return _seen


def used(sid: str) -> int:
    return sum(r["calls"] for (s, _k), r in _rows().items() if s == sid)


def full(x: dict) -> bool:
    return bool(x.get("limit")) and used(x["id"]) >= x["limit"]


def use(kind: str) -> list[dict]:
    """The services that can do this now, in the order to ask them. One that failed within the last minutes comes last, so nobody waits for it each time."""
    able = [x for x in listed() if x.get("on", True) and x.get(kind) and not full(x)]
    return sorted(able, key=lambda x: time.time() - _rows().get((x["id"], kind), {}).get("bad", 0) < REST)


def why_none(kind: str) -> str:
    can = [x for x in listed() if x.get("on", True) and x.get(kind)]
    return "every AI service has reached the monthly limit set for it" if can else f"no AI service is set up for {KINDS[kind]}" + ("" if own() else ": set ILMU_API_KEY")


def reason(e: Exception) -> str:
    """Why it failed, without a word of what the service said: that could repeat the question."""
    said = getattr(e, "status", None) or getattr(getattr(e.__cause__, "response", None), "status_code", None)
    if said:
        return {401: "it refused the key", 403: "it refused the key", 404: "it does not know this address or model", 402: "its credit is used up",
                429: "it wants fewer calls, or its credit is used up"}.get(said, f"it answered with error {said}")
    return "it answered in a form LARIS cannot read" if "JSON" in str(e) or isinstance(e.__cause__, (ValueError, KeyError, TypeError)) else "it could not be reached"


def failed(e: Exception, status: int) -> Exception:
    e.status = status
    return e


def count(x: dict, kind: str, error: str = "") -> None:
    with _lock:
        r = _rows().setdefault((x["id"], kind), {"calls": 0, "failed": 0, "error": None, "bad": 0})
        r["calls"] += 1
        r["failed"] += bool(error)
        r["error"], r["bad"] = error or None, time.time() if error else 0
    if own():
        threading.Thread(target=_save, args=(x["id"], kind, error), daemon=True).start()  # its own connection: the request's one may be rolled back


def _save(sid: str, kind: str, error: str) -> None:
    from . import db
    try:
        with db.tx("staff", "system:ai", tenant=db.ALL_TENANTS) as c:
            c.execute(f"""insert into ai_service_use(service, month, kind, calls, failed, error) values (%s, {MONTH}, %s, 1, %s, %s)
                          on conflict (service, month, kind) do update set calls = ai_service_use.calls + 1, failed = ai_service_use.failed + excluded.failed,
                            error = excluded.error, at = now()""", (sid, kind, int(bool(error)), error or None))
    except Exception:  # noqa: BLE001  counting never stops the work
        log.warning("the count of an AI call could not be saved")


def refresh() -> None:
    """What was counted this month before LARIS started, and the licence that opens LARIS Cloud."""
    global _licence
    from . import db
    with db.tx("staff", "system:ai", tenant=db.ALL_TENANTS) as c:
        rows = c.execute(f"select service, kind, calls, failed, error, extract(epoch from at) at from ai_service_use where month = {MONTH}").fetchall()
        t = c.execute("select license_token from tenants where license_token is not null order by name limit 1").fetchone()
    with _lock:
        for r in rows:
            now = _rows().setdefault((r["service"], r["kind"]), {"calls": 0, "failed": 0, "error": r["error"], "bad": float(r["at"]) if r["error"] else 0})
            now["calls"], now["failed"] = max(now["calls"], r["calls"]), max(now["failed"], r["failed"])  # a call made meanwhile is in both
    _licence = t["license_token"] if t else ""


def start() -> None:
    if own():
        def go():
            try:
                refresh()
            except Exception:  # noqa: BLE001
                log.exception("the counts of the AI services could not be read")
        threading.Thread(target=go, daemon=True).start()


def set_licence(token: str | None) -> None:
    global _licence
    _licence = token or ""


def key(x: dict) -> str:
    return _licence if x.get("key") == LICENCE else x.get("key") or ""


def address(x: dict) -> str:
    """"This computer" seen from inside a container is the container; the computer around it has a name of its own (docker-compose.yml, extra_hosts)."""
    u = x["url"].rstrip("/")
    return re.sub(r"^(https?://)(localhost|127\.0\.0\.1)(?=[:/]|$)", r"\1host.docker.internal", u) if Path("/.dockerenv").exists() else u


def headers(x: dict) -> dict:
    """ILMU keeps request content for up to 30 days unless this asks it not to; other services ignore the line."""
    return {"X-ILMU-No-Capture": "true", **({"Authorization": f"Bearer {k}"} if (k := key(x)) else {})}


def each(kind: str, ask, error: type[Exception]):
    """The first good answer. ask(service) raises `error` when that service failed; the last one's error is the caller's."""
    todo = use(kind)
    if not todo:
        raise error(why_none(kind))
    for n, x in enumerate(todo, 1):
        try:
            out = ask(x)
        except error as e:
            count(x, kind, reason(e))
            if n == len(todo):
                raise
            log.warning("AI service %s did not answer (%s), asking the next one", x["id"], reason(e))
        else:
            count(x, kind)
            answered.set(x[kind])
            return out


def near(url: str) -> bool:
    """In this building: this computer or the network around it."""
    h = (urlsplit(url).hostname or "").lower()
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private or ip.is_loopback
    except ValueError:
        return "." not in h or h.endswith((".local", ".lan", ".internal", ".localhost"))


def wrong_address(url: str) -> str | None:
    try:
        u = urlsplit(url)
        ok = u.scheme in ("http", "https") and u.hostname and "@" not in u.netloc and not u.query and not u.fragment and (u.port or True)
    except ValueError:
        ok = False
    if not ok or re.search(r"[\s'\"\\]", url):
        return "The address looks like https://api.example.com/v1, or http://localhost:11434/v1 for one on this computer."
    if u.scheme == "http" and not near(url):
        return "A service on the internet needs an address that starts with https://, or its key could be read on the way."
    return None


def models(url: str, k: str = "") -> list[str]:
    """The names of the models a service has; empty when it does not tell."""
    x = {"url": url, "key": k}
    try:
        r = httpx.get(address(x) + "/models", headers=headers(x), timeout=15)
        return sorted(str(m["id"]) for m in r.json()["data"])[:300] if r.status_code == 200 else []
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return []


def report() -> list[dict]:
    """For people: the list with this month's numbers and without the keys."""
    out = []
    for x in listed():
        rows = {k: r for (s, k), r in _rows().items() if s == x["id"]}
        out.append({"id": x["id"], "name": x["name"], "url": x["url"], "has_key": bool(x.get("key")), "on": x.get("on", True), "near": near(x["url"]),
                    **{k: x.get(k) or "" for k in KINDS}, "limit": x.get("limit") or 0, "warn": x.get("warn") or 0,
                    "used": used(x["id"]), "failed": sum(r["failed"] for r in rows.values()), "error": next((r["error"] for r in rows.values() if r["error"]), None)})
    return out


def warnings() -> list[str]:
    """What the owner should know now."""
    out, r = [], [x for x in report() if x["on"]]
    for x in r:
        if x["limit"] and x["used"] >= x["limit"]:
            out.append(f"{x['name']} has reached its limit of {x['limit']} calls this month.")
        elif x["warn"] and x["used"] >= x["warn"]:
            out.append(f"{x['name']} was asked {x['used']} times this month; you wanted to know from {x['warn']}.")
        if x["error"]:
            out.append(f"{x['name']} did not work the last time: {x['error']}.")
    if own():
        out += [f"No AI service is left for {KINDS[k]}." for k in KINDS if any(x[k] for x in r) and not use(k)]
    return out
