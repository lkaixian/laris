"""Web push alerts for the events that already notify a business: a new enquiry, an accepted quote, a payment. Text carries no price and no phone number.
Never raises and never holds up the request: the recipients are read on a connection of its own, the sending happens in a thread. Nothing here calls a model."""
import logging
from datetime import datetime, timezone

from . import db, fcm, perms, stores, webpush

log = logging.getLogger("laris")
SEND_FOR = {"enquiry": "manage_contacts", "quote_accepted": "manage_contacts", "payment": "view_revenue", "payment_claim": "record_payments", "mail_failed": "manage_contacts", "form_busy": "manage_contacts", "voice_full": "manage_contacts"}  # who may be told: an alert is data too


def first_name(name: str | None) -> str:
    return ((name or "").strip().split() or [""])[0][:30]


def _label(ua: str) -> str:
    """A short device label from the User-Agent; the header itself is never stored."""
    u = ua or ""
    os_ = next((n for k, n in (("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Windows", "Windows"), ("Mac OS", "Mac"), ("Linux", "Linux")) if k in u), "device")
    br = next((n for k, n in (("Edg/", "Edge"), ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari")) if k in u), "Browser")
    return f"{br} on {os_}"


PHONE = {"enquiry": "A customer is waiting for an answer.", "quote_accepted": "A customer accepted a quote.", "payment": "A payment was recorded.",
         "payment_claim": "A customer says they have paid. Check your account.",
         "mail_failed": "An email to a customer did not arrive.",
         "form_busy": "Your forms have taken as many answers as your plan allows in a day.",
         "voice_full": "This month's voice note minutes are used up. Customers are asked to type instead."}  # no names, no amounts


def recipients(c, tenant_id, event: str) -> list[dict]:
    return _allowed(event, c.execute("""select s.id, s.endpoint, s.p256dh, s.auth, u.role, r.permissions
                        from push_subscriptions s join users u on u.id = s.user_id and u.active
                        left join roles r on r.id = u.role_id where s.tenant_id = %s""", (tenant_id,)).fetchall())


def phones(c, tenant_id, event: str) -> list[dict]:
    """Phones that sign in to this business (not those that only approve sign-ins) of people who may know."""
    rows = _allowed(event, c.execute("""select d.id, d.push_token, u.role, r.permissions from app_devices d join users u on u.id = d.user_id and u.active
                                        left join roles r on r.id = u.role_id where d.tenant_id = %s and d.signs_in and d.push_token is not null""", (tenant_id,)).fetchall())
    return list({x["push_token"]: x for x in rows}.values())  # two people of this business on one phone: it rings once


def _allowed(event: str, rows: list[dict]) -> list[dict]:
    need, out = SEND_FOR[event], []
    for x in rows:
        got = perms.ALL if x["role"] == "owner" else perms.grant(x["permissions"]) if x["role"] == "staff" else perms.DEFAULT_STAFF
        if need in got:
            out.append(x)
    return out


def _deliver(tenant_id, subs, payload):
    gone, ok = [], []
    for s in subs:
        try:
            code = webpush.send(s, payload)
        except Exception as e:  # the push service is down, or the key is wrong: try again at the next event
            log.warning("push send failed: %s", type(e).__name__)
            continue
        (gone if code in (404, 410) else ok if 200 <= code < 300 else []).append(s["id"])
    try:
        with db.tx("owner", "system:push", tenant=tenant_id) as c:
            if gone:
                c.execute("delete from push_subscriptions where id = any(%s) and tenant_id = %s", (gone, tenant_id))
            if ok:
                c.execute("update push_subscriptions set last_ok_at = %s where id = any(%s) and tenant_id = %s", (datetime.now(timezone.utc), ok, tenant_id))
    except Exception as e:
        log.warning("push bookkeeping failed: %s", type(e).__name__)


def notify_quote(quote_id) -> None:
    try:
        with db.tx("owner", "system:push", tenant=db.ALL_TENANTS) as c:
            q = c.execute("select tenant_id from documents where id = %s", (quote_id,)).fetchone()
        if q:
            notify(q["tenant_id"], "quote_accepted", quote_id=quote_id)
    except Exception as e:
        log.warning("push notify failed: %s", type(e).__name__)


def _to_phones(tenant_id, event: str, rows) -> None:
    gone = [x["id"] for x in rows if fcm.send(x["push_token"], "LARIS", PHONE[event], {"kind": event}, work=True) == "gone"]
    if gone:
        try:
            with db.tx("owner", "system:push", tenant=tenant_id) as c:
                c.execute("update app_devices set push_token = null where id = any(%s)", (gone,))
        except Exception as e:
            log.warning("push bookkeeping failed: %s", type(e).__name__)


def notify(tenant_id, event: str, **info) -> None:
    """event: enquiry (name), quote_accepted (quote_id), payment, payment_claim (job_id), mail_failed (url). Safe to call anywhere, before or after the commit."""
    if fcm.enabled():
        try:
            with db.tx("owner", "system:push", tenant=tenant_id) as c:
                rows = phones(c, tenant_id, event)
            if rows:
                stores.thread(_to_phones, tenant_id, event, rows)
        except Exception as e:
            log.warning("push notify failed: %s", type(e).__name__)
    if not webpush.configured():
        return
    try:
        with db.tx("owner", "system:push", tenant=tenant_id) as c:
            subs = recipients(c, tenant_id, event)
            if not subs:
                return
            if event == "enquiry":
                payload = {"title": "New enquiry", "body": f"From {first_name(info.get('name'))}".strip(), "url": "/#/inbox", "tag": "enquiry"}
            elif event == "quote_accepted":
                q = c.execute("select doc_no from documents where id = %s and tenant_id = %s", (info.get("quote_id"), tenant_id)).fetchone()
                payload = {"title": "Quote accepted", "body": (q or {}).get("doc_no") or "", "url": f"/#/doc/{info.get('quote_id')}", "tag": "quote"}
            elif event == "payment_claim":
                payload = {"title": "A customer says they have paid", "body": "Check your account, then record it.", "url": f"/#/deals/{info.get('job_id')}", "tag": "payment"}
            elif event == "mail_failed":
                payload = {"title": "An email did not arrive", "body": "Check the customer's address, then send it again.", "url": info.get("url") or "/#/", "tag": "mail"}
            elif event == "form_busy":
                payload = {"title": "Your forms are full for today", "body": "They took as many answers as your plan allows in 24 hours.", "url": "/builder", "tag": "form"}
            elif event == "voice_full":
                payload = {"title": "Voice note minutes are used up", "body": "Customers are asked to type instead until the 1st.", "url": "/#/licence", "tag": "voice"}
            else:
                payload = {"title": "Payment received", "body": "", "url": "/#/receivables", "tag": "payment"}
        stores.thread(_deliver, tenant_id, subs, payload)
    except Exception as e:
        log.warning("push notify failed: %s", type(e).__name__)
