"""Receivables: who owes the business money and for how long. Pure: rows in, a worked answer out. No database, no clock, no AI.

An open invoice is one that is not void and whose order still has a balance (order total less what was paid). Its age is counted from the
invoice's due date: an invoice with no due date is never overdue (it sits in `current`). Buckets follow the usual 30/60/90 aging report:
  current   not yet due (or no due date)
  1-30      1 to 30 days past due
  31-60     31 to 60 days past due
  61-90     61 to 90 days past due
  90+       more than 90 days past due
The reminder ladder is plain rules, never the AI: a friendly note just before the due date, then firmer ones at 7, 14 and 30 days overdue.
A level is sent once; the next level goes out only when its day is reached."""
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .mailer import day
from .safe import safe

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
BUCKETS = ("current", "1-30", "31-60", "61-90", "90+")
# level -> days overdue at which it is sent (negative: days before the due date). Level 1 goes out 3 days before the due date.
LADDER = {1: -3, 2: 7, 3: 14, 4: 30}
LANGS = ("en", "ms", "zh", "ta")


def q(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, ROUND_HALF_UP)


def days_overdue(due_on: date | None, today: date) -> int | None:
    """Whole days past the due date (negative = days still to go); None when there is no due date."""
    return None if due_on is None else (today - due_on).days


def bucket(days: int | None) -> str:
    if days is None or days <= 0:
        return "current"
    return "1-30" if days <= 30 else "31-60" if days <= 60 else "61-90" if days <= 90 else "90+"


def aging(rows: list[dict], today: date) -> dict:
    """rows: {job_id, invoice_no, customer, due_on (date|None), balance}. Rows with nothing left to pay are dropped.
    -> {as_of, totals {bucket: str}, outstanding, overdue, customers [{customer, total, buckets}], invoices [...]}"""
    totals = {b: ZERO for b in BUCKETS}
    per: dict[str, dict] = defaultdict(lambda: {b: ZERO for b in BUCKETS})
    invoices = []
    for r in rows:
        bal = q(r["balance"])
        if bal <= 0:
            continue
        d = days_overdue(r.get("due_on"), today)
        b = bucket(d)
        totals[b] += bal
        per[r["customer"] or "(no customer)"][b] += bal
        invoices.append({**r, "balance": bal, "days_overdue": max(d, 0) if d is not None else None, "bucket": b})
    invoices.sort(key=lambda i: (-(i["days_overdue"] or 0), i["invoice_no"] or ""))
    customers = sorted(({"customer": c, "total": sum(v.values(), ZERO), "buckets": v} for c, v in per.items()), key=lambda x: (-x["total"], x["customer"]))
    out = sum(totals.values(), ZERO)
    return {"as_of": today, "totals": totals, "outstanding": out, "overdue": out - totals["current"], "customers": customers, "invoices": invoices}


def due_level(days: int | None) -> int:
    """The highest reminder level whose day has been reached (0 = none yet)."""
    if days is None:
        return 0
    return max((lv for lv, at in LADDER.items() if days >= at), default=0)


def next_level(days: int | None, last_sent: int) -> int | None:
    """The level to send now, or None when the customer already got it (or nothing is due yet). Never skips back, never repeats."""
    lv = due_level(days)
    return lv if lv > last_sent else None


MSG = {
    "en": {1: "Hi {customer}, a friendly reminder that invoice {no} for RM{amount} from {business} is due on {due}. Thank you!",
           2: "Hi {customer}, invoice {no} for RM{amount} from {business} was due on {due} and is {days} days overdue. Please arrange payment or tell us if there is a problem.",
           3: "Hi {customer}, invoice {no} (RM{amount}, due {due}) is now {days} days overdue. Please settle it this week, or contact {business} to agree a plan.",
           4: "Hi {customer}, final reminder: invoice {no} (RM{amount}) is {days} days overdue. Please pay now or contact {business} today."},
    "ms": {1: "Hai {customer}, peringatan mesra: invois {no} bernilai RM{amount} daripada {business} perlu dibayar pada {due}. Terima kasih!",
           2: "Hai {customer}, invois {no} bernilai RM{amount} daripada {business} telah lewat {days} hari (tarikh akhir {due}). Sila jelaskan bayaran atau maklumkan kami jika ada masalah.",
           3: "Hai {customer}, invois {no} (RM{amount}, tarikh akhir {due}) kini lewat {days} hari. Sila jelaskan minggu ini atau hubungi {business} untuk persetujuan bayaran.",
           4: "Hai {customer}, peringatan akhir: invois {no} (RM{amount}) lewat {days} hari. Sila bayar sekarang atau hubungi {business} hari ini."},
    "zh": {1: "{customer} 您好，温馨提醒：{business} 的发票 {no}（RM{amount}）将于 {due} 到期。谢谢！",
           2: "{customer} 您好，{business} 的发票 {no}（RM{amount}）已于 {due} 到期，现已逾期 {days} 天。请安排付款，如有问题请告知我们。",
           3: "{customer} 您好，发票 {no}（RM{amount}，到期日 {due}）已逾期 {days} 天。请本周内付款，或联系 {business} 商定付款安排。",
           4: "{customer} 您好，最后提醒：发票 {no}（RM{amount}）已逾期 {days} 天。请立即付款或今天联系 {business}。"},
    "ta": {1: "வணக்கம் {customer}, அன்பான நினைவூட்டல்: {business} வழங்கிய RM{amount} மதிப்பிலான இன்வாய்ஸ் {no}-ஐச் செலுத்த வேண்டிய தேதி {due}. நன்றி!",
           2: "வணக்கம் {customer}, {business} வழங்கிய RM{amount} மதிப்பிலான இன்வாய்ஸ் {no}-இன் கடைசி தேதி {due}; {days} நாட்கள் தாமதமாகியுள்ளது. தயவுசெய்து பணம் செலுத்துங்கள், அல்லது ஏதேனும் சிக்கல் இருந்தால் சொல்லுங்கள்.",
           3: "வணக்கம் {customer}, இன்வாய்ஸ் {no} (RM{amount}, கடைசி தேதி {due}) இப்போது {days} நாட்கள் தாமதமாகியுள்ளது. இந்த வாரத்திற்குள் செலுத்துங்கள், அல்லது ஒரு திட்டத்தை ஒப்புக்கொள்ள {business}-ஐத் தொடர்புகொள்ளுங்கள்.",
           4: "வணக்கம் {customer}, இறுதி நினைவூட்டல்: இன்வாய்ஸ் {no} (RM{amount}) {days} நாட்கள் தாமதமாகியுள்ளது. இப்போதே செலுத்துங்கள் அல்லது இன்றே {business}-ஐத் தொடர்புகொள்ளுங்கள்."},
}


def reminder_text(level: int, lang: str, *, customer: str, invoice_no: str, amount, due_on: date | None, days: int, business: str) -> str:
    """The fixed wording for a level, in the customer's language (English when the language is unknown). The owner's amounts come from the ledger."""
    lang = lang if lang in MSG else "en"
    t = MSG[lang][level]
    return t.format(customer=customer or "there", no=invoice_no, amount=f"{q(amount):,.2f}", due=day(due_on, lang) if due_on else "-",
                    days=max(days, 0), business=business or "us")


CSV_HEAD = ("Invoice", "Customer", "Due date", "Days overdue", "Bucket", "Balance (RM)")


def aging_csv(report: dict) -> str:
    """The aging report as CSV for the accountant. Cells that start with = + - @ are prefixed with ' so a spreadsheet never runs them as a formula."""
    import csv
    import io

    def cell(v):
        return safe("" if v is None else str(v))
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(CSV_HEAD)
    for i in report["invoices"]:
        w.writerow([cell(i["invoice_no"]), cell(i["customer"]), i["due_on"].isoformat() if i.get("due_on") else "", i["days_overdue"] if i["days_overdue"] is not None else "",
                    i["bucket"], f"{i['balance']:.2f}"])
    w.writerow([])
    for b in BUCKETS:
        w.writerow([f"Total {b}", "", "", "", "", f"{report['totals'][b]:.2f}"])
    w.writerow(["Total outstanding", "", "", "", "", f"{report['outstanding']:.2f}"])
    return buf.getvalue()
