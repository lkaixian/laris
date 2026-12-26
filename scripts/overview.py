"""The facts about this server that only LARIS itself knows: licence, people, database size, backups. For the Overview page of the LARIS Enterprise window and
`laris status`; counts and dates only. Prints one line per fact, or with --json a list of {level: ok|warn|bad, name, text, go}; go = the page to open for it."""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src import backup_state, db  # noqa: E402
from src import license as lic  # noqa: E402


def row(level, name, text, go=""):
    return {"level": level, "name": name, "text": text, "go": go}


def day(iso: str | None, hour: bool = False) -> str:
    d = datetime.fromisoformat(iso).astimezone()
    return f"{d.day} {d:%b %Y}" + (f", {d:%H:%M}" if hour else "")


def size(n: int) -> str:
    return f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{max(1, round(n / 1024 ** 2))} MB"


def licence(s: dict) -> tuple[str, str]:
    if not s["enforced"]:
        return "warn", "Not checked: no licence public key is set on this server."
    name = lic.plan_name(s["plan"], s["custom"]) if s["plan"] else ""
    people = f"{s['seats_used']} of {s['seats']} people" if s["seats"] else f"{s['seats_used']} people"
    if s["status"] in ("missing", "free"):
        return "warn", f"None yet. Open LARIS, then Licence, and paste the key we sent. {people}."
    if s["status"] in ("active", "expiring"):
        till = f"until {day(s['expires_at'])}, {s['days_left']} days left" if s["expires_at"] else "with no end date"
        return "warn" if s["status"] == "expiring" else "ok", f"{name}, {till}. {people}."
    why = {"expired": "has ended", "invalid": "is not valid any more", "check_required": "could not be checked online for 14 days", "clock_unverified": "waits: this computer's clock looks wrong"}
    return "bad", f"{name or 'The licence'} {why.get(s['status'], 'needs attention')}, so changes are paused. Open LARIS, then Licence."


def rows() -> list[dict]:
    out = []
    with db.tx("owner", "system:doctor", tenant=db.ALL_TENANTS) as c:
        if w := c.execute(Path(__file__).with_name("whose.sql").read_text(encoding="utf-8")).fetchone():
            out.append(row("ok", "Belongs to", next(iter(w.values()))["text"], "Owner"))
        tenants = c.execute("select id, coalesce(display_name, name) name from tenants order by name, id").fetchall()
        for t in tenants[:5]:
            s = lic.status(c, t["id"])
            out.append(row(*(lambda x: (x[0], "Licence" if len(tenants) == 1 else f"Licence, {t['name']}", x[1]))(licence(s))))
            if s["link"] and s["link"]["days_left"] < lic.LINK_GRACE_DAYS:
                out.append(row("warn", "Licence check", f"The LARIS licence service did not answer lately. LARIS works on for {s['link']['days_left']} more days without it.", "Health"))
        out.append(row("ok", "Database", size(c.execute("select pg_database_size(current_database()) n").fetchone()["n"]) + (f", {len(tenants)} businesses" if len(tenants) > 1 else "")))
    if (b := backup_state.assess()) is not None:
        run = backup_state._json(backup_state.Path(os.environ["BACKUP_DIR"]) / ".last-run.json") or {}
        last = f"Last one {day(run['at'], True)}. " if run.get("at") and run.get("ok") else ""
        text = {"backup_offsite_off": "They stay on this computer only: if it breaks, they are lost with it."}.get(b["code"], b["message"])
        out.append(row(b["level"], "Backups", last + text, "" if b["level"] == "ok" else "Backups"))
    return out


if __name__ == "__main__":
    found = rows()
    print(json.dumps(found) if "--json" in sys.argv else "\n".join(f"{r['name']}: {r['text']}" for r in found))
