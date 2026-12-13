"""The supplier purchase order as a PDF: English, with Chinese headings added when the supplier reads Chinese. Lines are in the supplier's currency, with the
Incoterm and its named place. It is a purchase order, not a customs document: it shows no duty or tax estimate and files nothing with anyone."""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import incoterms, quote_pdf

# English first; the Chinese is added beside it only when the supplier's languages include zh
H = {"po": ("PURCHASE ORDER", "采购订单"), "no": ("PO no.", "订单号"), "date": ("Date", "日期"), "ref": ("Reference", "参考号"), "buyer": ("Buyer", "买方"),
     "supplier": ("Supplier", "供应商"), "attn": ("Attention", "联系人"), "terms": ("Delivery terms", "交货条款"), "currency": ("Currency", "币种"),
     "desc": ("Description", "品名"), "qty": ("Qty", "数量"), "uom": ("Unit", "单位"), "price": ("Unit price", "单价"), "amount": ("Amount", "金额"),
     "sub": ("Subtotal", "小计"), "disc": ("Discount", "折扣"), "total": ("Total", "合计"), "note": ("Notes", "备注"),
     "ask": ("Please confirm the price, the quantity and the ready date, and send the commercial invoice, the packing list and, where it applies, the certificate of origin with the goods.",
             "请确认价格、数量和备货日期，并随货附上商业发票、装箱单和（如适用）原产地证书。"),
     "foot": ("Prepared with LARIS. This purchase order is a request to buy; it is not a customs document.", "由 LARIS 制作。本采购订单为采购要求，并非海关单据。")}


def _h(key: str, zh: bool) -> str:
    en, cn = H[key]
    return f"{en} / {cn}" if zh else en


def render(m: dict) -> bytes:
    """m: doc_no, date, ref, currency, incoterm, incoterm_place, buyer {name, address, ssm_no}, supplier {name, address, attention, country, languages},
    lines [{description, qty, uom, unit_price, amount}], subtotal, discount, total, note."""
    quote_pdf._fonts()
    zh = "zh" in (m["supplier"].get("languages") or [])
    P = lambda s, st=None: Paragraph(quote_pdf._rich(s, "en"), st or body)  # noqa: E731
    body = ParagraphStyle("b", fontName="Ubuntu", fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=body, fontSize=8, leading=10, textColor=colors.HexColor("#444444"))
    big = ParagraphStyle("t", parent=body, fontName="Ubuntu-Bold", fontSize=16, leading=20)
    bold = ParagraphStyle("bb", parent=body, fontName="Ubuntu-Bold")
    cur = m["currency"]
    term = f"{m['incoterm']} {m['incoterm_place']}".strip() if m.get("incoterm") else None
    buf = io.BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{m['doc_no']}")
    meta = [[P(_h("no", zh), small), P(m["doc_no"], bold), P(_h("date", zh), small), P(str(m["date"]))],
            [P(_h("ref", zh), small), P(m.get("ref") or "-"), P(_h("currency", zh), small), P(cur, bold)]]
    if term:
        meta.append([P(_h("terms", zh), small), P(f"Incoterms 2020: {term}", bold), "", ""])
    mt = Table(meta, colWidths=[32 * mm, 56 * mm, 28 * mm, 58 * mm])
    mt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")] + ([("SPAN", (1, 2), (3, 2))] if term else [])))
    def party(key, p):
        lines = [P(_h(key, zh), small), P(p["name"], bold)] + [P(x) for x in (p.get("address"), p.get("country_name"), f"{_h('attn', zh)}: {p['attention']}" if p.get("attention") else None) if x]
        return lines
    pt = Table([[party("buyer", m["buyer"]), party("supplier", m["supplier"])]], colWidths=[87 * mm, 87 * mm])
    pt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")), ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    head = [P(_h(k, zh), bold) for k in ("desc", "qty", "uom", "price", "amount")]
    head[3], head[4] = P(f"{_h('price', zh)} ({cur})", bold), P(f"{_h('amount', zh)} ({cur})", bold)
    rows = [head] + [[P(x["description"]), P(x["qty"]), P(x["uom"]), P(x["unit_price"]), P(x["amount"])] for x in m["lines"]]
    lt = Table(rows, colWidths=[78 * mm, 18 * mm, 18 * mm, 30 * mm, 30 * mm], repeatRows=1)
    lt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef3")), ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8d1d8")),
                            ("ALIGN", (3, 0), (4, -1), "RIGHT")]))
    tot = [[P(_h("sub", zh)), P(f"{cur} {m['subtotal']}")]]
    if m.get("discount") and m["discount"] != "0.00":
        tot.append([P(_h("disc", zh)), P(f"- {cur} {m['discount']}")])
    tot.append([P(_h("total", zh), bold), P(f"{cur} {m['total']}", bold)])
    tt = Table(tot, colWidths=[40 * mm, 40 * mm], hAlign="RIGHT")
    tt.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.black)]))
    out = [P(_h("po", zh), big), Spacer(1, 4 * mm), mt, Spacer(1, 4 * mm), pt, Spacer(1, 5 * mm), lt, Spacer(1, 3 * mm), tt, Spacer(1, 5 * mm)]
    if m.get("note"):
        out += [P(_h("note", zh), small), P(m["note"]), Spacer(1, 3 * mm)]
    out += [P(_h("ask", zh)), Spacer(1, 6 * mm), P(_h("foot", zh), small)]
    pdf.build(out)
    return buf.getvalue()
