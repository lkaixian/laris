"""Mailtrap HTTP API sender (httpx). send() never raises: a failed or disabled email is a False, never an error for the caller.
MAILTRAP_API_TOKEN (unset = email is off), MAILTRAP_INBOX_ID (set = sandbox inbox, nothing is delivered), MAILTRAP_SENDER_EMAIL, MAILTRAP_SENDER_NAME.
An answer goes to reply_to; without one to PRIVACY_EMAIL, so nobody writes to an address that no person reads."""
import base64
import io
import logging
import os
import re
import time

import httpx

from . import db
from .email_layout import render

log = logging.getLogger("laris")
LIVE = "https://send.api.mailtrap.io/api/send"
SANDBOX = "https://sandbox.api.mailtrap.io/api/send"
MAX_ATTACH = 8_000_000  # bytes of attachments per email, before base64
_warned = False


def enabled() -> bool:
    return bool(os.environ.get("MAILTRAP_API_TOKEN"))


def send(to: str, subject: str, text: str, html: str | None = None, category: str | None = None,
         attachments: list[dict] | None = None, reply_to: str | None = None, from_name: str | None = None) -> bool:
    """True only on a 2xx from Mailtrap. attachments = [{filename, content (bytes), mime, cid?}], at most MAX_ATTACH in all (else False);
    one with a cid is a picture shown inside the email.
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


def _code_mail(subject: str, title: str, what: str, code: str, ignore: str, footer: str) -> tuple[str, str, str]:
    return _mail(subject, title, f"Your LARIS {what} is inside. It expires in 10 minutes.", [("p", "Hello,"), ("p", f"Enter this code {ignore[0]}."),
                 ("code", code, "Expires in 10 minutes"), ("note", ignore[1])], footer)


def verification_mail(code: str) -> tuple[str, str, str]:
    """(subject, text, html) for send(to, *verification_mail(...)). The greeting is fixed: it goes to an address nobody has proven yet,
    so no user-supplied text (name, business) is echoed."""
    return _code_mail("Your LARIS verification code", "Your verification code", "verification code", code,
                      ("to verify your email address", "If you did not sign up, ignore this email."),
                      "You got this email because someone signed up to LARIS with this address.")


def login_code_mail(code: str) -> tuple[str, str, str]:
    return _code_mail("Your LARIS sign-in code", "Your sign-in code", "sign-in code", code,
                      ("to finish signing in", "If this was not you, someone knows your password: change it now."),
                      "You got this email because someone entered your password to sign in to LARIS.")


def phone_paired_mail(name: str, signs_in: bool = False) -> tuple[str, str, str]:
    return _mail("A phone was paired with your LARIS account", "A phone was paired", "If this was not you, remove it now.",
                 [("p", "Hello,"), ("p", f"A phone called {name} was just paired with your LARIS account. It can be used to approve your sign-ins{' and to sign in' if signs_in else ''}."),
                  ("note", "If this was not you: change your password, then remove the phone under Account, Two-step sign-in.")],
                 "You got this email because phones that can approve sign-ins protect your account.")


def passkey_added_mail(name: str) -> tuple[str, str, str]:
    return _mail("A passkey was added to your LARIS account", "A passkey was added", "If this was not you, remove it now.",
                 [("p", "Hello,"), ("p", f"A passkey called {name} was just added to your LARIS account. It signs in without your password."),
                  ("note", "If this was not you: change your password, then remove the passkey under Account, Passkeys.")],
                 "You got this email because passkeys can sign in to your account.")


def reset_mail(code: str) -> tuple[str, str, str]:
    return _code_mail("Your LARIS password reset code", "Reset your password", "password reset code", code,
                      ("to choose a new password", "If you did not ask for it, ignore this email. Your password has not changed."),
                      "You got this email because a password reset was requested for this address.")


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
        im = Image.open(io.BytesIO(base64.b64decode((url or "").split(",", 1)[1])), formats=("PNG", "JPEG", "WEBP"))
        if im.width * im.height > 40_000_000:
            return None
        im.thumbnail((320, 96))  # twice the shown size, for sharp screens
        out = io.BytesIO()
        im.convert("RGBA").save(out, "PNG")
    except (IndexError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    return {"filename": "logo.png", "content": out.getvalue(), "mime": "image/png", "cid": "logo", "size": (max(1, im.width // 2), max(1, im.height // 2))}


def day(d, lang: str) -> str:
    return f"{d.day} {d:%b %Y}" if lang == "en" else f"{d.year}年{d.month}月{d.day}日" if lang == "zh" else f"{d:%d/%m/%Y}"


def quote_mail(m: dict, note: str | None = None, accept_url: str | None = None, lang: str = "en", logo: dict | None = None, white_label: bool = False) -> tuple[str, str, str]:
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
    blocks = [("p", say("dear", who=m["customer"]["attention"] or m["customer"]["name"])), ("p", say("intro"))]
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


def job_reminder_mail(name: str, jobs: list[dict], link: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) listing jobs due today or overdue: quote number, customer and days late only, never cost or margin."""
    def when(n: int) -> str:
        return "due today" if n == 0 else f"{n} day{'s' if n != 1 else ''} overdue"
    n = len(jobs)
    blocks = [("p", f"Hello {name},"), ("p", f"{n} job{'s are' if n != 1 else ' is'} due today or overdue:"),
              ("table", ["Quote", "Customer", "Status"], [[j["doc_no"], j["customer"], when(j["days_overdue"])] for j in jobs])]
    if link:
        blocks.append(("button", "Open the job board", link))
    return _mail(f"Jobs to do: {n} due or overdue", f"{n} job{'s' if n != 1 else ''} due or overdue", f"{jobs[0]['doc_no']}: {when(jobs[0]['days_overdue'])}." if jobs else "Jobs to do.",
                 blocks, "You got this email because you have job reminders turned on in LARIS.")


def plan_mail(stage: str, plan: str, sen: int, day, url: str, no: str) -> tuple[str, str, str]:
    """LARIS's bill for a business's plan. stage: bill | soon | last | overdue | halted | paid. `day`: when the paid time ends, or when changes pause."""
    rm, d = f"RM{sen / 100:,.2f}", f"{day:%d %b %Y}"
    title, line = {
        "bill": (f"Your LARIS bill: {rm}", f"Your LARIS {plan} plan is paid until {d}. Pay {rm} before then to continue."),
        "soon": (f"LARIS bill due {d}", f"Your LARIS {plan} plan is paid until {d}. The bill of {rm} is not paid yet."),
        "last": (f"LARIS bill due {d}: last day", f"Your LARIS {plan} plan ends on {d}. The bill of {rm} is not paid yet."),
        "overdue": ("Your LARIS bill is overdue", f"The bill of {rm} for your LARIS {plan} plan was not paid in time. Everything keeps working until {d}, then changes pause."),
        "halted": ("Your LARIS account is paused", f"Your LARIS {plan} plan is unpaid, so nothing new can be saved or sent. You can still open and download everything, and nothing is deleted. Pay {rm} and it opens again by itself."),
        "paid": ("Payment received, thank you", f"We received {rm} for your LARIS {plan} plan. It is paid until {d}. There is nothing else to do."),
    }[stage]
    note = "Receipt" if stage == "paid" else "Bill"
    return _mail(f"{title} ({no})", title, line, [("p", line), ("button", "See the receipt" if stage == "paid" else f"Pay {rm}", url),
                                                 ("note", f"{note} number {no}. Payment is by Billplz. You can change or cancel your plan in LARIS under Licence.")],
                 "You got this email because you own a business that uses a paid LARIS plan.")


def permit_mail(name: str, expires_on, days_left: int) -> tuple[str, str, str]:
    """(subject, text, html) telling the owner a licence or permit is close to expiry or past it."""
    when = "has expired" if days_left < 0 else "expires today" if days_left == 0 else f"expires in {days_left} day{'s' if days_left != 1 else ''}"
    return _mail(f"{name} {when}", f"{name} {when}", f"Expiry date {expires_on}.", [("p", f"{name} {when} (expiry date {expires_on}). Renew it, then update the entry in LARIS.")],
                 "You got this email because this licence or permit is listed in your LARIS settings.")


def import_mail(what: str, when: str) -> tuple[str, str, str]:
    """(subject, text, html) for an overseas order: a document or deadline that needs the owner. LARIS files and ships nothing."""
    return _mail(what, what, when, [("p", f"{what}. {when}"), ("p", "Open the order in LARIS and its \"What to declare and pay\" guide. This is guidance, not legal or tax advice.")],
                 "You got this email because this order has overseas terms in your LARIS.")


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


def sst_mail(start, end, due, days_left: int) -> tuple[str, str, str]:
    """(subject, text, html) reminding the owner that the SST return for a taxable period is due. LARIS files nothing: the worksheet is prepared for MySST."""
    when = "is due today" if days_left == 0 else f"is due in {days_left} day{'s' if days_left != 1 else ''}"
    what = f"Your SST return for {start} to {end} {when} ({due})"
    return _mail(what, what, f"Prepare the worksheet in LARIS, then file on MySST.", [("p", f"{what}."), ("p", "Open Government in LARIS, prepare the SST worksheet for this period, and file the return on MySST yourself. Check the figures with your tax agent.")],
                 "You got this email because your business is marked SST registered and you chose a taxable period in LARIS.")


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


def license_mail(plan: str, seats: int, token: str, own_server: bool = False, custom: bool = False) -> tuple[str, str, str]:
    """(subject, text, html) telling a customer their licence is ready: a button to the Licence page and the key to paste."""
    b = base_url()
    if own_server:  # entered on the customer's own server, which needs the public key too
        from src import license as lic
        return _mail("Your LARIS Enterprise licence", "Your LARIS licence is ready", f"For your own server, {seats} seats.",
                     [("p", f"Your LARIS licence ({plan}, {seats} seats) is ready. It is for LARIS on your own server, not for this website."),
                      ("p", "1. While you set LARIS Enterprise up, enter this licence public key and this email address."), ("mono", lic.raw_key()),
                      *([("p", f"Use LARIS Enterprise {lic.CUSTOM_SINCE} or newer: older versions do not know this licence.")] if custom else []),
                      ("p", "2. When it runs, sign in there as the owner, open Licence and paste this licence key."), ("mono", token),
                      ("note", "Keep the licence key private: it works for one organisation.")],
                     "You got this email because a LARIS licence was issued for this address.")
    blocks = [("p", f"Your LARIS licence ({plan}, {seats} seats) is ready."),
              ("p", "Sign in as the owner with this email address, open Licence and accept it, or paste this key.")]
    if b:
        blocks.append(("button", "Open the Licence page", f"{b}/#/licence"))
    blocks += [("mono", token), ("note", "Keep it private: it works for one organisation.")]
    return _mail("Your LARIS licence key", "Your LARIS licence is ready", f"Your {plan} licence for {seats} seats is ready.", blocks,
                 "You got this email because a LARIS licence was issued for this address.")


def mac_confirm_mail(url: str) -> tuple[str, str, str]:
    """Asks the owner of an address to confirm it. Nothing typed on the page is echoed: the address is not proven yet."""
    return _mail("Confirm: tell me when LARIS for Mac is ready", "One more step", "Confirm your address and we will write once.",
                 [("p", "Someone asked us to tell this address when LARIS for Mac is ready."), ("button", "Confirm my address", url),
                  ("note", "We send one email when it is ready, then delete your address. If this was not you, ignore this email: the address is deleted after 7 days.")],
                 "You got this email because this address was entered on the LARIS download page.")


def mac_ready_mail(url: str) -> tuple[str, str, str]:
    return _mail("LARIS for Mac is ready", "LARIS for Mac is ready", "You asked us to tell you.",
                 [("p", "You asked us to tell you when LARIS for Mac is ready. It is on our download page now."), ("button", "Download LARIS for Mac", url),
                  ("note", "This is the only email about this. We have deleted your address from the list.")],
                 "You got this email because you confirmed this address on the LARIS download page.")


def ticket_mail(no: int, url: str, why: str) -> tuple[str, str, str]:
    """To the person who reported something: received ("new") or answered ("answer"). None of the words of the report are in it: the address is not proven."""
    new = why == "new"
    title = "We have your report" if new else "We answered your report"
    return _mail(f"LARIS report {no}: " + ("we have it" if new else "there is an answer"), title, "Follow it, add to it or delete it from one link.",
                 [("p", "Thank you for writing to us. Our answer will appear on the page below, and we will email you when it does." if new else "Our answer is on the page below. You can write back there."),
                  ("button", "Open the report", url),
                  ("note", "This link is private: anyone who has it can read the report. We never ask for a password or a code. If this was not you, open the link and delete the report.")],
                 f"You got this email because this address was entered in LARIS report {no}.")


def two_step_reset_mail(url: str, ready: str, hours: int, days: int) -> tuple[str, str, str]:
    return _mail("Two-step sign-in on your LARIS account will be switched off", "Two-step sign-in will be switched off", f"Not you? Stop it now. Nothing changes before {ready}.",
                 [("p", "Hello,"), ("p", "Someone told the LARIS team that you lost your phone and your recovery codes, and asked us to switch two-step sign-in off for your account."),
                  ("p", f"Nothing changes for {hours} hours. From {ready} you can sign in with your password alone, and two-step sign-in is then off. Set it up again straight away. This works for {days} days."),
                  ("note", "If this was not you, stop it now and change your password. We never ask for your password or a code."), ("button", "Stop this", url)],
                 "You got this email because it protects your LARIS account.")


def ticket_team_mail(no: int, app: str, what: str, url: str) -> tuple[str, str, str]:
    return _mail(f"{what}: {no} ({app})", f"{what}: {no}", f"About: {app}.", [("p", f"It is about: {app}. The words are on the desk only."), ("button", "Open the help desk", url)],
                 "You got this email because this address looks after the LARIS help desk.")
