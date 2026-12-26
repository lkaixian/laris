"""How healthy the backups are, from what scripts/backup.sh, scripts/restore_drill.sh and enterprise/backups.py leave in BACKUP_DIR (.last-run.json, .last-drill.json, .places.json).
Pure rules over those files and a clock; used by /status and the owner's System status. Nothing here has a secret in it."""
import json
import os
import time
from datetime import datetime
from pathlib import Path

LOCAL_MAX = 36 * 3600  # the newest dump on this machine
REMOTE_MAX = 30 * 3600  # the newest copy off this machine: the loop sleeps a day after the run and the monthly drill, so a day plus slack
DRILL_MAX = 40 * 86400  # a restore drill is due monthly
DOCS = "docs/backups.md"


def _json(path: Path):
    try:
        x = json.loads(path.read_text(encoding="utf-8"))
        return x if isinstance(x, dict) else None
    except (OSError, ValueError):
        return None


def _age(iso, now: float):
    try:
        age = now - datetime.fromisoformat(iso).timestamp()
    except (TypeError, ValueError):
        return None
    return age if age > -3600 else None  # a time in the future (a wrong clock) proves nothing


def places(folder: str | None = None) -> list[dict]:
    """How each backup place of an own server is doing: names, sizes and times. Empty when it has no list of them (yet)."""
    folder = (folder if folder is not None else os.environ.get("BACKUP_DIR", "")).strip()
    keep = ("name", "kind", "on", "ok", "error", "last_ok", "next", "bytes", "copies", "limit")
    return [{k: p.get(k) for k in keep} for p in (_json(Path(folder) / ".places.json") or {}).get("places", [])] if folder else []


def _places(places: list[dict], drill: dict | None, now: float) -> dict:
    """An own server with a list of backup places, each with its own times (enterprise/backups.py)."""
    def out(level, code, message, fix=""):
        return {"level": level, "code": code, "message": message, "fix": fix}
    look = "Open LARIS Enterprise, Backups (or type: laris places)."
    on = [p for p in places if p.get("on")]
    for p in on:
        if p.get("ok") is False:
            return out("bad", "backup_failed", f"The last backup to {p.get('name')} failed ({str(p.get('error') or 'no reason recorded')[:160]}).", look)
    late = [p for p in on if (_age(p.get("late_after"), now) or 0) > 0]
    if any(p["id"] == "here" for p in late):
        return out("bad", "backup_stale", "The backup on this computer is late.", "Check that LARIS runs all the time, and look at its backup log.")
    if drill and drill.get("ok") is False:
        return out("bad", "restore_drill_failed", f"A copy could not be put back in a test ({str(drill.get('error') or 'no reason recorded')[:160]}).", look)
    if late:
        return out("warn", "backup_offsite_old", f"The backup to {late[0].get('name')} is late.", look)
    if not any(p["id"] != "here" for p in on):
        return out("warn", "backup_offsite_off", "Backups stay on this machine only.", "Add a second place: LARIS Enterprise, Backups, Add a place. LARIS Cloud keeps 1 GB for nothing.")
    return out("ok", "backup_ok", "Every backup place has its newest copy.")


def assess(folder: str | None = None, now: float | None = None) -> dict | None:
    """None when no backup folder is configured. Otherwise {level: ok|warn|bad, code, message, fix}."""
    folder = (folder if folder is not None else os.environ.get("BACKUP_DIR", "")).strip()
    if not folder:
        return None
    now = time.time() if now is None else now
    d = Path(folder)
    if places := (_json(d / ".places.json") or {}).get("places"):
        return _places(places, _json(d / ".last-drill.json"), now)
    run, drill = _json(d / ".last-run.json"), _json(d / ".last-drill.json")
    try:
        newest = max((e.stat().st_mtime for e in os.scandir(d) if e.name.endswith(".sql.gz") and e.stat().st_size > 1024), default=0)  # a failed dump leaves a tiny file
    except OSError:
        newest = 0

    def out(level, code, message, fix):
        return {"level": level, "code": code, "message": message, "fix": fix}
    if now - newest > LOCAL_MAX:
        return out("bad", "backup_stale", "There is no database backup from the last 36 hours.", "Check that the backup service is running (docker compose logs backup).")
    if run and run.get("ok") is False:
        return out("bad", "backup_failed", f"The last backup run failed ({str(run.get('error') or 'no reason recorded')[:120]}).", f"Read docker compose logs backup, then see {DOCS}.")
    if drill and drill.get("ok") is False:
        return out("bad", "restore_drill_failed", "The last restore drill could not rebuild the database from the off-site copy.", f"Run scripts/restore_drill.sh by hand and read its output ({DOCS}).")
    if not run or not run.get("remote_configured"):
        return out("warn", "backup_offsite_off", "Backups stay on this machine only.", f"Set BACKUP_REMOTE and an encryption key for the backup service ({DOCS}).")
    age = _age(run.get("last_remote_ok_at"), now)
    if age is None or age > REMOTE_MAX:
        return out("warn", "backup_offsite_old", "The newest off-site backup is more than 30 hours old.", "Check the backup service logs and the bucket credentials.")
    dage = _age(drill.get("at"), now) if drill else None
    since = _age(run.get("first_remote_ok_at"), now)  # off-site for a while and never proven by a drill
    if not drill and since is not None and since > DRILL_MAX:
        return out("warn", "restore_drill_due", "No restore drill has ever run, and off-site copies have existed for more than 40 days.", "Run scripts/restore_drill.sh and check it passes.")
    if dage is not None and dage > DRILL_MAX:
        return out("warn", "restore_drill_due", "The monthly restore drill has not run for more than 40 days.", "Run scripts/restore_drill.sh and check it passes.")
    return out("ok", "backup_ok", "Backups are copied off this machine and the last restore drill passed or is not yet due.", "")
