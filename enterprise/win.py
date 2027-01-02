"""LARIS Enterprise for Windows: runs the whole server without Docker, from what LARIS-Enterprise.exe unpacked (docs/ENTERPRISE.md).
    laris.cmd help        in %LOCALAPPDATA%\\LARIS Enterprise. The window (enterprise/windows/laris-gui.ps1) runs this file for everything it does.
The commands and settings are those of enterprise/laris.sh. In that folder:
    versions\\2026.0.0.ALPHA\\   one folder per version: LARIS, its own Python (runtime), PostgreSQL (pgsql), Tesseract, Caddy and rclone
    current, previous   which version runs, and which one an update replaced
    .env, pgdata, backups, backup-config, logs    yours: no update touches them
`serve` is the program that stays running: it keeps the database, LARIS and HTTPS going and makes the daily backup. It starts when you sign in to Windows.
Lines that start with "== " are steps and "ERROR: " says why something failed: the window shows both."""
import argparse
import base64
import ctypes
import difflib
import hashlib
import getpass
import json
import logging
import logging.handlers
import os
import platform
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aitools  # noqa: E402
import backups as places  # noqa: E402
from backups import Problem  # noqa: E402

CODE = Path(__file__).resolve().parent.parent  # the version this file belongs to; not always the one that runs
HOME = Path(os.environ.get("LARIS_HOME") or CODE.parent.parent)
ENV, DONE, CURRENT, PREVIOUS = HOME / ".env", HOME / ".installed", HOME / "current", HOME / "previous"
DATA, BACKUPS, CONFIG, LOGS, RUN = HOME / "pgdata", HOME / "backups", HOME / "backup-config", HOME / "logs", HOME / "run"
TOOL, LOCAL, PORT = "laris.cmd", "http://127.0.0.1:5000", 5000
HIDE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
SECRET = re.compile("KEY|PASSWORD|TOKEN|SECRET")
VERSION = re.compile(r"\d+(\.\d+){1,2}(\.(ALPHA|BETA|RC))?")
AUTOSTART = r"Software\Microsoft\Windows\CurrentVersion\Run"
PARTS = {"app": "LARIS", "db": "the database", "backup": "backups", "https": "HTTPS", "anywhere": "the way in from outside", "update": "updates"}  # log files


def say(t: str = "") -> None:
    print(t, flush=True)


def step(t: str) -> None:
    say(f"== {t}")


# ---------------------------------------------------------------- versions
def version_of(code: Path) -> str:
    try:
        return (code / "VERSION").read_text(encoding="utf-8").split("\n")[0].strip()
    except OSError:
        return ""


def current() -> str:
    try:
        v = CURRENT.read_text(encoding="utf-8").strip()
    except OSError:
        v = ""
    return v if VERSION.fullmatch(v) else version_of(CODE)


def folder(version: str) -> Path:
    return HOME / "versions" / version


def live() -> Path:
    """The version that runs. This file may belong to a newer one, while it is being installed."""
    return folder(current())


def newer(a: str, b: str) -> bool:
    def key(v):  # 2026.0.0.ALPHA, then .BETA, then .RC, then 2026.0.0 itself
        n = [int(x) for x in v.split(".") if x.isdigit()]
        return n + [0] * (3 - len(n)) + [{"ALPHA": 0, "BETA": 1, "RC": 2}.get(v.rsplit(".", 1)[-1], 3)]
    return key(a) > key(b)


def previous() -> dict:
    try:
        p = json.loads(PREVIOUS.read_text(encoding="utf-8"))
        return p if folder(p["version"]).is_dir() else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


# ---------------------------------------------------------------- settings in .env (one KEY='value' per line, the same file as on Linux)
def protect(path: Path) -> None:
    """Readable by you, SYSTEM and administrators only."""
    sid = subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32" / "whoami.exe"), "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, creationflags=HIDE).stdout.strip().split('"')[-2]
    f = "(OI)(CI)F" if path.is_dir() else "F"
    r = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r", f"*{sid}:{f}", f"*S-1-5-18:{f}", f"*S-1-5-32-544:{f}", "/q"], capture_output=True, creationflags=HIDE)
    if r.returncode:
        raise Problem(f"could not restrict who may read {path}")


def lines() -> list[str]:
    return ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []


def settings() -> dict[str, str]:
    out = {}
    for x in lines():
        if m := re.fullmatch(r"([A-Z][A-Z0-9_]*)=(.*)", x):
            v = m[2]
            out[m[1]] = v[1:-1] if len(v) > 1 and v[0] == v[-1] == "'" else v
    return out


def save(changes: dict[str, str | None]) -> None:
    """None removes a setting. The file is made private before anything secret is in it."""
    out = lines()
    for k, v in changes.items():
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", k):
            raise Problem(f"a setting name is capital letters, digits and underscores: {k}")
        if v is not None and re.search(r"['\r\n\0]", v):
            raise Problem("a setting cannot contain a single quote or a line break")
        at = next((i for i, x in enumerate(out) if x.startswith(k + "=")), None)
        out = [x for i, x in enumerate(out) if i == at or not x.startswith(k + "=")]
        if at is not None:
            out[at:at + 1] = [] if v is None else [f"{k}='{v}'"]
        elif v is not None:
            out.append(f"{k}='{v}'")
    new = ENV.with_name(".env.new")
    new.write_text("", encoding="utf-8")
    protect(new)
    new.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    new.replace(ENV)


def app_env(extra: dict | None = None) -> dict[str, str]:
    """What docker-compose.yml gives the app on Linux."""
    s, code = settings(), live()
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")} | s
    e |= {"DATABASE_URL": f"postgresql://laris:{s.get('POSTGRES_PASSWORD', '')}@127.0.0.1:{s.get('LARIS_DB_PORT', '5433')}/laris", "SCHEDULER": "1", "REQUIRE_RLS": "1",
          "BACKUP_DIR": str(BACKUPS), "DOWNLOAD_DIR": str(HOME / "downloads"), "TESS_DIR": str(code / "tesseract"), "TESSDATA_PREFIX": str(code / "tesseract" / "tessdata")}
    return e | (extra or {})


def python(*a: str, windowless: bool = False) -> list[str]:
    return [str(live() / "runtime" / ("pythonw.exe" if windowless else "python.exe")), "-X", "utf8", *a]


def script_shown(*a: str) -> bool:
    """The same, with what it says shown at once: for one that waits for a person."""
    p = subprocess.Popen(python(*a), cwd=live(), env=app_env(None), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=HIDE)
    try:
        while t := p.stdout.read(1):
            print(t, end="", flush=True)
    except KeyboardInterrupt:
        p.kill()
        raise
    return p.wait() == 0


def script(*a: str, env: dict | None = None, quiet: bool = False) -> tuple[bool, str]:
    """Run one of LARIS's own scripts with the settings of this server."""
    r = subprocess.run(python(*a), cwd=live(), env=app_env(env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=HIDE)
    text = r.stdout.replace("docker compose logs", f"{TOOL} logs").replace("laris.sh", TOOL).rstrip()
    if text and not quiet:
        say(text)
    return r.returncode == 0, text


# ---------------------------------------------------------------- the database
class Pg:
    flags = HIDE

    def __init__(self):
        s = settings()
        self.port, self.password = int(s.get("LARIS_DB_PORT", "5433")), s.get("POSTGRES_PASSWORD", "")

    def env(self) -> dict[str, str]:
        return {**os.environ, "PGHOST": "127.0.0.1", "PGPORT": str(self.port), "PGUSER": "laris", "PGPASSWORD": self.password, "PGCLIENTENCODING": "UTF8", "PGCONNECT_TIMEOUT": "10"}

    def cmd(self, name: str, *a: str) -> list[str]:
        return [str(live() / "pgsql" / "bin" / f"{name}.exe"), *a]

    def sql(self, q: str, database: str = "laris") -> str:
        r = subprocess.run(self.cmd("psql", "-X", "-Atq", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", q), env=self.env(), capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, creationflags=HIDE)
        if r.returncode:
            raise Problem("the database refused: " + (r.stderr.strip().splitlines() or ["no reason given"])[0][:200])
        return r.stdout.strip()

    def up(self) -> bool:
        return not port_free(self.port)

    def ctl(self, *a: str) -> bool:  # no pipes: the database would keep them open for as long as it runs
        n = subprocess.DEVNULL
        return subprocess.run(self.cmd("pg_ctl", "-D", str(DATA), *a), stdin=n, stdout=n, stderr=n, creationflags=HIDE).returncode == 0

    def start(self) -> None:
        if self.up():
            return
        log = LOGS / "db.log"
        LOGS.mkdir(exist_ok=True)
        if log.exists() and log.stat().st_size > 10_000_000:
            log.replace(LOGS / "db.log.1")
        if not self.ctl("start", "-w", "-t", "120", "-l", str(log), "-o", f"-p {self.port} -c listen_addresses=127.0.0.1 -c timezone=UTC -c log_timezone=UTC"):
            raise Problem(f"the database did not start: {TOOL} logs db")
        if self.sql("select count(*) from pg_database where datname = 'laris'", "postgres") == "0":
            self.sql("create database laris", "postgres")

    def stop(self) -> None:
        if (DATA / "postmaster.pid").exists() and not self.ctl("stop", "-m", "fast", "-w", "-t", "60") and self.up():
            raise Problem(f"the database did not stop: {TOOL} logs db")

    def create(self) -> None:
        """A new database folder. Made beside its place, so one that was interrupted is never mistaken for a good one."""
        if (DATA / "PG_VERSION").exists():
            return
        new = HOME / "pgdata.new"
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir()
        protect(new)
        word = RUN / "pw"
        word.write_text("", encoding="utf-8")
        protect(word)
        word.write_text(self.password, encoding="utf-8")
        try:  # ICU: letters of every alphabet sort and change case, which the C locale alone does not do
            r = subprocess.run(self.cmd("initdb", "-D", str(new), "-U", "laris", f"--pwfile={word}", "--auth=scram-sha-256", "-E", "UTF8", "--locale=C", "--locale-provider=icu", "--icu-locale=und", "-T", "english"),
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", creationflags=HIDE)
        finally:
            word.unlink(missing_ok=True)
        if r.returncode:
            raise Problem("the database could not be created: " + " ".join(r.stderr.split())[-300:])
        new.replace(DATA)


@contextmanager
def database():
    """The database alone, for work that LARIS must not be running for (or when it is off)."""
    pg = Pg()
    mine = not pg.up()
    pg.start()
    try:
        yield pg
    finally:
        if mine:
            pg.stop()


def backups(pg: Pg) -> places.Places:
    s = settings()

    def days(k):
        return int(s[k]) if s.get(k, "").isdigit() else 90
    return places.Places(pg, BACKUPS, CONFIG, s.get("BACKUP_REMOTE", ""), live() / "rclone.exe", days("BACKUP_KEEP_LOCAL_DAYS"), days("BACKUP_KEEP_REMOTE_DAYS"), ENV, Path(s["SITE_DIR"]) if s.get("SITE_DIR") else None)


# ---------------------------------------------------------------- checks
def port_free(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) != 0


def answers(url: str, seconds: float = 5) -> bool:
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if url.startswith(LOCAL) else urllib.request.build_opener()
        with opener.open(url, timeout=seconds) as r:
            return r.status == 200
    except (OSError, ValueError):
        return False


def memory_gb() -> float:
    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in "total free tpage fpage tvirt fvirt ext".split()]
    s = Status()
    s.size = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.total / 2**30


def host_checks() -> list[dict]:
    out = []

    def add(level, name, message, fix=""):
        out.append({"level": level, "name": name, "message": message, "fix": fix})
    gb, need = shutil.disk_usage(HOME).free / 2**30, 2 if DONE.exists() else 3
    if gb < need:
        add("FAIL", "Disk", f"Only {gb:.1f} GB free on this disk.", f"Free at least {need} GB: LARIS keeps its data and backups here.")
    else:
        add("PASS", "Disk", f"{gb:.0f} GB free.")
    ram = memory_gb()
    if ram < 3.5:
        add("WARN", "Memory", f"This computer has {ram:.1f} GB of memory.", "LARIS will be slow. 4 GB or more is better.")
    else:
        add("PASS", "Memory", f"{ram:.0f} GB of memory.")
    if not running() and not port_free(PORT):
        add("FAIL", "Port 5000", "Another program on this computer already uses port 5000.", "Close that program, or stop the other LARIS on this computer, then check again.")
    elif not running():
        add("PASS", "Port 5000", "Free for LARIS.")
    return out


def assert_host() -> None:
    for c in host_checks():
        if c["level"] == "FAIL":
            raise Problem(f"{c['message']} {c['fix']}")
        if c["level"] == "WARN":
            say(f"{c['message']} {c['fix']}")


def assert_installed() -> None:
    if not ENV.exists():
        raise Problem("LARIS is not set up here yet.")


def public_url() -> str:
    d = settings().get("DOMAIN") or settings().get("ANYWHERE")
    return f"https://{d}" if d else LOCAL


# ---------------------------------------------------------------- the program that stays running
def _lock():
    """An open, locked file while LARIS runs; Windows lets go of it when the program ends, however it ends. None when someone else holds it."""
    import msvcrt
    RUN.mkdir(exist_ok=True)
    f = open(RUN / "lock", "a+b")
    try:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except OSError:
        f.close()
        return None


def running() -> bool:
    f = _lock()
    if f:
        f.close()
    return f is None


def _logger(name: str) -> logging.Logger:
    LOGS.mkdir(exist_ok=True)
    g = logging.getLogger(f"laris.{name}")
    if not g.handlers:
        h = logging.handlers.RotatingFileHandler(LOGS / f"{name}.log", maxBytes=10_000_000, backupCount=2, encoding="utf-8")
        g.addHandler(h)
        g.setLevel(logging.INFO)
        g.propagate = False
    return g


def note_restart(why: str) -> None:
    """What LARIS mended by itself, for the Overview page. The newest 200 lines are kept."""
    RUN.mkdir(exist_ok=True)
    f = RUN / "restarts"
    old = f.read_text(encoding="utf-8").splitlines()[-199:] if f.exists() else []
    f.write_text("\n".join([*old, f"{datetime.now().isoformat(timespec='seconds')} {why}"]) + "\n", encoding="utf-8")


def restarts() -> list[tuple[datetime, str]]:
    f = RUN / "restarts"
    return [(datetime.fromisoformat(t), why) for t, _, why in (x.partition(" ") for x in f.read_text(encoding="utf-8").splitlines())] if f.exists() else []


class Heart:
    """Decides, from one look every 30 seconds, whether something runs and yet does not answer. LARIS: four looks without an answer, or 20 minutes when it never
    answered since it started (a big update of the database takes long). The database: ten looks while LARIS itself does answer, and not twice in an hour."""

    def __init__(self):
        self.who, self.once, self.bad, self.dbbad, self.dbnext = None, False, 0, 0, 0.0

    def look(self, who, alive: bool, ready: bool, now: float) -> str:
        if who is not self.who:
            self.who, self.once, self.bad, self.dbbad = who, False, 0, 0
        if alive:
            self.once, self.bad = True, 0
            self.dbbad = 0 if ready else self.dbbad + 1
            if self.dbbad >= 10 and now >= self.dbnext:
                self.dbbad, self.dbnext = 0, now + 3600
                return "db"
            return ""
        self.bad += 1
        return "app" if self.bad >= (4 if self.once else 40) else ""


class Part:
    """A program LARIS needs, started again when it ends. Its output goes to logs\\<name>.log."""

    def __init__(self, name: str, command, env):
        self.name, self.command, self.env, self.p, self.next, self.wait = name, command, env, None, 0.0, 1
        self.why = ""  # why it was ended on purpose, when it hung

    def keep(self) -> None:
        now = time.monotonic()
        if self.p and self.p.poll() is None:
            if now - self.began > 60:
                self.wait = 1
            return
        if self.p and self.next == 0.0:
            _logger(self.name).info("%s ended with code %s; starting it again in %s s", PARTS[self.name], self.p.returncode, self.wait)
            note_restart(self.why or f"{PARTS[self.name]} ended by itself (code {self.p.returncode}).")
            self.why = ""
            self.next, self.wait = now + self.wait, min(self.wait * 2, 60)
        if now < self.next:
            return
        self.next, self.began = 0.0, now
        self.p = subprocess.Popen(self.command(), cwd=live(), env=self.env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=HIDE)
        threading.Thread(target=self._copy, args=(self.p.stdout,), daemon=True).start()

    def _copy(self, out) -> None:
        for x in out:
            _logger(self.name).info("%s", x.decode("utf-8", "replace").rstrip())

    def stop(self, ask: bool) -> None:
        if not self.p or self.p.poll() is not None:
            return
        if ask:  # the app stops by itself, after the requests it is answering, when its input closes
            self.p.stdin.close()
            try:
                self.p.wait(30)
            except subprocess.TimeoutExpired:
                pass
        if self.p.poll() is None:
            self.p.kill()
            self.p.wait(10)


def boot_time() -> datetime:
    import ctypes
    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    return datetime.fromtimestamp(time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000)


def _alive(pid: int) -> bool:
    import ctypes
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259


_JOB = []  # Windows lets go of a job when nobody holds it


def box_in(cores: float = 0, gb: float = 0) -> bool:
    """Put this program and everything it starts from now on (LARIS, its database, the rest) in one Windows job, held to the owner's limits.
    src/watch.py measures them there. More memory than gb is refused by Windows, and what then ends is started again."""
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)

    class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", w.DWORD), ("affinity", ctypes.c_size_t),
                    ("f", w.DWORD), ("g", w.DWORD), ("io", ctypes.c_uint64 * 6), ("h", ctypes.c_size_t), ("memory", ctypes.c_size_t), ("i", ctypes.c_size_t), ("j", ctypes.c_size_t)]
    k.CreateJobObjectW.restype, k.CreateJobObjectW.argtypes = w.HANDLE, [ctypes.c_void_p, w.LPCWSTR]
    k.GetCurrentProcess.restype = w.HANDLE
    k.GetProcessAffinityMask.argtypes = [w.HANDLE, ctypes.c_void_p, ctypes.c_void_p]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    me, job, x = k.GetCurrentProcess(), k.CreateJobObjectW(None, None), Limits()
    if cores:
        mine, all_ = ctypes.c_size_t(), ctypes.c_size_t()
        k.GetProcessAffinityMask(me, ctypes.byref(mine), ctypes.byref(all_))
        x.flags |= 0x10
        x.affinity = sum([b for i in range(64) if (b := 1 << i) & mine.value][: int(cores)])
    if gb:
        x.flags |= 0x200
        x.memory = int(gb * 1024 ** 3)
    ok = bool(job and k.SetInformationJobObject(job, 9, ctypes.byref(x), ctypes.sizeof(x)) and k.AssignProcessToJobObject(job, me))
    _JOB.append(job)
    return ok


def resting() -> bool:
    """LARIS is off on purpose: the owner stopped it, or an update, a restore or the like is at work (its process id is in the file)."""
    f = RUN / "off"
    who = f.read_text(encoding="utf-8").strip() if f.exists() else ""
    return who == "owner" or (who.isdigit() and _alive(int(who)) and time.time() - f.stat().st_mtime < 6 * 3600)


def cmd_serve(a) -> int:
    if a.watch and (not DONE.exists() or resting() or running()):  # Windows asks every five minutes, see autostart()
        return 0
    return serve()


def serve() -> int:
    for _ in range(20):
        if lock := _lock():
            break
        time.sleep(0.5)
    else:
        return 0  # it runs already
    was = RUN / "started"
    seen = was.stat().st_mtime if was.exists() and DONE.exists() else 0.0  # watch() touches it while LARIS runs
    if time.time() - seen < 600 and seen > boot_time().timestamp():  # not in the morning, after the computer was off (with "fast startup" Windows does not count that as a restart)
        note_restart("LARIS had ended without being stopped (somebody signed out of Windows, or it was ended by force).")
    (RUN / "started").write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
    if DONE.exists() and not has_task(TASK):
        autostart(True)  # an update is finished by the old version, and an early one does not know this task
    log, blog, stop = _logger("app"), _logger("backup"), RUN / "stop"
    log.info("%s LARIS %s starts", datetime.now().isoformat(timespec="seconds"), current())
    s = settings()
    if not box_in(float(s.get("LIMIT_CORES") or 0), float(s.get("LIMIT_MEMORY") or 0)):
        log.info("ERROR the limits on processor and memory could not be set, so LARIS runs without them")
    pg = Pg()
    parts = [Part("app", lambda: python("enterprise/win.py", "app"), app_env)]
    if settings().get("DOMAIN"):
        parts.append(Part("https", lambda: [str(live() / "caddy.exe"), "run", "--config", "enterprise/Caddyfile", "--adapter", "caddyfile"],
                          lambda: app_env({"UPSTREAM": f"127.0.0.1:{PORT}", "XDG_DATA_HOME": str(HOME / "caddy"), "XDG_CONFIG_HOME": str(HOME / "caddy")})))
    if settings().get("TUNNEL_TOKEN"):  # it gets its token in the environment, none of LARIS's secrets, and a home of its own: a cloudflared the business set up itself keeps its settings there
        parts.append(Part("anywhere", lambda: [str(live() / "cloudflared.exe"), "tunnel", "--no-autoupdate", "run", "--url", LOCAL],
                          lambda: dict(os.environ) | {"TUNNEL_TOKEN": settings().get("TUNNEL_TOKEN", ""), "HOME": str(RUN), "USERPROFILE": str(RUN)}))

    def daily():
        while True:
            time.sleep(60)
            if not DONE.exists() or not answers(f"{LOCAL}/ready"):
                continue
            try:
                places.tick(backups(pg), lambda t: blog.info("%s %s", datetime.now().isoformat(timespec="seconds"), t))
            except Exception as e:  # tried again in an hour; the health check shows it
                blog.info("%s backup failed: %s", datetime.now().isoformat(timespec="seconds"), e)
            try:
                look_for_update()
            except Exception as e:
                _logger("update").info("%s looking for an update failed: %s", datetime.now().isoformat(timespec="seconds"), e)
    threading.Thread(target=daily, daemon=True).start()

    def watch():
        heart, beat = Heart(), float(os.environ.get("LARIS_BEAT") or 30)  # shorter in the tests only
        while True:
            time.sleep(beat)
            if was.exists():
                os.utime(was)
            app = parts[0].p
            if not app or app.poll() is not None or stop.exists():
                continue
            alive = answers(f"{LOCAL}/health", 10)
            what = heart.look(app, alive, alive and answers(f"{LOCAL}/ready", 10), time.monotonic())
            if what == "app" and not stop.exists():
                parts[0].why = "LARIS ran but did not answer any more."
                app.kill()
            elif what == "db" and not stop.exists():
                note_restart("The database ran but did not answer any more.")
                try:
                    pg.stop()  # the loop below starts it again
                except Problem as e:
                    log.info("%s", e)
    threading.Thread(target=watch, daemon=True).start()
    try:
        n = 0
        while not stop.exists():
            try:
                if n % 10 == 0:
                    pg.start()
                for p in parts:
                    p.keep()
            except Exception as e:
                log.info("%s", e)
                time.sleep(5)
            n += 1
            time.sleep(0.5)
    finally:
        for p in reversed(parts):
            p.stop(ask=p.name == "app")
        try:
            pg.stop()
        except Problem as e:
            log.info("%s", e)
        log.info("%s LARIS stopped", datetime.now().isoformat(timespec="seconds"))
        was.unlink(missing_ok=True)
        stop.unlink(missing_ok=True)
        lock.close()
    return 0


def run_app() -> int:
    """LARIS itself. One worker: the scheduler and the sign-in throttles live in the process. It ends when its input closes, so it never outlives `serve`."""
    import uvicorn
    os.chdir(CODE)
    sys.path.insert(0, str(CODE))
    # no proxy headers here: the app reads the forwarded address itself (TRUST_PROXY), as it does on Linux
    server = uvicorn.Server(uvicorn.Config("src.app:app", host="127.0.0.1", port=PORT, proxy_headers=False, timeout_graceful_shutdown=20))

    def watch():
        sys.stdin.buffer.read()
        server.should_exit = True
    threading.Thread(target=watch, daemon=True).start()
    server.run()
    return 0


# ---------------------------------------------------------------- starting by itself
# After you sign in to Windows: an entry under Run, for at once, and a task that looks every five minutes whether LARIS still runs. Neither needs an administrator.
# With the computer, before anybody signs in: a task of the system for this account. Windows asks an administrator once; LARIS itself never gets those rights.
TASK, EARLY = "LARIS Enterprise", "LARIS Enterprise with the computer"


def _sid() -> str:
    return subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace", creationflags=HIDE).stdout.strip().rsplit(",", 1)[-1].strip('"')


def task_xml(early: bool, sid: str) -> str:
    if early:  # laris.cmd keeps its place through every update
        run = [os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "cmd.exe"), f'/d /s /c ""{HOME / "laris.cmd"}" serve --watch"']
    else:
        c = python(str(live() / "enterprise" / "win.py"), "serve", "--watch", windowless=True)
        run = [c[0], subprocess.list2cmdline(c[1:])]
    # made by an administrator, but this account may see and start it (not change it)
    may = f"<SecurityDescriptor>D:(A;;FA;;;BA)(A;;FA;;;SY)(A;;FRFX;;;{escape(sid)})</SecurityDescriptor>" if early else ""
    boot = "<BootTrigger><Enabled>true</Enabled></BootTrigger>" if early else ""
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
<RegistrationInfo><Description>Keeps LARIS Enterprise running</Description>{may}</RegistrationInfo>
<Triggers>{boot}<TimeTrigger><Repetition><Interval>PT5M</Interval></Repetition><StartBoundary>2026-01-01T00:00:00</StartBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>
<Principals><Principal id="me"><UserId>{escape(sid)}</UserId><LogonType>{"S4U" if early else "InteractiveToken"}</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
<StartWhenAvailable>true</StartWhenAvailable><Hidden>false</Hidden><ExecutionTimeLimit>PT0S</ExecutionTimeLimit><Priority>5</Priority></Settings>
<Actions Context="me"><Exec><Command>{escape(run[0])}</Command><Arguments>{escape(run[1])}</Arguments><WorkingDirectory>{escape(str(HOME))}</WorkingDirectory></Exec></Actions>
</Task>"""


def schtasks(*a: str, admin: bool = False) -> bool:
    """Windows' own task tool. admin: Windows asks for permission first, and this waits for the answer."""
    import ctypes
    if not admin or ctypes.windll.shell32.IsUserAnAdmin():
        n = subprocess.DEVNULL
        return subprocess.run(["schtasks", *a], stdin=n, stdout=n, stderr=n, creationflags=HIDE).returncode == 0
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "schtasks.exe")
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, subprocess.list2cmdline(a), None, 0) > 32


def has_task(name: str) -> bool:
    return schtasks("/query", "/tn", name)


def make_task(early: bool) -> bool:
    name, f = EARLY if early else TASK, RUN / "task.xml"
    f.write_text(task_xml(early, _sid()), encoding="utf-16")
    if not schtasks("/create", "/tn", name, "/xml", str(f), "/f", admin=early):
        return False
    return not early or _until(lambda: has_task(name), 30)


def drop_task(early: bool) -> bool:
    name = EARLY if early else TASK
    return not has_task(name) or (schtasks("/delete", "/tn", name, "/f", admin=early) and _until(lambda: not has_task(name), 30))


def _until(what, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while not what():
        if time.monotonic() > end:
            return False
        time.sleep(0.5)
    return True


def startup() -> str:
    return "off" if settings().get("AUTOSTART") == "off" else "boot" if has_task(EARLY) else "signin"


STARTS = {"boot": "It starts with the computer, before anybody signs in", "signin": "It starts when you sign in to Windows", "off": "It does not start by itself after the computer restarts"}


def cmd_startup(a) -> None:
    """When LARIS starts by itself: with the computer (boot), after signing in to Windows (signin), or not at all (off)."""
    assert_installed()
    if not a.when:
        say(f"{STARTS[startup()]}." + ("" if startup() == "off" else " If it stops or hangs, it is started again within minutes."))
        say(f"Change it: {TOOL} startup boot   or   {TOOL} startup signin   or   {TOOL} startup off")
        return
    was = running() and not resting()
    if a.when == "boot":
        step("Starting with the computer")
        say("Windows asks an administrator for permission.")
        if not has_task(EARLY) and not make_task(True):
            raise Problem("Windows did not give permission, so nothing was changed. LARIS starts when you sign in, as before.")
        save({"AUTOSTART": None})
        if was:
            stop()
            start()
            if not (RUN / "early").exists():
                drop_task(True)
                autostart(True)
                raise Problem("Windows does not let this account run programs before it signs in, so LARIS starts when you sign in, as before.")
        say("Done. LARIS now starts with the computer and keeps running when you sign out of Windows.")
        there = CONFIG / "places.json"
        if there.exists() and re.search(r'"path": ?"\\\\\\\\', there.read_text(encoding="utf-8")):  # \\\\computer\\folder, as JSON writes it
            say("One backup place is a folder on another computer. Windows may not open it for LARIS before you sign in: run a backup and look at Backups.")
        return
    if not drop_task(True):
        raise Problem("Windows did not give permission, so nothing was changed.")
    save({"AUTOSTART": "off" if a.when == "off" else None})
    autostart(was and a.when != "off")
    if was and (RUN / "early").exists():
        stop()
        start()
    say(f"Done. {STARTS[a.when]}.")


def autostart(on: bool) -> None:
    import winreg
    on = on and startup() == "signin"  # with the computer: that task does it all
    if not on:
        drop_task(False)
    elif not make_task(False):
        say("Windows did not accept the task that brings LARIS back when it is gone. It still starts when you sign in.")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, AUTOSTART) as k:
        if on:
            winreg.SetValueEx(k, "LARIS Enterprise", 0, winreg.REG_SZ, subprocess.list2cmdline(python(str(live() / "enterprise" / "win.py"), "serve", windowless=True)))
        else:
            try:
                winreg.DeleteValue(k, "LARIS Enterprise")
            except FileNotFoundError:
                pass


def start(seconds: int = 300) -> None:
    if (RUN / "stop").exists() and running():
        stop()
    (RUN / "stop").unlink(missing_ok=True)
    (RUN / "off").unlink(missing_ok=True)
    (RUN / "early").unlink(missing_ok=True)
    # through the task, so that it goes on after signing out; twice, because the one just stopped may still be ending
    if not running() and has_task(EARLY) and any(schtasks("/run", "/tn", EARLY) and _until(running, 15) for _ in range(2)):
        (RUN / "early").write_text("", encoding="utf-8")
    if not running():
        n = subprocess.DEVNULL
        env = {k: v for k, v in os.environ.items() if not re.match("LARIS_(OWNER_|NEW_|VALUE|USER|SIGNIN|BUSINESS)|OFFSITE_", k)}  # secrets of this one action
        subprocess.Popen(python(str(live() / "enterprise" / "win.py"), "serve", windowless=True), cwd=HOME, env=env, stdin=n, stdout=n, stderr=n,
                         creationflags=subprocess.DETACHED_PROCESS | GROUP)
    autostart(True)
    say("Waiting for LARIS to answer...")
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if answers(f"{LOCAL}/ready", 4) and running():
            return
        time.sleep(1)
    raise Problem(f"LARIS is not answering yet: {TOOL} logs app")


def stop(who: str = "") -> None:
    RUN.mkdir(exist_ok=True)
    (RUN / "off").write_text(who or str(os.getpid()), encoding="utf-8")  # so that nothing starts it in between; start() takes it away
    if running():
        (RUN / "stop").write_text("", encoding="utf-8")
        end = time.monotonic() + 120
        while running():
            if time.monotonic() > end:
                raise Problem("LARIS did not stop in two minutes. Restart the computer, then try again.")
            time.sleep(0.5)
    if DATA.exists():
        Pg().stop()  # left behind when `serve` was ended by force
    (RUN / "stop").unlink(missing_ok=True)


# ---------------------------------------------------------------- install
def cmd_install(a) -> None:
    step("1/5 Checking this computer")
    if DONE.exists() or (ENV.exists() and not a.force):
        raise Problem("LARIS is already installed here.")
    assert_host()
    if a.signin or not (a.owner_email or account() or a.offline or not sys.stdin or not sys.stdin.isatty()):
        say("Sign in with your LARIS account, and the rest is filled in. (Ctrl+C to go without.)")
        try:
            cmd_signin(argparse.Namespace(site="" if a.offline else a.cloud_url, json=False))
        except KeyboardInterrupt:
            say("Going on without signing in.")
        except Problem as e:
            say(f"{e} Going on without signing in.")
    me, licence = account(), "".join(os.environ.get("LARIS_LICENCE_KEY", "").split())
    if a.owner_email and me.get("email") != a.owner_email.strip().lower():
        me = {}  # that sign-in was somebody else's
    a.owner_email = a.owner_email or me.get("email", "")
    licence = licence or me.get("key") or ""
    shipped = CODE / "enterprise" / "license_public.key"
    key = a.public_key or (Path(a.public_key_file).read_text() if a.public_key_file else "") or (shipped.read_text() if shipped.exists() else "") or me.get("public_key") or ""
    key = "".join(key.split())
    if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", key):
        raise Problem("A licence public key is needed (44 characters ending in =): --public-key <text>. No licence yet? Ask us: https://larisniaga.com/#/enterprise/ask or larisniagaofficial@gmail.com")
    base64.b64decode(key, validate=True)
    if a.domain:
        assert_domain(a.domain)
        for p in 80, 443:
            if not port_free(p):
                raise Problem(f"Port {p} is used by another program (often IIS). HTTPS needs ports 80 and 443: stop that program first.")
    business, owner = a.business or os.environ.get("LARIS_BUSINESS", "") or me.get("business", ""), a.owner_name or os.environ.get("LARIS_OWNER_NAME", "") or me.get("name", "")
    if not business or not owner:
        raise Problem("The business name and the owner's name are needed.")
    if not re.fullmatch(r'[^@\s"]+@[^@\s"]+\.[^@\s"]+', a.owner_email or ""):
        raise Problem("The licence is bound to the owner's email, so a valid address is needed (--owner-email).")
    if any(re.search(r'^-|["\r\n]', v) for v in (business, owner, a.owner_user)):
        raise Problem("Names cannot contain a double quote or start with a hyphen.")
    if not a.offline and not re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?", a.cloud_url):
        raise Problem("The licence service address must start with https:// and have no path.")

    step("2/5 Saving settings")
    for d in RUN, BACKUPS, CONFIG, LOGS, HOME / "downloads":
        d.mkdir(exist_ok=True)
    for d in BACKUPS, CONFIG, LOGS, RUN:
        protect(d)
    CURRENT.write_text(version_of(CODE), encoding="utf-8")
    have = settings()  # an install that goes on after a failure keeps its passwords: a new one would lock out the database that already exists
    fresh = {"POSTGRES_PASSWORD": secrets.token_hex(24), "LARIS_APP_PASSWORD": secrets.token_hex(24), "SECRET_KEY": secrets.token_hex(48)}
    if "LARIS_DB_PORT" not in have:
        fresh["LARIS_DB_PORT"] = str(next(p for p in range(5433, 5533) if port_free(p)))
    save({k: v for k, v in fresh.items() if not have.get(k)} | {"LICENSE_PUBLIC_KEY": key, "TRUST_PROXY": "1", "SIGNUP_OFF": "1", "LARIS_CLOUD_URL": None if a.offline else a.cloud_url} | address(a.domain))
    say("Settings saved (readable by you and administrators only).")

    step("3/5 Creating the database")
    Pg().create()
    step("4/5 Starting LARIS")
    start(420)

    step("5/5 Creating the owner and a first backup")
    given = os.environ.get("LARIS_OWNER_PASSWORD")  # the window makes the password itself, so it never appears in the log
    pw = given or secrets.token_urlsafe(18)
    if not script("scripts/first_owner.py", business, owner, a.owner_user, "--email", a.owner_email, env={"FIRST_OWNER_PASSWORD": pw})[0]:
        raise Problem("The first owner could not be created: see the message above.")
    DONE.write_text(version_of(CODE), encoding="utf-8")
    used = False
    if licence:
        try:
            use_licence(licence)
            used = True
        except Problem as e:  # LARIS is installed all the same: the key can be put in later
            say(f"WARNING: the licence was not put in: {e}")
    try:
        backups(Pg()).local()
        say("First backup taken.")
    except Problem as e:
        say(f"The first backup did not run: {e}")
    say("LARIS is running.")
    say(f"Open:      {public_url()}")
    if not given:
        say(f"Sign in:   user name {a.owner_user}   password {pw}   (shown once: change it under Account, and keep it safe)")
    say("Next: sign in. Your licence is in use already." if used else f"Next: your licence. {TOOL} signin   fetches it from your LARIS account, or sign in to LARIS, open Licence and paste the key (it is bound to {a.owner_email}).")
    offer_path(a)


def assert_domain(d: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?", d):
        raise Problem("That web address is not valid: only letters, digits, dots and hyphens, with no https:// in front.")


def address(d: str) -> dict:
    return {"DOMAIN": d or None, "APP_PUBLIC_URL": f"https://{d}" if d else LOCAL}


# ---------------------------------------------------------------- everyday
def cmd_check(a) -> None:
    c = host_checks()
    say(json.dumps(c) if a.json else "\n".join(f"[{x['level']}] {x['name']}: {x['message']} {x['fix']}".rstrip() for x in c))


def whose() -> dict:
    """Whose LARIS this is: business, owner, address the licence was issued to, plan, end of the key. Asked of the database directly (an older LARIS may be running that has no script for it),
    and kept for when it is off. {} when nobody knows yet."""
    kept = RUN / "whose.json"
    try:
        pg = Pg()
        if DONE.exists() and pg.up() and (got := pg.sql((CODE / "scripts" / "whose.sql").read_text(encoding="utf-8"))):
            RUN.mkdir(exist_ok=True)
            kept.write_text(got, encoding="utf-8")
            return json.loads(got)
        return json.loads(kept.read_text(encoding="utf-8"))
    except (Problem, OSError, ValueError):
        return {}


# ---------------------------------------------------------------- signing in with a LARIS account (src/api/installer.py on our website)
def kept_account() -> Path:
    return RUN / "account.json"


def account() -> dict:
    """What the last sign-in in the browser gave: email, name, business, key. Kept until LARIS uses it. {} when nobody signed in."""
    try:
        return json.loads(kept_account().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ask_site(base: str, path: str, body: dict) -> dict:
    q = urllib.request.Request(f"{base}/api/cloud/signin{path}", json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "laris-enterprise"})
    try:
        with urllib.request.urlopen(q, timeout=20) as r:
            return json.loads(r.read(20_000))
    except urllib.error.HTTPError as e:
        try:
            said = json.loads(e.read(20_000))["error"]["message"]
        except (ValueError, KeyError, TypeError):
            said = ""
        raise Problem(said if said and e.code != 404 else "The LARIS website cannot do this yet. Use the licence key from our email instead.") from None
    except ValueError:
        raise Problem("The LARIS website gave an answer that makes no sense. Try again later, or use the licence key from our email.") from None


def signin(base: str, show: bool) -> dict:
    """The person allows it in the browser, where they sign in or register; this waits for the answer and keeps it."""
    base = base.rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?|http://(127\.0\.0\.1|localhost)(:[0-9]+)?", base):
        raise Problem("The licence service address must start with https:// and have no path.")
    try:
        d = ask_site(base, "", {"computer": platform.node()[:100], "system": f"Windows {platform.release()}"})
    except OSError:
        raise Problem("The LARIS website could not be reached. Is this computer online?") from None
    if not re.fullmatch(r"https?://[A-Za-z0-9.:-]+/#/installer\?code=[A-Z]{4}-[A-Z]{4}", d["url"]) or (d["url"].startswith("http:") and base.startswith("https:")):
        raise Problem("The LARIS website gave an address that is not ours. Nothing was opened.")
    say(f"OPEN {d['url']}")
    say(f"Your browser shows the code {d['code']}. Sign in or register there, then press Allow.")
    if show:
        webbrowser.open(d["url"])
    end = time.monotonic() + int(d["seconds"])
    while time.monotonic() < end:
        time.sleep(max(2, int(d["every"])))
        try:
            got = ask_site(base, "/answer", {"device": d["device"]})
        except OSError:
            continue  # the connection was away for a moment
        if got["state"] == "refused":
            raise Problem("You pressed No in the browser, so nothing was changed.")
        if got["state"] == "gone":
            break
        if got["state"] == "done":
            RUN.mkdir(exist_ok=True)
            protect(RUN)
            kept_account().write_text(json.dumps(got), encoding="utf-8")
            return got
    raise Problem("Nobody pressed Allow in time. Press Sign in again.")


def cmd_signin(a) -> None:
    got = signin(a.site or settings().get("LARIS_CLOUD_URL") or SITE, not a.json)
    if a.json:
        say("SIGNED " + json.dumps({k: got.get(k) for k in ("email", "name", "business", "plan", "seats", "until")} | {"found": bool(got.get("key"))}))
    say(f"Signed in as {got['name']} ({got['email']}).")
    if not got.get("key"):
        say(f"No licence key found for {got['email']}. Ask us for one: {SITE}/#/enterprise/ask" + (". Then sign in here again." if DONE.exists() else ". You can install LARIS now and sign in again when you have it."))
        if DONE.exists():
            kept_account().unlink(missing_ok=True)
        return
    say(f"Licence found: {got['plan']}, {got['seats']} people" + (f", until {got['until']}." if got.get("until") else ", with no end date."))
    if DONE.exists():
        use_licence(got["key"])


def cmd_licence(a) -> None:
    """Whose LARIS is this, and a way to change it: another key, and with --owner another address for the owner."""
    assert_installed()
    key = a.key or os.environ.get("LARIS_VALUE", "") or (account().get("key") or "" if a.owner else "")
    if not key:
        w = whose()
        say(f"This LARIS belongs to {w['text']}" if w else "Start LARIS once, then ask again.")
        say(f"Another licence or another account: {TOOL} signin   or   {TOOL} licence KEY")
        return
    use_licence(key, a.owner)


def use_licence(key: str, owner: str = "") -> None:
    if d := settings().get("ANYWHERE"):  # that address was given to the key in use, and only that key can give it back
        raise Problem(f"The address {d} belongs to the licence in use now. First: {TOOL} anywhere off. Then change the licence, and turn the address on again.")
    with database():
        good, text = script("scripts/licence.py", "use", *([owner] if owner else []), env={"LARIS_LICENCE_KEY": key}, quiet=True)
    last = (text.splitlines() or ["nothing came back"])[-1]
    if not good:
        raise Problem(last.removeprefix("ERROR: "))
    kept_account().unlink(missing_ok=True)
    s = settings()
    if s.get("ILMU_BASE_URL", "").endswith("/api/cloud/v1"):  # AI through LARIS Cloud signs in with the licence key
        save({"ILMU_API_KEY": key, "RUNPOD_API_KEY": key})
    cmd_restart()  # LARIS remembers the licence for a minute
    say(last)


def cmd_status(a) -> None:
    s = {"version": current(), "installed": ENV.exists(), "finished": DONE.exists(), "url": public_url(), "running": running(), "ready": answers(f"{LOCAL}/ready"), "previous": previous().get("version", "")}
    mine = version_of(CODE)
    s["update"] = mine if s["finished"] and newer(mine, s["version"]) else ""  # a newer LARIS-Enterprise.exe was opened
    n = noted()
    s |= {"channel": channel(), "release": n["version"] if channel() == "release" and n.get("version") and newer(s["version"], n["version"]) else ""}  # release: an older one, that `channel release --now` goes back to
    s |= {"newest": n["version"] if newer(n.get("version") or "0.0", s["version"]) else "", "looked": n.get("at", ""), "auto": settings().get("AUTO_UPDATE") == "1", "auto_at": update_at(), "clock": clock(), "path": on_path(), "startup": startup() if ENV.exists() else "", "anywhere": settings().get("ANYWHERE", ""), "site": settings().get("SITE_DIR", ""), "php": settings().get("SITE_PHP", ""), "whose": whose()}
    if a.json:
        say(json.dumps(s))
        return
    assert_installed()
    say(f"LARIS Enterprise {s['version']} at {s['url']}: " + ("running" if s["ready"] else "starting, or not answering" if s["running"] else "off"))
    if s["whose"]:
        say(f"It belongs to {s['whose']['text']}")


def weight(p: Path) -> int:
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) if p.is_dir() else 0


def troubles() -> list[tuple[str, str]]:
    """(level, line) of the warnings and errors in LARIS's log since it last started; of an error with many lines only the first."""
    f, out, level = LOGS / "app.log", [], "INFO"
    if f.exists():
        with open(f, "rb") as r:
            r.seek(max(0, f.stat().st_size - 2_000_000))
            for x in r.read().decode("utf-8", "replace").splitlines():
                if re.fullmatch(r"\S+T\S+ LARIS \S+ starts", x):
                    out, level = [], "INFO"
                    continue
                level = level_of(x, level)
                if level in ("WARNING", "ERROR") and (_LEVEL.search(x[:90]) or " ended with code " in x):
                    out.append((level, x))
    return out


def cmd_usage(a) -> None:
    """What takes the space, and how every backup place is doing (scripts/usage.py says it in words)."""
    assert_installed()
    d, known = shutil.disk_usage(HOME), {"program": weight(HOME / "versions"), "backups": weight(BACKUPS)}
    known["logs"] = sum(weight(p) for p in HOME.iterdir() if p.is_dir() and p not in (HOME / "versions", BACKUPS, DATA))
    with database():
        good, text = script("scripts/usage.py", *(x for k, v in known.items() for x in ("--part", f"{k}={v}")), "--free", str(d.free), "--total", str(d.total), *(["--json"] if a.json else []), quiet=True)
    if not good:
        raise Problem("What LARIS uses could not be measured. The health check says why.")
    say(text.strip().splitlines()[-1] if a.json else text.strip())


def cmd_overview(a) -> None:
    assert_installed()
    out = []

    def row(level, name, text, go=""):
        out.append({"level": level, "name": name, "text": text, "go": go})
    up, v, n = answers(f"{LOCAL}/ready"), current(), noted()
    if up:
        good, text = script("scripts/overview.py", "--json", quiet=True)
        try:
            out = json.loads(text.splitlines()[-1])
        except (ValueError, IndexError):
            row("warn", "Licence", "Could not be read. The health check says why.", "Health")
    if newer(n.get("version") or "0.0", v):
        row("warn", "Version", f"{v}. Version {n['version']} is out.", "Updates")
    else:
        row("ok", "Version", v + (f", the newest when we looked on {datetime.fromisoformat(n['at']):%d %b %Y}" if n.get("at") and n.get("version") else "") + ".")
    free, used = shutil.disk_usage(HOME).free, {"program": weight(HOME / "versions"), "database": weight(DATA), "backups": weight(BACKUPS)}
    row("bad" if free < 2e9 else "warn" if free < 5e9 else "ok", "Disk", f"LARIS uses {places.size(sum(used.values()))} (" + ", ".join(f"{k} {places.size(b)}" for k, b in used.items()) + f"). {places.size(free)} free on this disk.", "Usage")
    if up and (RUN / "started").exists():
        t = datetime.fromisoformat((RUN / "started").read_text(encoding="utf-8"))
        h = int((datetime.now() - t).total_seconds() // 3600)
        row("ok", "Running since", f"{t.day} {t:%b %Y, %H:%M}" + (f" ({h // 24} days)" if h >= 48 else f" ({h} hours)" if h >= 2 else "") + f". {STARTS[startup()]}.", "Settings")
    week = [x for x in restarts() if (datetime.now() - x[0]).days < 7]
    if week:
        t, why = week[-1]
        row("warn" if (datetime.now() - t).total_seconds() < 86400 else "ok", "Restarts", f"LARIS mended itself {len(week)} time{'s' * (len(week) != 1)} in the last 7 days. The last on {t.day} {t:%b, %H:%M}: {why}", "Console")
    bad = troubles()
    e = sum(x[0] == "ERROR" for x in bad)
    row("warn" if e else "ok", "Log", f"{e} error{'s' * (e != 1)} and {len(bad) - e} warning{'s' * (len(bad) - e != 1)} since LARIS started." if bad else "No warnings or errors since LARIS started.", "Console" if bad else "")
    if a.json:
        say(json.dumps({"rows": out, "log": [x for _, x in bad[-3:]]}))
        return
    say(f"LARIS Enterprise at {public_url()}: " + ("running" if up else "not running"))
    for r in out:
        say(f"  {r['name']:<14} {r['text']}")


def cmd_doctor(a) -> int:
    assert_installed()
    bad = False

    def line(level, text, fix=""):
        nonlocal bad
        bad |= level == "FAIL"
        say(f"[{level}] {text}" + (f"\n       fix: {fix}" if fix else ""))
    say("This computer")
    for c in host_checks():
        line(c["level"], f"{c['name']}: {c['message']}", c["fix"])
    if running():
        line("PASS", f"LARIS: running. {STARTS[startup()]}.")
    else:
        line("FAIL", "LARIS: not running", f"{TOOL} start")
    if d := settings().get("DOMAIN"):
        if answers(f"https://{d}/ready", 10):
            line("PASS", f"web address: https://{d} answers with a valid certificate")
        else:
            line("WARN", f"web address: https://{d} did not answer from this computer", f"Check that the address points here and that ports 80 and 443 are open, then {TOOL} logs https")
    if d := settings().get("ANYWHERE"):
        if answers(f"https://{d}/ready", 10):
            line("PASS", f"from anywhere: https://{d} answers")
        else:
            line("WARN", f"from anywhere: https://{d} did not answer", f"Is this computer online? Then {TOOL} logs anywhere")
    say("\nInside LARIS")
    if not a.bundle:
        return int(not script("scripts/doctor.py")[0] or bad)
    out = HOME / f"laris-diagnostics-{datetime.now():%Y%m%d-%H%M%S}"
    good, _ = script("scripts/doctor.py", "--bundle", f"{out}.zip")
    text = "\n".join(tail(n, 300) for n in PARTS)
    for find, put in ((r"[\w.%+-]+@[\w.-]+\.[A-Za-z]+", "<email>"), (r"[\w-]{32,}", "<token>"), (r"\d{1,3}(\.\d{1,3}){3}", "<ip>")):
        text = re.sub(find, put, text)
    Path(f"{out}-log.txt").write_text(text, encoding="utf-8")
    say(f"Send these two files at https://larisniaga.com/#/report?app=enterprise : {out}.zip and {out}-log.txt (no passwords, keys or customer data are in them).")
    return int(not good or bad)


def tail(name: str, n: int) -> str:
    try:
        with open(LOGS / f"{name}.log", "rb") as f:
            f.seek(max(0, f.seek(0, 2) - n * 400))
            got = f.read().decode("utf-8", "replace").splitlines()[-n:]
    except OSError:
        got = []
    return f"---- {PARTS[name]}\n" + "\n".join(got or ["(nothing yet)"])


LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")
_LEVEL = re.compile(r'\b(DEBUG\d?|INFO|INF|LOG|NOTICE|WARNING|WARN|WRN|ERROR|ERR|FATAL|FTL|PANIC|CRITICAL)\b(?=:|\s)|"level":"(\w+)"')
_AS = {"INF": "INFO", "WRN": "WARNING", "ERR": "ERROR", "FTL": "ERROR", "LOG": "INFO", "NOTICE": "INFO", "WARN": "WARNING", "FATAL": "ERROR", "PANIC": "ERROR", "CRITICAL": "ERROR"}


def level_of(line: str, before: str = "INFO") -> str:
    """LARIS, PostgreSQL and Caddy each write the level their own way. A line without one (a traceback) belongs to the line before it."""
    if m := _LEVEL.search(line[:90]):
        w = (m[1] or m[2]).upper()
        return "DEBUG" if w.startswith("DEBUG") else _AS.get(w, w)
    if re.match(r"Traceback |\S+T\S+ .* failed: ", line):
        return "ERROR"
    return "WARNING" if " ended with code " in line else before


def cmd_logs(a) -> None:
    """The last lines, and with --follow every new one until Ctrl+C."""
    want = {x for x in a.level.upper().replace(" ", ",").split(",") if x} or set(LEVELS)
    if want - set(LEVELS):
        raise Problem("logs: --level takes one or more of " + ", ".join(LEVELS) + ", with commas between them")
    seen = {}

    def show(n: str, x: str, text: str) -> None:
        seen[n] = level_of(x, seen.get(n, "INFO"))
        if seen[n] in want:
            say(text)
    if a.part != "all" and a.part not in PARTS:
        raise Problem("logs: choose all, " + ", ".join(PARTS))
    parts = list(PARTS) if a.part == "all" else [a.part]
    size = lambda n: f.stat().st_size if (f := LOGS / f"{n}.log").exists() else 0  # noqa: E731
    at = {n: size(n) for n in parts}
    for n in parts:
        head, *old = tail(n, 200).splitlines()
        say(head)
        for x in old:
            show(n, x, x)
    while a.follow:
        time.sleep(0.5)
        for n in parts:
            if size(n) < at[n]:
                at[n] = 0  # it was full, and a new file was started
            if size(n) > at[n]:
                with open(LOGS / f"{n}.log", "rb") as f:
                    f.seek(at[n])
                    new = f.read().rpartition(b"\n")[0]  # half a line waits for its other half
                at[n] += len(new) + 1 if new else 0
                for x in new.decode("utf-8", "replace").splitlines():
                    show(n, x, f"[{n}] {x}" if len(parts) > 1 else x)


def cmd_start(a) -> None:
    assert_installed()
    if not DONE.exists():
        raise Problem("Setup has not finished here yet. Open LARIS Enterprise and go through it again: what is done is kept.")
    step("Starting LARIS")
    if not running():
        assert_host()
    start()
    say("LARIS is running.")


def cmd_stop(a) -> None:
    assert_installed()
    step("Stopping LARIS")
    autostart(False)
    stop("owner")
    say(f"Stopped, also after the computer restarts, until you start it again: Start in the window, or {TOOL} start. Your data is kept.")


def cmd_restart(a=None) -> None:
    assert_installed()
    step("Restarting LARIS")
    stop()
    start()
    say("LARIS is running.")


# ---------------------------------------------------------------- change
def cmd_config(a) -> None:
    assert_installed()
    s, what = settings(), a.what
    if what == "list":
        for k, v in s.items():
            say(f"{k} = {'(set, hidden)' if SECRET.search(k) else v}")
    elif what == "get" and a.name:
        v = s.get(a.name, "")
        say("*" * len(v) if SECRET.search(a.name) else v)
    elif what == "set" and a.name and (v := a.value or os.environ.get("LARIS_VALUE")):
        save({a.name: v})
        say(f"{a.name} saved.")
        cmd_restart()
    elif what == "unset" and a.name:
        save({a.name: None})
        say(f"{a.name} removed.")
        cmd_restart()
    else:
        raise Problem("usage: config list | get NAME | set NAME value | unset NAME")


def cmd_domain(a) -> None:
    assert_installed()
    d = "" if a.name == "none" else a.name
    if settings().get("ANYWHERE"):
        raise Problem(f"People reach this server at {public_url()} now. Turn that off first: {TOOL} anywhere off")
    if d:
        assert_domain(d)
        if d != settings().get("DOMAIN"):
            for p in 80, 443:
                if not settings().get("DOMAIN") and not port_free(p):
                    raise Problem(f"Port {p} is used by another program (often IIS). HTTPS needs ports 80 and 443: stop that program first.")
    save(address(d))
    cmd_restart()
    say(f"Now served at {public_url()}.")


def cmd_anywhere(a) -> None:
    """An address of ours that leads here through a tunnel this computer opens itself: no router, no certificate, no domain of your own."""
    assert_installed()
    if a.name == "off":
        if settings().get("ANYWHERE"):
            save({"ANYWHERE": None, "TUNNEL_TOKEN": None} | address(""))
            cmd_restart()  # first: a tunnel that is in use cannot be removed
        with database():
            good, text = script("scripts/anywhere.py", "back", quiet=True)
        if not good:
            raise Problem(f"Nobody can come in from outside any more, but the address is still kept for you. To give it back, do this again later. ({text.splitlines()[-1].removeprefix('ERROR: ')})")
        say(f"Off. LARIS is at {LOCAL} again, on this computer only.")
        return
    if d := settings().get("DOMAIN"):
        raise Problem(f"This server has its own address already, https://{d}. To use one of ours instead, first: {TOOL} domain none")
    if not (live() / "cloudflared.exe").exists():
        raise Problem("This version cannot do that yet. Update LARIS first.")
    with database():
        good, text = script("scripts/anywhere.py", "take", a.name, quiet=True)
    got = text.splitlines()
    if not good or len(got) < 2:
        raise Problem((got or ["nothing came back"])[-1].removeprefix("ERROR: "))
    host, token = got[-2:]
    assert_domain(host)
    save(address("") | {"ANYWHERE": host, "TUNNEL_TOKEN": token, "APP_PUBLIC_URL": f"https://{host}"})
    cmd_restart()
    step(f"Trying https://{host}")
    for _ in range(20):
        if answers(f"https://{host}/ready", 5):
            say(f"People can now open LARIS from anywhere at https://{host}. It works while this computer is on and online.")
            return
        time.sleep(3)
    say(f"The address is yours: https://{host}. It does not answer yet; a new address can need a few minutes. If it stays like this: {TOOL} logs anywhere")


def cmd_site(a) -> None:
    """The business's own home page: a folder of files, which LARIS serves at /site/ (src/homepage.py)."""
    assert_installed()
    s = settings()
    if a.how == "on":
        d = Path(a.what).expanduser().resolve() if a.what else Path(s.get("SITE_DIR") or HOME / "site")
        if d != HOME / "site" and (d.is_relative_to(HOME) or HOME.is_relative_to(d)):
            raise Problem("Choose a folder outside LARIS's own folder: everything in it can be opened by anyone.")
        d.mkdir(parents=True, exist_ok=True)
        if not any(d.iterdir()):
            step(f"Putting a page to start from in {d}")
            shutil.copytree(live() / "enterprise" / "site", d, dirs_exist_ok=True)
            with database():
                good, text = script("scripts/site.py", quiet=True)
            if good:
                (d / "info.xml").write_text(text + "\n", encoding="utf-8")
        elif not any((d / f"index.{x}").is_file() for x in ("html", "htm", "php")):
            raise Problem(f"There is no index.html or index.php in {d}, so there is no page to show.")
        save({"SITE_DIR": str(d)})
        cmd_restart()
        say(f"{public_url()} now opens with your own home page. Its files are in {d}: a change shows as soon as you save it. Everything in that folder can be opened by anyone.")
    elif a.how == "off":
        save({"SITE_DIR": None})
        cmd_restart()
        say("LARIS opens with its sign-in page again. Your files are still there.")
    elif a.how == "php" and a.what == "off":
        save({"SITE_PHP": None})
        cmd_restart()
        say("Pages that end in .php are not shown any more.")
    elif a.how == "php" and a.what:
        exe = Path(a.what).resolve()
        exe = exe / "php-cgi.exe" if exe.is_dir() else exe
        try:
            text = subprocess.run([str(exe), "-v"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=20, creationflags=HIDE).stdout if exe.name.lower() == "php-cgi.exe" else ""
        except (OSError, subprocess.TimeoutExpired):
            text = ""
        if "cgi" not in text:
            raise Problem("That is not PHP for websites. Get PHP for Windows from https://windows.php.net/download (any x64 zip), unpack it, and give the php-cgi.exe in it.")
        save({"SITE_PHP": str(exe)})
        cmd_restart()
        say(f"Pages that end in .php now run with {text.split(' (')[0]}. Keep PHP up to date yourself: LARIS does not.")
    elif not a.how:
        say(f"On: {s['SITE_DIR']}, at {public_url()}/site/" + (f", with PHP from {s['SITE_PHP']}" if s.get("SITE_PHP") else ", without PHP") if s.get("SITE_DIR") else "Off: LARIS opens with its sign-in page.")
    else:
        raise Problem("usage: site on [FOLDER] | site off | site php FOLDER_OF_PHP | site php off")


def cmd_ai(a) -> int:
    """Which AI services LARIS asks, for what, in which order (scripts/ai.py)."""
    assert_installed()
    w = list(a.words)
    if w[:1] == ["own"] and len(w) > 1:
        os.environ["LARIS_VALUE"] = w[1]
        w = w[:1]
    if w[:1] in (["add"], ["own"]) or "--key" in w:  # typed, or from the window: never in the arguments
        w = [x for x in w if x != "--key"]
        os.environ["LARIS_VALUE"] = "" if {"-h", "--help"} & set(w) else asked("LARIS_VALUE", "The key of this AI service (empty when it needs none)", hide=True)
    good, text = script("scripts/ai.py", *w, env={"AI_SERVICES_KEYS": settings().get("AI_SERVICES_KEYS", "")}, quiet=True)
    lines = text.splitlines()
    new = lines.pop()[5:] if lines and lines[-1].startswith("SAVE=") else ""
    if lines:
        say("\n".join(lines))
    if good and new:
        save({"AI_SERVICES_KEYS": new})
        if running():
            cmd_restart()
    return 0 if good else 1


def cmd_limits(a) -> int:
    """What LARIS may use on this computer, and whom it tells when it comes near (scripts/limits.py). Windows keeps the limits, so LARIS starts again with them."""
    assert_installed()
    w = list(a.words)
    if w[:2] == ["tell", "hook"] and "off" not in w:
        os.environ["LARIS_VALUE"] = asked("LARIS_VALUE", "The address of the channel (an incoming webhook)", hide=True)
    with database():
        good, text = script("scripts/limits.py", *w, quiet=True)
    new = [x[4:].partition("=") for x in text.splitlines() if x.startswith("SET ")]
    if rest := "\n".join(x for x in text.splitlines() if not x.startswith("SET ")):
        say(rest)
    if good and new:
        save({k: v or None for k, _, v in new})
        if running():
            cmd_restart()
    return 0 if good else 1


def cmd_chats(a) -> int:
    """The business's own Telegram bot and WhatsApp Business account (scripts/chats.py). LARIS takes them up by itself: no restart."""
    assert_installed()
    w = [x for x in (a.what, a.off) if x]
    if a.what and not a.off:
        if a.what == "whatsapp" and not a.number:
            a.number = asked("LARIS_NUMBER", "The phone number ID (digits), from the WhatsApp page of your app at Meta")
        os.environ["LARIS_VALUE"] = asked("LARIS_VALUE", "The token @BotFather gave you" if a.what == "telegram" else "The access token of your app at Meta", hide=True)
        if a.what == "whatsapp":
            os.environ["LARIS_VALUE2"] = asked("LARIS_VALUE2", "The app secret, from App settings, Basic", hide=True)
    for k in ("bot", "number", "business"):
        w += [f"--{k}", getattr(a, k)] if getattr(a, k) else []
    if a.off == "new":
        return 0 if script_shown("scripts/chats.py", *w) else 1
    return 0 if script("scripts/chats.py", *w, *(["--json"] if a.json else []))[0] else 1


def cmd_devices(a) -> int:
    """Which devices may sign in, when only approved ones may (scripts/devices.py): the way back in when none is left."""
    assert_installed()
    return 0 if script("scripts/devices.py", *(x for x in (a.what, a.code) if x), *(["--business", a.business] if a.business else []))[0] else 1


def ai_control() -> aitools.Control:
    return aitools.Control(HOME, aitools.runner(lambda: python(str(live() / "enterprise" / "win.py"))), settings, TOOL)


def cmd_aitools(a) -> int:
    """What an AI tool on this computer may do with this server (aitools.py)."""
    assert_installed()
    CONFIG.mkdir(exist_ok=True)
    protect(CONFIG)
    return aitools.cli(ai_control(), a.words, ["cmd", "/c", str(HOME / TOOL), "mcp"], say)


def cmd_mcp(a) -> int:
    assert_installed()
    return aitools.mcp(ai_control())


def cmd_offsite(a) -> None:
    assert_installed()
    ep, bucket, kid, sk = (asked(f"OFFSITE_{k}", what) for k, what in (("ENDPOINT", "Storage endpoint (https://...)"), ("BUCKET", "Bucket name"), ("KEY_ID", "Access key id"), ("SECRET", "Secret access key")))
    if not (ep and bucket and kid and sk):
        raise Problem("OFFSITE_ENDPOINT, OFFSITE_BUCKET, OFFSITE_KEY_ID and OFFSITE_SECRET are all needed.")
    os.environ.update(OFFSITE_ENDPOINT=ep, OFFSITE_BUCKET=bucket, OFFSITE_KEY_ID=kid, OFFSITE_SECRET=sk)
    a.words = ["add", "s3", a.name]
    cmd_places(a)


def cmd_places(a) -> int:
    """Where copies go, when, with what in them, and in which order (backups.py)."""
    assert_installed()
    CONFIG.mkdir(exist_ok=True)
    protect(CONFIG)
    w = a.words
    if w[:2] == ["add", "s3"] and not os.environ.get("OFFSITE_SECRET"):
        for k, what in (("ENDPOINT", "Storage endpoint (https://...)"), ("BUCKET", "Bucket name"), ("KEY_ID", "Access key id"), ("SECRET", "Secret access key")):
            os.environ[f"OFFSITE_{k}"] = asked(f"OFFSITE_{k}", what)
    if (w or ["list"])[0] in ("list", "--json", "change", "remove"):  # no database needed
        return places.cli(backups(Pg()), [x for x in w if x != "list"], TOOL, say)
    with database() as pg:
        return places.cli(backups(pg), w, TOOL, say)


def cmd_reset_owner(a) -> None:
    assert_installed()
    who, name = a.user or os.environ.get("LARIS_USER", ""), a.signin or os.environ.get("LARIS_SIGNIN", "")
    with database():
        if a.list or not who:
            script("scripts/create_token.py", "list")
            return
        if name and (pw := asked("LARIS_NEW_PASSWORD", f"New password for {who} (10 characters or more)")):
            os.environ["LARIS_NEW_PASSWORD"] = pw  # create_token.py reads it there
        if not name or not os.environ.get("LARIS_NEW_PASSWORD"):
            raise Problem("A sign-in name and a new password (LARIS_NEW_PASSWORD) are needed.")
        if not script("scripts/create_token.py", "account", who, name, "--reactivate")[0]:
            raise Problem("The password was not changed: see the message above.")


# ---------------------------------------------------------------- backup and restore
def cmd_backup(a) -> int:
    assert_installed()
    a.words = ["run"]
    return cmd_places(a)


def cmd_drill(a) -> None:
    assert_installed()
    with database() as pg:
        b = backups(pg)
        there = [p for p in b.load() if p["kind"] != "here" and p["on"]]
        if not there:
            raise Problem(f"Copies stay on this computer only, so there is nothing to test. Add a place first: {TOOL} places add")
        for p in there:
            step(f"Testing the newest copy in {p['name']}")
            say(b.drill(p))


def put_back(file: Path) -> None:
    """LARIS must be off. The backup is loaded beside the live data, which is replaced only when all of it has loaded."""
    with database() as pg:
        safety = places.dump(pg, BACKUPS / f"laris-before-restore-{datetime.now():%Y%m%d-%H%M%S}.sql.gz")
        say(f"The data as it is now was saved to {safety}")
        places.load(pg, file, "laris_new")
        pg.sql("drop database if exists laris_old", "postgres")
        # LARIS is off: a connection that is still there is a leftover, and would refuse the rename. Both renames in one go, or none
        pg.sql("select pg_terminate_backend(pid) from pg_stat_activity where datname in ('laris', 'laris_new')", "postgres")
        pg.sql("alter database laris rename to laris_old; alter database laris_new rename to laris", "postgres")
        pg.sql("drop database laris_old", "postgres")
    say(f"Restored from {file}")


def cmd_restore(a) -> None:
    assert_installed()
    if a.list or not a.file:
        for f in sorted(BACKUPS.glob("laris-*.sql.gz"), key=lambda f: f.stat().st_mtime, reverse=True):
            say(f"{datetime.fromtimestamp(f.stat().st_mtime):%Y-%m-%d %H:%M}  {f.stat().st_size / 1e6:8.1f} MB  {f}")
        return
    file = Path(a.file).resolve()
    if not file.is_file():
        raise Problem(f"no such file: {file}")
    typed(a, "restore", f"This replaces ALL current data with {file}. The current data is saved first.")
    step("Checking the backup")
    places.check_dump(file)
    step("Putting the backup back")
    stop()
    try:
        put_back(file)
    except Problem as e:
        start()
        raise Problem(f"Nothing was changed: {e}") from None
    start()
    say("LARIS is running.")


# ---------------------------------------------------------------- versions: update over the internet or from a file, and roll back
SITE = "https://larisniaga.com"
OLD_SITE = "https://laris.larmkx.com"  # until 2026-12-26


def site(path: str, have: int = 0):
    """Our download page, or the licence service this server was set up with. Whatever it answers, nothing is installed without our signature."""
    q = urllib.request.Request((settings().get("LARIS_CLOUD_URL") or SITE).rstrip("/") + "/download/enterprise/" + path, headers={"User-Agent": "laris-enterprise"} | ({"Range": f"bytes={have}-"} if have else {}))
    try:
        return urllib.request.urlopen(q, timeout=60)
    except urllib.error.HTTPError as e:
        raise Problem(f"The LARIS download service answered with error {e.code}. Try again later.") from None
    except OSError:
        raise Problem("The LARIS download service could not be reached. Is this computer online?") from None


def channel() -> str:
    """release: versions that were on nightly first. nightly: each new version at once. The same signed files, only earlier."""
    return "nightly" if settings().get("CHANNEL") == "nightly" else "release"


def offered() -> dict:
    """The newest Windows setup file of this server's channel: {version, name, size, sha256, sig}."""
    with site("latest.json" + ("?channel=nightly" if channel() == "nightly" else "")) as r:
        try:
            m = json.loads(r.read(100_000))
            f = next(f for f in m["files"] if f["name"] == f"LARIS-Enterprise-{m['version']}.exe")
            if VERSION.fullmatch(m["version"]) and re.fullmatch(r"[0-9a-f]{64}", f["sha256"].lower()):
                (RUN / "update.json").write_text(json.dumps(noted() | {"version": m["version"], "at": datetime.now().isoformat(timespec="minutes")}), encoding="utf-8")
                return {"version": m["version"], "name": f["name"], "size": int(f["size"]), "sha256": f["sha256"].lower(), "sig": f.get("sig")}
        except (ValueError, KeyError, TypeError, AttributeError, StopIteration):
            pass
    raise Problem("The LARIS download service has no version for this computer at the moment.")


def noted() -> dict:
    try:
        return json.loads((RUN / "update.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def fetch(f: dict) -> Path:
    """Goes on where a broken download stopped. The signature is saved beside the file and checked by genuine()."""
    if not f["sig"]:
        raise Problem(f"Version {f['version']} is not signed for updates over the internet yet. Get the file from {SITE}/download/enterprise and open it.")
    to = HOME / "updates"
    to.mkdir(exist_ok=True)
    exe, part = to / f["name"], to / (f["name"] + ".part")
    for p in to.iterdir():
        if p not in (exe, part):
            p.unlink()
    if shutil.disk_usage(HOME).free < 2 * 2**30 + f["size"]:
        raise Problem("An update needs 2 GB of free disk. Free some space, then try again.")
    if not exe.exists():
        step(f"Downloading version {f['version']}")
        got = part.stat().st_size if part.exists() and part.stat().st_size < f["size"] else 0
        with site(f["name"], got) as r, open(part, "ab" if r.status == 206 else "wb") as o:
            got, told = got if r.status == 206 else 0, 0
            try:
                while chunk := r.read(1 << 20):
                    o.write(chunk)
                    got += len(chunk)
                    if got > f["size"]:
                        break
                    if got - told >= f["size"] / 50:
                        told = got
                        say(f"{got / 1e6:.0f} of {f['size'] / 1e6:.0f} MB")
            except OSError:
                pass
        if got < f["size"]:
            raise Problem("The download stopped before the end. Try again: it goes on from there.")
        with open(part, "rb") as p:
            good = hashlib.file_digest(p, "sha256").hexdigest() == f["sha256"]
        if not good:
            part.unlink()
            raise Problem("The download was damaged, so it was not used. Try again.")
        part.replace(exe)
    exe.with_name(exe.name + ".sig").write_text(json.dumps(f["sig"]), encoding="utf-8")
    return exe


def wall() -> datetime:
    """The clock of this computer. From Windows itself: a program that keeps running does not notice by itself that somebody changed the time zone."""
    if os.name != "nt":
        return datetime.now()
    t = (ctypes.c_uint16 * 8)()
    ctypes.windll.kernel32.GetLocalTime(t)
    return datetime(t[0], t[1], t[3], t[4], t[5], t[6])


def clock() -> str:
    """This computer's time and its distance to world time, as a person reads it."""
    z = f"{datetime.now().astimezone():%z}"
    return f"{wall():%H:%M} (UTC{z[:3]}:{z[3:5]})"


def update_at() -> str:
    s = settings().get("UPDATE_AT", "")
    return s if AT.fullmatch(s) else "02:00"


AT = re.compile(r"([01][0-9]|2[0-3]):[0-5][0-9]")


def update_time(at: str) -> bool:
    """From the chosen time on, for three hours: long enough for a computer that was off or busy, short enough not to surprise anybody in the day."""
    now = wall()
    return (now.hour * 60 + now.minute - int(at[:2]) * 60 - int(at[3:])) % 1440 < 180


def look_for_update() -> None:
    """Once a day, by `serve`: is there a newer version? With AUTO_UPDATE=1 it is installed at the owner's time, by the clock of this computer, once: a version that failed is not tried again."""
    s, n = settings(), noted()
    if not s.get("LARIS_CLOUD_URL"):
        return  # an offline installation contacts nobody by itself
    if n.get("at", "")[:10] != f"{datetime.now():%Y-%m-%d}":
        (RUN / "update.json").write_text(json.dumps(n | {"at": datetime.now().isoformat(timespec="minutes")}), encoding="utf-8")  # also when it fails: once a day is enough
        offered()
        n = noted()
    v = n.get("version") or "0.0"
    if s.get("AUTO_UPDATE") == "1" and update_time(update_at()) and newer(v, current()) and n.get("tried") != v:
        (RUN / "update.json").write_text(json.dumps(n | {"tried": v}), encoding="utf-8")
        with open(LOGS / "update.log", "ab") as out:
            subprocess.Popen(python(str(live() / "enterprise" / "win.py"), "update"), cwd=HOME, stdin=subprocess.DEVNULL, stdout=out, stderr=out, creationflags=GROUP | HIDE)


def genuine(file: str, signature: str) -> tuple[Path, str]:
    """The setup file and its version, once our signature on it is good."""
    exe = Path(file).resolve()
    sig = Path(signature) if signature else exe.with_name(exe.name + ".sig")
    if not exe.is_file():
        raise Problem(f"no such file: {exe}")
    if not sig.is_file():
        raise Problem(f"The signature file {sig.name} is missing. A LARIS file without its signature is never used.")
    good, text = script("scripts/release.py", "verify", str(exe), str(sig))
    if not good:
        raise Problem("Not used: this file is not a genuine LARIS release." if "REFUSED" in text else "The signature could not be checked, so nothing was changed.")
    new = str(json.loads(sig.read_text(encoding="utf-8"))["version"])
    if not VERSION.fullmatch(new):
        raise Problem("The signature names no version, so nothing was changed.")
    return exe, new


def cmd_update(a) -> None:
    """Without a file: the newest version from our site. With one: a signed LARIS-Enterprise-<version>.exe. Opening that file by hand does the same through the window, without the signature check: Windows has already run it then."""
    assert_installed()
    if a.auto:
        at = "0" + a.auto if re.fullmatch(r"[0-9]:[0-5][0-9]", a.auto) else a.auto
        if at not in ("on", "off") and not AT.fullmatch(at):
            raise Problem("update --auto takes on, off, or a time such as 03:30 (24 hours, by the clock of this computer)")
        save({"AUTO_UPDATE": None if at == "off" else "1"} | ({"UPDATE_AT": at} if AT.fullmatch(at) else {}))
        say("New versions are installed only when you say so." if at == "off" else
            f"New versions are installed by themselves at {update_at()}, by the clock of this computer: it is {clock()} here now. When it is off then, up to three hours later, or the next day. Your data is backed up first.")
        return
    if not a.file:
        f = offered()
        new = newer(f["version"], current())
        if a.json and not a.download:
            say(json.dumps({"version": f["version"], "newer": new, "mb": round(f["size"] / 1e6), "signed": bool(f["sig"])}))
            return
        if not new:
            say(f"You run {current()}, the newest version." if not newer(current(), f["version"]) else
                f"You run {current()}. The newest release is {f['version']}, which is older: LARIS updates again when a release is newer than yours. To go back now: {TOOL} channel release --now")
            return
        say(f"Version {f['version']} is out ({f['size'] / 1e6:.0f} MB). You run {current()}.")
        if a.check:
            return
        a.file, a.sig = str(fetch(f)), ""
        if a.download:
            say(f"FILE {a.file}")
            return
    step("1/4 Checking the signature")
    exe, new = genuine(a.file, a.sig)
    if not newer(new, current()):
        raise Problem(f"This is version {new} and you run {current()}: not newer.")
    step(f"2/4 Unpacking version {new}")
    r = subprocess.run([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={HOME}"])
    if r.returncode or version_of(folder(new)) != new:
        raise Problem("The new version could not be unpacked, so nothing was changed. Is the disk full?")
    switch(new, 2)
    shutil.rmtree(HOME / "updates", ignore_errors=True)


def cmd_switch(a) -> None:
    assert_installed()
    new = version_of(CODE)
    if not newer(new, current()):
        raise Problem(f"Version {current()} runs already.")
    switch(new, 0)


def copy_data(new: str) -> None:
    """LARIS must be off. A second database in the layout of version `new`, filled with everything it has a place for, takes the place of the first, which is kept as laris_ahead (scripts/convert_db.py)."""
    with database() as pg:
        pg.sql("drop database if exists laris_new", "postgres")
        pg.sql("create database laris_new", "postgres")
        r = subprocess.run([str(folder(new) / "runtime" / "python.exe"), "-X", "utf8", str(CODE / "scripts" / "convert_db.py"), "--code", str(folder(new)), "--to", "laris_new"],
                           cwd=folder(new), env=app_env({"LARIS_APP_PASSWORD": ""}), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=HIDE)
        rows = r.stdout.strip().splitlines()
        if r.returncode:
            pg.sql("drop database if exists laris_new", "postgres")
            raise Problem(next((x[7:] for x in rows if x.startswith("ERROR: ")), "your data could not be copied for that version, so nothing was changed."))
        left = [x[13:] for x in rows if x.startswith("STAYS BEHIND ")]
        say("Your data was copied and compared. " + ("That version has no place for these, so they stay in the backup only: " + "; ".join(left) if left else "Nothing stays behind."))
        pg.sql("drop database if exists laris_ahead", "postgres")
        swap(pg, "laris_ahead", "laris_new")


def swap(pg: Pg, aside: str, into: str) -> None:
    """The database `into` becomes laris, and laris becomes `aside`: both or none."""
    pg.sql("select pg_terminate_backend(pid) from pg_stat_activity where datname in ('laris', 'laris_new', 'laris_ahead')", "postgres")
    pg.sql(f"alter database laris rename to {aside}; alter database {into} rename to laris", "postgres")


def switch(new: str, done: int, copy: bool = False) -> None:
    old, all_ = current(), done + 2 + copy
    step(f"{done + 1}/{all_} Backing up")
    with database() as pg:
        dump = backups(pg).local()
    say(f"Backed up to {dump}")
    if copy:
        step(f"{done + 2}/{all_} Copying your data for version {new}")
        stop()
        try:
            with database() as pg:
                dump = backups(pg).local()  # again, now that nobody can write any more
            copy_data(new)
        except Problem as e:
            start()
            raise Problem(f"{str(e)[:1].upper()}{str(e)[1:]} Version {old} runs as before.") from None
    step(f"{all_}/{all_} Starting version {new}")
    stop()
    CURRENT.write_text(new, encoding="utf-8")
    try:
        start(420)
    except Problem:
        say("The new version did not start. Going back to the version before.")
        stop()
        CURRENT.write_text(old, encoding="utf-8")
        if copy:
            with database() as pg:
                swap(pg, "laris_new", "laris_ahead")
                pg.sql("drop database if exists laris_new", "postgres")
        start()
        raise Problem(f"The update was undone. LARIS runs version {old} as before.") from None
    PREVIOUS.write_text(json.dumps({"version": old, "dump": str(dump)}), encoding="utf-8")
    DONE.write_text(new, encoding="utf-8")
    for d in (HOME / "versions").iterdir():  # one version to go back to is kept
        if d.name not in (new, old):
            shutil.rmtree(d, ignore_errors=True)
    if copy:
        with database() as pg:
            pg.sql("drop database if exists laris_ahead", "postgres")  # the backup from before holds all of it
        say(f"The full data of version {old} is in {dump}. To go back to it: {TOOL} rollback --with-data")
    say(f"LARIS is now {new}.")


def cmd_channel(a) -> None:
    """Which versions this server gets. Changing it installs nothing by itself. From nightly to a release that is older, LARIS stays where it is until a release is newer, or goes back at once with --now."""
    assert_installed()
    if a.name:
        save({"CHANNEL": "nightly" if a.name == "nightly" else None})
        (RUN / "update.json").write_text(json.dumps({k: v for k, v in noted().items() if k not in ("version", "tried")}), encoding="utf-8")  # what the other channel had
    if a.now and channel() != "release":
        raise Problem(f"--now goes back to the newest release: {TOOL} channel release --now")
    try:
        f = offered()
    except Problem as e:
        if a.now:
            raise
        say(f"This server gets {channel()} versions. {e}")
        return
    if a.now and newer(current(), f["version"]):
        file = fetch(f)
        step("2/6 Checking the signature")
        exe, new = genuine(str(file), "")
        if new != f["version"]:
            raise Problem("The signature names another version, so nothing was changed.")
        step(f"3/6 Unpacking version {new}")
        r = subprocess.run([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", f"/DIR={HOME}"])
        if r.returncode or version_of(folder(new)) != new:
            raise Problem("That version could not be unpacked, so nothing was changed. Is the disk full?")
        switch(new, 3, copy=True)
        shutil.rmtree(HOME / "updates", ignore_errors=True)
        return
    v, me = f["version"], current()
    say(f"This server gets {channel()} versions. " + (f"Version {v} is out. You run {me}. Install it with: {TOOL} update" if newer(v, me) else f"You run {me}, the newest one." if not newer(me, v) else
        f"You run {me}, and the newest release is {v}. LARIS updates again when a release is newer than yours. To go back to {v} now: {TOOL} channel release --now"))


def cmd_rollback(a) -> None:
    assert_installed()
    p = previous()
    if not p:
        raise Problem("There is no previous version to roll back to: no update has been installed since LARIS was set up.")
    dump = Path(p["dump"])
    if a.with_data and not dump.is_file():
        raise Problem(f"The backup taken before the update ({dump}) is missing, so nothing was changed.")
    step(f"Rolling back from {current()} to {p['version']}")
    if a.with_data:
        places.check_dump(dump)
    now = current()
    stop()
    try:
        if a.with_data:
            put_back(dump)
    except Problem as e:
        start()
        raise Problem(f"Nothing was changed, version {now} still runs: {e}") from None
    CURRENT.write_text(p["version"], encoding="utf-8")
    PREVIOUS.unlink(missing_ok=True)
    start()
    say(f"LARIS is running version {current()}." + ("" if a.with_data else " The data was kept as it is now."))


# ---------------------------------------------------------------- the word `laris` in every command window
BIN, USER_ENV = HOME / "bin", "Environment"  # its own folder: HOME on the PATH would also make `open` a command
PATH_TEXT = """With it you can type  laris status  (or any other command) in every new command window. Without it you would have to give the whole folder each time. It changes nothing else, only this Windows account sees it, and  laris path off  takes it away."""


def _paths() -> tuple[str, int]:
    """This account's own PATH as it is written (with its %NAMES%), and its kind."""
    if os.name != "nt":
        return "", 2
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, USER_ENV) as k:
            return winreg.QueryValueEx(k, "Path")
    except FileNotFoundError:
        return "", winreg.REG_EXPAND_SZ


def on_path() -> bool:
    return str(BIN).lower() in [x.strip().rstrip("\\").lower() for x in _paths()[0].split(";")]


def put_on_path(on: bool) -> None:
    if on:
        BIN.mkdir(exist_ok=True)
        (BIN / "laris.cmd").write_text('@"%~dp0..\\laris.cmd" %*\n', encoding="ascii")
    old, kind = _paths()
    if on != on_path():
        import winreg
        rest = [x for x in old.split(";") if x and x.strip().rstrip("\\").lower() != str(BIN).lower()]
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, USER_ENV) as k:
            winreg.SetValueEx(k, "Path", 0, kind, ";".join(rest + [str(BIN)] * on))
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x1A, 0, "Environment", 2, 2000, None)  # new windows see it without signing in again
    if not on:
        shutil.rmtree(BIN, ignore_errors=True)


def cmd_path(a) -> None:
    if a.how:
        put_on_path(a.how == "on")
        say("Done. Open a new command window and type: laris status" if a.how == "on" else "The laris command is taken off your PATH. LARIS itself runs on.")
        return
    say(f"The laris command is {'on' if on_path() else 'not on'} your PATH.\n{PATH_TEXT}")


def offer_path(a) -> None:
    if not a.add_path and keyboard() and not on_path():
        say(f"\nAdd the laris command to your PATH?\n{PATH_TEXT}")
        a.add_path = input("Add it? (Y/n): ").strip().lower() in ("", "y", "yes")
    if a.add_path:
        put_on_path(True)
        say("The laris command is ready: open a new command window and type  laris help")


# ---------------------------------------------------------------- repair
def damaged(code: Path) -> list[str] | None:
    """Program files that are missing or not as we made them (files.sha256, written by build.ps1). None: this version came without that list."""
    try:
        rows = [x.split("  ", 1) for x in (code / "files.sha256").read_text(encoding="utf-8").splitlines() if x]
    except OSError:
        return None

    def same(name, sha):
        try:
            with open(code / name, "rb") as f:
                return hashlib.file_digest(f, "sha256").hexdigest() == sha
        except OSError:
            return False
    return [name for sha, name in rows if not same(name, sha)]


def shortcut() -> Path:
    return Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/LARIS Enterprise.lnk"


def make_shortcut() -> None:
    """The same as in setup.iss."""
    system, q = Path(os.environ["SystemRoot"]) / "System32", lambda x: str(x).replace("'", "''")
    shell = system / "WindowsPowerShell/v1.0/powershell.exe"
    text = (f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{q(shortcut())}'); $s.TargetPath = '{q(system / 'conhost.exe')}'; $s.IconLocation = '{q(HOME / 'laris.ico')}'; "
            f"$s.Arguments = '{q(shell)} -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File \"{q(HOME / 'open.ps1')}\"'; $s.WorkingDirectory = [Environment]::GetFolderPath('MyDocuments'); $s.Save()")
    subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-Command", text], stdin=subprocess.DEVNULL, capture_output=True, creationflags=HIDE)


def cmd_repair(a) -> None:
    """Checks every program file and replaces the damaged ones from the same version's setup file (downloaded, or the one given), then puts folders, permissions,
    shortcut, start with Windows and the database's indexes right and starts LARIS. Your data and settings are kept, and backed up on the way."""
    assert_installed()
    v, code = current(), live()
    step("1/4 Checking the program files")
    bad = damaged(code)
    if bad is None:
        say(f"Version {v} came without a list of its files, so they cannot be compared one by one. An update replaces them all.")
    elif not bad:
        say("Every program file is as it should be.")
    else:
        say(f"{len(bad)} damaged or missing: " + ", ".join(bad[:8]) + (" and more" if len(bad) > 8 else ""))
    if a.check:
        return
    fresh = HOME / "repair"
    if bad:
        if not a.file:
            f = offered()
            if f["version"] != v:
                raise Problem(f"Nothing was changed: our site has version {f['version']} and you run {v}. Install that one under Updates, which replaces every program file, or repair with the file LARIS-Enterprise-{v}.exe if you still have it.")
            a.file, a.sig = str(fetch(f)), ""
        exe, of = genuine(a.file, a.sig)
        if of != v:
            raise Problem(f"That file is version {of} and you run {v}, so nothing was changed. Choose LARIS-Enterprise-{v}.exe.")
        shutil.rmtree(fresh, ignore_errors=True)
        subprocess.run([str(exe), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/unpack=1", f"/DIR={fresh}"])
        if damaged(fresh / "versions" / v) != []:
            raise Problem("Fresh copies could not be unpacked, so nothing was changed. Is the disk full?")
    step("2/4 Replacing what is damaged" if bad else "2/4 Folders, permissions and shortcuts")
    stop()
    for name in bad or []:
        (code / name).parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(fresh / "versions" / v / name, code / name)
        except PermissionError:
            raise Problem(f"{name} is in use. Restart the computer, then repair again.") from None
    if bad:
        say(f"Replaced {len(bad)}.")
    for d in "src", "scripts", "enterprise":
        for c in (code / d).rglob("__pycache__"):
            shutil.rmtree(c, ignore_errors=True)
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.rmtree(HOME / "updates", ignore_errors=True)
    for d in RUN, BACKUPS, CONFIG, LOGS, HOME / "downloads":
        d.mkdir(exist_ok=True)
    for d in RUN, BACKUPS, CONFIG, LOGS, DATA, ENV:
        protect(d)
    for n in "laris.cmd", "open.ps1", "laris.ico":
        shutil.copy2(code / "enterprise" / "windows" / n, HOME / n)
    if not shortcut().exists():
        make_shortcut()
        say("The Start menu entry is back.")
    step("3/4 Backing up and refreshing the database")
    with database() as pg:
        say(f"Backed up to {backups(pg).local()}")  # a copy that works has read every row
        pg.sql("reindex database laris")
        pg.sql("analyze")
    step("4/4 Starting LARIS")
    start()
    say("LARIS is repaired and running.")


# ---------------------------------------------------------------- uninstall
def cmd_uninstall(a) -> None:
    assert_installed()
    typed(a, "uninstall", "LARIS stops working until it is started again." if a.keep_data else "This deletes the LARIS database and cannot be undone. A last backup is saved in your user folder first.")
    if a.keep_data:
        cmd_stop(a)
        return
    step("Saving a last backup")
    final = Path.home() / f"laris-final-backup-{datetime.now():%Y%m%d-%H%M%S}"
    final.mkdir()
    protect(final)
    if (DATA / "PG_VERSION").exists():
        with database() as pg:
            places.dump(pg, final / "laris.sql.gz")
    shutil.copy(ENV, final / "env")
    if CONFIG.exists():
        shutil.copytree(CONFIG, final / "backup-config")
    say(f"Last backup (database, settings and backup key): {final}  (it holds secrets: keep it private)")
    step("Removing LARIS")
    autostart(False)
    if not drop_task(True):
        say(f'Windows did not give permission to remove the task "{EARLY}". It does nothing without LARIS; you can delete it in Task Scheduler.')
    put_on_path(False)
    stop()
    shutil.rmtree(DATA, ignore_errors=False) if DATA.exists() else None
    shutil.rmtree(HOME / "caddy", ignore_errors=True)  # the private keys of the web address: a new installation asks for new ones
    for f in ENV, DONE, PREVIOUS:
        f.unlink(missing_ok=True)
    say("LARIS is removed. The daily backups in its folder" + (" and your home page" if (HOME / "site").exists() else "") + " are left; delete them when you no longer need them.")
    say("To bring the data back later: set LARIS up again, then put laris.sql.gz back under Backups.")


def keyboard() -> bool:
    """A person at a command window. isatty() alone also says yes to NUL."""
    if not (sys.stdin and sys.stdin.isatty()):
        return False
    if os.name != "nt":
        return True
    import msvcrt
    return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno())), ctypes.byref(ctypes.c_ulong())))


def asked(name: str, what: str, hide: bool = False) -> str:
    """From the environment (the window, scripts), or typed by a person; what is secret stays invisible."""
    if (v := os.environ.get(name, "")) or not keyboard():
        return v
    return (getpass.getpass if hide or SECRET.search(name) and name != "OFFSITE_KEY_ID" else input)(f"{what}: ").strip()


def typed(a, word: str, what: str) -> None:
    """A destructive step needs its word: --confirm on the command line, or typed."""
    if a.confirm == word:
        return
    try:
        got = input(f'{what} Type "{word}" to go on: ') if sys.stdin and sys.stdin.isatty() else None
    except EOFError:  # NUL counts as a keyboard on Windows
        got = None
    if got is None:
        raise Problem(f"{what} This needs --confirm {word}.")
    if got != word:
        raise Problem("Cancelled, nothing changed.")


# ---------------------------------------------------------------- main
def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=TOOL, description=f"LARIS Enterprise {current()} for Windows", allow_abbrev=False,
                                epilog=f"{TOOL} help <command> says more about one. The LARIS Enterprise window has all of them too, under Console.")
    sub = p.add_subparsers(dest="command", metavar="command", required=True)

    def add(name, f, text, *args):
        # what LARIS runs for itself is not in the list
        c = sub.add_parser(name, **({} if text.startswith("(") else {"help": text}), description=text, allow_abbrev=False)
        c.set_defaults(run=f)
        for x in args:
            names, kw = (x if isinstance(x, tuple) else (x, {}))
            c.add_argument(*names.split(), **(kw or ({"action": "store_true"} if names.startswith("-") else {})))
    opt, maybe = {"default": ""}, {"nargs": "?", "default": ""}
    add("install", cmd_install, "set LARIS up on this computer", ("--public-key", opt), ("--public-key-file", opt), ("--domain", opt), "--offline", "--signin", ("--cloud-url", {"default": "https://larisniaga.com"}),
        ("--business", opt), ("--owner-name", opt), ("--owner-user", {"default": "owner"}), ("--owner-email", opt), "--force", ("--add-path", {"action": "store_true", "help": "also make laris a command in every command window"}))
    add("check", cmd_check, "look whether this computer is good enough for LARIS; changes nothing", "--json")
    add("status", cmd_status, "say whether LARIS is running, which version and at which address", "--json")
    add("usage", cmd_usage, "what takes the space on this computer and in the database, and how every backup place is doing", "--json")
    add("limits", cmd_limits, "what LARIS may use of this computer (--cores, --memory, --disk in GB) and whom it tells when it comes near: limits tell telegram; limits --help says more", ("words", {"nargs": argparse.REMAINDER}))
    add("overview", cmd_overview, "say everything about this server on one page: licence, version, disk, backups, warnings", "--json")
    add("doctor", cmd_doctor, "check everything, name what is wrong and how to fix it; --bundle makes two files for support", "--bundle")
    add("logs", cmd_logs, "show the last log lines of one part: app (LARIS), db, backup, https, anywhere, update, or all; -f goes on live", ("part", {"nargs": "?", "default": "app"}), "-f --follow",
        ("--level", {"default": "", "metavar": "LEVELS", "help": "only these, for example warning,error. Without it: everything"}))
    add("start", cmd_start, "start LARIS now, and by itself every time you sign in to Windows")
    add("stop", cmd_stop, "stop LARIS, and keep it off until you start it again; your data stays")
    add("restart", cmd_restart, "stop and start again: people cannot use LARIS for about a minute")
    add("config", cmd_config, "show or change a setting: list, get NAME, set NAME value, unset NAME; LARIS restarts after a change", ("what", {"nargs": "?", "default": "list"}), ("name", maybe), ("value", maybe))
    add("domain", cmd_domain, "set the web address people use, with HTTPS; none serves this computer only", "name")
    add("anywhere", cmd_anywhere, "let people reach this server from anywhere at an address of ours: anywhere NAME, or anywhere off", "name")
    add("site", cmd_site, "open LARIS with a home page of your own: on [FOLDER], off, php FOLDER_OF_PHP, php off", ("how", {"nargs": "?", "default": "", "choices": ["", "on", "off", "php"]}), ("what", maybe))
    add("signin", cmd_signin, "sign in with your LARIS account in the browser: finds your licence key and puts it in", "--json", ("--site", opt))
    add("licence", cmd_licence, "say whose LARIS this is; licence KEY puts in another key, --owner NAME also gives that owner the address the key was issued to", ("key", maybe), ("--owner", opt))
    add("ai", cmd_ai, "the AI services LARIS asks, in your order: list them, or cloud, own KEY (ILMU), add, change, remove, test, models; ai add --help says more", ("words", {"nargs": argparse.REMAINDER}))
    add("chats", cmd_chats, "your own Telegram bot and WhatsApp Business account: chats shows them; chats telegram new lets the LARIS bot make one, chats telegram and chats whatsapp take a token, and off after either one (--bot NAME when you have several)",
        ("what", {"nargs": "?", "default": "", "choices": ["", "telegram", "whatsapp"]}), ("off", {"nargs": "?", "default": "", "choices": ["", "off", "new"]}), ("--bot", opt), ("--number", opt), ("--business", opt), "--json")
    add("aitools", cmd_aitools, "AI control, what an AI tool on this computer may do with this server: on, off, add NAME, change, remove, yes NUMBER, no NUMBER, log; aitools add --help says more", ("words", {"nargs": argparse.REMAINDER}))
    add("mcp", cmd_mcp, "(used by an AI tool) the program it talks to")
    add("places", cmd_places, "where copies of your data go: list them, or add, change, remove, run, test, get; places add --help says more", ("words", {"nargs": argparse.REMAINDER}))
    add("offsite", cmd_offsite, "send an encrypted copy of every backup to storage you own; asks for its address and keys (the same as places add s3)", ("name", maybe))
    add("reset-owner", cmd_reset_owner, "give someone a new password when they cannot sign in; --list shows the names", ("user", maybe), ("signin", maybe), "--list")
    add("devices", cmd_devices, "the devices that may sign in, when only approved ones may: devices approve CODE, refuse CODE, remove CODE; devices off lets any device in",
        ("what", {"nargs": "?", "default": "", "choices": ["", "approve", "refuse", "remove", "off"]}), ("code", maybe), ("--business", opt))
    add("backup", cmd_backup, "send a copy to every backup place now, on top of the planned ones")
    add("restore", cmd_restore, "replace all data with a backup (the data of now is saved first); --list shows them", ("file", maybe), "--list", ("--confirm", opt))
    add("drill", cmd_drill, "prove that the newest encrypted copy can be put back, without touching your data")
    add("update", cmd_update, "install the newest version from our site, or from a file; backs up first, undoes itself if it does not start", ("file", maybe), ("--sig", opt),
        ("--check", {"action": "store_true", "help": "only say whether there is a newer version"}), ("--download", {"action": "store_true", "help": "only fetch it, and say where it is"}), "--json", ("--auto", {"default": "", "metavar": "on|off|TIME", "help": "install new versions by itself, at 02:00 or the time you give, by the clock of this computer"}))
    add("channel", cmd_channel, "which versions this server gets: release, or nightly for each new version at once; channel release --now goes back to the newest release and copies your data into its layout",
        ("name", {"nargs": "?", "default": "", "choices": ["", "release", "nightly"]}), ("--now", {"action": "store_true", "help": "go back to an older release at once"}))
    add("switch", cmd_switch, "(used by the window) change to the version this program belongs to")
    add("rollback", cmd_rollback, "roll back to the version from before the last update", ("--with-data", {"action": "store_true", "help": "also put the data back as it was before the update"}))
    add("repair", cmd_repair, "replace damaged program files and put folders, shortcuts and the database right; your data stays", ("file", maybe), ("--sig", opt),
        ("--check", {"action": "store_true", "help": "only say what is damaged"}))
    add("uninstall", cmd_uninstall, "remove LARIS and its database, after a last backup; --keep-data only stops it", "--keep-data", ("--confirm", opt))
    add("path", cmd_path, "make laris a command in every command window: on or off", ("how", {"nargs": "?", "choices": ["on", "off"]}))
    add("startup", cmd_startup, "when LARIS starts by itself: with the computer (boot), after you sign in to Windows (signin), or not (off)", ("when", {"nargs": "?", "choices": ["boot", "signin", "off"]}))
    add("serve", cmd_serve, "(used by start) keep LARIS running", "--watch")
    add("app", lambda a: run_app(), "(used by serve) LARIS itself")
    add("version", lambda a: say(current()), "say which version runs")
    p.commands = sub.choices
    return p


GROUPS = {"Set up": "check install path", "Look": "status overview doctor logs version", "Run": "start stop restart startup", "Change": "signin licence config domain anywhere site ai aitools chats limits reset-owner devices", "Data": "usage backup places restore offsite drill",
          "Versions": "update channel rollback", "Mend or remove": "repair uninstall"}


def overview(commands) -> str:
    out = [f"LARIS Enterprise {current()} for Windows. Type  {TOOL} <command>  (or  laris <command>  once it is on your PATH)."]
    for g, names in GROUPS.items():
        out += ["", g] + [f"  {n:<12} {commands[n].description}" for n in names.split()]
    return "\n".join(out + ["", f"{TOOL} help <command> lists its options. The LARIS Enterprise window has all of them too, under Console."])


def main(argv=None) -> int:
    argv, p = list(sys.argv[1:] if argv is None else argv), parser()
    if not argv or argv[0] in ("help", "/?"):
        if argv[1:] and argv[1] in p.commands:
            p.commands[argv[1]].print_help()
        else:
            say(overview(p.commands))
        return 0
    if argv[0] not in p.commands and not argv[0].startswith("-"):
        near = difflib.get_close_matches(argv[0], p.commands, 1)
        say(f'ERROR: There is no command "{argv[0]}".' + (f' Did you mean "{near[0]}"?' if near else "") + f" {TOOL} help lists them all.")
        return 2
    if argv[0] in ("places", "ai", "limits", "aitools") and not {"-h", "--help"} & set(argv):  # its words are read by backups.py, ai.py and limits.py; argparse would stop at one that starts with a hyphen
        a = p.parse_args(argv[:1])
        a.words = argv[1:]
    else:
        a = p.parse_args(argv)
    try:
        if settings().get("LARIS_CLOUD_URL", "").rstrip("/") == OLD_SITE:  # set up before we moved: the same service, at its new address
            save({"LARIS_CLOUD_URL": SITE})
        return a.run(a) or 0
    except KeyboardInterrupt:
        say("Stopped.")
    except Problem as e:
        say(f"ERROR: {e}")
    except (OSError, subprocess.SubprocessError) as e:
        say(f"ERROR: {type(e).__name__}: {e}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
