"""Mailtrap HTTP API sender (httpx). send() never raises: a failed or disabled email is a False, never an error for the caller.
MAILTRAP_API_TOKEN (unset = email is off), MAILTRAP_INBOX_ID (set = sandbox inbox, nothing is delivered), MAILTRAP_SENDER_EMAIL, MAILTRAP_SENDER_NAME.
An answer goes to reply_to; without one to PRIVACY_EMAIL, so nobody writes to an address that no person reads."""
import base64
import contextvars
import io
import logging
import os
import re
import time

import httpx

from . import db, ocr
from .email_layout import render
from .mail_words import W

log = logging.getLogger("laris")
LIVE = "https://send.api.mailtrap.io/api/send"
SANDBOX = "https://sandbox.api.mailtrap.io/api/send"
MAX_ATTACH = 8_000_000  # bytes of attachments per email, before base64
_warned = False
LANG = contextvars.ContextVar("mail_lang", default="en")  # the language of the page that asked (app.py sets it), for people we do not know yet


def enabled() -> bool:
    return bool(os.environ.get("MAILTRAP_API_TOKEN"))


def send(to: str, subject: str, text: str, html: str | None = None, category: str | None = None,
         attachments: list[dict] | None = None, reply_to: str | None = None, from_name: str | None = None,
         about: str | None = None) -> bool:
    """True only on a 2xx from Mailtrap. attachments = [{filename, content (bytes), mime, cid?}], at most MAX_ATTACH in all (else False);
    one with a cid is a picture shown inside the email. about = "order/<id>" or "quote/<id>": the paper it carries, so a refused address can be shown there (api/mail_events.py).
    Logs neither the token nor the recipient nor the body."""
    global _warned
    token = os.environ.get("MAILTRAP_API_TOKEN")
    if not token:
        if not _warned:
            log.warning("email is off: MAILTRAP_API_TOKEN is not set, no email will be sent")
            _warned = True
        return False
    inbox = (os.environ.get("MAILTRAP_INBOX_ID") or "").strip()
    body = {"from": {"email": os.environ.get("MAILTRAP_SENDER_EMAIL") or "noreply@example.com", "name": from_name or os.environ.get("MAILTRAP_SENDER_NAME") or "LARIS"},
            "to": [{"email": to}], "subject": subject, "text": text}
    if html:
        body["html"] = html
    if reply_to := (reply_to or os.environ.get("PRIVACY_EMAIL") or "").strip():
        body["reply_to"] = {"email": reply_to}
    if category:
        body["category"] = category
    if about:
        body["custom_variables"] = {"about": f"{getattr(db.STORE.get(), 'slug', '')}/{about}"}
    if attachments:
        if sum(len(a["content"]) for a in attachments) > MAX_ATTACH:
            log.warning("email not sent: attachments over %s bytes", MAX_ATTACH)
            return False
        body["attachments"] = [{"filename": a["filename"], "type": a["mime"], "content": base64.b64encode(a["content"]).decode(),
                                **({"disposition": "inline", "content_id": a["cid"]} if a.get("cid") else {"disposition": "attachment"})} for a in attachments]
    try:
        r = httpx.post(f"{SANDBOX}/{inbox}" if inbox else LIVE, json=body, headers={"Authorization": f"Bearer {token}"}, timeout=10)
        if r.is_success:
            return True
        log.warning("mailtrap refused an email: HTTP %s", r.status_code)
    except Exception as e:  # never raises; the exception type only, its text can carry the request URL
        log.warning("mailtrap request failed: %s", type(e).__name__)
    return False


def send_retry(*a, **kw) -> bool:
    """send(), tried up to 3 times (2 s, then 8 s apart) for a provider blip. Not when email is off. Blocks, so only for background tasks.
    ponytail: a restart between tries still loses the mail; the user's "send a new code" button is the recovery, no outbox table
    because a stored mail would hold the plain verification code."""
    for wait in (2, 8, None):
        if send(*a, **kw):
            return True
        if wait is None or not enabled():
            return False
        time.sleep(wait)
    return False


def base_url() -> str | None:
    if store := db.STORE.get():  # a business with its own database has its own address too
        return store.web()
    return (os.environ.get("APP_PUBLIC_URL") or "").strip().rstrip("/") or None


def _mail(subject: str, title: str, preheader: str, blocks: list, footer: str, brand: str = "LARIS", via: str | None = None, **look) -> tuple[str, str, str]:
    text, html = render(title=title, preheader=preheader, blocks=blocks, brand=brand, via=via, footer=footer, base_url=base_url(), **look)
    return subject, text, html


def words(key: str, lang: str | None, **kw):
    """(language, say): say("s") is that line of the email `key` in the reader's language, else in the language of the page that asked."""
    lang = lang if lang in W[key] else LANG.get()
    w = W[key][lang]
    return lang, lambda k: w[k].format(**kw)


def _code_mail(key: str, code: str, lang: str | None) -> tuple[str, str, str]:
    """The greeting is fixed: a code can go to an address nobody has proven yet, so no user-supplied text (name, business) is echoed."""
    lang, say = words(key, lang)
    c = W["code"][lang]
    return _mail(say("s"), say("t"), c["p"], [("p", c["hi"]), ("p", say("a")), ("code", code, c["exp"]), ("note", say("n"))], say("f"), lang=lang)


def verification_mail(code: str, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) for send(to, *verification_mail(...))."""
    return _code_mail("verify", code, lang)


def login_code_mail(code: str, lang: str | None = None) -> tuple[str, str, str]:
    return _code_mail("login", code, lang)


def confirm_mail(code: str, lang: str | None = None) -> tuple[str, str, str]:
    return _code_mail("confirm", code, lang)


def new_email_mail(code: str, lang: str | None = None) -> tuple[str, str, str]:
    return _code_mail("new_email", code, lang)


def email_changed_mail(new: str, lang: str | None = None) -> tuple[str, str, str]:
    """To the address that was replaced; `new` is masked."""
    lang, say = words("email_changed", lang, new=new)
    return _mail(say("s"), say("t"), say("p"), [("p", W["code"][lang]["hi"]), ("p", say("a")), ("note", say("n"))], say("f"), lang=lang)


def reset_mail(code: str, lang: str | None = None) -> tuple[str, str, str]:
    return _code_mail("reset", code, lang)


def phone_paired_mail(name: str, signs_in: bool = False, lang: str | None = None) -> tuple[str, str, str]:
    lang, say = words("phone", lang, name=name)
    return _mail(say("s"), say("t"), say("p"), [("p", W["code"][lang]["hi"]), ("p", say("b" if signs_in else "a")), ("note", say("n"))], say("f"), lang=lang)


def device_mail(person: str, business: str, link: str, lang: str | None = None) -> tuple[str, str, str]:
    lang, say = words("device", lang, person=person, business=business)
    return _mail(say("s"), say("t"), say("p"), [("p", W["code"][lang]["hi"]), ("p", say("a")), ("button", say("go"), link), ("note", say("n"))], say("f"), lang=lang)


def passkey_added_mail(name: str, lang: str | None = None) -> tuple[str, str, str]:
    lang, say = words("passkey", lang, name=name)
    return _mail(say("s"), say("t"), say("p"), [("p", W["code"][lang]["hi"]), ("p", say("a")), ("note", say("n"))], say("f"), lang=lang)


Q = {  # the quotation email, in the language of the business's documents
    "en": dict(quote="Quotation {no}", subject="Quotation {no} from {org}", dear="Dear {who},", intro="Thank you for asking us. Here is our quotation.", item="Item", qty="Qty", amount="Amount",
               more="and {n} more in the PDF", no="Quotation", until="Valid until", total="Total", go="See it and accept",
               sign="On that page you type your name to accept. It is not a certified digital signature.", pdf="The full quotation is attached as a PDF.",
               ask="Questions, or something to change? Reply to this email and {org} gets it.", call="Questions, or something to change? Contact {org} at {phone}. Replies to this email do not reach them.",
               deaf="Replies to this email do not reach {org}. Use the contact you already have for them.", foot="{org} sent you this quotation with LARIS.", own="{org} sent you this quotation."),
    "ms": dict(quote="Sebut harga {no}", subject="Sebut harga {no} daripada {org}", dear="{who},", intro="Terima kasih kerana bertanya. Berikut ialah sebut harga kami.", item="Butiran", qty="Kuantiti", amount="Jumlah",
               more="dan {n} lagi dalam PDF", no="Sebut harga", until="Sah sehingga", total="Jumlah keseluruhan", go="Lihat dan terima",
               sign="Di halaman itu anda menaip nama untuk menerima. Ia bukan tandatangan digital yang diperakui.", pdf="Sebut harga penuh dilampirkan sebagai PDF.",
               ask="Ada soalan atau perubahan? Balas e-mel ini dan {org} akan menerimanya.", call="Ada soalan atau perubahan? Hubungi {org} di {phone}. Balasan kepada e-mel ini tidak sampai kepada mereka.",
               deaf="Balasan kepada e-mel ini tidak sampai kepada {org}. Gunakan hubungan mereka yang anda sedia ada.", foot="{org} menghantar sebut harga ini kepada anda dengan LARIS.", own="{org} menghantar sebut harga ini kepada anda."),
    "zh": dict(quote="报价单 {no}", subject="{org} 的报价单 {no}", dear="{who}，您好：", intro="感谢您的询价。以下是我们的报价单。", item="项目", qty="数量", amount="金额",
               more="其余 {n} 项见 PDF", no="报价单", until="有效期至", total="总计", go="查看并接受",
               sign="在该页面输入您的姓名即表示接受。这不是经认证的数字签名。", pdf="完整报价单见附件 PDF。",
               ask="有疑问或需要修改？直接回复此邮件，{org} 就会收到。", call="有疑问或需要修改？请致电 {phone} 联系 {org}。回复此邮件对方不会收到。",
               deaf="回复此邮件，{org} 不会收到。请使用您已有的联系方式。", foot="{org} 通过 LARIS 向您发送此报价单。", own="{org} 向您发送此报价单。"),
    "ta": dict(quote="விலைப்புள்ளி {no}", subject="{org} வழங்கும் விலைப்புள்ளி {no}", dear="{who},", intro="கேட்டதற்கு நன்றி. எங்கள் விலைப்புள்ளி இதோ.", item="பொருள்", qty="அளவு", amount="தொகை",
               more="மேலும் {n} PDF இல் உள்ளன", no="விலைப்புள்ளி", until="செல்லுபடியாகும் வரை", total="மொத்தம்", go="பார்த்து ஏற்கவும்",
               sign="அந்தப் பக்கத்தில் ஏற்க உங்கள் பெயரைத் தட்டச்சு செய்யவும். இது சான்றளிக்கப்பட்ட டிஜிட்டல் கையொப்பம் அல்ல.", pdf="முழு விலைப்புள்ளி PDF ஆக இணைக்கப்பட்டுள்ளது.",
               ask="கேள்வி அல்லது மாற்றம் உள்ளதா? இந்த மின்னஞ்சலுக்குப் பதிலளித்தால் {org} பெறும்.", call="கேள்வி அல்லது மாற்றம் உள்ளதா? {org} ஐ {phone} இல் தொடர்பு கொள்ளவும். இந்த மின்னஞ்சலுக்கான பதில் அவர்களைச் சேராது.",
               deaf="இந்த மின்னஞ்சலுக்கான பதில் {org} ஐச் சேராது. உங்களிடம் உள்ள தொடர்பைப் பயன்படுத்தவும்.", foot="{org} இந்த விலைப்புள்ளியை LARIS மூலம் அனுப்பியது.", own="{org} இந்த விலைப்புள்ளியை அனுப்பியது."),
}
SHOWN = 8  # lines of a quotation shown in the email itself; the PDF has them all


def shop_logo(url: str | None) -> dict | None:
    """The business's logo as a picture inside the email (many mail programs block pictures from the web, and Outlook shows no WebP). None = no usable logo."""
    from PIL import Image
    try:
        im = ocr.open_picture(base64.b64decode((url or "").split(",", 1)[1]))
        im.thumbnail((320, 96))  # twice the shown size, for sharp screens
        out = io.BytesIO()
        im.convert("RGBA").save(out, "PNG")
    except (IndexError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    return {"filename": "logo.png", "content": out.getvalue(), "mime": "image/png", "cid": "logo", "size": (max(1, im.width // 2), max(1, im.height // 2))}


def day(d, lang: str) -> str:
    return f"{d.day} {d:%b %Y}" if lang == "en" else f"{d.year}年{d.month}月{d.day}日" if lang == "zh" else f"{d:%d/%m/%Y}"


def quote_mail(m: dict, note: str | None = None, accept_url: str | None = None, lang: str = "en", logo: dict | None = None, white_label: bool = False,
               own: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) for a quotation sent as a PDF attachment, in the business's own look. Built from the customer model: no cost data.
    accept_url: the customer's simulated-signature link, shown as a button."""
    w, i, cur = Q.get(lang) or Q["en"], m["issuer"], m["currency"]
    org, doc, until = " ".join(i["name"].split()), m["doc_no"], m["valid_until"]
    say = lambda k, **kw: w[k].format(no=doc, org=org, **kw)
    facts = [(w["no"], doc)]
    if until:
        facts.append((w["until"], day(until, lang)))
    if m.get("total") is not None:
        facts.append((w["total"], f"{cur} {m['total']:,.2f}"))
    blocks = [("p", say("dear", who=m["customer"]["attention"] or m["customer"]["name"])), ("p", say("intro")), *(("p", x) for x in (own or "").splitlines())]
    if note:
        blocks.append(("p", note))
    lines = [x for x in m.get("lines") or [] if not x["is_header"]]
    if lines:
        rows = [[x["description"], f"{x['qty']:f} {x['uom'] or ''}".strip() if x["qty"] is not None else "", f"{x['amount']:,.2f}" if x["amount"] is not None else ""] for x in lines[:SHOWN]]
        if len(lines) > SHOWN:
            rows.append([say("more", n=len(lines) - SHOWN), "", ""])
        blocks.append(("table", [w["item"], w["qty"], f"{w['amount']} ({cur})"], rows, "num"))
    blocks.append(("facts", facts))
    if accept_url:
        blocks += [("button", w["go"], accept_url), ("note", w["sign"])]
    blocks += [("note", w["pdf"]), ("p", say("ask") if i.get("email") else say("call", phone=i["phone"]) if i.get("phone") else say("deaf"))]
    return _mail(say("subject"), say("quote"), say("intro"), blocks, say("own" if white_label else "foot"), brand=org, lang=lang,
                 color=i.get("brand_color") or "#0f5c47", logo=("logo", *logo["size"]) if logo else None)


def from_shop(name: str, white_label: bool) -> str:
    """The sender's name a customer sees. No line breaks or angle brackets: it goes into the From line."""
    name = " ".join(re.sub(r"[\x00-\x1f\x7f<>\"]", " ", name).split())[:70]
    return name if white_label else f"{name} (LARIS)"


def job_reminder_mail(name: str, jobs: list[dict], link: str | None = None, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) listing jobs due today or overdue: quote number, customer and days late only, never cost or margin."""
    lang, say = words("jobs", lang, n=len(jobs), name=name)
    when = lambda n: say("today") if not n else say("late1") if n == 1 else W["jobs"][lang]["late"].format(d=n)
    blocks = [("p", say("hi")), ("p", say("a")), ("table", [say("quote"), say("customer"), say("status")], [[j["doc_no"], j["customer"], when(j["days_overdue"])] for j in jobs])]
    if link:
        blocks.append(("button", say("go"), link))
    return _mail(say("s"), say("t"), f"{jobs[0]['doc_no']}: {when(jobs[0]['days_overdue'])}", blocks, say("f"), lang=lang)


def plan_mail(stage: str, plan: str, sen: int, when, url: str, no: str, lang: str | None = None) -> tuple[str, str, str]:
    """LARIS's bill for a business's plan. stage: bill | soon | last | overdue | halted | paid, or photos: `plan` is how many photo reads were
    bought; or refund_asked | refunded. `when`: the day the paid time ends, when changes pause, or by when a refund is paid."""
    lang = lang or LANG.get()
    lang, say = words("plan", lang, rm=f"RM{sen / 100:,.2f}", plan=plan, d=day(when, lang), no=no)
    paid = stage in ("paid", "photos", "refund_asked", "refunded")
    return _mail(f"{say(stage)} ({no})", say(stage), say(f"{stage}_a"), [("p", say(f"{stage}_a")), ("button", say("see" if paid else "go"), url), ("note", say("rc" if paid else "n"))], say("f"), lang=lang)


def _due(days: int) -> str:
    return "gone" if days < 0 else ("today", "tomorrow")[days] if days < 2 else "soon"


def permit_mail(name: str, expires_on, days_left: int, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) telling the owner a licence or permit is close to expiry or past it."""
    lang = lang or LANG.get()
    lang, say = words("permit", lang, name=name, d=day(expires_on, lang), n=days_left)
    when = say(_due(days_left))
    return _mail(when, when, say("p"), [("p", say("a"))], say("f"), lang=lang)


def import_mail(what: str, doc_no: str, on, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) for an overseas order: a document or deadline that needs the owner. what: form_e | self_billed | arrival. LARIS files and ships nothing."""
    lang = lang or LANG.get()
    lang, say = words("import", lang, no=doc_no, d=day(on, lang))
    return _mail(say(what), say(what), say(f"{what}_a"), [("p", say(f"{what}_a")), ("p", say("b"))], say("f"), lang=lang)


def shipping_request_mail(url: str, origin: str, dest: str) -> tuple[str, str, str]:
    """(subject, text, html) asking a shipping company for a quote. It names no business and no person: only the shipment and a private reply link."""
    return _mail(f"Quote request: {origin} to {dest}", "Quote request", "Reply with one private link: no account needed.",
                 [("p", f"A Malaysian business asks for a quote for a shipment from {origin} to {dest}, through the LARIS guidance platform."), ("button", "See the details and send your quote", url),
                  ("note", "The link works for 14 days and takes one quote. LARIS is not a freight forwarder and does not book shipments; the business contacts you directly if it chooses you.")],
                 "You got this email because your company is listed in the LARIS shipping directory. Reply to remove your listing.")


def shipping_review_mail(url: str) -> tuple[str, str, str]:
    """(subject, text, html) telling a shipping company a business left feedback and it may reply once, publicly. Names no business and quotes nothing."""
    return _mail("A business left feedback about a shipment", "Feedback about a shipment", "You may reply once, publicly.",
                 [("p", "A business that shipped with you through the LARIS guidance platform left feedback. You can read it and add one public reply."), ("button", "Read it and reply", url),
                  ("note", "The link works for 60 days and takes one reply. LARIS does not edit ratings and does not let any company pay for a better one.")],
                 "You got this email because your company is listed in the LARIS shipping directory.")


def sst_mail(start, end, due, days_left: int, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) reminding the owner that the SST return for a taxable period is due. LARIS files nothing: the worksheet is prepared for MySST."""
    lang = lang or LANG.get()
    lang, say = words("sst", lang, start=day(start, lang), end=day(end, lang), due=day(due, lang), n=days_left)
    what = say(_due(days_left))
    return _mail(what, what, say("p"), [("p", say("a")), ("p", say("b"))], say("f"), lang=lang)


def report_mail(brand: str, start, end, lang: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) that carries the owner's PDF report. No figure is in the email itself."""
    lang = lang or LANG.get()
    lang, say = words("report", lang, brand=brand, start=day(start, lang), end=day(end, lang))
    b = base_url()
    return _mail(say("s"), say("t"), say("p"), [("p", say("a")), *([("button", say("go"), f"{b}/#/performance")] if b else []), ("note", say("n"))], say("f"), brand=brand, lang=lang)


def licence_asked_mail(name: str, plan: str, seats: int | None, rid, lang: str | None = None) -> tuple[str, str, str]:
    lang, say = words("licence_asked", lang, name=name, plan=plan, rid=rid, seats=W["licence_asked"][lang if lang in W["licence_asked"] else LANG.get()]["n1"].format(seats=seats) if seats else "")
    return _mail(say("s"), say("t"), say("a"), [("p", say("hi")), ("p", say("a")), ("note", say("n"))], say("f"), lang=lang)


def opp_verify_mail(url: str) -> tuple[str, str, str]:
    """The buyer confirms the posting. Nothing the buyer typed is echoed: the address is not proven yet."""
    return _mail("Confirm your posting on the LARIS opportunity board", "Confirm your posting", "One click and businesses in Johor can see your need.",
                 [("p", "Someone used this email address to post a need on the LARIS opportunity board."), ("button", "Confirm and publish", url),
                  ("note", "The link works for 48 hours. If it was not you, ignore this email and nothing is published.")], "You got this email because this address was used on the opportunity board.")


def opp_manage_mail(url: str) -> tuple[str, str, str]:
    return _mail("Your posting is live: your private link", "Your posting is live", "Keep this link private.",
                 [("p", "Your posting is live. Matching businesses have been told. Use your private link to see their replies, close the posting or mark it filled."),
                  ("button", "Manage my posting", url), ("note", "The link works for 60 days. The posting ends on the date you chose. Anyone with the link can manage it.")],
                 "You got this email because you posted on the LARIS opportunity board.")


def opp_alert_mail(category: str, location: str, needed_by, url: str) -> tuple[str, str, str]:
    """To a matched business. No buyer name, email or phone: those are shared only after the business sends a quote."""
    what = f"New buyer need: {category}, {location}, needed by {needed_by}"
    return _mail(what, "A buyer needs something you offer", "Open it in LARIS.", [("p", f"{what}."), ("button", "See the need", url),
                 ("note", "You can quote it from the Opportunities page. The buyer's contact details are shown once you send a quote.")],
                 "You got this email because you joined the opportunity board in LARIS and chose this category.")


def standing_mail(level: str, business: str, reason: str, lang: str | None = None) -> tuple[str, str, str]:
    """To the owner: the LARIS team changed the standing of their account. The reason is what a person of the team wrote."""
    lang, say = words("standing", lang, biz=business)
    b = base_url()
    more = [] if level == "good" else [("button", say("go"), f"{b}/#/licence")] if b else []
    return _mail(say(level), say(level), say(f"{level}_a"), [("p", say(f"{level}_a")), ("p", f"{say('why')} {reason}"), *more, *([] if level == "good" else [("note", say("n"))])], say("f"), lang=lang)


def license_mail(plan: str, seats: int | None, token: str, own_server: bool = False, custom: bool = False) -> tuple[str, str, str]:
    """(subject, text, html) telling a customer their licence is ready: a button to the Licence page and the key to paste."""
    b, n = base_url(), f"{seats} seats" if seats else "no limit on people"
    if own_server:  # entered on the customer's own server, which needs the public key too
        from src import license as lic
        return _mail("Your LARIS Enterprise licence", "Your LARIS licence is ready", f"For your own server, {seats} seats.",
                     [("p", f"Your LARIS licence ({plan}, {seats} seats) is ready. It is for LARIS on your own server, not for this website."),
                      ("p", "1. While you set LARIS Enterprise up, enter this licence public key and this email address."), ("mono", lic.raw_key()),
                      *([("p", f"Use LARIS Enterprise {lic.CUSTOM_SINCE} or newer: older versions do not know this licence.")] if custom else []),
                      ("p", "2. When it runs, sign in there as the owner, open Licence and paste this licence key."), ("mono", token),
                      ("note", "Keep the licence key private: it works for one organisation.")],
                     "You got this email because a LARIS licence was issued for this address.")
    blocks = [("p", f"Your LARIS licence ({plan}, {n}) is ready."),
              ("p", "Sign in as the owner with this email address, open Licence and accept it, or paste this key.")]
    if b:
        blocks.append(("button", "Open the Licence page", f"{b}/#/licence"))
    blocks += [("mono", token), ("note", "Keep it private: it works for one organisation.")]
    return _mail("Your LARIS licence key", "Your LARIS licence is ready", f"Your {plan} licence ({n}) is ready.", blocks,
                 "You got this email because a LARIS licence was issued for this address.")


def mac_confirm_mail(url: str) -> tuple[str, str, str]:
    """Asks the owner of an address to confirm it. Nothing typed on the page is echoed: the address is not proven yet."""
    return _mail("Confirm: tell me when LARIS for Mac is ready", "One more step", "Confirm your address and we will write once.",
                 [("p", "Someone asked us to tell this address when LARIS for Mac is ready."), ("button", "Confirm my address", url),
                  ("note", "We send one email when it is ready, then delete your address. If this was not you, ignore this email: the address is deleted after 7 days.")],
                 "You got this email because this address was entered on the LARIS download page.")


def status_confirm_mail(url: str) -> tuple[str, str, str]:
    return _mail("Confirm: tell me about LARIS outages", "One more step", "Confirm your address and we will write when something breaks.",
                 [("p", "Someone asked us to email this address when LARIS has an outage, and again when it is over."), ("button", "Confirm my address", url),
                  ("note", "If this was not you, ignore this email: the address is deleted after 7 days.")],
                 "You got this email because this address was entered on the LARIS status page.")


def status_off_mail() -> tuple[str, str, str]:
    return _mail("You are off the LARIS outage list", "No more outage emails", "Your address was removed.",
                 [("p", "Someone entered this address on the LARIS status page to stop the outage emails. We deleted it and will not write again."),
                  ("button", "Join the list again", f"{base_url()}/status/notify"), ("note", "If this was not you, press the button to get the emails again.")],
                 "You got this email because this address was on the outage list of the LARIS status page.")


def status_mail(what: str, start: str, end: str | None, off: str | None) -> tuple[str, str, str]:
    """An outage: it has started (no end), or it is over. off = the link that takes this address off the list."""
    title = f"{'Resolved' if end else 'Problem'}: {what}"
    return _mail(title, title, "It is over." if end else "We are looking into it.",
                 [("p", f"From {start} to {end} (Malaysia time). LARIS is working again." if end else f"Since {start} (Malaysia time). We are looking into it, and will write again when it is over."),
                  ("button", "Open the status page", f"{base_url()}/status"), *([("note", f"No more of these emails: {off}")] if off else [])],
                 "You got this email because this address is on the outage list of the LARIS status page.")


def mac_ready_mail(url: str) -> tuple[str, str, str]:
    return _mail("LARIS for Mac is ready", "LARIS for Mac is ready", "You asked us to tell you.",
                 [("p", "You asked us to tell you when LARIS for Mac is ready. It is on our download page now."), ("button", "Download LARIS for Mac", url),
                  ("note", "This is the only email about this. We have deleted your address from the list.")],
                 "You got this email because you confirmed this address on the LARIS download page.")


def two_step_reset_mail(url: str, ready: str, hours: int, days: int, lang: str | None = None) -> tuple[str, str, str]:
    lang, say = words("two_step", lang, ready=ready, hours=hours, days=days)
    return _mail(say("s"), say("t"), say("p"), [("p", W["code"][lang]["hi"]), ("p", say("a")), ("p", say("b")), ("note", say("n")), ("button", say("go"), url)], say("f"), lang=lang)


def forum_team_mail(what: str, url: str) -> tuple[str, str, str]:
    return _mail(what, what, "The words are in the Forum only.", [("p", "The words are in the Forum only."), ("button", "Open the Forum", url)],
                 "You got this email because this address looks after the LARIS Forum.")


def ticket_team_mail(no: int, app: str, what: str, url: str) -> tuple[str, str, str]:
    return _mail(f"{what}: {no} ({app})", f"{what}: {no}", f"About: {app}.", [("p", f"It is about: {app}. The words are on the desk only."), ("button", "Open the help desk", url)],
                 "You got this email because this address looks after the LARIS help desk.")
