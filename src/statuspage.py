"""Public /status: current state, 90 days of history and incidents. Sampled once a minute by the scheduler process.
This runs on the server it reports on: while the server is off nothing is sampled, so the gap is recorded as an outage on the next sample."""
import html
import logging
import os
from collections import deque
from datetime import datetime, timedelta

from . import ai_services, backup_state, db, download_notify, mailer, pipeline, scheduler
from .sitepage import shell

log = logging.getLogger("laris")
NAMES = {"application": "Application", "database": "Database", "ai": "AI features", "background": "Background tasks", "backups": "Backups"}
WHAT = {"application": "The website and the API", "database": "Where records are kept", "ai": "Reading messages, photos and documents, and answering questions", "background": "Reminders, follow-ups and scheduled messages",
        "backups": "Daily copy of the database"}
GAP = timedelta(minutes=5)  # longer than a restart or deploy
DAYS = 90
# What an incident is called: something that stopped, or something that works but fails too often.
DOWN = {"application": "LARIS could not be reached", "database": "Records could not be reached", "background": "Reminders and scheduled messages delayed", "backups": "Daily backup did not finish"}
ERRORS = {"application": "Elevated error rate on the website and API", "ai": "Elevated error rate in AI features"}
_db_down_since = None
_now, _minutes, _elevated = [0, 0], deque(maxlen=5), set()  # requests and failed ones in this minute; the last five minutes; what fails too often now


def count(path: str, code: int) -> None:
    """One answer of the API (src/app.py). Only how many, and how many were our fault (5xx): never whose."""
    if path.startswith("/api/"):
        _now[0] += 1
        _now[1] += code >= 500


def _look(c) -> None:
    """Too many failures? The API: 5 or more in five minutes, and one in twenty. The AI: 3 or more in fifteen minutes, and three in ten."""
    global _now
    _minutes.append(_now)
    _now = [0, 0]
    n, bad = (sum(x[i] for x in _minutes) for i in (0, 1))
    a = c.execute("select count(*) n, count(*) filter (where not ok) bad from ai_calls where kind <> 'mcp' and at > now() - interval '15 minutes'").fetchone()
    _elevated.clear()
    _elevated.update(k for k, on in (("application", bad >= 5 and bad * 20 >= n), ("ai", a["bad"] >= 3 and a["bad"] * 10 >= a["n"] * 3)) if on)


def current(database: bool) -> dict:
    """True working, "warn" working but not safe enough (amber), "errors" working but failing too often (amber, and an incident), False broken."""
    parts = {"application": "errors" if "application" in _elevated else True, "database": database}
    if ai_services.listed():
        parts["ai"] = "errors" if "ai" in _elevated else True
    if os.environ.get("SCHEDULER") == "1":
        st = scheduler.status()
        parts["background"] = not st["errors"] and st["ok"] is not False
    if st := backup_state.assess():
        parts["backups"] = {"ok": True, "warn": "warn", "bad": False}[st["level"]]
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
        with db.tx("owner", "system:status", tenant=db.ALL_TENANTS, main=True) as c:
            last = c.execute("select at from status_beat").fetchone()
            if _db_down_since:
                _outage(c, "database", _db_down_since, now)
            elif last and now - last["at"] > GAP:
                _outage(c, "application", last["at"].astimezone(pipeline.MY), now)
            _look(c)
            for key, state in current(True).items():
                kind = {"errors": "errors", False: "down"}.get(state)
                ok = state is not False  # amber still counts as up: it is a warning, not an outage
                _add(c, key, now.date(), ok=int(ok), bad=int(not ok))
                if not kind:
                    c.execute("update status_incidents set resolved_at=%s where service=%s and resolved_at is null", (now, key))
                else:
                    c.execute("update status_incidents set kind='down' where service=%s and resolved_at is null and %s='down'", (key, kind))  # it got worse
                    c.execute("""insert into status_incidents(service, started_at, kind) select %s,%s,%s
                                 where not exists (select 1 from status_incidents where service=%s and resolved_at is null)""", (key, now, kind, key))
            c.execute("insert into status_beat(at) values (%s) on conflict (id) do update set at=excluded.at", (now,))
            c.execute("delete from status_days where day < %s", (now.date() - timedelta(days=DAYS),))
            c.execute("delete from status_incidents where resolved_at < %s", (now - timedelta(days=DAYS),))
        _db_down_since = None
    except Exception as e:
        _db_down_since = _db_down_since or now
        log.warning("status sample failed (%s)", type(e).__name__)


SETTLE = timedelta(minutes=5)  # shorter troubles are on the page only
MAX_DAY = 10  # new outages told in a day: something that comes and goes must not fill an inbox
_told = deque(maxlen=MAX_DAY)


def tell(now: datetime | None = None) -> int:
    """Emails the people who asked (and our own team) about an outage of five minutes or more, and again when it is over. Returns how many outages were written about.
    While the whole server is off nothing can be sent from here: that needs a watcher elsewhere (docs/deploy.md); people then hear about it once it is back.
    ponytail: marked as told before sending, so a restart halfway loses mails instead of repeating them."""
    if not download_notify.on():
        return 0
    now, out = now or datetime.now(pipeline.MY), []
    with download_notify._tx() as c:
        for i in c.execute("""select * from status_incidents where started_at > %s and ((told_at is null and coalesce(resolved_at, %s) - started_at >= %s)
                              or (told_at is not null and end_told_at is null and resolved_at is not null)) order by started_at for update""", (now - timedelta(days=2), now, SETTLE)).fetchall():
            if i["told_at"] is None:
                while _told and now - _told[0] > timedelta(days=1):
                    _told.popleft()
                quiet = len(_told) >= MAX_DAY
                if not quiet:
                    _told.append(now)
            else:
                quiet = False
            c.execute("update status_incidents set told_at=coalesce(told_at, %s), end_told_at=%s where service=%s and started_at=%s",
                      (now, now if i["resolved_at"] or quiet else None, i["service"], i["started_at"]))
            if not quiet:
                out.append(i)
        people = c.execute("select id, email from download_notify where topic='status' and confirmed_at is not null order by confirmed_at").fetchall() if out else []
    team = os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()
    for i in out:
        to = [] if i["service"] == "backups" else [(p["email"], download_notify.link(p["id"])) for p in people]  # a late backup stops nobody's work
        for email, off in to + ([(team, None)] if team and team not in [e for e, _ in to] else []):
            mailer.send(email, *mailer.status_mail(_what(i), _when(i["started_at"]), _when(i["resolved_at"]) if i["resolved_at"] else None, off), category="status")
    return len(out)


def safe_tell():
    try:
        with db.within(None):
            tell()
    except Exception as e:
        log.warning("status: outage emails failed (%s)", type(e).__name__)


CSS = """.banner{display:flex;flex-wrap:wrap;gap:.2rem 1rem;justify-content:space-between;align-items:center;padding:1rem 1.2rem;border-radius:12px;color:#fff;font-weight:600;font-size:1.15rem}
.banner small{font-weight:400;font-size:.85rem}.banner.ok{background:#1f7a4a}.banner.bad{background:#b3382f}.banner.part{background:#8a5a00}
.card{border:1px solid var(--line);border-radius:18px;background:var(--card);box-shadow:0 6px 18px rgb(22 35 29/.06);padding:.8rem 1rem;margin:.8rem 0}.head,.days{display:flex;justify-content:space-between;align-items:center;gap:1rem}.head .meta{display:block}
.days{font-size:.8rem;color:var(--muted)}.pill{border-radius:99px;padding:.1rem .7rem;font-size:.85rem;font-weight:700;white-space:nowrap;background:#e2f3e9;color:#14603a}.pill.down{background:#fbe5e3;color:#97271f}.pill.warn{background:#fff1cc;color:#7a5200}.note{display:block;margin-top:.5rem;font-size:.9rem;color:#7a5200}
.bars{display:flex;gap:1px;height:34px;margin:.6rem 0 .2rem}.bars i,.key i{flex:1;border-radius:2px}
.key{display:flex;flex-wrap:wrap;gap:.3rem 1.1rem;font-size:.85rem;color:var(--muted)}.key i{display:inline-block;width:.7rem;height:.7rem;margin-right:.35rem}
.bars .ok,.key .ok{background:#2e9e5b}.part{background:#d99a00}.bars .bad,.key .bad{background:#d64545}.none{background:#8883}"""


def _when(t):
    return t.astimezone(pipeline.MY).strftime("%d/%m/%Y %H:%M")


def _what(i) -> str:
    return (ERRORS if i["kind"] == "errors" else DOWN).get(i["service"]) or f"{NAMES.get(i['service'], i['service'])}: problem"


def _lasted(mins: int) -> str:
    return f"{mins} min" if mins < 60 else f"{mins // 60} h {mins % 60} min" if mins < 2880 else f"{mins // 1440} days {mins % 1440 // 60} h"


def _incident(i):
    what = _what(i)
    if not i["resolved_at"]:
        return f"<div class='card'><b>{what}</b><br>Since {_when(i['started_at'])}. We are looking into it.</div>"
    mins = max(1, round((i["resolved_at"] - i["started_at"]).total_seconds() / 60))
    return f"<div class='card'><b>{what}</b><br><span class='meta'>Resolved. {_when(i['started_at'])} to {_when(i['resolved_at'])} ({_lasted(mins)})</span></div>"


def reason(key, up) -> str:
    """The one-line reason under a card that is amber or red (backups only today). The text comes from src/backup_state.py and holds no secret."""
    st = backup_state.assess() if key == "backups" and up != True else None  # noqa: E712
    return f"<span class='note'>{html.escape(st['message'])}</span>" if st else ""


def render() -> str:
    days, incidents, database = {}, [], True
    try:
        with db.tx("staff", "", timeout=3, tenant=db.ALL_TENANTS, main=True) as c:
            for r in c.execute("select service, day, ok, bad from status_days").fetchall():
                days[(r["service"], r["day"])] = (r["ok"], r["bad"])
            incidents = c.execute("select service, started_at, resolved_at, kind from status_incidents order by started_at desc limit 50").fetchall()
    except Exception as e:
        log.warning("status page: database unreachable (%s)", type(e).__name__)
        database = False
    parts = current(database)
    now = datetime.now(pipeline.MY)
    hit = lambda key, day: any(i["service"] == key and i["started_at"].astimezone(pipeline.MY).date() <= day <= (i["resolved_at"] or now).astimezone(pipeline.MY).date() for i in incidents)  # noqa: E731
    cards = []
    for key, up in parts.items():
        bars, ok_all, bad_all, recorded = [], 0, 0, 0
        for n in range(DAYS - 1, -1, -1):
            day = now.date() - timedelta(days=n)
            ok, bad = days.get((key, day), (0, 0))
            ok_all, bad_all, recorded = ok_all + ok, bad_all + bad, recorded + bool(ok + bad)
            tone = "none" if not ok + bad else ("part" if hit(key, day) else "ok") if not bad else "part" if bad / (ok + bad) < 0.05 else "bad"
            note = "no data" if tone == "none" else ("many errors for a while" if tone == "part" else "no problems") if not bad else f"{bad} min of problems"
            bars.append(f"<i class='{tone}' title='{day:%d/%m/%Y}: {note}'></i>")
        # say how much history the percentage rests on: "100%" from two days is not "100% for 90 days"
        pct = f"{100 * ok_all / (ok_all + bad_all):.2f}% uptime over {recorded} day{'s' if recorded != 1 else ''}" if recorded else "no history yet"
        cards.append(f"<div class='card'><div class='head'><span><b>{NAMES[key]}</b><span class='meta'>{WHAT[key]}</span></span>"
                     f"<span class='pill{' warn' if up in ('warn', 'errors') else '' if up else ' down'}'>{'&#9888; Attention' if up == 'warn' else '&#9888; Many errors' if up == 'errors' else '&#10003; Working' if up else '&#9888; Problem'}</span></div>{reason(key, up)}"
                     f"<div class='bars' role='img' aria-label='{NAMES[key]}: {pct}'>{''.join(bars)}</div><div class='days'><span>90 days ago</span><span>{pct}</span><span>Today</span></div></div>")
    broken = [k for k, up in parts.items() if up is False]
    slow = [ERRORS[k] for k, up in parts.items() if up == "errors"]
    open_now = [_incident(i) for i in incidents if not i["resolved_at"]]
    past = [_incident(i) for i in incidents if i["resolved_at"]]
    body = (f'<h1>LARIS status</h1><div class="banner {"bad" if broken else "part" if slow else "ok"}">'
            f'<span>{"Some services have a problem" if broken else slow[0] if slow else "All services are working"}</span><small>Checked {_when(now)} (Malaysia time)</small></div>{"".join(cards)}'
            '<p class="key"><span><i class="ok"></i>No problems</span><span><i class="part"></i>Short problem</span><span><i class="bad"></i>Outage</span><span><i class="none"></i>No data</span></p>'
            + ('<p><a class="chip" href="/status/notify">Email me when something breaks</a> <a class="chip" href="/status/notify/stop">Stop these emails</a></p>' if download_notify.on() else "") +
            f'<h2>Current incidents</h2>{"".join(open_now) or "<p>No current incidents.</p>"}'
            f'<h2>Past incidents, 90 days</h2>{"".join(past) or "<p>No incidents recorded.</p>"}'
            f'<p class="meta">This page reloads every minute. It runs on the same server as LARIS: if it does not load, LARIS is down.</p>')
    return shell("LARIS status", body, head='<meta http-equiv="refresh" content="60">', css=CSS, path="/status")
