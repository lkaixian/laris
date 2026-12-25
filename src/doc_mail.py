"""What goes with an order's papers when they are sent to the customer: the email in the shop's own look, and the one-line message for Telegram and
WhatsApp, in the language of the business's documents. Built from the customer model, so there is no cost in it."""
from datetime import date

from . import mailer

W = {
    "en": dict(proforma="Proforma {no}", invoice="Invoice {no}", receipt="Receipt {no}", delivery_order="Delivery order {no}", subject="{doc} from {org}", dear="Dear {who},",
               l_proforma="To start your order, please pay the deposit of {amt}.", l_invoice="Your order is ready to be paid: {amt} is left to pay.", l_invoice_paid="Here is your invoice. It is already paid in full.",
               l_receipt="We received {amt}. Thank you.", l_delivery_order="Here is the list of what we are delivering to you.", l_sign="Please check what arrived and confirm it on this page.",
               deposit="Deposit", total="Total", left="Left to pay", due="Please pay by", got="Received", online="Pay the deposit securely online", pay="See it and pay", see="See your order", sign="Check and confirm",
               page="On that page you see your order, how to pay, and every document.", pdf="The document is attached as a PDF.",
               ask="Questions? Reply to this email and {org} gets it.", call="Questions? Contact {org} at {phone}. Replies to this email do not reach them.",
               deaf="Replies to this email do not reach {org}. Use the contact you already have for them.", foot="{org} sent you this with LARIS.", own="{org} sent you this."),
    "ms": dict(proforma="Proforma {no}", invoice="Invois {no}", receipt="Resit {no}", delivery_order="Pesanan penghantaran {no}", subject="{doc} daripada {org}", dear="{who},",
               l_proforma="Untuk memulakan pesanan anda, sila bayar deposit sebanyak {amt}.", l_invoice="Pesanan anda sedia untuk dibayar: baki {amt}.", l_invoice_paid="Berikut ialah invois anda. Ia telah dibayar sepenuhnya.",
               l_receipt="Kami telah menerima {amt}. Terima kasih.", l_delivery_order="Berikut ialah senarai barang yang kami hantar kepada anda.", l_sign="Sila semak barang yang tiba dan sahkan di halaman ini.",
               deposit="Deposit", total="Jumlah keseluruhan", left="Baki", due="Sila bayar sebelum", got="Diterima", online="Bayar deposit dalam talian dengan selamat", pay="Lihat dan bayar", see="Lihat pesanan anda", sign="Semak dan sahkan",
               page="Di halaman itu anda melihat pesanan, cara membayar, dan setiap dokumen.", pdf="Dokumen ini dilampirkan sebagai PDF.",
               ask="Ada soalan? Balas e-mel ini dan {org} akan menerimanya.", call="Ada soalan? Hubungi {org} di {phone}. Balasan kepada e-mel ini tidak sampai kepada mereka.",
               deaf="Balasan kepada e-mel ini tidak sampai kepada {org}. Gunakan hubungan mereka yang anda sedia ada.", foot="{org} menghantar ini kepada anda dengan LARIS.", own="{org} menghantar ini kepada anda."),
    "zh": dict(proforma="形式发票 {no}", invoice="发票 {no}", receipt="收据 {no}", delivery_order="送货单 {no}", subject="{org} 的{doc}", dear="{who}，您好：",
               l_proforma="请支付订金 {amt}，我们即可开始处理您的订单。", l_invoice="您的订单可以付款了：尚余 {amt}。", l_invoice_paid="这是您的发票，已全部付清。",
               l_receipt="我们已收到 {amt}，谢谢您。", l_delivery_order="这是我们为您送货的清单。", l_sign="请核对收到的货品，并在此页面确认。",
               deposit="订金", total="总计", left="未付余额", due="请于此日期前付款", got="已收", online="在线安全支付订金", pay="查看并付款", see="查看您的订单", sign="核对并确认",
               page="在该页面可以查看订单、付款方式和所有单据。", pdf="单据见附件 PDF。",
               ask="有疑问？直接回复此邮件，{org} 就会收到。", call="有疑问？请致电 {phone} 联系 {org}。回复此邮件对方不会收到。",
               deaf="回复此邮件，{org} 不会收到。请使用您已有的联系方式。", foot="{org} 通过 LARIS 向您发送。", own="{org} 向您发送。"),
    "ta": dict(proforma="ப்ரோஃபார்மா {no}", invoice="விலைப்பட்டியல் {no}", receipt="ரசீது {no}", delivery_order="டெலிவரி ஆணை {no}", subject="{org} வழங்கும் {doc}", dear="{who},",
               l_proforma="உங்கள் ஆர்டரைத் தொடங்க, {amt} முன்பணத்தைச் செலுத்தவும்.", l_invoice="உங்கள் ஆர்டருக்குப் பணம் செலுத்தலாம்: {amt} மீதமுள்ளது.", l_invoice_paid="இதோ உங்கள் விலைப்பட்டியல். முழுவதும் செலுத்தப்பட்டுவிட்டது.",
               l_receipt="{amt} பெற்றோம். நன்றி.", l_delivery_order="நாங்கள் உங்களுக்கு வழங்கும் பொருட்களின் பட்டியல் இதோ.", l_sign="வந்த பொருட்களைச் சரிபார்த்து இந்தப் பக்கத்தில் உறுதிப்படுத்தவும்.",
               deposit="முன்பணம்", total="மொத்தம்", left="மீதம்", due="செலுத்த வேண்டிய கடைசி நாள்", got="பெற்றது", online="முன்பணத்தைப் பாதுகாப்பாக ஆன்லைனில் செலுத்த", pay="பார்த்து செலுத்தவும்", see="உங்கள் ஆர்டரைப் பார்க்கவும்", sign="சரிபார்த்து உறுதிப்படுத்தவும்",
               page="அந்தப் பக்கத்தில் உங்கள் ஆர்டர், செலுத்தும் வழி, எல்லா ஆவணங்களையும் காணலாம்.", pdf="ஆவணம் PDF ஆக இணைக்கப்பட்டுள்ளது.",
               ask="கேள்விகள் உள்ளதா? இந்த மின்னஞ்சலுக்குப் பதிலளித்தால் {org} பெறும்.", call="கேள்விகள் உள்ளதா? {org} ஐ {phone} இல் அழைக்கவும். இந்த மின்னஞ்சலுக்கான பதில் அவர்களைச் சேராது.",
               deaf="இந்த மின்னஞ்சலுக்கான பதில் {org} ஐச் சேராது. உங்களிடம் உள்ள தொடர்பைப் பயன்படுத்தவும்.", foot="{org} இதை LARIS மூலம் உங்களுக்கு அனுப்பியது.", own="{org} இதை உங்களுக்கு அனுப்பியது."),
}


def _amount(kind: str, m: dict):
    """The one figure the message is about: the deposit asked for, what is left, or what was received. A delivery order says no money."""
    return {"proforma": (m.get("deposit") or {}).get("amount"), "invoice": m.get("balance_due"), "receipt": m.get("total")}.get(kind)


def _money(m: dict, x) -> str:
    return f"{'RM' if m['currency'] == 'MYR' else m['currency']} {x:,.2f}"


def _say(kind: str, m: dict, lang: str, sign: bool):
    w, amt = W.get(lang) or W["en"], _amount(kind, m)
    org = " ".join(m["issuer"]["name"].split())
    say = lambda k, **kw: w[k].format(no=m["doc_no"], org=org, amt=_money(m, amt) if amt is not None else "", **kw)
    return w, org, say, "l_sign" if sign else "l_invoice_paid" if kind == "invoice" and not amt else f"l_{kind}"


def line(kind: str, m: dict, lang: str, url: str | None = None, sign: bool = False, own: str | None = None) -> str:
    """The message for a chat: which paper, from whom, what it asks, and the customer's page."""
    _, org, say, k = _say(kind, m, lang, sign)
    return f"{org}: {say(kind)}. {say(k)}" + (f"\n{own}" if own and not sign else "") + (f"\n{url}" if url else "")


def quote_line(m: dict, lang: str, url: str | None = None, own: str | None = None) -> str:
    """The same for a quotation: its number, the total, and the page to accept it on."""
    q = mailer.Q.get(lang) or mailer.Q["en"]
    return (q["subject"].format(no=m["doc_no"], org=" ".join(m["issuer"]["name"].split())) + (f"\n{q['total']}: {_money(m, m['total'])}" if m.get("total") is not None else "") + (f"\n{own}" if own else "")
            + (f"\n{q['go']}: {url}" if url else ""))


def mail(kind: str, m: dict, lang: str, url: str | None = None, sign: bool = False, logo: dict | None = None, white_label: bool = False,
         own: str | None = None) -> tuple[str, str, str]:
    """(subject, text, html) of a paper sent by email. sign: the delivery page to confirm on, with no PDF attached. own: the shop's own words (api/mail_own.py)."""
    w, org, say, k = _say(kind, m, lang, sign)
    i, facts = m["issuer"], []
    money = lambda x: _money(m, x)
    if kind in ("proforma", "invoice"):
        facts.append((w["total"], money(m["total"])))
    if kind == "proforma":
        facts.append((w["deposit"], money(_amount(kind, m))))
    if kind == "invoice":
        facts.append((w["left"], money(m["balance_due"])))
        if m.get("due_on") and m["balance_due"]:
            facts.append((w["due"], mailer.day(date.fromisoformat(str(m["due_on"])), lang)))
    if kind == "receipt":
        facts += [(w["got"], money(m["total"])), (w["left"], money(m["balance_due"]))]
    c = m["customer"]
    blocks = [("p", say("dear", who=c["attention"] or c["name"])), ("p", say(k)), *(("p", x) for x in (own or "").splitlines() if not sign)] + ([("facts", facts)] if facts else [])
    if url:
        blocks += [("button", w["sign" if sign else "pay" if kind == "proforma" or kind == "invoice" and m["balance_due"] else "see"], url)] + ([] if sign else [("note", w["page"])])
    blocks += ([] if sign else [("note", w["pdf"])]) + [("p", say("ask") if i.get("email") else say("call", phone=i["phone"]) if i.get("phone") else say("deaf"))]
    return mailer._mail(say("subject", doc=say(kind)), say(kind), say(k), blocks, say("own" if white_label else "foot"), brand=org, lang=lang,
                        color=i.get("brand_color") or "#0f5c47", logo=("logo", *logo["size"]) if logo else None)
