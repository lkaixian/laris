"""Public /status: current state, 90 days of history and incidents. Sampled once a minute by the scheduler process.
This runs on the server it reports on: while the server is off nothing is sampled, so the gap is recorded as an outage on the next sample."""
import logging
import os
from datetime import datetime, timedelta

from . import db, health, pipeline, scheduler

log = logging.getLogger("laris")
NAMES = {"application": "Application", "database": "Database", "background": "Background tasks", "backups": "Backups"}
GAP = timedelta(minutes=5)  # longer than a restart or deploy
DAYS = 90
_db_down_since = None


def current(database: bool) -> dict:
    parts = {"application": True, "database": database}
    if os.environ.get("SCHEDULER") == "1":
        st = scheduler.status()
        parts["background"] = not st["errors"] and st["ok"] is not False
    if os.environ.get("BACKUP_DIR", "").strip():
        parts["backups"] = health.backup_stale(None) is None
    return parts


def _add(c, service, day, ok=0, bad=0):
    c.execute("""insert into status_days(service, day, ok, bad) values (%s,%s,%s,%s)
                 on conflict (service, day) do update set ok = status_days.ok + excluded.ok, bad = status_days.bad + excluded.bad""",
              (service, day, ok, bad))


def _outage(c, service, start, end):
    """A past outage nobody could record while it happened."""
    c.execute("insert into status_incidents(service, started_at, resolved_at) values (%s,%s,%s)", (service, start, end))
    at = max(start, end - timedelta(days=DAYS))
    while at < end:
        nxt = min(end, datetime.combine(at.date() + timedelta(days=1), datetime.min.time(), at.tzinfo))
        _add(c, service, at.date(), bad=round((nxt - at).total_seconds() / 60))
        at = nxt


def sample(now: datetime | None = None):
    global _db_down_since
    now = now or datetime.now(pipeline.MY)
    try:
        with db.tx("owner", "system:status", tenant=db.ALL_TENANTS) as c:
            last = c.execute("select at from status_beat").fetchone()
            if _db_down_since:
                _outage(c, "database", _db_down_since, now)
            elif last and now - last["at"] > GAP:
                _outage(c, "application", last["at"].astimezone(pipeline.MY), now)
            for key, ok in current(True).items():
                _add(c, key, now.date(), ok=int(ok), bad=int(not ok))
                if ok:
                    c.execute("update status_incidents set resolved_at=%s where service=%s and resolved_at is null", (now, key))
                else:
                    c.execute("""insert into status_incidents(service, started_at) select %s,%s
                                 where not exists (select 1 from status_incidents where service=%s and resolved_at is null)""", (key, now, key))
            c.execute("insert into status_beat(at) values (%s) on conflict (id) do update set at=excluded.at", (now,))
            c.execute("delete from status_days where day < %s", (now.date() - timedelta(days=DAYS),))
            c.execute("delete from status_incidents where resolved_at < %s", (now - timedelta(days=DAYS),))
        _db_down_since = None
    except Exception as e:
        _db_down_since = _db_down_since or now
        log.warning("status sample failed (%s)", type(e).__name__)


PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="60"><title>LARIS status</title>
<style>
:root{{color-scheme:light dark;--ok:#2e9e5b;--part:#d99a00;--bad:#d64545;--none:#8884}}
body{{font:16px/1.5 system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem}}
.banner{{padding:.8rem 1rem;border-radius:8px;color:#fff;font-weight:600}}
.card{{border:1px solid #8884;border-radius:8px;padding:.8rem 1rem;margin:.8rem 0}}
.head,.foot{{display:flex;justify-content:space-between;gap:1rem}}.foot{{font-size:.8rem;opacity:.7}}
.bars{{display:flex;gap:1px;height:34px;margin:.5rem 0 .2rem}}.bars i{{flex:1;border-radius:1px}}
.ok{{background:var(--ok)}}.part{{background:var(--part)}}.bad{{background:var(--bad)}}.none{{background:var(--none)}}
</style>
<h1>LARIS status</h1><div class="banner {tone}">{banner}</div>
{services}
<h2>Current incidents</h2>{now}
<h2>Past incidents, 90 days</h2>{past}
<p class="foot">Checked {at} (Malaysia time). This page reloads every minute. It runs on the same server as LARIS: if it does not load, LARIS is down.</p></html>"""


def _when(t):
    return t.astimezone(pipeline.MY).strftime("%d/%m/%Y %H:%M")


def _incident(i):
    name = NAMES.get(i["service"], i["service"])
    if not i["resolved_at"]:
        return f"<div class='card'><b>{name}: problem</b><br>Since {_when(i['started_at'])}</div>"
    mins = max(1, round((i["resolved_at"] - i["started_at"]).total_seconds() / 60))
    return f"<div class='card'><b>{name}: resolved</b><br>{_when(i['started_at'])} to {_when(i['resolved_at'])} ({mins} min)</div>"


def render() -> str:
    days, incidents, database = {}, [], True
    try:
        with db.tx("staff", "", timeout=3, tenant=db.ALL_TENANTS) as c:
            for r in c.execute("select service, day, ok, bad from status_days").fetchall():
                days[(r["service"], r["day"])] = (r["ok"], r["bad"])
            incidents = c.execute("select service, started_at, resolved_at from status_incidents order by started_at desc limit 50").fetchall()
    except Exception as e:
        log.warning("status page: database unreachable (%s)", type(e).__name__)
        database = False
    parts = current(database)
    now = datetime.now(pipeline.MY)
    cards = []
    for key, up in parts.items():
        bars, ok_all, bad_all = [], 0, 0
        for n in range(DAYS - 1, -1, -1):
            day = now.date() - timedelta(days=n)
            ok, bad = days.get((key, day), (0, 0))
            ok_all, bad_all = ok_all + ok, bad_all + bad
            tone = "none" if not ok + bad else "ok" if not bad else "part" if bad / (ok + bad) < 0.05 else "bad"
            note = "no data" if tone == "none" else "no problems" if not bad else f"{bad} min of problems"
            bars.append(f"<i class='{tone}' title='{day:%d/%m/%Y}: {note}'></i>")
        pct = f"{100 * ok_all / (ok_all + bad_all):.2f}% uptime" if ok_all + bad_all else "no history yet"
        cards.append(f"<div class='card'><div class='head'><b>{NAMES[key]}</b><span>{'Working' if up else 'Problem'}</span></div>"
                     f"<div class='bars'>{''.join(bars)}</div><div class='foot'><span>90 days ago</span><span>{pct}</span><span>Today</span></div></div>")
    broken = [k for k, up in parts.items() if not up]
    open_now = [_incident(i) for i in incidents if not i["resolved_at"]]
    past = [_incident(i) for i in incidents if i["resolved_at"]]
    return PAGE.format(tone="bad" if broken else "ok", banner="Some services have a problem" if broken else "All services are working",
                       services="".join(cards), now="".join(open_now) or "<p>No current incidents.</p>",
                       past="".join(past) or "<p>No incidents recorded.</p>", at=_when(now))
