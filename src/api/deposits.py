"""Deposits paid online, and the order's documents sent to the customer (Telegram, email, or a ready WhatsApp message).

Each business uses ITS OWN Billplz account: it pastes its keys under Settings (encrypted like its Telegram bot token) and the deposit goes straight to
its account; LARIS never holds the money. When the customer accepts a quote on its link and the quote has a deposit, LARIS issues the proforma,
makes a Billplz bill for the deposit and sends both. A payment is recorded exactly once: from Billplz's signed notice, or from
"Check now" (which asks Billplz directly), through the same code as a payment keyed in by hand, so the receipt is issued and sent too.
Stripe is paused: STRIPE_ENABLED=1 brings it back for a business without Billplz. Links it already made are still recorded when they are paid.
Everything that talks to the customer is best effort: a failed message never undoes an issued document or a recorded payment, it is written down."""
import json
import logging
import os
import re
import secrets
from decimal import Decimal
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .. import billplz, db, doc_mail, mailer, perms, pipeline, push, quote_pdf, quote_send, tgbots
from ..errors import ApiError
from .auth_routes import must_confirm
from .chain import _job, _net, deal_doc_model, make_payment, make_proforma, money
from .customer import order_url
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, svc, throttle, write_ctx
from .license_pay import MAX_BODY, verify

log = logging.getLogger("laris")
r = APIRouter()
STRIPE = "https://api.stripe.com/v1"
SENDABLE = ("proforma", "receipt", "delivery_order", "invoice")
LABEL = {"proforma": "Proforma invoice", "receipt": "Receipt", "delivery_order": "Delivery order", "invoice": "Invoice"}
LINK_HOURS = {"stripe": 20, "billplz": 25 * 24}  # reuse an open link this long: a Checkout link lives 24 hours, a Billplz bill 30 days


def system_ctx(conn, tenant_id, name="LARIS") -> Ctx:
    """The acting context for things LARIS does by itself (an accepted quote, a confirmed payment): owner-class, no user."""
    db.zone(conn, tenant_id)
    return Ctx(conn=conn, role="owner", user_id=None, tenant_id=tenant_id, name=name, perms=perms.ALL)


# ---------------------------------------------------------------- the papers, to the customer
def _target(conn, job_id) -> dict:
    """The order's customer and where they can be reached: {quote_id, pn, name, telegram, email, phone}; each of the last three may be None."""
    row = conn.execute("""select j.quote_id, p.name, p.contact, p.phone, p.email, e.channel, t.wa_phone_number_id pn
                          from jobs j left join documents q on q.id = j.quote_id left join parties p on p.id = coalesce(q.party_id, j.party_id)
                          left join enquiries e on e.id = q.enquiry_id join tenants t on t.id = j.tenant_id where j.id = %s""", (job_id,)).fetchone()
    contact = (row["contact"] or "").strip()
    # a Telegram enquiry keeps the bare chat id; others need tg:<id>
    tg = contact and row["channel"] == "telegram" and contact or quote_send.recipient(row, "telegram")
    return {"quote_id": row["quote_id"], "pn": row["pn"], "name": row["name"], "telegram": tg or None, "email": quote_send.recipient(row, "email"),
            "phone": quote_send.phone_of(row)}


def reach(conn, job_id) -> dict:
    """Which of the send buttons can work for this customer. Yes or no only: the address itself stays in the address book."""
    t = _target(conn, job_id)
    return {k: bool(t[k]) for k in ("email", "telegram", "phone")}


def _note(conn, tenant_id, doc_id, channel: str, status: str, detail: str | None = None):
    conn.execute("insert into deal_doc_sends(tenant_id, deal_doc_id, channel, status, detail) values (%s,%s,%s,%s,%s)", (tenant_id, doc_id, channel, status, (detail or "")[:300] or None))
    return {"status": status, "detail": detail, "channel": channel}


def send_doc(conn, s, tenant_id, doc_id, pay_url: str | None = None, channel: str | None = None, sign_url: str | None = None) -> dict:
    """An issued paper to the customer: on Telegram when they are there, else by email, or on the channel asked for. pay_url: the online deposit link, for the chat message. sign_url: only the page to confirm a delivery on.
    Never raises: the outcome is written to deal_doc_sends and returned. whatsapp opens a ready message on the shop's own phone: {status: open, phone, text}."""
    d = conn.execute("select * from deal_docs where id=%s and tenant_id=%s", (doc_id, tenant_id)).fetchone()
    if not d or d["kind"] not in SENDABLE or d["status"] == "void":
        return {"status": "skipped", "detail": "this document is not sent"}
    tgt = _target(conn, d["job_id"])
    channel = channel or ("telegram" if tgt["telegram"] or not tgt["email"] else "email")
    to = tgt["phone" if channel == "whatsapp" else channel]
    if not to:
        return _note(conn, tenant_id, doc_id, channel, "skipped", {"email": "this customer has no email address", "whatsapp": "this customer has no phone number"}.get(channel, "this customer has no Telegram chat and no email address"))
    try:
        with conn.transaction():
            m = deal_doc_model(system_ctx(conn, tenant_id), d)
            t = conn.execute("select doc_language, white_label, mail_own ->> %s as own from tenants where id=%s", (d["kind"], tenant_id)).fetchone()
            lang, no, kind = t["doc_language"], d["doc_no"], d["kind"]
            url = sign_url or order_url(conn, tenant_id, d["job_id"])
            text = doc_mail.line(kind, m, lang, url, bool(sign_url), t["own"]) + (f"\n{doc_mail.W[lang]['online']}: {pay_url}" if pay_url else "")
            if channel == "whatsapp":
                return {"status": "open", "phone": to, "text": text, "detail": None, "channel": channel}
            pdf = None if sign_url else quote_pdf.render(kind, m, d["layout_snapshot"], lang)
            name, wid = re.sub(r"[^A-Za-z0-9_-]", "_", no) + ".pdf", None
            if channel == "email":
                logo = mailer.shop_logo(m["issuer"]["logo_url"])
                if not s.mail(to, *doc_mail.mail(kind, m, lang, url, bool(sign_url), logo, t["white_label"], t["own"]), "order",
                              attachments=([{"filename": name, "content": pdf, "mime": "application/pdf"}] if pdf else []) + ([logo] if logo else []),
                              reply_to=m["issuer"]["email"], from_name=mailer.from_shop(m["issuer"]["name"], t["white_label"]), about=f"order/{doc_id}"):
                    raise RuntimeError("the email was not accepted; try again, or send it another way")
            else:
                via = tgbots.via(conn, tenant_id, "telegram", tgt["pn"], to)
                wid = s.send_document("telegram", to, pdf, name, text, via) if pdf else s.send("telegram", to, text, via)
    except RuntimeError as e:  # the channel's own plain reasons ("the customer must open the bot and press Start first"); they carry no token
        return _note(conn, tenant_id, doc_id, channel, "failed", str(e))
    except Exception as e:
        log.warning("deal doc %s: %s send failed (%s)", doc_id, channel, type(e).__name__)
        return _note(conn, tenant_id, doc_id, channel, "failed", f"{'Telegram' if channel == 'telegram' else 'The email service'} did not accept it; try again")
    if tgt["quote_id"] and not sign_url:
        conn.execute("insert into messages(enquiry_id, document_id, direction, channel, body, external_id) values (null,%s,'out',%s,%s,%s) on conflict do nothing",
                     (tgt["quote_id"], channel, f"{LABEL[kind]} {no} sent as a PDF", wid))
    return _note(conn, tenant_id, doc_id, channel, "sent")


# ---------------------------------------------------------------- Billplz (the business's own account)
def billplz_of(conn, tenant_id) -> dict | None:
    row = conn.execute("select * from tenant_billplz where tenant_id=%s", (tenant_id,)).fetchone()
    return {"secret": tgbots.decrypt(row["secret_enc"]), "xsign": tgbots.decrypt(row["xsign_enc"]), "collection": row["collection_id"], "sandbox": row["sandbox"],
            "key": row["webhook_key"], "ok_at": row["notice_ok_at"], "bad_at": row["notice_bad_at"]} if row else None


def stripe_on() -> bool:
    return os.environ.get("STRIPE_ENABLED") == "1"


def gateway_of(conn, tenant_id) -> tuple[str, dict] | None:
    """The account a new deposit link is made in."""
    if conf := billplz_of(conn, tenant_id):
        return "billplz", conf
    conf = stripe_of(conn, tenant_id) if stripe_on() else None
    return ("stripe", conf) if conf else None


def _make(ctx: Ctx, provider: str, conf: dict, job_id, pf, due) -> tuple[str, str]:
    """A payable link for the deposit -> (its id at the provider, its address)."""
    base = mailer.base_url() or ""
    if provider == "billplz":
        who = ctx.conn.execute("select coalesce(p.name, '') n, p.contact from jobs j left join documents q on q.id=j.quote_id left join parties p on p.id=coalesce(q.party_id, j.party_id) where j.id=%s", (job_id,)).fetchone()
        own = ctx.conn.execute("select email from users where tenant_id=%s and role='owner' and active and email_verified_at is not null order by created_at limit 1", (ctx.tenant_id,)).fetchone()
        b = billplz.new_bill(conf, sen=int(due * 100), name=who["n"], contact=who["contact"], fallback_email=own and own["email"], about=f"Deposit for {pf['doc_no']}",
                             callback=f"{base}/webhooks/billplz/{conf['key']}", back=f"{base}/billplz/return", ref=pf["doc_no"])
        return b["id"], b["url"]
    sess = _stripe(conf, "POST", "/checkout/sessions", data={
        "mode": "payment", "line_items[0][quantity]": 1, "line_items[0][price_data][currency]": "myr",
        "line_items[0][price_data][unit_amount]": int(due * 100), "line_items[0][price_data][product_data][name]": f"Deposit for {pf['doc_no']}",
        "client_reference_id": str(job_id), "metadata[job_id]": str(job_id), "metadata[proforma]": pf["doc_no"],
        "success_url": f"{base}/#/paid", "cancel_url": f"{base}/#/paid?cancelled=1"})
    return sess["id"], sess["url"]


def close_links(ctx: Ctx, job_id) -> None:
    """The order's open links are no longer wanted. A Billplz bill lives 30 days, so it is taken back there as well."""
    conf = None
    for x in ctx.conn.execute("update deposit_links set status='expired' where tenant_id=%s and job_id=%s and status='open' returning provider, session_id", (ctx.tenant_id, job_id)).fetchall():
        if x["provider"] == "billplz" and (conf := conf or billplz_of(ctx.conn, ctx.tenant_id)):
            billplz.drop_bill(conf, x["session_id"])


# ---------------------------------------------------------------- Stripe (the business's own account)
def stripe_of(conn, tenant_id) -> dict | None:
    row = conn.execute("select secret_enc, webhook_secret_enc, webhook_key from tenant_stripe where tenant_id=%s", (tenant_id,)).fetchone()
    if not row:
        return None
    return {"secret": tgbots.decrypt(row["secret_enc"]), "whsec": tgbots.decrypt(row["webhook_secret_enc"]) if row["webhook_secret_enc"] else None, "key": row["webhook_key"]}


def _stripe(conf, method: str, path: str, **kw):
    try:
        resp = httpx.request(method, STRIPE + path, auth=(conf["secret"], ""), timeout=15, **kw)
    except httpx.HTTPError as e:
        log.warning("stripe %s failed: %s", path, type(e).__name__)  # never the body: it can echo customer details
        raise ApiError(503, "stripe_unreachable", "Stripe could not be reached. Try again in a minute.") from None
    if resp.status_code in (401, 403):
        raise ApiError(422, "stripe_rejected", "Stripe refused the key. Check it in Settings.")
    if resp.status_code >= 400:
        log.warning("stripe %s: HTTP %s", path, resp.status_code)
        raise ApiError(503, "stripe_error", "Stripe could not do that. Try again in a minute.")
    return resp.json()


def deposit_due(conn, job_id, pf) -> Decimal:
    return money(Decimal(pf["extra"]["deposit_amount"]) - _net(conn, job_id)[1])


def ensure_link(ctx: Ctx, job_id, pf) -> dict | None:
    """The order's open deposit link while it is still good, a fresh one when none is, or None: no payment account connected, or nothing left to pay."""
    c = ctx.conn
    gw = gateway_of(c, ctx.tenant_id)
    due = deposit_due(c, job_id, pf)
    if not gw or due <= 0:
        return None
    provider, conf = gw
    live = c.execute("""select * from deposit_links where tenant_id=%s and job_id=%s and deal_doc_id=%s and status='open' and amount=%s and provider=%s
                        and created_at > now() - make_interval(hours => %s) order by created_at desc limit 1""", (ctx.tenant_id, job_id, pf["id"], due, provider, LINK_HOURS[provider])).fetchone()
    if live:
        return live
    close_links(ctx, job_id)
    sid, url = _make(ctx, provider, conf, job_id, pf, due)
    return c.execute("""insert into deposit_links(tenant_id, job_id, deal_doc_id, session_id, url, amount, provider) values (%s,%s,%s,%s,%s,%s,%s) returning *""",
                     (ctx.tenant_id, job_id, pf["id"], sid, url, due, provider)).fetchone()


def after_proforma(ctx: Ctx, s, pf: dict) -> None:
    """A proforma was issued: make the deposit link (when a payment account is connected) and send the proforma to the customer. Never raises, never undoes the proforma."""
    try:
        with ctx.conn.transaction():
            link = None
            try:
                link = ensure_link(ctx, pf["job_id"], pf)
            except ApiError as e:
                log.warning("deposit link not made: %s", e.code)
            send_doc(ctx.conn, s, ctx.tenant_id, pf["id"], link["url"] if link else None)
    except Exception as e:
        log.warning("after proforma failed: %s", type(e).__name__)


def after_receipt(ctx: Ctx, s, rc: dict) -> None:
    try:
        with ctx.conn.transaction():
            pf = ctx.conn.execute("select * from deal_docs where job_id=%s and tenant_id=%s and kind='proforma' and status <> 'void'", (rc["job_id"], ctx.tenant_id)).fetchone()
            if not pf or deposit_due(ctx.conn, rc["job_id"], pf) <= 0:
                close_links(ctx, rc["job_id"])  # paid another way (cash, QR): nobody should be able to pay it a second time
            send_doc(ctx.conn, s, ctx.tenant_id, rc["id"])
    except Exception as e:
        log.warning("after receipt failed: %s", type(e).__name__)


def on_accepted(s, quote_id) -> None:
    """The customer accepted on the link and an order now exists: when the quote has a deposit, issue the proforma, make the deposit link and send both."""
    try:
        with db.tx("owner", "system:accept-link", tenant=db.ALL_TENANTS) as c:
            q = c.execute("select tenant_id, deposit_pct from documents where id=%s", (quote_id,)).fetchone()
            j = c.execute("select id from jobs where quote_id=%s", (quote_id,)).fetchone()
            if not q or not j or not q["deposit_pct"] or q["deposit_pct"] <= 0:
                return
            if c.execute("select 1 from deal_docs where job_id=%s and kind='proforma' and status <> 'void'", (j["id"],)).fetchone():
                return
            ctx = system_ctx(c, q["tenant_id"])
            pf = make_proforma(ctx, j["id"], None)
            after_proforma(ctx, s, pf)
    except Exception as e:
        log.warning("after accept failed: %s", type(e).__name__)


def settle_in(c, session: dict, tenant_id, provider: str = "stripe") -> tuple[str, object, object]:
    """Record the deposit for a PAID Checkout session or Billplz bill on connection `c`, once, for the business whose account vouched for it. -> (outcome, tenant id, receipt id); outcome is 'recorded', 'already',
    'unknown' or 'mismatch'. Safe to call twice (both retry): the payment's idempotency key is the session or bill id."""
    sid = session.get("id") or ""
    link = c.execute("select * from deposit_links where session_id=%s and tenant_id=%s and provider=%s for update", (sid, tenant_id, provider)).fetchone()
    if not link:
        return "unknown", None, None
    if link["status"] == "paid":
        return "already", link["tenant_id"], None
    if session.get("payment_status") != "paid":
        return "unknown", link["tenant_id"], None
    if session.get("amount_total") != int(link["amount"] * 100) or str(session.get("currency", "")).lower() != link["currency"].lower():
        log.warning("%s amount does not match its deposit link; not recorded", provider)
        return "mismatch", link["tenant_id"], None
    ctx = system_ctx(c, link["tenant_id"], provider.capitalize())
    j = _job(ctx, link["job_id"], lock=True)
    p, rc = make_payment(ctx, j, link["amount"], "card" if provider == "stripe" else "transfer", sid[:100], pipeline.today_my(), "deposit", f"{provider}:{sid}")
    c.execute("update deposit_links set status='paid', paid_at=now(), payment_id=%s where id=%s", (p["id"], link["id"]))
    return "recorded", link["tenant_id"], rc["id"]


def as_session(bill: dict) -> dict:
    """A Billplz bill in the shape settle_in reads."""
    sen = billplz.paid_sen(bill)
    return {"id": bill.get("id"), "payment_status": "unpaid" if sen is None else "paid", "amount_total": sen, "currency": "myr"}


def settle(s, session: dict, source: str, tenant_id) -> str:
    """settle_in on its own transaction (the webhook), then the receipt goes to the customer."""
    with db.tx("owner", f"system:{source}", tenant=db.ALL_TENANTS) as c:
        outcome, tenant_id, rc_id = settle_in(c, session, tenant_id, source)
    if rc_id:
        push.notify(tenant_id, "payment")
        with db.tx("owner", f"system:{source}", tenant=db.ALL_TENANTS) as c:
            send_doc(c, s, tenant_id, rc_id)
    return outcome


# ---------------------------------------------------------------- routes: Billplz settings (owner)
class BillplzIn(BaseModel, extra="forbid"):
    api_key: str = Field(min_length=10, max_length=200)
    x_signature: str = Field(min_length=10, max_length=200)
    sandbox: bool = False


def _billplz_out(conf) -> dict:
    return {"configured": bool(conf), **({"sandbox": conf["sandbox"], "collection": conf["collection"], "notice_ok_at": conf["ok_at"], "notice_bad_at": conf["bad_at"]} if conf else {})}


@r.get("/api/settings/billplz")
def get_billplz(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _billplz_out(billplz_of(ctx.conn, ctx.tenant_id)))


@r.put("/api/settings/billplz")
def put_billplz(body: BillplzIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Save the business's own Billplz keys (encrypted). The API key is tried first, by opening LARIS's collection there. Never echoes a key back."""
    require_owner(ctx)
    key, xs = body.api_key.strip(), body.x_signature.strip()
    if not billplz.KEY.fullmatch(key) or not billplz.KEY.fullmatch(xs) or key == xs:
        raise ApiError(422, "bad_key", "Copy both keys from Billplz: Settings, Keys & Integration. The API key and the X Signature key are different.")
    if not (mailer.base_url() or "").startswith("https://"):
        raise ApiError(409, "https_needed", "Billplz only sends payment notices to an https address, and this server has none yet.")
    must_confirm(ctx, request)
    throttle(f"billplz-keys:{ctx.tenant_id}", 10, 3600, "Too many attempts. Wait a while.")
    old = ctx.conn.execute("select collection_id, sandbox, webhook_key from tenant_billplz where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    conf, col = {"secret": key, "sandbox": body.sandbox}, None
    if old and old["sandbox"] == body.sandbox:
        try:
            col = billplz.call(conf, "GET", f"/v4/collections/{old['collection_id']}")["id"]  # same account: keep its collection
        except ApiError as e:
            if e.code != "billplz_error":
                raise
    if not col:
        org = ctx.conn.execute("select coalesce(display_name, name) n from tenants where id=%s", (ctx.tenant_id,)).fetchone()["n"]
        col = billplz.new_collection(conf, f"Deposits {org}")  # a wrong key is refused here, before anything is stored
    ctx.conn.execute("""insert into tenant_billplz(tenant_id, secret_enc, xsign_enc, collection_id, sandbox, webhook_key) values (%s,%s,%s,%s,%s,%s)
                        on conflict (tenant_id) do update set secret_enc=excluded.secret_enc, xsign_enc=excluded.xsign_enc, collection_id=excluded.collection_id,
                        sandbox=excluded.sandbox, notice_ok_at=null, notice_bad_at=null, updated_at=now()""",
                     (ctx.tenant_id, tgbots.encrypt(key), tgbots.encrypt(xs), col, body.sandbox, old["webhook_key"] if old else secrets.token_urlsafe(18)))
    audit(ctx, "tenant_billplz", ctx.tenant_id, f"Billplz connected ({'sandbox' if body.sandbox else 'live'})")  # the keys are never logged
    return reply(ctx, _billplz_out(billplz_of(ctx.conn, ctx.tenant_id)))


@r.delete("/api/settings/billplz")
def delete_billplz(request: Request, ctx: Ctx = Depends(write_ctx)):
    """Disconnect. A bill already sent could still be paid and nobody here would hear of it, so open bills are taken back first."""
    require_owner(ctx)
    must_confirm(ctx, request)
    for x in ctx.conn.execute("select distinct job_id from deposit_links where tenant_id=%s and status='open' and provider='billplz'", (ctx.tenant_id,)).fetchall():
        close_links(ctx, x["job_id"])
    ctx.conn.execute("delete from tenant_billplz where tenant_id=%s", (ctx.tenant_id,))
    audit(ctx, "tenant_billplz", ctx.tenant_id, "Billplz disconnected")
    return reply(ctx, {"configured": False})


# ---------------------------------------------------------------- routes: Stripe settings (owner)
class StripeIn(BaseModel, extra="forbid"):
    secret_key: str = Field(min_length=8, max_length=300)
    webhook_secret: str | None = Field(None, max_length=300)


def _conf_out(conf) -> dict:
    return {"configured": bool(conf), "paused": not stripe_on(), **({"mode": "test" if "_test_" in conf["secret"] else "live", "webhook_path": f"/webhooks/stripe/{conf['key']}", "webhook_secret_set": bool(conf["whsec"])} if conf else {})}


@r.get("/api/settings/stripe")
def get_stripe(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _conf_out(stripe_of(ctx.conn, ctx.tenant_id)))


@r.put("/api/settings/stripe")
def put_stripe(body: StripeIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Save the business's own Stripe keys (encrypted). The secret key is tested with Stripe before it is kept. Never echoes a key back."""
    require_owner(ctx)
    if not stripe_on():
        raise ApiError(409, "stripe_paused", "Stripe is paused in LARIS. Connect Billplz instead.")
    key, wh = body.secret_key.strip(), (body.webhook_secret or "").strip() or None
    if not re.fullmatch(r"(sk|rk)_(test|live)_[A-Za-z0-9]+", key):
        raise ApiError(422, "bad_key", "That is not a Stripe secret key. It starts with sk_test_ or sk_live_ (or rk_ for a restricted key).")
    if wh and not re.fullmatch(r"whsec_[A-Za-z0-9]+", wh):
        raise ApiError(422, "bad_webhook_secret", "The webhook signing secret starts with whsec_.")
    must_confirm(ctx, request)
    throttle(f"stripe-keys:{ctx.tenant_id}", 10, 3600, "Too many attempts. Wait a while.")
    _stripe({"secret": key}, "GET", "/balance")  # a wrong key is refused here, before anything is stored
    old = ctx.conn.execute("select webhook_key from tenant_stripe where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    ctx.conn.execute("""insert into tenant_stripe(tenant_id, secret_enc, webhook_secret_enc, webhook_key) values (%s,%s,%s,%s)
                        on conflict (tenant_id) do update set secret_enc=excluded.secret_enc, webhook_secret_enc=excluded.webhook_secret_enc, updated_at=now()""",
                     (ctx.tenant_id, tgbots.encrypt(key), tgbots.encrypt(wh) if wh else None, old["webhook_key"] if old else secrets.token_urlsafe(18)))
    audit(ctx, "tenant_stripe", ctx.tenant_id, f"Stripe connected ({'test' if '_test_' in key else 'live'} mode)")  # the key is never logged
    return reply(ctx, _conf_out(stripe_of(ctx.conn, ctx.tenant_id)))


@r.delete("/api/settings/stripe")
def delete_stripe(request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    must_confirm(ctx, request)
    ctx.conn.execute("delete from tenant_stripe where tenant_id=%s", (ctx.tenant_id,))
    audit(ctx, "tenant_stripe", ctx.tenant_id, "Stripe disconnected")
    return reply(ctx, {"configured": False})


# ---------------------------------------------------------------- routes: the order
def _live_pf(ctx: Ctx, job_id):
    pf = ctx.conn.execute("select * from deal_docs where job_id=%s and tenant_id=%s and kind='proforma' and status <> 'void'", (job_id, ctx.tenant_id)).fetchone()
    if not pf:
        raise ApiError(409, "no_proforma", "this order has no proforma yet")
    return pf


def _link_out(link) -> dict | None:
    return {k: link[k] for k in ("status", "amount", "url", "created_at", "paid_at")} if link else None


@r.post("/api/jobs/{job_id}/deposit-link")
def deposit_link(job_id: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Make (or reuse) the online deposit link for the order and send the proforma with it on Telegram again."""
    require_perm(ctx, "record_payments")
    _job(ctx, job_id)
    pf = _live_pf(ctx, job_id)
    if not gateway_of(ctx.conn, ctx.tenant_id):
        raise ApiError(409, "online_pay_off", "Billplz is not connected. The owner can connect it under Settings, Getting paid.")
    throttle(f"depositlink:{ctx.tenant_id}", 30, 3600, "Too many links in an hour. Wait a while.")
    link = ensure_link(ctx, job_id, pf)
    if not link:
        raise ApiError(409, "nothing_due", "the deposit is already paid")
    sent = send_doc(ctx.conn, svc(request), ctx.tenant_id, pf["id"], link["url"])
    audit(ctx, "jobs", job_id, f"deposit link for {pf['doc_no']} made and sent ({sent['status']})")
    return reply(ctx, {"link": _link_out(link), "sent": sent})


@r.post("/api/jobs/{job_id}/deposit/check")
def deposit_check(job_id: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Ask the payment company whether the deposit link was paid and record it if so, for a notice that did not arrive."""
    require_perm(ctx, "record_payments")
    _job(ctx, job_id)
    link = ctx.conn.execute("select * from deposit_links where tenant_id=%s and job_id=%s order by created_at desc limit 1", (ctx.tenant_id, job_id)).fetchone()
    conf = link and (billplz_of if link["provider"] == "billplz" else stripe_of)(ctx.conn, ctx.tenant_id)
    if not conf or not link:
        raise ApiError(409, "no_deposit_link", "no deposit link has been made for this order")
    throttle(f"depositcheck:{ctx.tenant_id}", 60, 3600, "Too many checks in an hour. Wait a while.")
    if link["status"] == "open":
        sess = as_session(billplz.get_bill(conf, link["session_id"])) if link["provider"] == "billplz" else _stripe(conf, "GET", f"/checkout/sessions/{link['session_id']}")
        outcome, tenant_id, rc_id = settle_in(ctx.conn, sess, ctx.tenant_id, link["provider"])  # on this request's own connection
        if rc_id:
            send_doc(ctx.conn, svc(request), tenant_id, rc_id)
    again = ctx.conn.execute("select * from deposit_links where id=%s", (link["id"],)).fetchone()
    return reply(ctx, {"link": _link_out(again)})


class SendIn(BaseModel, extra="forbid"):
    channel: Literal["email", "telegram", "whatsapp"] | None = None  # None: wherever the customer is reached


@r.post("/api/deal-docs/{doc_id}/send")
def resend(doc_id: UUID, request: Request, body: SendIn | None = None, ctx: Ctx = Depends(write_ctx)):
    """Send an issued document to the customer. For WhatsApp the answer is {phone, text}: a message with their page's address, to send from the shop's own phone."""
    if not ctx.perms & {"record_payments", "issue_delivery"}:
        require_perm(ctx, "record_payments")  # a role with neither is refused before the document is even looked up
    d = ctx.conn.execute("select kind, job_id from deal_docs where id=%s and tenant_id=%s", (doc_id, ctx.tenant_id)).fetchone()
    if not d:
        raise ApiError(404, "not_found", "document not found")
    require_perm(ctx, "issue_delivery" if d["kind"] == "delivery_order" else "record_payments")
    throttle(f"docsend:{ctx.tenant_id}", 60, 3600, "Too many sends in an hour. Wait a while.")
    link = None
    if d["kind"] == "proforma":
        try:
            link = ensure_link(ctx, d["job_id"], _live_pf(ctx, d["job_id"]))
        except ApiError:
            link = None
    return reply(ctx, send_doc(ctx.conn, svc(request), ctx.tenant_id, doc_id, link["url"] if link else None, body and body.channel))


def order_extras(c, tenant_id, job_id, doc_ids) -> dict:
    """What the order screen adds: the latest deposit link, the latest send of each document, and how the customer can be reached."""
    link = c.execute("select * from deposit_links where tenant_id=%s and job_id=%s order by created_at desc limit 1", (tenant_id, job_id)).fetchone()
    sends = {str(x["deal_doc_id"]): {"status": x["status"], "detail": x["detail"], "at": x["at"], "channel": x["channel"]} for x in c.execute(
        "select distinct on (deal_doc_id) deal_doc_id, status, detail, at, channel from deal_doc_sends where tenant_id=%s and deal_doc_id = any(%s) order by deal_doc_id, at desc", (tenant_id, doc_ids)).fetchall()}
    return {"deposit_link": _link_out(link), "online_pay": gateway_of(c, tenant_id) is not None, "sent": sends, "reach": reach(c, job_id)}


# ---------------------------------------------------------------- Billplz's payment notice (one address per business), and where the payer's browser lands
@r.post("/webhooks/billplz/{key}")
async def billplz_notice(key: str, request: Request):
    if int(request.headers.get("content-length") or billplz.MAX_BODY + 1) > billplz.MAX_BODY or not re.fullmatch(r"[A-Za-z0-9_-]{16,40}", key):
        return PlainTextResponse("bad request", status_code=400)
    form = {k: v for k, v in (await request.form()).items() if isinstance(v, str)}

    def work() -> bool:
        with db.tx("owner", "system:billplz", tenant=db.ALL_TENANTS) as c:
            row = c.execute("select tenant_id, xsign_enc from tenant_billplz where webhook_key=%s", (key,)).fetchone()
            if not row:
                return False
            ok = billplz.signed(form, tgbots.decrypt(row["xsign_enc"]))
            c.execute(f"update tenant_billplz set {'notice_ok_at' if ok else 'notice_bad_at'}=now() where webhook_key=%s", (key,))
        if ok:
            settle(svc(request), as_session(form), "billplz", row["tenant_id"])
        return ok
    if not await run_in_threadpool(work):
        return PlainTextResponse("bad signature", status_code=400)
    return PlainTextResponse("OK")


@r.get("/billplz/return")
def billplz_return(request: Request):
    """Only chooses which page the payer sees: nothing is recorded from here, anyone can open this address."""
    return RedirectResponse("/#/paid" + ("" if request.query_params.get("billplz[paid]") == "true" else "?cancelled=1"), status_code=303)


# ---------------------------------------------------------------- Stripe's webhook (one address per business)
@r.post("/webhooks/stripe/{key}")
async def stripe_deposit_webhook(key: str, request: Request):
    raw = await request.body()
    if len(raw) > MAX_BODY or not re.fullmatch(r"[A-Za-z0-9_-]{16,40}", key):
        return PlainTextResponse("bad request", status_code=400)

    def secret():
        with db.tx(tenant=db.ALL_TENANTS) as c:
            row = c.execute("select tenant_id, webhook_secret_enc from tenant_stripe where webhook_key=%s", (key,)).fetchone()
            return (tgbots.decrypt(row["webhook_secret_enc"]), row["tenant_id"]) if row and row["webhook_secret_enc"] else (None, None)
    whsec, tenant_id = await run_in_threadpool(secret)
    if not whsec or not verify(raw, request.headers.get("stripe-signature", ""), whsec):
        return PlainTextResponse("bad signature", status_code=400)
    try:
        ev = json.loads(raw)
        obj = ev["data"]["object"]
        typ = ev["type"]
    except (ValueError, KeyError, TypeError):
        return PlainTextResponse("ok")
    if typ in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        await run_in_threadpool(settle, svc(request), obj, "stripe", tenant_id)
    elif typ == "checkout.session.expired":
        def expire():
            with db.tx("owner", "system:stripe", tenant=db.ALL_TENANTS) as c:
                c.execute("update deposit_links set status='expired' where session_id=%s and tenant_id=%s and status='open'", (obj.get("id"), tenant_id))
        await run_in_threadpool(expire)
    return PlainTextResponse("ok")
