"""LARIS doctor: what is wrong with this installation, in plain words, and how to fix it. Runs inside the app container:
  docker compose exec app python scripts/doctor.py            list every check (exit 1 when something failed)
  docker compose exec app python scripts/doctor.py --json     the same, for a script or the support team
  docker compose exec app python scripts/doctor.py --bundle /tmp/laris-diagnostics.zip   a file to send to support (no passwords, keys, names or customer data)
`enterprise/laris.sh doctor` runs this plus the checks that only the host can do (Docker, disk, the public address). Settings are named, never shown."""
import json
import os
import platform
import shutil
import socket
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import backup_state, clock, db, mailer  # noqa: E402
from src import license as lic  # noqa: E402

OK, WARN, FAIL = "ok", "warn", "fail"


def _set(name: str) -> bool:
    return bool(os.environ.get(name, "").strip())


def item(level, name, message, fix=""):
    return {"level": level, "name": name, "message": message, "fix": fix}


def env_checks():
    out = []
    out.append(item(OK, "secret key", "SECRET_KEY is set.") if _set("SECRET_KEY") else item(FAIL, "secret key", "SECRET_KEY is not set, so security codes are derived from the database address.", "laris.sh config set SECRET_KEY \"$(openssl rand -hex 32)\""))
    url = os.environ.get("APP_PUBLIC_URL", "").strip()
    if not url:
        out.append(item(WARN, "public address", "APP_PUBLIC_URL is not set, so links in emails may be wrong.", "laris.sh domain your.domain.example"))
    elif not url.startswith("https://"):
        out.append(item(WARN, "public address", "APP_PUBLIC_URL is not https, so sign-in cookies and tokens travel unprotected.", "laris.sh domain your.domain.example"))
    else:
        out.append(item(OK, "public address", f"The site's address is {urlparse(url).hostname}."))
    out.append(item(OK, "background runner", "The scheduler is on.") if os.environ.get("SCHEDULER") == "1" else item(WARN, "background runner", "SCHEDULER is not 1: follow-ups, reminders and licence checks do not run.", "laris.sh config set SCHEDULER 1"))
    out.append(item(OK, "email", "Email sending is set up.") if mailer.enabled() else item(WARN, "email", "Email is off: sign-up codes, password resets and quotes cannot be emailed.", "laris.sh config set MAILTRAP_API_TOKEN <token>"))
    return out


def _app_bypasses_rls(owner_conn) -> bool:
    """The running app signs in as laris_app when LARIS_APP_PASSWORD is set, while this process holds the owner login: test the login the app really uses."""
    pw = os.environ.get("LARIS_APP_PASSWORD")
    if not pw:
        return db.rls_status(owner_conn)[0]
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(db.app_role_url(db.url(), pw), row_factory=dict_row, prepare_threshold=None, connect_timeout=10) as c:
        return db.rls_status(c)[0]


def db_checks():
    out = []
    try:
        with db.tx("owner", "system:doctor", tenant=db.ALL_TENANTS) as c:
            ver = c.execute("show server_version").fetchone()["server_version"]
            tenants = c.execute("select to_regclass('public.tenants') t").fetchone()["t"]
            out.append(item(OK, "database", f"PostgreSQL {ver} answers."))
            out.append(item(OK, "schema", "The tables are installed.") if tenants else item(FAIL, "schema", "The LARIS tables are missing.", "laris.sh restart (the app installs them on start), then look at laris.sh logs"))
            if tenants:
                bypass = _app_bypasses_rls(c)
                out.append(item(FAIL, "business separation", "The database login can see every business's data.", "Set LARIS_APP_PASSWORD so the app uses the restricted login (laris.sh config set LARIS_APP_PASSWORD ...)") if bypass
                           else item(OK, "business separation", "Each business's data is kept apart by the database."))
    except Exception as e:  # the type only: a driver message can quote a row
        out.append(item(FAIL, "database", f"The database did not answer ({type(e).__name__}).", "laris.sh status, then laris.sh logs db"))
    return out


def licence_checks():
    out = []
    if not lic.configured():
        return [item(WARN, "licence", "No licence public key is configured, so licensing is not enforced here.", "Put the key you were given in LICENSE_PUBLIC_KEY (laris.sh config set LICENSE_PUBLIC_KEY ...)")]
    try:
        with db.tx("owner", "system:doctor", tenant=db.ALL_TENANTS) as c:
            tenants = c.execute("select id, license_token is not null has_key from tenants order by name, id").fetchall()
            for t in tenants:
                s = lic.status(c, t["id"])
                label = f"licence of business {str(t['id'])[:8]}"
                if s["status"] in ("active", "expiring"):
                    out.append(item(WARN if s["status"] == "expiring" else OK, label, f"{s['plan']} plan, {s['seats_used']} of {s['seats']} seats, {s['days_left']} days left.", "Ask for a renewal." if s["status"] == "expiring" else ""))
                elif s["status"] == "free":
                    out.append(item(OK, label, "Free plan."))
                else:
                    out.append(item(FAIL, label, f"Licence is {s['status'].replace('_', ' ')}: changes are paused.",
                                    "The owner opens Licence in the app and presses Check now." if s["status"] == "check_required" else "The owner opens Licence and activates a key."))
                if s["link"]:
                    lk = s["link"]
                    out.append(item(OK if lk["days_left"] >= 14 else WARN if lk["days_left"] > 0 else FAIL, f"{label} service link",
                                    f"Last answer from the LARIS licence service: {lk['last_ok'] or 'none yet'}; {lk['days_left']} of 14 days left." + (f" Last problem: {lk['last_error']}." if lk["last_error"] else ""),
                                    "Check this server can reach LARIS_CLOUD_URL over https (laris.sh doctor shows the test)." if lk["days_left"] < 14 else ""))
    except Exception as e:
        out.append(item(FAIL, "licence", f"The licence could not be read ({type(e).__name__}).", "See the database check above."))
    base = os.environ.get("LARIS_CLOUD_URL", "").strip()
    if base:
        host = urlparse(base).hostname or ""
        try:
            socket.getaddrinfo(host, 443)
            out.append(item(OK, "licence service address", f"{host} resolves."))
        except OSError:
            out.append(item(FAIL, "licence service address", f"{host} does not resolve: this server has no working DNS or internet.", "Check the server's network and DNS."))
    else:
        out.append(item(OK, "licence service", "No LARIS_CLOUD_URL: this copy runs fully offline on its key."))
    return out


def machine_checks():
    out = []
    for label, path in (("disk (system)", "/"), ("disk (backups)", os.environ.get("BACKUP_DIR", "/backups"))):
        try:
            u = shutil.disk_usage(path)
        except OSError:
            continue
        free = u.free / u.total
        lvl = FAIL if free < 0.05 or u.free < 1e9 else WARN if free < 0.15 or u.free < 3e9 else OK
        out.append(item(lvl, label, f"{u.free / 1e9:.1f} GB free ({free:.0%}).", "Free some space or enlarge the disk; the database stops when it fills up." if lvl != OK else ""))
    b = backup_state.assess()
    if b is None:
        out.append(item(WARN, "backups", "No backup folder is configured for the app.", "Keep the backup service in docker-compose.yml."))
    else:
        out.append(item({"ok": OK, "warn": WARN, "bad": FAIL}[b["level"]], "backups", b["message"], b.get("fix", "")))
    try:
        ntp = clock.ntp_time()
        skew = abs(ntp - time.time()) if ntp else None
        out.append(item(WARN, "clock", "No internet time service answered (UDP 123): the licence uses this machine's clock.", "Allow outbound UDP 123, or ignore if the clock is right.") if skew is None
                   else item(FAIL if skew > 300 else OK, "clock", f"The clock is {skew:.0f} s from internet time.", "Set the machine's time (timedatectl set-ntp true)." if skew > 300 else ""))
    except Exception:
        pass
    return out


def run() -> list[dict]:
    return env_checks() + db_checks() + licence_checks() + machine_checks()


SAFE_ENV = ("SCHEDULER", "TRUST_PROXY", "REQUIRE_RLS", "LOG_LEVEL")  # values are shown only for these; every other setting appears as set / not set


def bundle(path: str, checks: list[dict]) -> None:
    """Names and states only. Never a value of a secret, a business name, a user, an email or a row of data."""
    info = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "python": platform.python_version(), "platform": platform.platform(),
            "version": (Path(__file__).resolve().parent.parent / "VERSION").read_text().strip() if (Path(__file__).resolve().parent.parent / "VERSION").is_file() else "unknown",
            "settings": {k: (os.environ.get(k) if k in SAFE_ENV else ("set" if _set(k) else "not set")) for k in sorted(os.environ) if k.isupper() and not k.startswith(("PATH", "HOME", "LANG", "PYTHON", "TERM", "HOSTNAME"))}}
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doctor.json", json.dumps(checks, indent=2))
        z.writestr("info.json", json.dumps(info, indent=2))


def main(argv) -> int:
    checks = run()
    if "--bundle" in argv:
        bundle(argv[argv.index("--bundle") + 1], checks)
        print("wrote", argv[argv.index("--bundle") + 1])
    if "--json" in argv:
        print(json.dumps(checks, indent=2))
    else:
        mark = {OK: "PASS", WARN: "WARN", FAIL: "FAIL"}
        for c in checks:
            print(f"[{mark[c['level']]}] {c['name']}: {c['message']}")
            if c["fix"] and c["level"] != OK:
                print(f"       fix: {c['fix']}")
        bad, warn = sum(c["level"] == FAIL for c in checks), sum(c["level"] == WARN for c in checks)
        print(f"\n{len(checks)} checks: {bad} failed, {warn} to look at.")
    return 1 if any(c["level"] == FAIL for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
