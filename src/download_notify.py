"""Two lists of email addresses, by topic. status: told when LARIS has an outage and when it is over (src/statuspage.py), until they take the address off.
mac: the waiting list of /download: an address counts only after its owner presses the link we send, gets one email once a Mac build is on this
server, and is deleted then. Never confirmed = deleted after 7 days."""
import logging
import re
from uuid import UUID

from . import db, downloadpage, mailer

log = logging.getLogger("laris")
EMAIL = re.compile(r"^[^@\s<>\"',;]{1,64}@[^@\s<>\"',;]+\.[^@\s<>\"',;.]{2,}$")
MAX_STATUS = 1000  # addresses on the outage list
BATCH = 50  # emails per scheduler run (every 15 minutes)


def on() -> bool:
    return mailer.enabled() and bool(mailer.base_url())


def clean(email: str) -> str | None:
    email = email.strip().lower()
    return email if len(email) <= 254 and EMAIL.match(email) else None


def _tx():
    return db.tx("owner", "download-notify", tenant=db.ALL_TENANTS, main=True)


def link(row_id) -> str:
    return f"{mailer.base_url()}/download/notify/{row_id}"


def subscribe(email: str, topic: str = "mac") -> str | None:
    """The link to email, or None when this address is already confirmed (nothing more to send)."""
    with _tx() as c:
        if topic == "status" and c.execute("select count(*) n from download_notify where topic='status'").fetchone()["n"] >= MAX_STATUS:
            return None
        row = c.execute("""insert into download_notify(email, topic) values (%s,%s)
                           on conflict (email, topic) do update set created_at = now() where download_notify.confirmed_at is null returning id""", (email, topic)).fetchone()
    return link(row["id"]) if row else None


def _id(token: str) -> UUID | None:
    try:
        return UUID(token)
    except ValueError:
        return None


def state(token: str) -> str | None:
    """'waiting' | 'confirmed' | None (unknown, removed or expired)."""
    with _tx() as c:
        row = c.execute("select confirmed_at from download_notify where id=%s", (_id(token),)).fetchone()
    return row and ("confirmed" if row["confirmed_at"] else "waiting")


def topic(token: str) -> str:
    with _tx() as c:
        row = c.execute("select topic from download_notify where id=%s", (_id(token),)).fetchone()
    return row["topic"] if row else "mac"


def confirm(token: str) -> bool:
    with _tx() as c:
        return c.execute("update download_notify set confirmed_at = coalesce(confirmed_at, now()) where id=%s", (_id(token),)).rowcount == 1


def remove(token: str) -> None:
    with _tx() as c:
        c.execute("delete from download_notify where id=%s", (_id(token),))


def leave(email: str) -> bool:
    """Off the outage list, asked for on the status page. True when the address was on it."""
    with _tx() as c:
        return c.execute("delete from download_notify where email=%s and topic='status'", (email,)).rowcount > 0


def run() -> int:
    """Scheduler: drop the unconfirmed, and once this server holds a Mac build send each person their one email. Returns how many were sent."""
    with _tx() as c:
        c.execute("delete from download_notify where confirmed_at is null and created_at < now() - interval '7 days'")
        ready = on() and any(downloadpage.kind(f["name"]) == "mac" for f in (downloadpage.manifest() or {}).get("files", []))
        rows = c.execute("select id, email from download_notify where confirmed_at is not null and topic='mac' order by confirmed_at limit %s", (BATCH,)).fetchall() if ready else []
    sent = 0
    for r in rows:  # one at a time: a stop halfway neither loses nor repeats more than one
        if mailer.send(r["email"], *mailer.mac_ready_mail(f"{mailer.base_url()}/download?os=mac"), category="download"):
            remove(str(r["id"]))
            sent += 1
    return sent


def safe_run() -> None:
    try:
        if n := run():
            log.info("downloads: told %d people about the Mac version", n)
    except Exception as e:
        log.warning("downloads: Mac notices failed (%s)", type(e).__name__)
