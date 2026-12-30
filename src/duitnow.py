"""DuitNow QR for an order: the shop's own QR from its bank, with this order's amount and bill number put in. Also svg(), the QR drawing used elsewhere.

Format: PayNet, DuitNow QR, Merchant Presented Mode, QR Data Object V1.5 (docs.paynet.my, read 2026-12-23). Field 26 must hold the acquirer's (bank's) code and
a merchant number that bank gave out, so LARIS cannot make a code from a phone or SSM number: it starts from the bank's code and changes only
01 (one payment), 54 (amount), 62-01 (bill number) and 63 (checksum). A code with field 82 carries the bank's own hash of its content and is never changed.
PayNet does not say every bank accepts a code changed this way: the owner scans one first, and can choose to show the bank's code as it is."""
import re
from decimal import ROUND_HALF_UP, Decimal

from reportlab.graphics import renderSVG
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing

AID = "A0000006150001"   # DuitNow in Malaysia (field 26, part 00)
CURRENCY_MYR = "458"
MAX_PIXELS = 40_000_000
EMV = re.compile(r"0002\d\d")   # how every payment QR of the EMVCo family begins (01 abroad, 02 for DuitNow)
# PayNet table 9. Only for showing the owner whose code it is; a code from a bank not listed here still works.
BANKS = {"501664": "Affin Bank", "504374": "Alliance Bank", "432134": "Al Rajhi Bank", "564169": "AmBank", "603346": "Bank Islam", "589267": "Bank Rakyat", "564167": "Bank Muamalat",
         "589373": "Agrobank", "420709": "BSN", "629152": "Bank of China", "501854": "CIMB Bank", "589170": "Citibank", "588830": "Hong Leong Bank", "589836": "HSBC", "639406": "KFH",
         "588734": "Maybank", "432310": "MBSB Bank", "504324": "OCBC Bank", "564162": "Public Bank", "564160": "RHB Bank", "539981": "Standard Chartered", "519469": "UOB",
         "629295": "AEON Bank", "629303": "Boost Bank", "629279": "GXBank", "629311": "KAF Digital Bank", "629287": "Ryt Bank", "890012": "BigPay", "890061": "Boost",
         "890160": "Curlec", "890020": "Fave", "890038": "Finexus", "890103": "GHL", "890046": "GrabPay", "890079": "iPay88", "890111": "Merchantrade", "890087": "Razer Merchant Services",
         "890095": "Revenue Solution", "890129": "Setel", "890004": "ShopeePay", "890053": "Touch 'n Go eWallet", "890350": "Wise"}

# Wallets with a QR of their own, known by its address. Shown unchanged: LARIS cannot put an amount in it.
WALLETS = ((re.compile(r"https?://([a-z0-9-]+\.)*alipay\.com/", re.I), "Alipay"), (re.compile(r"(wxp|weixin)://", re.I), "WeChat Pay"),
           (re.compile(r"https?://([a-z0-9-]+\.)*tngdigital\.com\.my/", re.I), "Touch 'n Go eWallet"))


class QrError(ValueError):
    pass


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE: polynomial 0x1021, initial value 0xFFFF, no reflection, no final xor. crc16(b'123456789') == 0x29B1."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def tlv(tag: str, value: str) -> str:
    if len(value) > 99:
        raise QrError(f"field {tag} is longer than 99 characters")
    return f"{tag}{len(value):02d}{value}"


def _split(text: str) -> dict:
    """{tag: value} in the order they appear."""
    out, i = {}, 0
    while i < len(text):
        tag, n = text[i:i + 2], text[i + 2:i + 4]
        if not (tag.isdigit() and n.isdigit()) or tag in out or i + 4 + int(n) > len(text):
            raise QrError("a field is cut short")
        out[tag] = text[i + 4:i + 4 + int(n)]
        i += 4 + int(n)
    return out


def _join(f: dict) -> str:
    return "".join(tlv(k, v) for k, v in f.items())


def parse(payload: str) -> dict:
    """Read a payload back to {tag: value} (top level) and check its checksum. Raises QrError when it is not a valid payload."""
    if not re.fullmatch(r"[\x20-\x7e]{12,1000}", payload or "") or payload[-8:-4] != "6304":
        raise QrError("not a payment QR")
    if f"{crc16(payload[:-4].encode('ascii')):04X}" != payload[-4:].upper():
        raise QrError("the checksum does not match")
    return _split(payload)


def check(payload: str) -> dict:
    """Is this the lasting DuitNow QR a bank gives a shop? -> {merchant, bank, fixed}; fixed = the bank sealed it, so the amount cannot be added."""
    f = parse(payload)
    acc = _split(f.get("26", ""))
    if acc.get("00") != AID or not re.fullmatch(r"\d{1,6}", acc.get("01", "")) or not acc.get("02"):
        raise QrError("this is not a DuitNow QR from a bank")
    if acc["01"] == "898989":
        raise QrError("this is a JomPAY QR. Use the DuitNow QR your bank gave you for receiving money")
    if f.get("53") != CURRENCY_MYR or f.get("58") != "MY" or not f.get("59"):
        raise QrError("this QR is not for a business in Malaysia paid in ringgit")
    if f.get("01") != "11" or "54" in f:
        raise QrError("this QR is for one payment only. Use the one your bank gave you to print and keep")
    return {"merchant": f["59"], "bank": BANKS.get(acc["01"], f"Bank code {acc['01']}"), "fixed": "82" in f}


def describe(payload: str) -> dict:
    """check(), or for any other lasting QR a wallet gives (its own link, another country's QR) the same shape with duitnow False: it is only ever shown unchanged."""
    try:
        return {**check(payload), "duitnow": True}
    except QrError as why:
        if not re.fullmatch(r"[\x20-\x7e]{1,1000}", payload or ""):
            raise QrError("this QR cannot be used for payments") from why
        if EMV.match(payload):    # a payment QR: refuse a damaged one, one for a single payment, and JomPAY, which is for bills
            f = parse(payload)
            if "54" in f or f.get("01") == "12" or "JomPAY" in str(why):
                raise
            return {"merchant": f.get("59", ""), "bank": "", "fixed": True, "duitnow": False}
        return {"merchant": "", "bank": next((name for at, name in WALLETS if at.match(payload)), ""), "fixed": True, "duitnow": False}


def for_order(payload: str, amount, reference: str | None = None) -> str:
    """The bank's code for one payment: same account, with the amount and the bill number."""
    if check(payload)["fixed"]:
        raise QrError("the bank sealed this QR, so an amount cannot be added")
    amt = Decimal(str(amount)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    if not Decimal("0.01") <= amt <= Decimal("9999999999.99"):
        raise QrError("the amount must be between RM0.01 and RM9,999,999,999.99")
    old = parse(payload)
    ref = re.sub(r"[^A-Za-z0-9-]", "", reference or "")[:25]
    extra = _split(old.get("62", ""))
    if ref:
        extra = {"01": ref, **{k: v for k, v in extra.items() if k != "01"}}
        if len(_join(extra)) > 99:      # the bank filled the field: its parts matter more than our bill number
            extra = _split(old.get("62", ""))
    f = {}
    for k, v in old.items():
        if k in ("54", "62", "63"):
            continue
        f[k] = v
        if k == "53":
            f["54"] = f"{amt:.2f}"
    f["01"] = "12"
    if extra:
        f["62"] = _join(extra)
    body = _join(f) + "6304"
    return body + f"{crc16(body.encode('ascii')):04X}"


def read_picture(data: bytes) -> str:
    """The payment QR in a photo, screenshot or saved poster, a DuitNow one first. Raises QrError in words the owner can act on."""
    import zxingcpp
    from PIL import ImageOps

    from . import ocr
    try:
        im = ocr.open_picture(data, most=1 << 40)  # its size gets a message of its own
        if im.width * im.height > MAX_PIXELS:
            raise QrError("the picture is too large. Send a smaller one or a screenshot")
        im = ImageOps.exif_transpose(im).convert("L")
    except QrError:
        raise
    except Exception as e:
        raise QrError("the picture could not be opened. Send a JPEG, PNG or WebP") from e
    found = [x.text for x in zxingcpp.read_barcodes(im, formats=zxingcpp.BarcodeFormat.QRCode) if x.text]
    if not found:
        raise QrError("no QR was found in the picture. Take it straight on, in good light, with the whole QR showing")
    good, why = [], None
    for text in found:       # a poster can hold a second QR, such as a link to the bank's site
        try:
            good.append((not describe(text)["duitnow"], not EMV.match(text), text))
        except QrError as e:
            why = why or e
    if why and all(plain for _, plain, _ in good):   # the payment QR itself is the wrong sort: say so, do not fall back to the link beside it
        raise why
    return min(good)[2]


def svg(payload: str, size: int = 240) -> str:
    """The QR as an SVG string (black on white, quiet zone included)."""
    w = qr.QrCodeWidget(payload, barLevel="M", barBorder=4)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(w)
    return renderSVG.drawToString(d)
