"""Opening hours: is it open now, and how many open minutes has somebody waited? Also what the LARIS team promises on its own help desk."""
from datetime import date, datetime, time, timedelta, timezone

from . import db

# Our promise. The support page, the emails, the desk and the alarm all read it here. Public holidays are not known: the alarm then only comes early.
SUPPORT = {"open": "09:00", "close": "18:00", "days": [1, 2, 3, 4, 5]}  # Malaysia time; Monday = 1
REPLY_DAYS, PRIORITY_HOURS = 1, 4  # changed the days above? The emails say "Monday to Friday" in words: src/ticket_mail.py, "soon" and "first"
DAY = 9 * 60  # working minutes in one of our days
MOST = timedelta(days=60)  # looks back no further


def week_of(start: str, end: str, days: list[int]) -> list:
    """The same hours on these days (Monday = 1)."""
    return [[[start, end]] if n in days else [] for n in range(1, 8)]


ALWAYS = week_of("00:00", "00:00", range(1, 8))
# our own days off, for example {"from": "2027-02-06", "to": "2027-02-10"}: they do not count as working time
SUPPORT |= {"week": week_of(SUPPORT["open"], SUPPORT["close"], SUPPORT["days"]), "holidays": []}


def holiday(day: date, hours: dict) -> dict | None:
    return next((h for h in hours["holidays"] if h["from"] <= day.isoformat() <= h["to"]), None)


def _clock(hours: dict):
    return hours.get("zone") or db.HOME


def _spans(first: date, last: date, hours: dict):
    """The open hours that begin on these days, never overlapping. hours: week = seven days from Monday, each a list of [open, close] as HH:MM (a close at or before
    the open is on the next day, so 00:00 to 00:00 is the whole day); holidays = [{from, to}], both dates included; zone = whose clock, LARIS's own when there is none."""
    done, here = None, _clock(hours)
    for n in range((last - first).days + 1):
        day = first + timedelta(days=n)
        for a, b in [] if holiday(day, hours) else sorted(hours["week"][day.weekday()]):
            x = datetime.combine(day, time.fromisoformat(a), here).astimezone(timezone.utc)
            y = datetime.combine(day + timedelta(days=b <= a), time.fromisoformat(b), here).astimezone(timezone.utc)
            x = max(x, done) if done else x
            if x < y:
                yield x, y
                done = y


def is_open(now: datetime, hours: dict) -> bool:
    today = now.astimezone(_clock(hours)).date()
    return any(x <= now < y for x, y in _spans(today - timedelta(days=1), today, hours))


def minutes(a: datetime, b: datetime, hours: dict) -> int:
    """How many minutes between a and b were open."""
    a, b = max(a, b - MOST).astimezone(_clock(hours)), b.astimezone(_clock(hours))
    return int(sum((max(timedelta(), min(b, y) - max(a, x)) for x, y in _spans(a.date() - timedelta(days=1), b.date(), hours)), timedelta()).total_seconds() // 60)


def promised(priority: bool) -> int:
    """Working minutes in which a report gets its answer."""
    return PRIORITY_HOURS * 60 if priority else REPLY_DAYS * DAY
