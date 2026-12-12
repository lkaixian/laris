"""The financing evidence pack: what a lender or a programme officer can read about the business, taken only from its own LARIS records.
Fixed rules over stored rows: no model is called, nothing is estimated except where a line says so, nothing is audited. Money is Decimal, half up to the cent.
The PDF reuses src/quote_pdf.py (fonts, the business's letterhead, logo and chop) and src/doc_layout.py (language words)."""
import io
from datetime import date, timedelta
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import doc_layout, quote_pdf, readiness
from . import receivables as rcv
from .myinvois import q

_t = doc_layout._t
NOTE = "Generated from the business's own LARIS records. Not audited."
ZERO = Decimal("0.00")
MONTHS = 12
WEEKS = 12

# Funding schemes: for information only, never an eligibility claim. Each has its source and the date it was last checked.
SCHEMES = [
    {"name": "Johor Entrepreneur Micro Financing Scheme", "provider": "Johor State Government",
     "offer": "An extra RM100 million interest-free, announced in Johor Budget 2027", "source": "Bernama, 26 Nov 2026", "checked": "2026-12-12"},
    {"name": "CIMB JS-SEZ financing", "provider": "CIMB",
     "offer": "RM10 billion commitment for the JS-SEZ, of which RM1.15 billion had gone to SMEs", "source": "New Straits Times, 6 Feb 2026", "checked": "2026-12-12"},
    {"name": "Strategic Co-Investment Fund (CoSIF)", "provider": "MITI",
     "offer": "An extra RM200 million under Budget 2026", "source": "MITI, 14 Oct 2025", "checked": "2026-12-12"},
]
SCHEME_NOTE = "For information. Check eligibility and terms with the provider; LARIS does not say whether you qualify."


def _month_starts(today: date) -> list[date]:
    y, m = today.year, today.month
    out = []
    for _ in range(MONTHS):
        out.append(date(y, m, 1))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return out[::-1]


def gather(c, tid, today: date, invoices: list[dict], open_rows: list[dict]) -> dict:
    """invoices: api/accounting.INVOICES rows for the 12 months; open_rows: receivables OPEN rows. Everything else is read here."""
    starts = _month_starts(today)
    rows = {s: {"month": f"{s:%Y-%m}", "invoiced": ZERO, "credited": ZERO, "paid": ZERO} for s in starts}
    for r in invoices:
        s = r["issued_on"].replace(day=1)
        if s in rows:
            rows[s]["credited" if r["kind"] == "credit_note" else "invoiced"] += q(r["total"])
    for p in c.execute("""select paid_on, case when reverses_payment_id is null then amount else -amount end as amount from payments
                          where tenant_id=%s and paid_on >= %s and paid_on <= %s""", (tid, starts[0], today)).fetchall():
        s = p["paid_on"].replace(day=1)
        if s in rows:
            rows[s]["paid"] += q(p["amount"])
    months = [{**v, "net_sales": v["invoiced"] - v["credited"]} for v in rows.values()]
    f = readiness.facts(c, tid, today)
    rep = readiness.checks(f)
    snaps = c.execute("select week_of, score from readiness_snapshots where tenant_id=%s order by week_of desc limit %s", (tid, WEEKS)).fetchall()[::-1]
    t = c.execute("select coalesce(display_name, name) as name, address, ssm_no, einvoice_tin, sst_registered, sst_no from tenants where id=%s", (tid,)).fetchone()
    esg = c.execute("""select count(distinct month) filter (where kind='electricity') as electricity_months, count(*) as entries from esg_entries
                       where tenant_id=%s and month > %s""", (tid, today - timedelta(days=365))).fetchone()
    pct = lambda good, total: None if not total else round(100 * good / total)
    return {"business": {"name": t["name"], "address": t["address"], "ssm_no": t["ssm_no"]}, "as_of": today, "months": months,
            "totals": {"net_sales": sum((m["net_sales"] for m in months), ZERO), "paid": sum((m["paid"] for m in months), ZERO)},
            "receivables": rcv.aging(open_rows, today), "on_time_pct": pct(f["on_time"], f["dated"]), "chain_pct": pct(f["complete"], f["done"]),
            "sst": {"registered": bool(t["sst_registered"]), "number": t["sst_no"] if t["sst_registered"] else None},
            "einvoice": {"details_complete": all(f[k] for k in ("einvoice_tin", "einvoice_msic", "einvoice_state", "einvoice_postcode")), "lhdn_verified_on": f["tin_verified_on"]},
            "readiness": {"score": rep["score"], "done": rep["done"], "total": rep["total"], "trend": [{"week_of": s["week_of"], "score": s["score"]} for s in snaps]},
            "esg": {"electricity_months": esg["electricity_months"], "entries": esg["entries"], "waste_entries": f["waste12"],
                    "note": "Electricity and waste are typed or logged by the business; any carbon figure is an estimate."},
            "schemes": SCHEMES, "scheme_note": SCHEME_NOTE, "note": NOTE}


W = {
    "title": _t("Financing evidence pack", "Pek bukti pembiayaan", "融资证明材料", "Financing evidence pack"),
    "asof": _t("As of", "Setakat", "截至", "As of"),
    "sales": _t("Sales and payments, last 12 months", "Jualan dan bayaran, 12 bulan lepas", "近 12 个月销售与收款", "Sales and payments, last 12 months"),
    "month": _t("Month", "Bulan", "月份", "Month"), "inv": _t("Invoiced", "Diinvois", "开票", "Invoiced"), "cn": _t("Credit notes", "Nota kredit", "贷项通知单", "Credit notes"),
    "net": _t("Net sales", "Jualan bersih", "净销售额", "Net sales"), "paid": _t("Received", "Diterima", "已收款", "Received"), "total": _t("Total", "Jumlah", "合计", "Total"),
    "aging": _t("Money owed to the business", "Wang tertunggak kepada perniagaan", "客户欠款", "Money owed to the business"),
    "ops": _t("How the business runs", "Bagaimana perniagaan beroperasi", "运营情况", "How the business runs"),
    "ontime": _t("Jobs delivered on time (last 90 days)", "Kerja dihantar tepat masa (90 hari lepas)", "准时交付的工单（近 90 天）", "Jobs delivered on time (last 90 days)"),
    "chain": _t("Jobs with complete paperwork (last 90 days)", "Kerja dengan dokumen lengkap (90 hari lepas)", "文件齐全的工单（近 90 天）", "Jobs with complete paperwork (last 90 days)"),
    "sst": _t("SST", "SST", "SST", "SST"), "einv": _t("E-invoice details", "Butiran e-invois", "电子发票资料", "E-invoice details"),
    "reg": _t("Registered", "Berdaftar", "已登记", "Registered"), "notreg": _t("Not registered", "Tidak berdaftar", "未登记", "Not registered"),
    "complete": _t("complete", "lengkap", "齐全", "complete"), "incomplete": _t("incomplete", "tidak lengkap", "不齐全", "incomplete"),
    "lhdn": _t("tax number verified with LHDN on", "nombor cukai disahkan dengan LHDN pada", "税号已于以下日期经 LHDN 核实", "tax number verified with LHDN on"),
    "nolhdn": _t("not verified with LHDN", "belum disahkan dengan LHDN", "尚未经 LHDN 核实", "not verified with LHDN"),
    "ready": _t("JS-SEZ readiness score", "Skor kesediaan JS-SEZ", "JS-SEZ 就绪度分数", "JS-SEZ readiness score"),
    "trend": _t("Score by week", "Skor mengikut minggu", "每周分数", "Score by week"),
    "esg": _t("ESG records", "Rekod ESG", "ESG 记录", "ESG records"),
    "schemes": _t("Funding schemes (for information)", "Skim pembiayaan (untuk maklumat)", "融资计划（仅供参考）", "Funding schemes (for information)"),
    "none": _t("no records", "tiada rekod", "无记录", "no records"), "chop": _t("Company chop", "Cop syarikat", "公司印章", "Company chop"),
    "note": _t(NOTE, "Dijana daripada rekod LARIS perniagaan sendiri. Tidak diaudit.", "根据企业自己的 LARIS 记录生成，未经审计。", NOTE),
    "schemenote": _t(SCHEME_NOTE, "Untuk maklumat. Semak kelayakan dan syarat dengan pemberi; LARIS tidak menyatakan sama ada anda layak.",
                     "仅供参考。请向提供方确认资格与条款；LARIS 不判断您是否符合条件。", SCHEME_NOTE),
    "src": _t("Source", "Sumber", "来源", "Source"), "checked": _t("checked", "disemak", "核对于", "checked"),
}


def pdf(d: dict, org: dict, lang: str = "en") -> bytes:
    """A4 pack. `org` holds the business's images from the tenant row: logo_data_url, chop_data_url, letterhead_data_url."""
    quote_pdf._fonts()
    base = quote_pdf._base(lang)
    st = ParagraphStyle("b", fontName=base, fontSize=9, leading=11.5, shaping=1)
    P = lambda text, bold=False, size=9, color=colors.black, **kw: Paragraph(f"<b>{quote_pdf._rich(text, lang)}</b>" if bold else quote_pdf._rich(text, lang), st.clone("p", fontSize=size, leading=size * 1.3, textColor=color, **kw))
    w = lambda k: W[k].get(lang) or W[k]["en"]
    right = lambda text: Paragraph(quote_pdf._rich(text, lang), st.clone("r", alignment=TA_RIGHT))
    paper = quote_pdf._logo(org.get("letterhead_data_url"), A4)
    logo = quote_pdf._logo(org.get("logo_data_url"))
    money = lambda x: f"{x:,.2f}"
    green = colors.HexColor("#0f5c47")
    grid = lambda t: t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, green), ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#d5e0d9")),
                                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e1f0e8")), ("VALIGN", (0, 0), (-1, -1), "TOP")])) or t
    b = d["business"]
    story = []
    if not paper:
        if logo:
            story.append(logo)
        story += [P(b["name"], True, 14), *([P(b["address"])] if b["address"] else [])]
    story += [P(" | ".join(x for x in (f"SSM {b['ssm_no']}" if b["ssm_no"] else "", f"SST {d['sst']['number']}" if d["sst"]["number"] else "") if x) or " "),
              Spacer(1, 3 * mm), P(w("title"), True, 18, green), P(f"{w('asof')} {d['as_of']:%Y-%m-%d}", size=9), Spacer(1, 3 * mm), P(w("sales"), True, 11)]
    rows = [[P(w(k), True) for k in ("month", "inv", "cn", "net", "paid")]]
    rows += [[P(m["month"]), right(money(m["invoiced"])), right(money(m["credited"])), right(money(m["net_sales"])), right(money(m["paid"]))] for m in d["months"]]
    rows.append([P(w("total"), True), "", "", right(money(d["totals"]["net_sales"])), right(money(d["totals"]["paid"]))])
    story += [grid(Table(rows, repeatRows=1, colWidths=[28 * mm, 36 * mm, 36 * mm, 36 * mm, 36 * mm])), Spacer(1, 4 * mm), P(w("aging"), True, 11)]
    rcv_ = d["receivables"]
    ar = [[P(k, True) for k in ("current", "1-30", "31-60", "61-90", "90+", w("total"))]]
    ar.append([right(money(rcv_["totals"][k])) for k in rcv.BUCKETS] + [right(money(rcv_["outstanding"]))])
    story += [grid(Table(ar)), Spacer(1, 4 * mm), P(w("ops"), True, 11)]
    pct = lambda v: "-" if v is None else f"{v}%"
    ei = d["einvoice"]
    ops = [[P(w("ontime")), right(pct(d["on_time_pct"]))], [P(w("chain")), right(pct(d["chain_pct"]))],
           [P(w("sst")), right(w("reg") if d["sst"]["registered"] else w("notreg"))],
           [P(w("einv")), right(f"{w('complete') if ei['details_complete'] else w('incomplete')}; " + (f"{w('lhdn')} {ei['lhdn_verified_on']}" if ei["lhdn_verified_on"] else w("nolhdn")))],
           [P(w("ready")), right(f"{d['readiness']['score']}/100 ({d['readiness']['done']}/{d['readiness']['total']})")],
           [P(w("trend")), right(", ".join(f"{s['score']}" for s in d["readiness"]["trend"]) or w("none"))],
           [P(w("esg")), right(f"{d['esg']['electricity_months']}/12 electricity, {d['esg']['waste_entries']} waste ({d['esg']['note']})")]]
    story += [grid(Table(ops, colWidths=[75 * mm, 97 * mm])), Spacer(1, 4 * mm), P(w("schemes"), True, 11), P(w("schemenote"), size=8)]
    story += [P(f"{s['name']} ({s['provider']}): {s['offer']}. {w('src')}: {s['source']}, {w('checked')} {s['checked']}.", size=8) for s in d["schemes"]]
    chop = quote_pdf._logo(org.get("chop_data_url"), (44 * mm, 24 * mm))
    story += [Spacer(1, 6 * mm), chop or P(w("chop")), Spacer(1, 3 * mm), P(w("note"), size=8)]

    def behind(canvas, _doc):
        if paper:
            paper.drawOn(canvas, (A4[0] - paper.drawWidth) / 2, A4[1] - paper.drawHeight)
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title=f"{w('title')}: {b['name']}", author=b["name"], leftMargin=16 * mm, rightMargin=16 * mm,
                      **({"topMargin": 42 * mm, "bottomMargin": 36 * mm} if paper else {})).build(story, onFirstPage=behind, onLaterPages=behind)
    return buf.getvalue()
