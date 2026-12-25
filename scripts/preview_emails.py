"""python scripts/preview_emails.py OUTDIR : every email LARIS sends, as .html and .txt plus an index.html, built by the real code with made-up names."""
import base64
import io
import os
import sys
from datetime import date
from decimal import Decimal
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import doc_mail, invite_mail, mailer, ticket_mail  # noqa: E402

TICKET = {"no": 1042, "mail_key": "0a1b2c3d4e5f"}
ANSWER = {"en": "Please update to the newest version.\nIf the list stays empty, send us a picture of the page.", "ms": "Sila kemas kini kepada versi terbaharu.",
          "zh": "请更新到最新版本。", "ta": "புதிய பதிப்புக்குப் புதுப்பிக்கவும்."}
os.environ.setdefault("MAILTRAP_INBOUND_ADDRESS", "desk@example.com"), os.environ.setdefault("MAILTRAP_INBOUND_ID", "1")

WEB, DAY = "https://example.com", date(2026, 12, 31)


def _logo() -> str:
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (300, 120), "#ffffff")
    ImageDraw.Draw(im).rounded_rectangle((20, 20, 280, 100), 40, fill="#c8102e")
    out = io.BytesIO()
    im.save(out, "PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def _quote(lang: str, color: str | None = None, logo: bool = False, email: str | None = "sales@example.com", n: int = 3, white: bool = False):
    names = ["Name card, 300 gsm, both sides", "Bunting 2 x 5 ft with stand", "Sticker sheet A4, waterproof"]
    lines = [{"description": names[i % 3], "qty": Decimal(2 + i), "uom": "pcs", "amount": Decimal(1450 + i * 35), "is_header": False} for i in range(n)]
    m = {"doc_no": "QT-2026-0042", "customer": {"name": "Sample Customer", "attention": None}, "valid_until": DAY, "currency": "MYR", "total": Decimal("4455"), "lines": lines,
         "issuer": {"name": "Sample Print Shop", "email": email, "phone": "03-0000 0000", "brand_color": color, "logo_url": _logo() if logo else None}}
    pic = mailer.shop_logo(m["issuer"]["logo_url"])
    s, t, h = mailer.quote_mail(m, "Delivery to Batu Pahat is included.", f"{WEB}/#/q/sample", lang, pic, white)
    return s, t, h.replace("cid:logo", _logo()) if pic else h


def _paper(kind: str, lang: str = "en", color: str | None = "#c8102e", logo: bool = True, sign: bool = False):
    m = {"doc_no": {"proforma": "PF", "invoice": "INV", "receipt": "RC", "delivery_order": "DO"}[kind] + "-2026-0042", "currency": "MYR", "total": Decimal("4455"), "balance_due": Decimal("2227.5"),
         "deposit": {"amount": Decimal("2227.5")}, "due_on": str(DAY), "customer": {"name": "Sample Customer", "attention": None},
         "issuer": {"name": "Sample Print Shop", "email": "sales@example.com", "phone": "03-0000 0000", "brand_color": color, "logo_url": _logo() if logo else None}}
    s, t, h = doc_mail.mail(kind, m, lang, f"{WEB}/#/o/sample", sign, mailer.shop_logo(m["issuer"]["logo_url"]))
    return s, t, h.replace("cid:logo", _logo())


def samples() -> dict:
    m = mailer
    return {
        "quote": _quote("en", "#c8102e", True), "quote-yellow-ms": _quote("ms", "#ffd400", n=12, white=True), "quote-zh": _quote("zh", "#1f6f4a", email=None), "quote-ta": _quote("ta", "#1d4ed8"),
        "proforma": _paper("proforma"), "invoice-ms": _paper("invoice", "ms"), "receipt-zh": _paper("receipt", "zh", "#1f6f4a"), "delivery-ta": _paper("delivery_order", "ta", None, False), "sign": _paper("delivery_order", sign=True),
        "verify": m.verification_mail("482913"), "sign-in": m.login_code_mail("482913"), "reset": m.reset_mail("482913"),
        "phone": m.phone_paired_mail("Sample phone", True), "passkey": m.passkey_added_mail("Sample laptop"), "two-step": m.two_step_reset_mail(WEB, "31 Dec 2026, 09:00 (Malaysia time)", 72, 7),
        "invite": invite_mail.invite_mail("Sample Print Shop", "staff", "Sample Owner", WEB), "partner": invite_mail.partner_invite_mail("Sample Partner", "Group A", WEB),
        "jobs": m.job_reminder_mail("Sample", [{"doc_no": f"QT-2026-00{i}", "customer": "Sample Customer", "days_overdue": i} for i in range(3)], WEB),
        **{f"plan-{k}": m.plan_mail(k, "Standard", 9900, DAY, WEB, "B-1") for k in ("bill", "soon", "last", "overdue", "halted", "paid")},
        "permit": m.permit_mail("Business licence", DAY, 12), "import": m.import_mail("form_e", "PO-2026-0001", DAY), "sst": m.sst_mail(DAY, DAY, DAY, 7),
        "report": m.report_mail("Sample Print Shop", DAY, DAY), "licence-asked": m.licence_asked_mail("Sample", "Standard", 5, "R-1"),
        **{f"{k}-{x}": f(x) for x in ("ms", "zh", "ta") for k, f in {
            "sign-in": lambda x: m.login_code_mail("482913", x), "two-step": lambda x: m.two_step_reset_mail(WEB, "31 Dec 2026, 09:00", 72, 7, x), "phone": lambda x: m.phone_paired_mail("Sample phone", True, x),
            "jobs": lambda x: m.job_reminder_mail("Sample", [{"doc_no": "QT-2026-001", "customer": "Sample Customer", "days_overdue": 2}], WEB, x), "plan": lambda x: m.plan_mail("halted", "Standard", 9900, DAY, WEB, "B-1", x),
            "sst": lambda x: m.sst_mail(DAY, DAY, DAY, 7, x), "report": lambda x: m.report_mail("Sample Print Shop", DAY, DAY, x), "invite": lambda x: invite_mail.invite_mail("Sample Print Shop", "staff", "Sample Owner", WEB, x)}.items()},
        "licence": m.license_mail("Standard", 5, "SAMPLE." + "x" * 200),
        "ship-ask": m.shipping_request_mail(WEB, "Johor", "Singapore"), "ship-review": m.shipping_review_mail(WEB),
        "board-verify": m.opp_verify_mail(WEB), "board-live": m.opp_manage_mail(WEB), "board-new": m.opp_alert_mail("Printing", "Johor", DAY, WEB),
        "mac-confirm": m.mac_confirm_mail(WEB), "mac-ready": m.mac_ready_mail(WEB),
        **{f"ticket-new-{x}": ticket_mail.mail({**TICKET, "lang": x}, WEB) for x in ("en", "ta")},
        **{f"ticket-answer-{x}": ticket_mail.mail({**TICKET, "lang": x}, WEB, ANSWER[x], x == "ms") for x in ANSWER}, "ticket-team": m.ticket_team_mail(1042, "web", "A new report", WEB),
    }


def main(out: str) -> None:
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("APP_PUBLIC_URL", WEB)
    links = []
    for name, (subject, text, html) in samples().items():
        (d / f"{name}.html").write_text(html, encoding="utf-8")
        (d / f"{name}.txt").write_text(text, encoding="utf-8")
        links.append(f'<li><a href="{name}.html">{escape(subject)}</a> (<a href="{name}.txt">{name}</a>)</li>')
    (d / "index.html").write_text(f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Email previews</title><ul>{"".join(links)}</ul></html>', encoding="utf-8")
    print(f"{len(links)} emails in {d / 'index.html'}")


if __name__ == "__main__":
    main(sys.argv[1])
