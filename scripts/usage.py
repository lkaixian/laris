"""What takes the space on an own server, for the Usage page of the LARIS Enterprise window and `laris usage`. Sizes and dates only, never what is in a record.
The tools (enterprise/win.py, laris.ps1, laris.sh) measure what is outside the database and hand it over: --part program=BYTES --part backups=BYTES --free BYTES --total BYTES."""
import argparse
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scripts import limits  # noqa: E402
from src import backup_state, db, watch  # noqa: E402
from src.api.storage import measure  # noqa: E402

DATA = {"files": "Photos and files", "records": "Quotes, orders, customers and other records", "chats": "Customer messages", "history": "Activity log"}
PART = {"program": "Program", "database": "Database", "backups": "Backups on this computer", "logs": "Logs and the rest"}


def size(n: int) -> str:
    return f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.0f} MB" if n >= 1024 ** 2 else f"{n / 1024:.0f} KB"


def usage(parts: dict[str, int], free: int, total: int) -> dict:
    data, rows = dict.fromkeys(DATA, 0), 0
    with db.tx("owner", "system:doctor", tenant=db.ALL_TENANTS) as c:
        parts["database"] = c.execute("select pg_database_size(current_database()) n").fetchone()["n"]
        ids = [t["id"] for t in c.execute("select id from tenants").fetchall()]
        w = watch.row(c)
    for tid in ids:
        with db.tx("owner", "system:doctor", tenant=tid) as c:
            m = measure(c, tid)
        rows += m["rows"]
        for k in data:
            data[k] += m["parts"][k]
    return {"disk": [{"key": k, "name": PART[k], "bytes": parts.get(k, 0)} for k in PART], "free": free, "total": total, "rows": rows,
            "data": [{"key": k, "name": DATA[k], "bytes": data[k]} for k in DATA], "places": backup_state.places(), "limits": limits.view(w, watch.machine())}


def day(iso: str) -> str:
    return f"{datetime.fromisoformat(iso).astimezone():%d %b %Y, %H:%M}"


def words(u: dict) -> list[str]:
    out = [f"LARIS uses {size(sum(x['bytes'] for x in u['disk']))} on this computer" + (f"; {size(u['free'])} of {size(u['total'])} is free." if u["total"] else ".")]
    out += [f"  {x['name']:<28} {size(x['bytes']):>9}" for x in u["disk"]]
    out.append(f"In the database ({u['rows']:,} records):")
    out += [f"  {x['name']:<46} {size(x['bytes']):>9}" for x in u["data"]]
    if u["places"]:
        out.append("Backup places:")
    for p in u["places"]:
        out.append(f"  {p['name']}: " + (f"{size(p['bytes'])}" + (f" of {size(p['limit'])}" if p.get("limit") else "") + f" in {p['copies']} copies" if p.get("copies") else "no copy yet")
                   + (f", last {day(p['last_ok'])}" if p.get("last_ok") else "") + (f", next {day(p['next'])}" if p.get("next") else ", paused") + (f". PROBLEM: {p.get('error')}" if p.get("ok") is False else ""))
    return out + ["Limits and alerts:"] + ["  " + x for x in limits.words(u["limits"])]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--part", action="append", default=[])
    a.add_argument("--free", type=int, default=0)
    a.add_argument("--total", type=int, default=0)
    a.add_argument("--json", action="store_true")
    a = a.parse_args()
    u = usage({k: int(v or 0) for k, v in (p.split("=", 1) for p in a.part)}, a.free, a.total)
    print(json.dumps(u) if a.json else "\n".join(words(u)))
