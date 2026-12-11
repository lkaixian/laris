"""Public web enquiry form (shop QR / iframe) and the enquiry inbox. The public page is plain HTML with no script and no model
call: it only stores what the visitor typed, for a person to read. Nothing is sent back to the visitor by email or chat."""
import html
import re
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .. import auth, db, duitnow, mailer, pipeline
from .deps import Ctx, audit, hit, read_ctx, reply, require_owner, require_perm, write_ctx

r = APIRouter(prefix="/api")
MAX_FORM = 16_384  # bytes; app.py refuses a bigger body before it is parsed
TOKEN = re.compile(r"[A-Za-z0-9_-]{16,64}")
PHONE = re.compile(r"\+?[0-9][0-9 ()-]{5,19}")
EMAIL = re.compile(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+")

PAGE = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{title}</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:28rem;margin:1.5rem auto;padding:0 1rem;color:#111;background:#fff}}
label{{display:block;margin-top:.75rem;font-weight:600}}input,textarea{{width:100%;box-sizing:border-box;font:inherit;padding:.5rem;border:1px solid #767676;border-radius:.4rem}}
button{{margin-top:1rem;font:inherit;font-weight:600;padding:.6rem 1.2rem;border:0;border-radius:.4rem;background:#1d4ed8;color:#fff}}
.hp{{position:absolute;left:-9999px}}.note{{color:#555;font-size:.9rem}}.err{{color:#b91c1c;font-weight:600}}</style>
<h1>{title}</h1>{body}</html>"""

FORM = """<p class="err" role="alert">{error}</p><form method="post">
<label for="n">Name / Nama</label><input id="n" name="name" required minlength="2" maxlength="80" autocomplete="name" value="{name}">
<label for="p">Phone / Telefon</label><input id="p" name="phone" type="tel" maxlength="20" autocomplete="tel" value="{phone}">
<label for="e">Email / E-mel</label><input id="e" name="email" type="email" maxlength="254" autocomplete="email" value="{email}">
<label for="m">What do you need? / Apa yang anda perlukan?</label><textarea id="m" name="message" required maxlength="2000" rows="6">{message}</textarea>
<div class="hp" aria-hidden="true"><label>Leave empty<input name="website" tabindex="-1" autocomplete="off"></label></div>
<p class="note">Give a phone number or an email so we can reply. Your details are used only to answer this enquiry.<br>
Beri nombor telefon atau e-mel supaya kami boleh membalas. Maklumat anda digunakan untuk menjawab pertanyaan ini sahaja.</p>
<button type="submit">Send / Hantar</button></form>"""


def _page(title: str, body: str, status: int = 200) -> HTMLResponse:
    return HTMLResponse(PAGE.format(title=html.escape(title), body=body), status_code=status)


def _gone() -> HTMLResponse:
    return _page("Form not available", "<p>This enquiry form is switched off or the address is wrong.</p>", 404)


def _clean(s: str, cap: int) -> str:
    """Control characters out (newlines stay), bounded."""
    return "".join(ch for ch in s[:cap] if ch >= " " or ch == "\n").strip()


def _shop(c, token: str):
    """The business behind a form address, leaving the connection narrowed to it. None when unknown or off."""
    if not TOKEN.fullmatch(token):
        return None
    t = c.execute("select id, coalesce(display_name, name) as name from tenants where web_form_token=%s", (token,)).fetchone()
    if t:
        c.execute("select set_config('laris.tenant', %s, true)", (str(t["id"]),))
    return t


def _form(shop: str, error: str = "", status: int = 200, **v) -> HTMLResponse:
    vals = {k: html.escape(v.get(k, "")) for k in ("name", "phone", "email", "message")}
    return _page(shop, FORM.format(error=html.escape(error), **vals), status)


@r.get("/public/enquire/{token}", response_class=HTMLResponse)
def form(token: str, request: Request):
    if not hit(f"enq-get:{auth.client_ip(request)}", 60, 60):
        return _page("Please wait", "<p>Too many requests. Try again in a minute.</p>", 429)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = _shop(c, token)
    return _form(t["name"]) if t else _gone()


@r.post("/public/enquire/{token}", response_class=HTMLResponse)
def submit(token: str, request: Request, name: str = Form(""), phone: str = Form(""), email: str = Form(""), message: str = Form(""),
           website: str = Form("")):
    if not hit(f"enq-ip:{auth.client_ip(request)}", 5, 3600):
        return _page("Please wait", "<p>Too many enquiries from this connection. Try again later, or contact the business directly.</p>", 429)
    name, phone, email, message = " ".join(_clean(name, 80).split()), _clean(phone, 20), _clean(email, 254), _clean(message, 2000)
    with db.tx("staff", "public:web", tenant=db.ALL_TENANTS) as c:
        t = _shop(c, token)
        if not t:
            return _gone()
        sent = _page(t["name"], "<p>Thank you, your enquiry has been received.<br>Terima kasih, pertanyaan anda telah diterima.</p>")
        if website:  # the hidden field only a script fills in: same answer, nothing stored
            return sent
        error = ("Type your name." if len(name) < 2 else "Type what you need." if not message else
                 "Give a phone number or an email address." if not (phone or email) else
                 "Check the phone number." if phone and not PHONE.fullmatch(phone) else
                 "Check the email address." if email and not EMAIL.fullmatch(email) else "")
        if error:
            return _form(t["name"], error, 422, name=name, phone=phone, email=email, message=message)
        if not hit(f"enq-shop:{t['id']}", 100, 86400):
            return _page(t["name"], "<p>The form is busy today. Please contact the business directly.</p>", 429)
        _store(c, t["id"], name, phone, email.lower(), message)
    return sent


def _store(c, tid, name, phone, email, message):
    """A visitor is only matched to an existing customer when name AND phone/email agree: a typed name alone must never change
    or attach to someone else's record."""
    p = c.execute("""select id from parties where tenant_id=%s and role='customer' and name=%s
                       and coalesce(contact,'')=%s and coalesce(lower(email),'')=%s""", (tid, name, phone, email)).fetchone()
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
@r.get("/inbox")
def inbox(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    rows = ctx.conn.execute(
        """select e.id, e.channel, e.status, e.created_at, p.id as party_id, p.name as customer, p.phone, p.email,
                  (select coalesce(m.transcript, m.body) from messages m where m.enquiry_id=e.id and m.direction='in' order by m.created_at, m.id limit 1) as text,
                  d.id as doc_id, d.doc_no
           from enquiries e join parties p on p.id=e.party_id
           left join lateral (select id, doc_no from documents where enquiry_id=e.id and direction='out' order by created_at desc limit 1) d on true
           where e.tenant_id=%s and e.status<>'closed' order by e.created_at desc limit 200""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"enquiries": rows})
