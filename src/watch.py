"""What LARIS uses on a business's own server, the limits its owner set, and telling the owner when something needs them (scripts/limits.py, docs/ENTERPRISE.md, "Limits and alerts").
The limits on processor cores and memory are kept by Docker, or by Windows (enterprise/win.py): LIMIT_CORES and LIMIT_MEMORY only say here what they are.
The limit on storage is kept here: past it no new photo or file is taken, everything else goes on. Sizes only, never what is in a record."""
import json
import logging
import os
import re
import shutil
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psycopg
from psycopg import sql

from . import db, tgbots
from .ai_services import near
from .error_words import say
from .own import businesses

log = logging.getLogger("laris")
GB = 1024 ** 3
AT = 90  # percent of a limit from which the owner is told
OVER, UNDER = 5, 30  # looks (one a minute) in a row before something counts as wrong, and before it counts as well again
full = False  # read by app.py for every upload
troubles: dict = {}  # what is wrong now, for System status: a request may see one business only, and the table belongs to the server
_past: deque = deque(maxlen=OVER + 1)  # (time, processor seconds, bytes of memory)
_streak: dict[str, int] = {}
_slow: dict = {"n": 0, "disk": 0, "health": {}}


def limit(name: str) -> float:
    try:
        return max(float(os.environ.get(name) or 0), 0)
    except ValueError:
        return 0


def size(n: float) -> str:
    return f"{n / GB:.1f} GB" if n >= GB else f"{n / 1024 ** 2:.0f} MB"


# ---------------------------------------------------------------- measuring
CGROUP = {"mem": ("memory.current", "memory/memory.usage_in_bytes"), "stat": ("memory.stat", "memory/memory.stat"), "cpu": ("cpu.stat", "cpuacct/cpuacct.usage"),
          "max": ("memory.max", "memory/memory.limit_in_bytes")}


def container(read) -> tuple[float | None, int | None, float]:
    """(processor seconds since it started, bytes in use, how full its own share of the memory is, 0 to 1) of one container. read(name) gives the text of a file under /sys/fs/cgroup, or nothing.
    Files the system only keeps in memory while there is room are not counted, as `docker stats` does."""
    mem, stat, cpu, most = (next((t for n in CGROUP[k] if (t := read(n))), "").strip() for k in ("mem", "stat", "cpu", "max"))
    cache = re.search(r"^(?:total_)?inactive_file (\d+)$", stat, re.M)
    usec = re.search(r"^usage_usec (\d+)$", cpu, re.M)
    used = max(int(mem) - int(cache[1] if cache else 0), 0) if mem.isdigit() else None
    return (int(usec[1]) / 1e6 if usec else int(cpu) / 1e9 if cpu.isdigit() else None), used, used / int(most) if used and most.isdigit() and 0 < int(most) < 1 << 60 else 0


def _file(name: str) -> str:
    try:
        return Path("/sys/fs/cgroup", name).read_text()
    except OSError:
        return ""


def windows_job() -> tuple[float | None, int | None]:
    """The same for every program LARIS started on Windows, its database too: enterprise/win.py keeps them together in one job."""
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)

    class Used(ctypes.Structure):
        _fields_ = [("user", ctypes.c_int64), ("kernel", ctypes.c_int64), ("user2", ctypes.c_int64), ("kernel2", ctypes.c_int64), ("faults", w.DWORD), ("total", w.DWORD), ("active", w.DWORD), ("ended", w.DWORD)]

    class Ids(ctypes.Structure):
        _fields_ = [("all", w.DWORD), ("n", w.DWORD), ("pid", ctypes.c_size_t * 2000)]

    class Mem(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("faults", w.DWORD), *((x, ctypes.c_size_t) for x in ("peak", "now", "qpp", "qp", "qpnp", "qnp", "page", "peakpage", "private"))]
    k.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.c_void_p]
    k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, [w.DWORD, w.BOOL, w.DWORD]
    k.K32GetProcessMemoryInfo.argtypes, k.CloseHandle.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD], [w.HANDLE]
    used, ids, total = Used(), Ids(), 0
    if not (k.QueryInformationJobObject(None, 1, ctypes.byref(used), ctypes.sizeof(used), None) and k.QueryInformationJobObject(None, 3, ctypes.byref(ids), ctypes.sizeof(ids), None)):
        return None, None  # LARIS was not started by its own tool
    for pid in ids.pid[:ids.n]:
        if h := k.OpenProcess(0x1000, False, pid):
            m = Mem(cb=ctypes.sizeof(Mem))
            total += m.private if k.K32GetProcessMemoryInfo(h, ctypes.byref(m), m.cb) else 0
            k.CloseHandle(h)
    return (used.user + used.kernel) / 1e7, total


def together() -> tuple[float | None, int | None, float]:
    """LARIS and its database, and the share of the fuller one of the two. In Docker the database is in a container of its own, which only its owner login can look into."""
    if os.name == "nt":
        return *windows_job(), 0
    cpu, mem, share = container(_file)
    url = os.environ.get("DATABASE_URL_OWNER")
    if cpu is None and mem is None or not url:
        return cpu, mem, share
    try:
        with psycopg.connect(url, autocommit=True, prepare_threshold=None, connect_timeout=5) as c:
            c2, m2, s2 = container(lambda n: c.execute("select pg_read_file(%s, 0, 100000, true)", (f"/sys/fs/cgroup/{n}",)).fetchone()[0])
    except psycopg.Error:  # another database than ours, or one that may not
        c2, m2, s2 = None, None, 0
    return (cpu + (c2 or 0) if cpu is not None else None), (mem + (m2 or 0) if mem is not None else None), max(share, s2)


def stored(c) -> int:
    """The database and the backups on this computer."""
    n = c.execute("select pg_database_size(current_database()) n").fetchone()["n"]
    d = Path(os.environ.get("BACKUP_DIR") or "-")
    for f in d.rglob("*") if d.is_dir() else ():
        try:
            n += f.stat().st_size if f.is_file() else 0
        except OSError:  # a backup that is being made or thrown away
            pass
    return n


def machine() -> dict:
    """What this computer has (in Docker: what Docker has), whatever LARIS is allowed."""
    if os.name == "nt":
        import ctypes

        class M(ctypes.Structure):
            _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), *((f"m{i}", ctypes.c_ulonglong) for i in range(7))]
        m = M(len=ctypes.sizeof(M))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        memory = m.m0
    else:
        memory = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    d = shutil.disk_usage(os.environ.get("BACKUP_DIR") if os.path.isdir(os.environ.get("BACKUP_DIR") or "") else ".")
    return {"cores": os.cpu_count() or 1, "memory": memory, "disk": d.total, "free": d.free}


# ---------------------------------------------------------------- what is kept
def row(c) -> dict:
    return c.execute("select settings, to_enc, open, seen from server_watch").fetchone() or {"settings": {}, "to_enc": None, "open": {}, "seen": {}}


def targets(r: dict) -> dict:
    """{"telegram": tenant id, "whatsapp": {"tenant", "number"}, "email": [..], "hook": address}, only what is on."""
    try:
        return json.loads(tgbots.decrypt(r["to_enc"])) if r["to_enc"] else {}
    except Exception:  # noqa: BLE001  SECRET_KEY changed: the health page says the same of the bot
        log.warning("alerts: the saved places cannot be read any more")
        return {}


def save(c, **kw) -> None:
    if "to" in kw:
        to = kw.pop("to")
        kw["to_enc"] = tgbots.encrypt(json.dumps(to)) if to else None
    for k, v in kw.items():
        c.execute(sql.SQL("update server_watch set {} = %s").format(sql.Identifier(k)), (v if k == "to_enc" else json.dumps(v),))


# ---------------------------------------------------------------- telling
def _hook(url: str, text: str, http=None) -> None:
    """The incoming address of a channel in Slack, Discord, Google Chat, Mattermost or anything that takes the same."""
    host = httpx.URL(url).host
    body = {"content": text[:1900]} if host.endswith(("discord.com", "discordapp.com")) else {"text": text}
    (http or httpx).post(url, json=body, timeout=15).raise_for_status()


def tell(text: str, to: dict, svc=None) -> dict[str, str | None]:
    """Send one message everywhere it should go -> {place: what went wrong, or None}. Never the text of an exception: it can hold a token or a secret address."""
    from .api.deps import Services
    from .api.ops import briefing_chats
    svc, out = svc or Services(), {}

    def telegram():
        with db.tx("owner", "system:watch", tenant=to["telegram"]) as c:
            token, chats = tgbots.staff_token(c, to["telegram"]), briefing_chats(c, to["telegram"])
        if not token:
            return "Connect your Telegram bot first."
        if not chats:
            return "No owner has linked their Telegram yet. In LARIS: Account, Link my Telegram."
        for x in chats:
            svc.send("telegram", x, text, token)

    def whatsapp():
        w = to["whatsapp"]
        with db.tx("owner", "system:watch", tenant=w["tenant"]) as c:
            n = tgbots.number_for(c, w["tenant"])
        if not n:
            return "Connect your WhatsApp Business account first."
        svc.send("whatsapp", w["number"], text, n)

    def email():
        if not all([svc.mail(x, text.splitlines()[0][:150], text, category="server_alert") for x in to["email"]]):
            return "The email could not be sent. Check the email settings."
    for k, fn in (("telegram", telegram), ("whatsapp", whatsapp), ("email", email), ("hook", lambda: _hook(to["hook"], text, svc.http))):
        if to.get(k):
            try:
                out[k] = fn()
            except Exception as e:  # noqa: BLE001
                log.warning("alert by %s failed: %s", k, type(e).__name__)
                out[k] = ("WhatsApp did not take the message. Write to the business number once from that phone, which opens the chat for 24 hours, or set an approved template."
                          if k == "whatsapp" else "The message did not arrive. Check the address." if k == "hook" else "Telegram did not take the message.")
    return out


# ---------------------------------------------------------------- one look
def wrong(cpu, mem, share, disk, m: dict, at: float, disk_limit: float) -> dict[str, tuple[str, int]]:
    """{what: (in words, looks in a row before it counts)} of what is over its limit now."""
    out = {}
    cores, memory = limit("LIMIT_CORES") or m["cores"], limit("LIMIT_MEMORY") * GB or m["memory"]
    if cpu is not None and cpu >= cores * at / 100:
        out["cpu"] = f"LARIS has been using {cpu:.1f} of {cores:g} processor cores for {OVER} minutes, so it may be slow.", OVER
    if mem is not None and (part := max(share, mem / memory)) >= at / 100:
        out["memory"] = f"LARIS uses {part * 100:.0f} % of the memory it may use. When it needs more than that, it stops and is started again.", OVER
    if disk_limit and disk >= disk_limit * GB:
        out["disk_full"] = f"LARIS stores {size(disk)}, and you allow {size(disk_limit * GB)}. New photos and files are refused until you raise the limit or make room.", 1
    elif disk_limit and disk >= disk_limit * GB * at / 100:
        out["disk"] = f"LARIS stores {size(disk)}, and you allow {size(disk_limit * GB)}.", 1
    if m["free"] < max(2 * GB, m["disk"] * 0.03):
        out["free"] = f"Only {size(m['free'])} is free on the disk of this computer.", 1
    return out


def _health(b: dict) -> dict[str, tuple[str, int]]:
    """What else the owner of a server wants to hear without opening LARIS: backups, the licence, an AI service, the background work."""
    from . import health
    from .api.deps import Ctx
    out = {}
    with db.tx("owner", "system:watch", tenant=b["tenant_id"]) as c:
        ctx = Ctx(conn=c, role="owner", user_id=b["user_id"], tenant_id=b["tenant_id"], name=b["owner"])
        for chk in (health.backup_stale, health.backup_offsite, health.licence, health.ai_trouble, health.scheduler_failing):
            if (it := chk(ctx)) and it["level"] != "info":
                out[it["code"]] = f"{it['message']}\n{it['fix']}", 1
    return out


def look(svc=None, now: datetime | None = None) -> dict:
    """Once a minute, on an own server (scheduler.start): measure, compare, and tell the owner once when something begins and once when it is over."""
    global full, troubles
    now = now or datetime.now(timezone.utc)
    who = businesses()
    with db.tx("owner", "system:watch", tenant=db.ALL_TENANTS) as c:
        r = row(c)
        if _slow["n"] % 5 == 0:
            _slow["disk"] = stored(c)
    if _slow["n"] % 15 == 0 and who:
        _slow["health"] = _health(who[0])
    _slow["n"] += 1
    m, s, disk = machine(), r["settings"], _slow["disk"]
    secs, mem, share = together()
    _past.append((time.monotonic(), secs, mem))
    a, z = _past[0], _past[-1]
    cpu = (z[1] - a[1]) / (z[0] - a[0]) if None not in (a[1], z[1]) and z[0] > a[0] and z[1] >= a[1] else None
    bad = wrong(cpu, mem, share, disk, m, s.get("at") or AT, s.get("disk") or 0) | _slow["health"]
    full = "disk_full" in bad
    opened = dict(r["open"])
    news = []
    for k in {*bad, *opened, *_streak}:
        n = _streak.get(k, 0)
        _streak[k] = n = max(n, 0) + 1 if k in bad else min(n, 0) - 1
        if k in bad and k in opened:
            opened[k] = {**opened[k], "text": bad[k][0]}
        elif k in bad and n >= bad[k][1]:
            opened[k] = {"text": bad[k][0], "since": now.isoformat(timespec="seconds"), "told": False}
        elif k in opened and n <= -(UNDER if k in ("cpu", "memory") else 1):
            old = opened.pop(k)
            news += [("Back to normal: {}", old["text"].split("\n")[0])] if old["told"] else []
        elif k not in bad and k not in opened and n <= -UNDER:
            del _streak[k]
    to = targets(r)
    due = [x for x in opened.values() if not x["told"] and (now.timestamp() - x.get("tried", 0)) >= 900]
    if to and (due or news):
        name, lang = (who[0]["name"], who[0]["language"]) if who else ("LARIS", "en")
        lines = ["\n".join(say(p, lang) for p in x["text"].split("\n")) for x in due] + [say(t, lang).format(say(v, lang)) for t, v in news]
        got = tell(f"LARIS, {name}\n\n" + "\n\n".join(lines), to, svc)
        for x in due:
            x.update({"told": True} if None in got.values() else {"tried": now.timestamp()})
    seen = {"at": now.isoformat(timespec="seconds"), "cpu": None if cpu is None else round(cpu, 2), "memory": mem, "disk": disk}
    with db.tx("owner", "system:watch", tenant=db.ALL_TENANTS) as c:
        save(c, open=opened, seen=seen)
    troubles = opened
    return opened


def safe_look() -> None:
    try:
        look()
    except Exception as e:  # noqa: BLE001  the type only
        log.warning("measuring LARIS failed: %s", type(e).__name__)


def allowed_hook(url: str) -> bool:
    u = httpx.URL(url)
    return bool(u.host) and (u.scheme == "https" or u.scheme == "http" and near(url))

