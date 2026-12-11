"""An iCalendar (RFC 5545) feed of all-day events. Pure: events in, text out."""
from datetime import date, datetime, timedelta, timezone


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _fold(line: str) -> str:
    """Lines are at most 75 octets: 18 characters of up to 4 bytes each is always safe, continuation lines start with a space."""
    if len(line.encode()) <= 75:
        return line
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode()) > 74:
            out.append(cur)
            cur = ""
        cur += ch
    return "\r\n ".join(out + [cur])


def calendar(name: str, events: list[tuple[str, date, str]]) -> str:
    """events: (uid, day, title)."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//LARIS//EN", "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{_esc(name)}"]
    for uid, day, title in events:
        lines += ["BEGIN:VEVENT", f"UID:{uid}@laris", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
                  f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}", f"SUMMARY:{_esc(title)}", "END:VEVENT"]
    return "\r\n".join(_fold(x) for x in lines + ["END:VCALENDAR"]) + "\r\n"
