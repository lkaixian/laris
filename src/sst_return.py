"""SST return worksheet: the figures an owner keys into MySST for one taxable period, worked out from the invoices and credit notes LARIS issued. LARIS does
NOT file: JKDM / MySST has no public API. Pure code (rows in, figures out), plus the CSV and PDF of the worksheet. No model is called; money is Decimal to the cent.

What is certain and what is not (read before trusting a number):
  * Figures are by invoice date (accrual), the same basis as accounting_export.sst_summary. A business that files service tax on money received needs its tax agent.
  * Frozen invoice lines carry only the document's SST total, not a rate, so the rate shown for a group is the effective rate (SST / net) snapped to the nearest
    standard rate (5, 6, 8, 10) when the cent rounding explains the gap. A tiny invoice can land on a neighbouring rate; the totals are exact either way.
  * LARIS keeps one tax type per business (sales tax or service tax, set in e-invoice settings); a business that charges both must split the figures by hand.
  * The field layout of the SST-02 return is NOT confirmed from any source in this repository, so the figures are grouped by meaning and LAYOUT_STATUS says so.
  * The taxable period (two months) and the filing deadline (last day of the month after the period ends) are the commonly stated rules and are marked to verify."""
import calendar
import csv
import io
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from . import doc_layout, quote_pdf
from .myinvois import q
from .safe import safe

LABEL = "Prepared from LARIS records for you to file on MySST yourself. Check with your tax agent."
LAYOUT_STATUS = "TO VERIFY"
STANDARD_RATES = (Decimal(5), Decimal(6), Decimal(8), Decimal(10))
FILING_MONTHS_AFTER = 1  # TO VERIFY with RMCD: the return is due by the end of the month after the taxable period
REMIND_DAYS = 7
TAX_NAMES = {"01": "Sales tax", "02": "Service tax"}


def _month_end(n: int) -> date:
    y, m = divmod(n, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1])


def period_of(day: date, parity: int) -> tuple[date, date]:
    """The two-month taxable period holding `day`. parity 1: Jan-Feb, Mar-Apr ... ; parity 2: Feb-Mar, Apr-May ... Dec-Jan."""
    n = day.year * 12 + day.month - 1
    start = n - ((n - (parity - 1)) % 2)
    return date(start // 12, start % 12 + 1, 1), _month_end(start + 1)


def deadline(end: date) -> date:
    return _month_end(end.year * 12 + end.month - 1 + FILING_MONTHS_AFTER)


def recent_periods(parity: int, today: date, count: int = 6) -> list[dict]:
    """The period holding today and the ones before it, newest first, each with its filing deadline and whether it has ended."""
    out, d = [], today
    for _ in range(count):
        s, e = period_of(d, parity)
        out.append({"start": s, "end": e, "deadline": deadline(e), "ended": e < today})
        d = date(s.year - (s.month == 1), (s.month - 2) % 12 + 1, 1)  # the month before this period starts
    return out


def next_deadline(parity: int, today: date) -> dict:
    """The earliest filing deadline that has not passed (today counts): the period it belongs to."""
    return min((p for p in recent_periods(parity, today, 4) if p["deadline"] >= today), key=lambda p: p["deadline"])


def _rate(net: Decimal, tax: Decimal) -> Decimal:
    raw = (tax / net * 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    slack = Decimal("0.5") / net  # percentage points the cent rounding of the tax can move the rate
    near = min(STANDARD_RATES, key=lambda s: abs(s - raw))
    return near if abs(near - raw) <= slack + Decimal("0.01") else raw


def worksheet(rows: list[dict], start: date, end: date, tax_type: str = "02") -> dict:
    """rows: the invoices query of api/accounting.py ({doc_no, kind, issued_on, customer, tax_total, total, against}). Only documents issued start..end count."""
    zero = Decimal("0.00")
    groups: dict[Decimal, dict] = {}
    exempt = {"net": zero, "documents": []}
    credits = {"taxed_net": zero, "tax": zero, "untaxed_net": zero, "documents": []}
    for r in sorted(rows, key=lambda r: (r["issued_on"], r["doc_no"])):
        if not start <= r["issued_on"] <= end:
            continue
        tax = q(r.get("tax_total") or 0)
        net = q(r["total"]) - tax
        doc = {"doc_no": r["doc_no"], "issued_on": r["issued_on"], "customer": r.get("customer") or "", "net": net, "tax": tax}
        if r["kind"] == "credit_note":
            credits["documents"].append({**doc, "against": r.get("against") or ""})
            credits["taxed_net" if tax else "untaxed_net"] += net
            credits["tax"] += tax
        elif tax:
            g = groups.setdefault(_rate(net, tax) if net > 0 else Decimal(0), {"rate": None, "net": zero, "tax": zero, "documents": []})
            g["net"] += net
            g["tax"] += tax
            g["documents"].append(doc)
        else:
            exempt["net"] += net
            exempt["documents"].append(doc)
    sections = [{**g, "rate": f"{k:g}"} for k, g in sorted(groups.items())]
    taxable = sum((g["net"] for g in sections), zero)
    tax_charged = sum((g["tax"] for g in sections), zero)
    return {"period": {"from": start, "to": end}, "tax_type": TAX_NAMES[tax_type], "basis": "invoice date", "layout": LAYOUT_STATUS, "label": LABEL,
            "sections": sections, "not_taxed": exempt, "credit_notes": credits,
            "totals": {"taxable_sales": taxable, "tax_charged": tax_charged, "not_taxed_sales": exempt["net"],
                       "credit_notes_taxed": credits["taxed_net"], "credit_notes_tax": credits["tax"], "credit_notes_untaxed": credits["untaxed_net"],
                       "taxable_after_credit": taxable - credits["taxed_net"], "tax_payable": tax_charged - credits["tax"], "not_taxed_after_credit": exempt["net"] - credits["untaxed_net"]}}


HEAD = ("Section", "Rate %", "Document", "Date", "Customer", "Against", "Net sales", "SST")


def csv_text(w: dict) -> str:
    """One row per document, then the totals; every text cell passes the formula-injection guard (src/safe.py). A credit note's amounts are negative."""
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\r\n")
    out.writerow([safe(LABEL)])
    out.writerow([safe(f"{w['tax_type']}, {w['period']['from']} to {w['period']['to']}, by {w['basis']}. Field layout of the SST-02 return: {w['layout']}.")])
    out.writerow(HEAD)
    for g in w["sections"]:
        for d in g["documents"]:
            out.writerow([safe("Taxable sales"), g["rate"], safe(d["doc_no"]), d["issued_on"], safe(d["customer"]), "", d["net"], d["tax"]])
    for d in w["not_taxed"]["documents"]:
        out.writerow([safe("Sales without SST"), "", safe(d["doc_no"]), d["issued_on"], safe(d["customer"]), "", d["net"], d["tax"]])
    for d in w["credit_notes"]["documents"]:
        out.writerow([safe("Credit notes deducted"), "", safe(d["doc_no"]), d["issued_on"], safe(d["customer"]), safe(d["against"]), -d["net"], -d["tax"]])
    t = w["totals"]
    for label, net, tax in (("Total taxable sales", t["taxable_sales"], t["tax_charged"]), ("Total sales without SST", t["not_taxed_sales"], ""),
                            ("Total credit notes", -(t["credit_notes_taxed"] + t["credit_notes_untaxed"]), -t["credit_notes_tax"]),
                            ("Taxable sales after credit notes", t["taxable_after_credit"], ""), ("SST to declare (after credit notes)", "", t["tax_payable"])):
        out.writerow([safe(label), "", "", "", "", "", net, tax])
    return buf.getvalue()


_t = doc_layout._t
WORDS = {
    "title": _t("SST return worksheet", "Lembaran kerja pulangan SST", "SST 申报工作表", "SST return worksheet"),
    "label": _t(LABEL, "Disediakan daripada rekod LARIS untuk anda failkan sendiri di MySST. Semak dengan ejen cukai anda.", "根据 LARIS 记录整理，供您自行在 MySST 申报。请向税务代理核对。", LABEL),
    "layout": _t("Field layout of the SST-02 return: TO VERIFY. Figures are grouped by meaning.", "Susun atur medan SST-02: PERLU DISAHKAN. Angka dikumpulkan mengikut maksud.", "SST-02 栏位布局：待核实。数字按含义分组。", "Field layout of the SST-02 return: TO VERIFY. Figures are grouped by meaning."),
    "basis": _t("Counted by invoice date.", "Dikira mengikut tarikh invois.", "按发票日期计算。", "Counted by invoice date."),
    "taxable": _t("Taxable sales", "Jualan bercukai", "应税销售", "Taxable sales"), "rate": _t("rate", "kadar", "税率", "rate"),
    "exempt": _t("Sales without SST (exempt, zero-rated or not subject: LARIS does not record which)", "Jualan tanpa SST (dikecualikan, kadar sifar atau tidak tertakluk: LARIS tidak merekodkan yang mana)",
                 "无 SST 的销售（豁免、零税率或不适用：LARIS 不记录属于哪一种）", "Sales without SST (exempt, zero-rated or not subject: LARIS does not record which)"),
    "credits": _t("Credit notes deducted", "Nota kredit ditolak", "已扣减的贷项通知单", "Credit notes deducted"),
    "doc": _t("Document", "Dokumen", "单据", "Document"), "date": _t("Date", "Tarikh", "日期", "Date"), "net": _t("Net sales", "Jualan bersih", "净销售额", "Net sales"), "sst": _t("SST", "SST", "SST", "SST"),
    "totals": _t("To key into MySST", "Untuk dimasukkan ke MySST", "需填入 MySST 的数字", "To key into MySST"),
    "t_taxable": _t("Taxable sales", "Jualan bercukai", "应税销售", "Taxable sales"), "t_tax": _t("SST charged", "SST dikenakan", "已收 SST", "SST charged"),
    "t_exempt": _t("Sales without SST", "Jualan tanpa SST", "无 SST 销售", "Sales without SST"), "t_credit": _t("Credit notes (net, taxed)", "Nota kredit (bersih, bercukai)", "贷项通知单（净额，含税部分）", "Credit notes (net, taxed)"),
    "t_credit_tax": _t("Credit notes SST", "SST nota kredit", "贷项通知单 SST", "Credit notes SST"), "t_after": _t("Taxable sales after credit notes", "Jualan bercukai selepas nota kredit", "扣减贷项后的应税销售", "Taxable sales after credit notes"),
    "t_pay": _t("SST to declare", "SST untuk diisytiharkan", "应申报 SST", "SST to declare"), "period": _t("Taxable period", "Tempoh bercukai", "课税期间", "Taxable period"), "none": _t("None in this period.", "Tiada dalam tempoh ini.", "本期没有。", "None in this period."),
}


def pdf(w: dict, business: str, lang: str = "en") -> bytes:
    """A4 worksheet: the totals first, then every document behind each figure. Multi-page when there are many invoices."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    quote_pdf._fonts()
    base = quote_pdf._base(lang)
    green, muted, line = colors.HexColor("#0f5c47"), colors.HexColor("#4a515a"), colors.HexColor("#d5e0d9")
    p = lambda text, size=9, bold=False, color=colors.black, **kw: Paragraph(quote_pdf._rich(text, lang), ParagraphStyle("x", fontName="Ubuntu-Bold" if bold and base == "Ubuntu" else base, fontSize=size, leading=size * 1.3, textColor=color, **kw))
    W = lambda k: WORDS[k].get(lang) or WORDS[k]["en"]
    right = {"alignment": 2}
    m = lambda x: f"{x:,.2f}"
    story = [p(W("title"), 18, True, green), p(f"{business}  |  {w['tax_type']}", 11, True), p(f"{W('period')}: {w['period']['from']} - {w['period']['to']}  |  {W('basis')}", 9, color=muted), Spacer(1, 2 * mm)]
    box = Table([[p(W("label"), 10, True, colors.HexColor("#8a5a00"))], [p(W("layout"), 8, color=colors.HexColor("#8a5a00"))]], colWidths=[170 * mm])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff3d6")), ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#8a5a00"))]))
    t = w["totals"]
    tot = [(W("t_taxable"), t["taxable_sales"]), (W("t_tax"), t["tax_charged"]), (W("t_exempt"), t["not_taxed_sales"]), (W("t_credit"), t["credit_notes_taxed"]),
           (W("t_credit_tax"), t["credit_notes_tax"]), (W("t_after"), t["taxable_after_credit"]), (W("t_pay"), t["tax_payable"])]
    tt = Table([[p(W("totals"), 10, True), ""]] + [[p(k, 9, k == W("t_pay")), p(m(v), 9, k == W("t_pay"), **right)] for k, v in tot], colWidths=[120 * mm, 50 * mm])
    tt.setStyle(TableStyle([("SPAN", (0, 0), (1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 0.8, green), ("LINEBELOW", (0, 1), (-1, -1), 0.25, line)]))
    story += [box, Spacer(1, 3 * mm), tt]

    def block(title, docs, sign=1):
        story.extend([Spacer(1, 4 * mm), p(title, 10, True)])
        if not docs:
            story.append(p(W("none"), 8, color=muted))
            return
        head = [p(W(k), 8, color=muted) for k in ("doc", "date")] + [p("", 8), p(W("net"), 8, color=muted, **right), p(W("sst"), 8, color=muted, **right)]
        body = [[p(d["doc_no"], 8), p(str(d["issued_on"]), 8), p(d["customer"], 8), p(m(sign * d["net"]), 8, **right), p(m(sign * d["tax"]), 8, **right)] for d in docs]
        tb = Table([head] + body, colWidths=[30 * mm, 24 * mm, 66 * mm, 25 * mm, 25 * mm], repeatRows=1)
        tb.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, green), ("LINEBELOW", (0, 1), (-1, -1), 0.25, line), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(tb)

    for g in w["sections"]:
        block(f"{W('taxable')}, {W('rate')} {g['rate']}%: {m(g['net'])} / SST {m(g['tax'])}", g["documents"])
    if not w["sections"]:
        block(W("taxable"), [])
    block(f"{W('exempt')}: {m(w['not_taxed']['net'])}", w["not_taxed"]["documents"])
    block(f"{W('credits')}: -{m(w['credit_notes']['taxed_net'] + w['credit_notes']['untaxed_net'])} / SST -{m(w['credit_notes']['tax'])}", w["credit_notes"]["documents"], -1)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(line)
        canvas.line(20 * mm, 16 * mm, A4[0] - 20 * mm, 16 * mm)
        para = p(W("label"), 8, color=muted)
        para.wrapOn(canvas, A4[0] - 40 * mm, 10 * mm)
        para.drawOn(canvas, 20 * mm, 9 * mm)
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=14 * mm, bottomMargin=20 * mm, title=W("title")).build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
