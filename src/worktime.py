"""Opening hours: is it open now, and how many open minutes has somebody waited? Also what the LARIS team promises on its own help desk."""
from datetime import date, datetime, time, timedelta

from . import pipeline

# Our promise. The support page, the emails, the desk and the alarm all read it here. Public holidays are not known: the alarm then only comes early.
SUPPORT = {"open": "09:00", "close": "18:00", "days": [1, 2, 3, 4, 5]}  # Malaysia time; Monday = 1
REPLY_DAYS, PRIORITY_HOURS = 1, 4  # changed the days above? The emails say "Monday to Friday" in words: src/ticket_mail.py, "soon" and "first"
DAY = 9 * 60  # working minutes in one of our days
MOST = timedelta(days=60)  # looks back no further


def _spans(first: date, last: date, hours: dict):
    """The open hours that begin on these days. hours: open and close as HH:MM, days as ISO weekdays; a close at or before the open is on the next day."""
    start, end = time.fromisoformat(hours["open"]), time.fromisoformat(hours["close"])
    for n in range((last - first).days + 1):
        day = first + timedelta(days=n)
        if day.isoweekday() in hours["days"]:
            yield datetime.combine(day, start, pipeline.MY), datetime.combine(day + timedelta(days=end <= start), end, pipeline.MY)


def is_open(now: datetime, hours: dict) -> bool:
    today = now.astimezone(pipeline.MY).date()
    return any(x <= now < y for x, y in _spans(today - timedelta(days=1), today, hours))


def minutes(a: datetime, b: datetime, hours: dict) -> int:
    """How many minutes between a and b were open."""
    a, b = max(a, b - MOST).astimezone(pipeline.MY), b.astimezone(pipeline.MY)
    return int(sum((max(timedelta(), min(b, y) - max(a, x)) for x, y in _spans(a.date() - timedelta(days=1), b.date(), hours)), timedelta()).total_seconds() // 60)


def promised(priority: bool) -> int:
    """Working minutes in which a report gets its answer."""
    return PRIORITY_HOURS * 60 if priority else REPLY_DAYS * DAY
