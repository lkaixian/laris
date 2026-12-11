"""DuitNow QR payloads: the EMVCo merchant-presented QR text (tag-length-value with a CRC-16) and an SVG of it. Pure, no network, no new dependency
(reportlab draws the code). A customer scans it in any Malaysian banking or e-wallet app and the amount and reference are already filled in.

What is certain: the TLV layout, the field order, the amount format, the 25-character name and reference limits and the CRC-16/CCITT-FALSE checksum
(`tests/test_duitnow.py` checks the checksum against the standard test vector and re-reads every payload it makes).
What the business must confirm before going live: the DuitNow network identifier and the proxy sub-fields below follow PayNet's merchant QR layout as
published to participating banks. They are constants here (and DUITNOW_AID can override the identifier) so they can be corrected in one place; scan a
generated code with a real banking app on a RM0.10 test before showing it to a customer. Money is Decimal, never float."""
import os
import re
from decimal import ROUND_HALF_UP, Decimal

from reportlab.graphics import renderSVG
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing

AID = os.environ.get("DUITNOW_AID", "A0000006150000")  # PayNet DuitNow network identifier (confirm with your bank; see the module note)
PROXY_TYPES = {"mobile": "01", "nric": "02", "passport": "03", "brn": "04"}   # what the DuitNow ID is: phone, NRIC, passport or business registration number
CURRENCY_MYR = "458"
COUNTRY = "MY"
DEFAULT_MCC = "0000"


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


def _clean(s: str, n: int, what: str) -> str:
    """Printable ASCII only (banking apps reject anything else in these fields), trimmed to n characters."""
    out = re.sub(r"\s+", " ", "".join(ch if 32 <= ord(ch) < 127 else " " for ch in (s or ""))).strip()[:n].strip()
    if not out:
        raise QrError(f"{what} is empty after removing characters a QR cannot carry")
    return out


def normalise_proxy(kind: str, value: str) -> str:
    """The DuitNow ID as banks expect it: a mobile number as digits with the +60 country code; others as typed without spaces or dashes."""
    if kind not in PROXY_TYPES:
        raise QrError(f"proxy type must be one of {', '.join(PROXY_TYPES)}")
    v = re.sub(r"[\s-]", "", value or "")
    if kind == "mobile":
        d = re.sub(r"\D", "", v)
        d = d[1:] if d.startswith("0") else d[2:] if d.startswith("60") else d
        if not 8 <= len(d) <= 10 or not d.startswith("1"):
            raise QrError("a Malaysian mobile number looks like 012-345 6789")
        return "+60" + d
    if not re.fullmatch(r"[A-Za-z0-9]{6,20}", v):
        raise QrError("the ID must be 6 to 20 letters or digits")
    return v.upper()


def build(*, proxy_type: str, proxy_value: str, merchant_name: str, city: str = "Malaysia", amount=None, reference: str | None = None, mcc: str = DEFAULT_MCC) -> str:
    """The QR text. amount None makes a static code (the customer types the amount); an amount makes a dynamic one. reference is the bill number."""
    if not re.fullmatch(r"\d{4}", mcc):
        raise QrError("the merchant category code is four digits")
    body = tlv("00", "01") + tlv("01", "11" if amount is None else "12")
    body += tlv("26", tlv("00", AID) + tlv("01", PROXY_TYPES[proxy_type]) + tlv("02", normalise_proxy(proxy_type, proxy_value)))
    body += tlv("52", mcc) + tlv("53", CURRENCY_MYR)
    if amount is not None:
        amt = Decimal(str(amount)).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if not Decimal("0.01") <= amt <= Decimal("99999999.99"):
            raise QrError("the amount must be between RM0.01 and RM99,999,999.99")
        body += tlv("54", f"{amt:.2f}")
    body += tlv("58", COUNTRY) + tlv("59", _clean(merchant_name, 25, "the business name")) + tlv("60", _clean(city, 15, "the city"))
    if reference:
        ref = re.sub(r"[^A-Za-z0-9-]", "", reference)[:25]
        if ref:
            body += tlv("62", tlv("01", ref))
    body += "6304"
    return body + f"{crc16(body.encode('ascii')):04X}"


def parse(payload: str) -> dict:
    """Read a payload back to {tag: value} (top level) and check its checksum. Raises QrError when it is not a valid payload. Used by the tests and to
    show the owner what a code says before it is sent."""
    if not re.fullmatch(r"[\x20-\x7e]{12,}", payload or "") or payload[-8:-4] != "6304":
        raise QrError("not a QR payload")
    if f"{crc16(payload[:-4].encode('ascii')):04X}" != payload[-4:]:
        raise QrError("the checksum does not match")
    out, i = {}, 0
    while i < len(payload):
        tag, n = payload[i:i + 2], payload[i + 2:i + 4]
        if not n.isdigit() or i + 4 + int(n) > len(payload):
            raise QrError("a field is cut short")
        out[tag] = payload[i + 4:i + 4 + int(n)]
        i += 4 + int(n)
    return out


def svg(payload: str, size: int = 240) -> str:
    """The QR as an SVG string (black on white, quiet zone included)."""
    w = qr.QrCodeWidget(payload, barLevel="M", barBorder=4)
    x0, y0, x1, y1 = w.getBounds()
    d = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    d.add(w)
    return renderSVG.drawToString(d)
