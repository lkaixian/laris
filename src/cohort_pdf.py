"""The one-page "Cohort impact report" a programme partner downloads (GET /api/partner/cohorts/{id}/report.pdf).
Every figure is already worked out by the database and src/api/partner.py; this file only lays them out (fonts, words and colours come from
src/quote_pdf.py and src/doc_layout.py). No model is called. Tamil wording falls back to English until a native reader has checked it."""
import io

from reportlab.graphics.shapes import Drawing, Line, PolyLine, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import doc_layout, quote_pdf

_t = doc_layout._t
NOTE = "Figures come from each business's own LARIS records. Not audited."
WORDS = {
    "title": _t("Cohort impact report", "Laporan impak kohort", "队列成效报告", "Cohort impact report"),
    "period": _t("Period", "Tempoh", "期间", "Period"), "to": _t("to", "hingga", "至", "to"), "made": _t("made", "dibuat", "生成于", "made"),
    "synthetic": _t("SYNTHETIC DEMO DATA: these are not real businesses.", "DATA DEMO SINTETIK: ini bukan perniagaan sebenar.", "合成演示数据：并非真实企业。", "SYNTHETIC DEMO DATA: these are not real businesses."),
    "smes": _t("Businesses", "Perniagaan", "企业数", "Businesses"), "avg": _t("Average score now", "Skor purata kini", "当前平均分", "Average score now"),
    "median": _t("Median score now", "Skor median kini", "当前中位分", "Median score now"), "ba": _t("Average, join to now", "Purata, sertai hingga kini", "平均分：加入时至今", "Average, join to now"),
    "chart": _t("Readiness score by week (line: average, dashed: median)", "Skor kesediaan mengikut minggu (garis: purata, putus-putus: median)",
                "每周就绪度分数（实线：平均，虚线：中位）", "Readiness score by week (line: average, dashed: median)"),
    "checks": _t("Businesses passing each check", "Perniagaan lulus setiap semakan", "各项检查的通过比例", "Businesses passing each check"),
    "gaps": _t("Top 3 gaps across the cohort", "3 jurang teratas dalam kohort", "队列最大的三项差距", "Top 3 gaps across the cohort"),
    "missing": _t("not passing", "belum lulus", "未通过", "not passing"),
    "rows": _t("Businesses", "Perniagaan", "企业", "Businesses"), "score": _t("Score", "Skor", "分数", "Score"), "passed": _t("Checks passed", "Semakan lulus", "通过项数", "Checks passed"),
    "district": _t("District", "Daerah", "地区", "District"), "more": _t("more not listed", "lagi tidak disenaraikan", "其余未列出", "more not listed"),
    "few": _t("A group figure is shown only when at least {} businesses are in the cohort.", "Angka kumpulan hanya ditunjukkan apabila sekurang-kurangnya {} perniagaan dalam kohort.",
              "队列至少有 {} 家企业时才显示群体数据。", "A group figure is shown only when at least {} businesses are in the cohort."),
    "note": _t(NOTE, "Angka datang daripada rekod LARIS setiap perniagaan sendiri. Tidak diaudit.", "数字来自各企业自己的 LARIS 记录，未经审计。", NOTE),
    "sme": _t("SME", "PKS", "企业", "SME"),
}
CHECKS = {
    "sst": _t("SST registration", "Pendaftaran SST", "SST 登记", "SST registration"), "einvoice": _t("E-invoice details", "Butiran e-invois", "电子发票资料", "E-invoice details"),
    "quote_speed": _t("Quote turnaround", "Masa siapkan sebut harga", "报价速度", "Quote turnaround"), "on_time": _t("On-time delivery", "Penghantaran tepat masa", "准时交付", "On-time delivery"),
    "esg": _t("ESG records", "Rekod ESG", "ESG 记录", "ESG records"), "chain": _t("Complete paperwork", "Dokumen lengkap", "文件齐全", "Complete paperwork"), "terms": _t("Payment terms", "Terma bayaran", "付款条款", "Payment terms"),
    "pdpa": _t("Data protection contact", "Hubungan perlindungan data", "数据保护联系人", "Data protection contact"), "waste": _t("Waste log", "Log sisa", "废料记录", "Waste log"),
    "sgd": _t("Quoting in SGD", "Sebut harga dalam SGD", "以新币报价", "Quoting in SGD"),
}
GREEN, MUTED = colors.HexColor("#0f5c47"), colors.HexColor("#4a515a")


def _w(table, key, lang):
    return table[key].get(lang) or table[key]["en"]


def _chart(series, lang, width=170 * mm, height=46 * mm):
    d = Drawing(width, height)
    left, bottom, top = 22, 12, height - 6
    plot_w, plot_h = width - left - 8, top - bottom
    for v in (0, 50, 100):
        y = bottom + plot_h * v / 100
        d.add(Line(left, y, left + plot_w, y, strokeColor=colors.HexColor("#d5e0d9"), strokeWidth=0.5))
        d.add(String(left - 4, y - 3, str(v), fontName="Ubuntu", fontSize=7, textAnchor="end", fillColor=MUTED))
    if series:
        from datetime import date
        t = [date.fromisoformat(s["week_of"]).toordinal() for s in series]
        span = (t[-1] - t[0]) or 1
        xy = lambda s, k, i: (left + plot_w * (t[i] - t[0]) / span if len(t) > 1 else left + plot_w / 2, bottom + plot_h * float(s[k]) / 100)
        for k, dash in (("avg", None), ("median", [3, 2])):
            pts = [c for i, s in enumerate(series) for c in xy(s, k, i)]
            if len(series) > 1:
                d.add(PolyLine(pts, strokeColor=GREEN if k == "avg" else MUTED, strokeWidth=1.6 if k == "avg" else 1, strokeDashArray=dash))
            elif k == "avg":
                d.add(String(pts[0], pts[1], "•", fontName="Ubuntu", fontSize=10, fillColor=GREEN, textAnchor="middle"))
        d.add(String(left, 2, series[0]["week_of"], fontName="Ubuntu", fontSize=7, fillColor=MUTED))
        d.add(String(left + plot_w, 2, series[-1]["week_of"], fontName="Ubuntu", fontSize=7, fillColor=MUTED, textAnchor="end"))
    return d


def render(rep: dict, lang: str = "en") -> bytes:
    """A4, one page. `rep` is src/api/partner.report(): the cohort, the head count, series, shares, gaps, before / after and the SME rows."""
    quote_pdf._fonts()
    base = quote_pdf._base(lang)
    p = lambda text, size=9, bold=False, color=colors.black, **kw: Paragraph(quote_pdf._rich(text, lang), ParagraphStyle("x", fontName="Ubuntu-Bold" if bold and base == "Ubuntu" else base, fontSize=size, leading=size * 1.3, textColor=color, **kw))
    W = lambda k: _w(WORDS, k, lang)
    co = rep["cohort"]
    story = [p(W("title"), 18, True, GREEN), p(f"{co['name']}  |  {co['partner']}", 11, True)]
    rng = rep["range"]
    story.append(p(f"{W('period')}: {rng['from']} {W('to')} {rng['to']}  |  {rep['generated_on']}" if rng else f"{rep['generated_on']}", 9, color=MUTED))
    story.append(Spacer(1, 3 * mm))
    if co["synthetic"]:
        banner = Table([[p(W("synthetic"), 10, True, colors.HexColor("#8a5a00"))]], colWidths=[170 * mm])
        banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff3d6")), ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#8a5a00"))]))
        story += [banner, Spacer(1, 3 * mm)]
    now, ba = rep["now"], rep["before_after"]
    kpi = [[W("smes"), W("avg"), W("median"), W("ba")], [str(rep["members"]), f"{now['avg']:g}%" if now else "-", f"{now['median']:g}%" if now else "-",
                                                    f"{ba['before']:g}% → {ba['after']:g}%" if ba else "-"]]
    t = Table([[p(v, 8, color=MUTED) for v in kpi[0]], [p(v, 14, True) for v in kpi[1]]], colWidths=[34 * mm, 44 * mm, 44 * mm, 48 * mm])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d5e0d9")), ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5e0d9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [t, Spacer(1, 3 * mm)]
    if not rep["enough"]:
        story.append(p(W("few").format(rep["min_group"]), 10))
    else:
        story += [p(W("chart"), 9, True), _chart(rep["series"], lang), Spacer(1, 2 * mm)]
        rows = [[p(_w(CHECKS, c["key"], lang) if c["key"] in CHECKS else c["key"], 8), p(f"{c['pct']}%  ({c['passing']}/{c['total']})", 8)] for c in rep["checks"]]
        left = Table([[p(W("checks"), 9, True), ""]] + rows, colWidths=[44 * mm, 28 * mm])
        left.setStyle(TableStyle([("SPAN", (0, 0), (1, 0)), ("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN), ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#d5e0d9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        gaps = [p(f"{i}. {_w(CHECKS, g['key'], lang) if g['key'] in CHECKS else g['key']}: {g['missing']}/{g['total']} {W('missing')}", 9) for i, g in enumerate(rep["gaps"], 1)]
        right = Table([[p(W("gaps"), 9, True)]] + [[g] for g in gaps], colWidths=[86 * mm])
        right.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN)]))
        story.append(Table([[left, right]], colWidths=[76 * mm, 92 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
    smes = rep["smes"]
    if smes:
        story += [Spacer(1, 3 * mm), p(W("rows"), 9, True)]
        shown = smes[:12]
        head = [p(W(k), 8, color=MUTED) for k in ("sme", "district", "score", "passed")]
        body = [[p(s["name"] or f"{W('sme')} {s['ref']}", 8), p((s["district"] or "-").replace("_", " ").title(), 8),
                 p(f"{s['score']}%" if s["score"] is not None else "-", 8), p(f"{s['done']}/{s['total']}" if s["done"] is not None else "-", 8)] for s in shown]
        tb = Table([head] + body, colWidths=[70 * mm, 40 * mm, 25 * mm, 33 * mm])
        tb.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, 0), 0.8, GREEN), ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#d5e0d9")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story.append(tb)
        if len(smes) > len(shown):
            story.append(p(f"+{len(smes) - len(shown)} {W('more')}", 8, color=MUTED))
    note = W("note")

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#d5e0d9"))
        canvas.line(20 * mm, 16 * mm, A4[0] - 20 * mm, 16 * mm)
        para = p(note, 8, color=MUTED)
        para.wrapOn(canvas, A4[0] - 40 * mm, 10 * mm)
        para.drawOn(canvas, 20 * mm, 9 * mm)
        canvas.restoreState()

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=14 * mm, bottomMargin=20 * mm, title=W("title")).build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
