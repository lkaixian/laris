"""Public web enquiry form (shop QR / iframe) and the enquiry inbox. The public page is plain HTML with no script and no model
call: it only stores what the visitor typed, for a person to read. Nothing is sent back to the visitor by email or chat."""
import html
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal
from urllib.parse import quote
from uuid import UUID

import httpx
from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .. import auth, availability, db, duitnow, license as lic, mailer, pipeline, push, tgbots, worktime
from ..channels import whatsapp
from ..quote_send import chat_to
from ..tabular import sniff
from ..errors import ApiError
from .bot_text import bot_settings, hours_of
from .routes import MAX_UPLOAD, form_answers, read_capped
from .deps import Depends, Ctx, audit, hit, read_ctx, reply, require_owner, require_perm, svc, throttle, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")
MAX_FORM = 16_384  # bytes; app.py refuses a bigger body before it is parsed
TOKEN = re.compile(r"[A-Za-z0-9_-]{16,64}")
PHONE = re.compile(r"\+?[0-9][0-9 ()-]{5,19}")
EMAIL = re.compile(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+")

PAGE = """<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{title}</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:28rem;margin:1.5rem auto;padding:0 1rem;color:#111;background:#fff}}
label{{display:block;margin-top:.75rem;font-weight:600}}input,textarea{{width:100%;box-sizing:border-box;font:inherit;padding:.5rem;border:1px solid #767676;border-radius:.4rem}}
button{{margin-top:1rem;font:inherit;font-weight:600;padding:.6rem 1.2rem;border:0;border-radius:.4rem;background:#1d4ed8;color:#fff}}
.hp{{position:absolute;left:-9999px}}.note{{color:#555;font-size:.9rem}}nav{{display:flex;flex-wrap:wrap;gap:.25rem 1rem}}nav a{{color:#1d4ed8;padding:.5rem 0}}.err{{color:#b91c1c;font-weight:600}}</style>
<h1>{title}</h1>{body}</html>"""

FORM = """{langs}<p class="err" role="alert">{error}</p><form method="post">
<label for="n">{l_name}</label><input id="n" name="name" required minlength="2" maxlength="80" autocomplete="name" value="{name}">
<label for="p">{l_phone}</label><input id="p" name="phone" type="tel" maxlength="20" autocomplete="tel" value="{phone}">
<label for="e">{l_email}</label><input id="e" name="email" type="email" maxlength="254" autocomplete="email" value="{email}">
<label for="m">{l_message}</label><textarea id="m" name="message" required maxlength="2000" rows="6">{message}</textarea>
<div class="hp" aria-hidden="true"><label>Leave empty<input name="website" tabindex="-1" autocomplete="off"></label></div>
<p class="note">{l_note}</p>
<button type="submit">{l_send}</button></form>"""

LANGS = {"en": "English", "ms": "Bahasa Melayu", "zh": "中文", "ta": "தமிழ்"}
SAY = {k: dict(zip(LANGS, v)) for k, v in {
    "name": ("Name", "Nama", "姓名", "பெயர்"),
    "phone": ("Phone", "Telefon", "电话", "தொலைபேசி"),
    "email": ("Email", "E-mel", "电子邮件", "மின்னஞ்சல்"),
    "message": ("What do you need?", "Apa yang anda perlukan?", "您需要什么？", "உங்களுக்கு என்ன தேவை?"),
    "note": ("Give a phone number or an email so we can reply. Your details are used only to answer this enquiry.",
             "Beri nombor telefon atau e-mel supaya kami boleh membalas. Maklumat anda digunakan untuk menjawab pertanyaan ini sahaja.",
             "请留下电话或电子邮件，以便我们回复。您的资料只用于回复此询问。",
             "நாங்கள் பதிலளிக்க ஒரு தொலைபேசி எண் அல்லது மின்னஞ்சலைக் கொடுங்கள். உங்கள் விவரங்கள் இந்த விசாரணைக்குப் பதிலளிக்க மட்டுமே பயன்படும்."),
    "send": ("Send", "Hantar", "发送", "அனுப்பு"),
    "sent": ("Thank you, your enquiry has been received.", "Terima kasih, pertanyaan anda telah diterima.", "谢谢，我们已收到您的询问。", "நன்றி, உங்கள் விசாரணை கிடைத்தது."),
    "gone_h": ("Form not available", "Borang tidak tersedia", "表单无法使用", "படிவம் கிடைக்கவில்லை"),
    "gone": ("This enquiry form is switched off or the address is wrong.", "Borang pertanyaan ini ditutup atau alamatnya salah.", "此询问表单已关闭，或网址不正确。", "இந்த விசாரணைப் படிவம் நிறுத்தப்பட்டுள்ளது அல்லது முகவரி தவறானது."),
    "wait_h": ("Please wait", "Sila tunggu", "请稍候", "காத்திருக்கவும்"),
    "wait": ("Too many requests. Try again in a minute.", "Terlalu banyak permintaan. Cuba lagi sebentar lagi.", "请求过多，请一分钟后再试。", "அதிகமான கோரிக்கைகள். ஒரு நிமிடத்தில் மீண்டும் முயலவும்."),
    "many": ("Too many enquiries from this connection. Try again later, or contact the business directly.", "Terlalu banyak pertanyaan daripada sambungan ini. Cuba lagi nanti, atau hubungi perniagaan ini terus.",
             "此网络发送的询问过多。请稍后再试，或直接联系商家。", "இந்த இணைப்பிலிருந்து அதிகமான விசாரணைகள். பின்னர் முயலவும், அல்லது வணிகத்தை நேரடியாகத் தொடர்பு கொள்ளவும்."),
    "busy": ("The form is busy today. Please contact the business directly.", "Borang ini sibuk hari ini. Sila hubungi perniagaan ini terus.", "今天表单较繁忙，请直接联系商家。", "இன்று படிவம் பரபரப்பாக உள்ளது. வணிகத்தை நேரடியாகத் தொடர்பு கொள்ளவும்."),
    "e_name": ("Type your name.", "Taip nama anda.", "请输入姓名。", "உங்கள் பெயரைத் தட்டச்சு செய்யவும்."),
    "e_message": ("Type what you need.", "Taip apa yang anda perlukan.", "请输入您的需要。", "உங்களுக்குத் தேவையானதைத் தட்டச்சு செய்யவும்."),
    "e_reach": ("Give a phone number or an email address.", "Beri nombor telefon atau alamat e-mel.", "请留下电话号码或电子邮件地址。", "ஒரு தொலைபேசி எண் அல்லது மின்னஞ்சல் முகவரியைக் கொடுங்கள்."),
    "e_phone": ("Check the phone number.", "Semak nombor telefon.", "请检查电话号码。", "தொலைபேசி எண்ணைச் சரிபார்க்கவும்."),
    "e_email": ("Check the email address.", "Semak alamat e-mel.", "请检查电子邮件地址。", "மின்னஞ்சல் முகவரியைச் சரிபார்க்கவும்."),
}.items()}


def _lang(asked: str) -> str:
    """The language the storefront passed on or the visitor picked, else the browser's (app.py)."""
    return asked if asked in LANGS else mailer.LANG.get()


def _page(lang: str, title: str, body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(PAGE.format(lang=lang, title=html.escape(title), body=body), status_code=status)


def _note(lang: str, title: str, key: str, status: int = 200) -> HTMLResponse:
    return _page(lang, title, f"<p>{SAY[key][lang]}</p>", status)


def _clean(s: str, cap: int) -> str:
    """Control characters out (newlines stay), bounded."""
    return "".join(ch for ch in s[:cap] if ch >= " " or ch == "\n").strip()


def _shop(c, token: str):
    """The business behind a form address, leaving the connection narrowed to it. None when unknown or off."""
    if not TOKEN.fullmatch(token):
        return None
    t = c.execute("select id, coalesce(display_name, name) as name from tenants where web_form_token=%s", (token,)).fetchone()
    if t:
        db.enter(c, t["id"])
    return None if t and lic.shut(c, t["id"]) else t


def _form(lang: str, shop: str, about: str, error: str = "", status: int = 200, **v) -> HTMLResponse:
    vals = {k: html.escape(v.get(k, "")) for k in ("name", "phone", "email", "message")}
    links = "".join(f'<a lang="{k}" href="?lang={k}{f"&amp;about={quote(about, safe='')}" if about else ""}">{n}</a>' for k, n in LANGS.items() if k != lang)
    return _page(lang, shop, FORM.format(langs=f"<nav>{links}</nav>", error=error and SAY[error][lang], **vals, **{f"l_{k}": SAY[k][lang] for k in ("name", "phone", "email", "message", "note", "send")}), status)


@r.get("/public/enquire/{token}", response_class=HTMLResponse)
def form(token: str, request: Request, about: str = Query("", max_length=200), lang: str = Query("", max_length=5)):
    lang = _lang(lang)
    if not hit(f"enq-get:{auth.caller(request)}", 60, 60):
        return _note(lang, SAY["wait_h"][lang], "wait", 429)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = _shop(c, token)
    about = _clean(about, 200)
    return _form(lang, t["name"], about, message=about) if t else _note(lang, SAY["gone_h"][lang], "gone", 404)  # `about`: the storefront names the product asked about


@r.post("/public/enquire/{token}", response_class=HTMLResponse)
def submit(token: str, request: Request, name: str = Form(""), phone: str = Form(""), email: str = Form(""), message: str = Form(""),
           website: str = Form(""), about: str = Query("", max_length=200), lang: str = Query("", max_length=5)):
    lang = _lang(lang)
    if not hit(f"enq-ip:{auth.caller(request)}", 5, 3600):
        return _note(lang, SAY["wait_h"][lang], "many", 429)
    name, phone, email, message = " ".join(_clean(name, 80).split()), _clean(phone, 20), _clean(email, 254), _clean(message, 2000)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = _shop(c, token)
        if not t:
            return _note(lang, SAY["gone_h"][lang], "gone", 404)
        sent = _note(lang, t["name"], "sent")
        if website:  # the hidden field only a script fills in: same answer, nothing stored
            return sent
        error = ("e_name" if len(name) < 2 else "e_message" if not message else
                 "e_reach" if not (phone or email) else
                 "e_phone" if phone and not PHONE.fullmatch(phone) else
                 "e_email" if email and not EMAIL.fullmatch(email) else "")
        if error:
            return _form(lang, t["name"], _clean(about, 200), error, 422, name=name, phone=phone, email=email, message=message)
        if not hit(f"enq-shop:{t['id']}", 100, 86400):
            return _note(lang, t["name"], "busy", 429)
        _store(c, t["id"], name, phone, email.lower(), message)
    push.notify(t["id"], "enquiry", name=name)
    return sent


def _store(c, tid, name, phone, email, message):
    """A visitor is only matched to an existing customer when name AND phone/email agree: a typed name alone must never change
    or attach to someone else's record. -> the new enquiry's id"""
    p = c.execute("""select id from parties where tenant_id=%(t)s and role='customer' and name=%(n)s
                       and coalesce(laris_phone(contact), contact, '') = coalesce(laris_phone(%(c)s), %(c)s) and coalesce(lower(email),'')=%(e)s""", {"t": tid, "n": name, "c": phone, "e": email}).fetchone()
    if p:
        pid = p["id"]
    else:
        if c.execute("select 1 from parties where tenant_id=%s and role='customer' and name=%s", (tid, name)).fetchone():
            name = f"{name} (web {secrets.token_hex(3)})"
        pid = c.execute("""insert into parties(tenant_id,role,name,contact,phone,email) values (%s,'customer',%s,%s,%s,%s) returning id""",
                        (tid, name, phone or None, phone or None, email or None)).fetchone()["id"]
    enq = c.execute("insert into enquiries(tenant_id,party_id,channel,status) values (%s,%s,'web','new') returning id",
                    (tid, pid)).fetchone()["id"]
    pipeline._record_message(c, enq, None, "in", "web", message, None)
    return enq


# ---- owner: switch the form on and get its address, embed code and QR
class WebForm(BaseModel, extra="forbid"):
    enabled: bool


def _web_form(ctx: Ctx, request: Request) -> dict:
    token = ctx.conn.execute("select web_form_token from tenants where id=%s", (ctx.tenant_id,)).fetchone()["web_form_token"]
    if not token:
        return {"enabled": False, "url": None, "embed": None, "qr_svg": None}
    url = f"{mailer.base_url() or str(request.base_url).rstrip('/')}/api/public/enquire/{token}"
    return {"enabled": True, "url": url, "embed": f'<iframe src="{url}" title="Enquiry form" width="100%" height="640" style="border:0"></iframe>',
            "qr_svg": duitnow.svg(url)}


@r.get("/settings/web-form")
def web_form(request: Request, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _web_form(ctx, request))


@r.put("/settings/web-form")
def set_web_form(body: WebForm, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Off clears the address; on again makes a new one (old QR codes stop working)."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set web_form_token = case when %s then coalesce(web_form_token, %s) end where id=%s",
                     (body.enabled, secrets.token_urlsafe(16), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"web enquiry form switched {'on' if body.enabled else 'off'}")
    return reply(ctx, _web_form(ctx, request))


# ---- inbox
LATE_MINUTES = 240  # 4 hours in which the shop is open (Settings > Channels). ponytail: a target of their own if owners ask
# the first answer: marked by hand, a quote sent, or a message out on the enquiry or its quote (least() skips nulls)
ROWS = """select e.id, e.channel, e.status, e.created_at, e.assigned_to, e.person_at, u.name as assignee, p.contact, p.id as party_id, p.name as customer, p.phone, p.email,
         (select coalesce(m.transcript, m.body) from messages m where m.enquiry_id=e.id and m.direction='in' order by m.created_at, m.id limit 1) as text,
         d.id as doc_id, d.doc_no,
         least(e.responded_at,
               (select min(x.sent_at) from documents x where x.enquiry_id=e.id and x.direction='out'),
               (select min(m.created_at) from messages m where m.direction='out' and m.enquiry_id=e.id),
               (select min(m.created_at) from documents x join messages m on m.document_id=x.id where m.direction='out' and x.enquiry_id=e.id)) as responded_at
  from enquiries e join parties p on p.id=e.party_id left join users u on u.id=e.assigned_to
  left join lateral (select id, doc_no from documents where enquiry_id=e.id and direction='out' order by created_at desc limit 1) d on true
  where e.tenant_id=%s """


def _minutes(a: datetime, b: datetime) -> int:
    return max(0, int((b - a).total_seconds() // 60))


@r.get("/inbox")
def inbox(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    c, now = ctx.conn, datetime.now(timezone.utc)
    rows = c.execute(ROWS + "and e.status<>'closed' order by (e.status='new' and e.responded_at is null) desc, e.created_at desc limit 200", (ctx.tenant_id,)).fetchall()
    rows.sort(key=lambda x: x["created_at"], reverse=True)  # 200 at most, and nobody still waiting is left out for a newer one already answered
    said = {}
    for m in c.execute("""select enquiry_id, direction, coalesce(transcript, body) as text, created_at from messages
                          where enquiry_id = any(%s) order by created_at, id""", ([x["id"] for x in rows],)).fetchall():
        said.setdefault(m.pop("enquiry_id"), []).append(m)
    hours, filled = hours_of(bot_settings(c, ctx.tenant_id)), form_answers(c, ctx.tenant_id, [x["id"] for x in rows])
    for x in rows:
        x.update(filled.get(x["id"], {}))
        talk = said.get(x["id"], [])
        first = next((i for i, m in enumerate(talk) if m["direction"] == "in"), -1)
        x["thread"] = (talk[:first] + talk[first + 1:] if first >= 0 else talk)[-20:]  # the first message is in `text`
        x["can_reply"] = chat_to(x, x["channel"]) is not None
        x.pop("contact")
        since = x["created_at"]
        x["with_person"] = x["person_at"] is not None and now - x.pop("person_at") < timedelta(days=1)
        x.pop("person_at", None)
        if x["with_person"] and talk and talk[-1]["direction"] == "in" and any(m["direction"] == "out" for m in talk):  # they wrote again after our answer
            i = len(talk)
            while talk[i - 1]["direction"] == "in":
                i -= 1
            since, x["responded_at"] = talk[i]["created_at"], None
        end = x["responded_at"] or now
        x["waiting_minutes"] = _minutes(since, end)
        x["late"] = x["responded_at"] is None and worktime.minutes(since, end, hours) >= LATE_MINUTES
    avg = c.execute("select avg(greatest(0, extract(epoch from (responded_at - created_at)) / 60)) as m from (" + ROWS +
                    "and e.created_at >= now() - interval '30 days') q where responded_at is not null", (ctx.tenant_id,)).fetchone()["m"]
    people = c.execute("select id, name from users where tenant_id=%s and active order by name, id", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"enquiries": rows, "people": people, "me": ctx.user_id, "late_after_minutes": LATE_MINUTES,
                       "average_response_minutes_30d": None if avg is None else int(avg)})


def _mine(ctx: Ctx, eid: UUID) -> dict:
    require_perm(ctx, "manage_contacts")
    e = ctx.conn.execute("select id, party_id, channel, status from enquiries where id=%s and tenant_id=%s for update",
                         (eid, ctx.tenant_id)).fetchone()
    if not e:
        raise ApiError(404, "not_found", "enquiry not found")
    return e


class EnquiryEdit(BaseModel, extra="forbid"):
    assigned_to: UUID | None = None  # sent as null: nobody
    action: Literal["replied", "close"] | None = None


@r.post("/inbox/{eid}")
def edit_enquiry(eid: UUID, body: EnquiryEdit, ctx: Ctx = Depends(write_ctx)):
    _mine(ctx, eid)
    c = ctx.conn
    if "assigned_to" in body.model_fields_set:
        if body.assigned_to and not c.execute("select 1 from users where id=%s and tenant_id=%s and active",
                                              (body.assigned_to, ctx.tenant_id)).fetchone():
            raise ApiError(422, "bad_assignee", "choose an active person of this business")
        c.execute("update enquiries set assigned_to=%s where id=%s", (body.assigned_to, eid))
        audit(ctx, "enquiries", eid, "enquiry assigned" if body.assigned_to else "enquiry unassigned", None,
              {"assigned_to": body.assigned_to})
    if body.action:
        c.execute("update enquiries set " + ("responded_at=coalesce(responded_at, now()), person_at=null" if body.action == "replied" else "status='closed'")
                  + " where id=%s", (eid,))
        audit(ctx, "enquiries", eid, "enquiry marked answered" if body.action == "replied" else "enquiry closed")
    return reply(ctx, {"id": eid})


class Say(BaseModel, extra="forbid"):
    text: str = Field(min_length=1, max_length=2000)


@r.post("/inbox/{eid}/reply")
def say(eid: UUID, body: Say, request: Request, ctx: Ctx = Depends(write_ctx)):
    """A person answers in the customer's own chat (WhatsApp or Telegram). From then on people answer this customer, not the program (webhooks._chat)."""
    e, c, text = _mine(ctx, eid), ctx.conn, body.text.strip()
    if not text:
        raise ApiError(422, "no_text", "Write your answer first.")
    if e["status"] == "closed":
        raise ApiError(409, "closed", "this enquiry is closed")
    to = chat_to(c.execute("select contact, email from parties where id=%s", (e["party_id"],)).fetchone(), e["channel"])
    if not to:
        raise ApiError(422, "no_chat", "This customer did not write in a chat. Call them or send an email.")
    throttle(f"inbox-reply:{ctx.tenant_id}", 60, 600, "Too many messages in 10 minutes. Wait a while.")
    pn = c.execute("select wa_phone_number_id from tenants where id=%s", (ctx.tenant_id,)).fetchone()["wa_phone_number_id"]
    try:
        wid = svc(request).send(e["channel"], to, text, tgbots.via(c, ctx.tenant_id, e["channel"], pn, to))
    except Exception as x:
        if isinstance(x, httpx.HTTPStatusError) and e["channel"] == "whatsapp" and whatsapp.is_outside_window(x):
            raise ApiError(409, "window_closed", "WhatsApp lets you answer only within 24 hours of the customer's last message. Call them instead.")
        log.warning("inbox reply not sent on %s: %s", e["channel"], type(x).__name__)
        raise ApiError(503, "not_sent", "The message was not sent. Try again in a minute.")
    pipeline._record_message(c, eid, None, "out", e["channel"], text, wid)
    c.execute("update enquiries set responded_at=coalesce(responded_at, now()), person_at=now() where id=%s", (eid,))
    audit(ctx, "enquiries", eid, "enquiry answered in chat")
    return reply(ctx, {"id": eid})


def _from_form(ctx: Ctx, e: dict) -> dict | None:
    """The customer picked products and quantities in a form (src/api/forms.py): the quote is made from those picks, and no model reads anything."""
    c, tid = ctx.conn, ctx.tenant_id
    a = c.execute("select answers from form_answers where enquiry_id=%s and tenant_id=%s order by at limit 1", (e["id"], tid)).fetchone()
    picks = [p for i in a["answers"] for p in i.get("picks", ())] if a else []
    if not picks:
        return None
    rows = {str(x["id"]): x for x in c.execute(availability.COLS + " from listing_items where tenant_id=%s and status='confirmed' and id = any(%s::uuid[])", (tid, [p["item"] for p in picks])).fetchall()}
    also = "; ".join(f"{i['label']}: {' '.join(i['value'].split())[:120]}" for i in a["answers"] if i["value"] and not i.get("picks") and i["id"] not in ("phone", "email"))
    t = c.execute("select * from tenants where id=%s", (tid,)).fetchone()
    doc, no, _ = availability.catalog_quote(c, t, e["party_id"], e["id"], e["channel"], [(rows.get(p["item"]), p["name"], Decimal(p["qty"]), "unit", p["size"]) for p in picks],
                                            ctx.user_id, f"the customer also wrote: {also[:600]}" if also else "")
    c.execute("update enquiries set status='quoted' where id=%s and tenant_id=%s", (e["id"], tid))
    audit(ctx, "documents", doc, f"quote made from a form: {no}")
    return {"doc_id": doc, "doc_no": no}


@r.post("/inbox/{eid}/draft")
def draft(eid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """A person asks for a draft quote from the stored message: same rules engine as any enquiry, nothing is sent."""
    e = _mine(ctx, eid)
    if e["status"] != "new":
        raise ApiError(409, "already_quoted", "this enquiry already has a quote or is closed")
    if made := _from_form(ctx, e):
        return reply(ctx, made, 201)
    m = ctx.conn.execute("""select left(string_agg(coalesce(transcript, body), E'\\n' order by created_at, id), 4000) as text
                            from messages where enquiry_id=%s and direction='in'""", (eid,)).fetchone()
    if not m["text"]:
        raise ApiError(422, "no_text", "this enquiry has no text to read")
    throttle(f"ai:{ctx.tenant_id}", 30, 600, "Too many requests in 10 minutes. Wait a while.")
    res = pipeline.handle_enquiry(ctx.conn, ctx.tenant_id, e["party_id"], e["channel"], m["text"], actor=ctx.user_id,
                                  ilmu_client=svc(request).ilmu, enquiry_id=eid)
    ctx.conn.execute("update documents set created_by=%s where id=%s", (ctx.user_id, res["doc_id"]))
    return reply(ctx, {"doc_id": res["doc_id"], "doc_no": res["doc_no"]}, 201)


@r.post("/enquiries/read")
def read_file(request: Request, file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """The text in a customer's photo or document, for a person to correct before drafting a quote from it. Nothing is stored.
    Printed text only: the OCR engine cannot be trusted with handwriting (that needs a vision model that is not set up)."""
    require_perm(ctx, "manage_contacts")
    throttle(f"ai:{ctx.tenant_id}", 30, 600, "Too many requests in 10 minutes. Wait a while.")  # shared with the other readers
    data = read_capped(file, MAX_UPLOAD, "file over 10 MB")
    mime = sniff(data, file.filename, file.content_type)
    if not mime:
        raise ApiError(415, "unsupported_media", "upload a PDF, photo (JPEG, PNG, WebP), XLSX, DOCX or CSV")
    text, conf = pipeline.read_attachment(data, mime, svc(request).ocr)
    return reply(ctx, {"text": text, "confidence": conf, "unsure": conf is not None and conf < pipeline.MIN_READ_CONF})
