"""What became of an email a customer was sent. Mailtrap posts here when an address refuses one (docs.mailtrap.io, Webhooks); the order or the quote then says so.
MAILTRAP_WEBHOOK_SECRET is the secret Mailtrap shows for the webhook; without it this address does not exist.
Each email carries only a reference to its paper (mailer.send, about=): no name and no address is read or kept here."""
import hashlib
import hmac
import json
import logging
import os
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse
from starlette.concurrency import run_in_threadpool

from .. import db, push, stores

log = logging.getLogger("laris")
r = APIRouter()
FAILED = ("bounce", "reject", "suspension")  # a soft bounce is tried again by Mailtrap itself
NOT_DELIVERED = "[not delivered]"  # the web and the apps show it in the reader's language


@r.post("/webhooks/mail")
async def mail_events(request: Request):
    secret = os.environ.get("MAILTRAP_WEBHOOK_SECRET", "").strip()
    raw = await request.body()
    if not secret:
        return PlainTextResponse("Not Found", 404)
    if not hmac.compare_digest(hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest().encode(), request.headers.get("mailtrap-signature", "").strip().lower().encode()):
        return PlainTextResponse("bad signature", 401)
    try:
        events = json.loads(raw)["events"]
        events = [x for x in events if isinstance(x, dict) and x.get("event") in FAILED]
    except (ValueError, KeyError, TypeError):
        return PlainTextResponse("not understood", 400)
    for x in events:
        await run_in_threadpool(_failed, x)
    return PlainTextResponse("ok")


def _failed(x: dict) -> None:
    about = x["custom_variables"].get("about") if isinstance(x.get("custom_variables"), dict) else None
    try:
        slug, kind, ref = str(about).split("/")
        ref = UUID(ref)
    except ValueError:  # a sign-in code or another email that belongs to no paper
        return
    store = stores.get(slug) if slug else None
    if slug and not store:
        return
    at = datetime.fromtimestamp(x["timestamp"], timezone.utc) if isinstance(x.get("timestamp"), (int, float)) else datetime.now(timezone.utc)
    eid = "mail:" + str(x.get("event_id") or f"{x.get('message_id')}:{x['event']}")[:120]
    with db.within(store):
        with db.tx("owner", "system:mail", tenant=db.ALL_TENANTS) as c:
            if kind == "order":  # dated by the event: a later send that worked stays the newest
                row = c.execute("""insert into deal_doc_sends(tenant_id, deal_doc_id, channel, status, detail, at) select tenant_id, id, 'email', 'failed', %s, %s from deal_docs d
                                   where id=%s and not exists (select 1 from deal_doc_sends s where s.deal_doc_id=d.id and s.at=%s and s.detail=%s) returning tenant_id,
                                   (select job_id from deal_docs where id=deal_doc_id) as job_id""", (NOT_DELIVERED, at, ref, at, NOT_DELIVERED)).fetchone()
                url = f"/#/deals/{row['job_id']}" if row else None
            elif kind == "quote":
                row = c.execute("select tenant_id from documents where id=%s and direction='out'", (ref,)).fetchone()
                if row and not c.execute("""insert into messages(enquiry_id, document_id, direction, channel, body, external_id, created_at) values (null,%s,'out','email',%s,%s,%s)
                                            on conflict do nothing returning id""", (ref, NOT_DELIVERED, eid, at)).fetchone():
                    row = None
                url = f"/#/doc/{ref}"
            else:
                return
        if row:
            push.notify(row["tenant_id"], "mail_failed", url=url)
