"""The Supplier Passport as one A4 PDF (English or Malay) with the business's letterhead or logo and a QR of the link. Lines come from passport.build();
nothing is added here. Fonts, letterhead and logo handling are src/quote_pdf.py's, the layout follows src/finpack.py."""
import io

from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import quote_pdf

WORDS = {
    "title": {"en": "JS-SEZ Supplier Passport", "ms": "Pasport Pembekal JS-SEZ"},
    "updated": {"en": "Last updated", "ms": "Dikemas kini"},
    "verified": {"en": "VERIFIED", "ms": "DISAHKAN"}, "measured": {"en": "MEASURED", "ms": "DIUKUR"}, "self_declared": {"en": "SELF-DECLARED", "ms": "DINYATAKAN SENDIRI"},
    "insufficient": {"en": "NOT ENOUGH RECORDS YET", "ms": "REKOD BELUM CUKUP"}, "not_provided": {"en": "NOT PROVIDED", "ms": "TIADA MAKLUMAT"},
    "key": {"en": "VERIFIED: confirmed by a third party. MEASURED: calculated by LARIS from the supplier's own records, with the period shown. SELF-DECLARED: stated by the supplier and not checked. No AI makes these figures.",
            "ms": "DISAHKAN: disahkan pihak ketiga. DIUKUR: dikira oleh LARIS daripada rekod pembekal sendiri, dengan tempoh dinyatakan. DINYATAKAN SENDIRI: dinyatakan pembekal dan tidak disemak. Tiada AI menghasilkan angka ini."},
    "scan": {"en": "Open the live passport", "ms": "Buka pasport terkini"},
}


def qr_drawing(url: str, size: float) -> Drawing:
    """The same reportlab QR as duitnow.svg (level M, quiet zone 4), as a flowable for the PDF."""
    w = qr.QrCodeWidget(url, barLevel="M", barBorder=4)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(w)
    return d


def pdf(p: dict, org: dict, lang: str, url: str | None) -> bytes:
    lang = "ms" if lang == "ms" else "en"
    quote_pdf._fonts()
    st = ParagraphStyle("b", fontName=quote_pdf._base(lang), fontSize=8.5, leading=11, shaping=1)
    P = lambda text, bold=False, size=8.5, color=colors.black: Paragraph(f"<b>{quote_pdf._rich(text, lang)}</b>" if bold else quote_pdf._rich(text, lang), st.clone("p", fontSize=size, leading=size * 1.3, textColor=color))  # noqa: E731
    w = lambda k: WORDS[k][lang]  # noqa: E731
    paper = quote_pdf._logo(org.get("letterhead_data_url"), A4)
    logo = quote_pdf._logo(org.get("logo_data_url"))
    green = colors.HexColor("#0f5c47")
    story = []
    if not paper and logo:
        story.append(logo)
    head = [P(w("title"), True, 18, green), P(p["business"], True, 12), P(f"{w('updated')}: {p['generated_at'].replace('T', ' ')[:16]} UTC", size=8)]
    if url:
        story.append(Table([[head, [qr_drawing(url, 24 * mm), P(w("scan"), size=7)]]], colWidths=[140 * mm, 32 * mm], style=[("VALIGN", (0, 0), (-1, -1), "TOP")]))
    else:
        story += head
    story += [Spacer(1, 3 * mm), P(w("key"), size=7.5), Spacer(1, 2 * mm)]
    for g in p["groups"]:
        rows = [[P(i["name"][lang], True), P(i["value"][lang] if i["value"] else "-"), P(w(i["label"]), True, 7.5, green if i["label"] == "verified" else colors.black),
                 P(i["evidence"][lang] if i["evidence"] else "", size=7.5)] for i in g["items"]]
        if not rows:
            continue
        story += [P(g["name"][lang], True, 10, green), Table(rows, colWidths=[44 * mm, 42 * mm, 26 * mm, 60 * mm], style=TableStyle(
            [("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5e0d9")), ("VALIGN", (0, 0), (-1, -1), "TOP")])), Spacer(1, 2 * mm)]

    def behind(canvas, _doc):
        if paper:
            paper.drawOn(canvas, (A4[0] - paper.drawWidth) / 2, A4[1] - paper.drawHeight)
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title=f"{w('title')}: {p['business']}", author=p["business"], leftMargin=16 * mm, rightMargin=16 * mm,
                      **({"topMargin": 42 * mm, "bottomMargin": 36 * mm} if paper else {"topMargin": 14 * mm, "bottomMargin": 14 * mm})).build(story, onFirstPage=behind, onLaterPages=behind)
    return buf.getvalue()
