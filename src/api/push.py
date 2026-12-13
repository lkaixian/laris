"""Web push for this device (src/push.py): get the public key, turn alerts on or off, send a test. Any signed-in user may manage their own devices.
Off (404 and the screen hides) until the operator sets VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY and VAPID_SUBJECT."""
import logging
import os

import psycopg
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from .. import push, webpush
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, write_ctx

r = APIRouter(prefix="/api/push")
log = logging.getLogger("laris")
MAX_PER_USER = 10


def _on():
    if not webpush.configured():
        raise ApiError(404, "push_off", "Phone alerts are not set up on this server.")


class Sub(BaseModel, extra="forbid"):
    endpoint: str = Field(max_length=1000)
    p256dh: str = Field(min_length=80, max_length=100)
    auth: str = Field(min_length=20, max_length=30)


class Gone(BaseModel, extra="forbid"):
    endpoint: str = Field(max_length=1000)


@r.get("/key")
def key(ctx: Ctx = Depends(read_ctx)):
    """The public key the browser needs to subscribe, and how many devices this user has."""
    _on()
    n = ctx.conn.execute("select count(*) n from push_subscriptions where tenant_id=%s and user_id=%s", (ctx.tenant_id, ctx.user_id)).fetchone()["n"]
    return reply(ctx, {"key": os.environ["VAPID_PUBLIC_KEY"].strip(), "devices": n})


@r.post("/subscribe")
def subscribe(body: Sub, request: Request, ctx: Ctx = Depends(write_ctx)):
    _on()
    if not webpush.endpoint_ok(body.endpoint):
        raise ApiError(422, "bad_endpoint", "That is not a browser push address.")
    c = ctx.conn
    mine = c.execute("select count(*) n from push_subscriptions where tenant_id=%s and user_id=%s and endpoint<>%s", (ctx.tenant_id, ctx.user_id, body.endpoint)).fetchone()["n"]
    if mine >= MAX_PER_USER:
        raise ApiError(409, "too_many_devices", f"At most {MAX_PER_USER} devices per person. Turn one off first.")
    # a device that changes hands (another sign-in on the same browser) moves to the new person, within this business only
    try:
        with c.transaction():  # savepoint: the failed statement must not poison the request transaction
            c.execute("""insert into push_subscriptions(tenant_id, user_id, endpoint, p256dh, auth, user_agent) values (%s,%s,%s,%s,%s,%s)
                         on conflict (endpoint) do update set user_id = excluded.user_id, p256dh = excluded.p256dh, auth = excluded.auth, user_agent = excluded.user_agent
                         where push_subscriptions.tenant_id = excluded.tenant_id""",
                      (ctx.tenant_id, ctx.user_id, body.endpoint, body.p256dh, body.auth, push._label(request.headers.get("user-agent", ""))))
    except psycopg.errors.InsufficientPrivilege:
        pass  # the endpoint is another business's row (row-level security refuses the update): answered like a success, nothing changes and nothing is revealed
    audit(ctx, "users", ctx.user_id, "phone alerts turned on for a device")
    return reply(ctx, {"ok": True}, 201)


@r.post("/unsubscribe")
def unsubscribe(body: Gone, ctx: Ctx = Depends(write_ctx)):
    ctx.conn.execute("delete from push_subscriptions where tenant_id=%s and user_id=%s and endpoint=%s", (ctx.tenant_id, ctx.user_id, body.endpoint))
    audit(ctx, "users", ctx.user_id, "phone alerts turned off for a device")
    return reply(ctx, {"ok": True})


@r.post("/test")
def test(ctx: Ctx = Depends(write_ctx)):
    """Sends one alert to this person's own devices, and says how it went."""
    _on()
    subs = ctx.conn.execute("select id, endpoint, p256dh, auth from push_subscriptions where tenant_id=%s and user_id=%s", (ctx.tenant_id, ctx.user_id)).fetchall()
    sent = gone = 0
    for s in subs:
        try:
            code = webpush.send(s, {"title": "LARIS", "body": "Test alert: phone alerts work.", "url": "/#/", "tag": "test"})
        except Exception as e:
            log.warning("push test failed: %s", type(e).__name__)
            continue
        if code in (404, 410):
            ctx.conn.execute("delete from push_subscriptions where id=%s and tenant_id=%s", (s["id"], ctx.tenant_id))
            gone += 1
        elif 200 <= code < 300:
            sent += 1
            ctx.conn.execute("update push_subscriptions set last_ok_at=now() where id=%s and tenant_id=%s", (s["id"], ctx.tenant_id))
    return reply(ctx, {"devices": len(subs), "sent": sent, "removed": gone})
