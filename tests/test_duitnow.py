"""DuitNow QR (src/duitnow.py): reading the bank's code from a picture, what is refused, and putting an order's amount and bill number in it."""
import io

import pytest
from PIL import Image, ImageDraw

from src import duitnow as dn


def bank_qr(**change) -> str:
    """The lasting code a bank gives a shop, laid out as in PayNet's table. change: tag number -> value, None leaves the tag out."""
    f = {"00": "02", "01": "11", "26": dn.tlv("00", dn.AID) + dn.tlv("01", "588734") + dn.tlv("02", "MBBQR1234567890"), "52": "5943", "53": "458", "58": "MY",
         "59": "KEDAI MAJU SDN BHD", "60": "JOHOR BAHRU", "62": dn.tlv("07", "TERM01"), **{k[1:]: v for k, v in change.items()}}
    body = dn._join({k: v for k, v in f.items() if v is not None}) + "6304"
    return body + f"{dn.crc16(body.encode()):04X}"


def picture(text: str | None, fmt="PNG", turn=0, second=None) -> bytes:
    """A poster with the code on it, drawn from reportlab's own modules so that what LARIS draws is also what is read back."""
    from reportlab.graphics.barcode import qrencoder
    im = Image.new("RGB", (900, 900), "white")
    for t, at, px in ((text, 40, 9), (second, 600, 6)):
        if not t:
            continue
        q = qrencoder.QRCode(None, qrencoder.QRErrorCorrectLevel.M)
        q.addData(t)
        q.make()
        d = ImageDraw.Draw(im)
        for r in range(q.getModuleCount()):
            for c in range(q.getModuleCount()):
                if q.isDark(r, c):
                    d.rectangle((at + c * px, at + r * px, at + c * px + px - 1, at + r * px + px - 1), fill="black")
    b = io.BytesIO()
    im.rotate(turn, expand=True, fillcolor="white").save(b, fmt)
    return b.getvalue()


def test_crc_matches_the_standard_test_vector():
    assert dn.crc16(b"123456789") == 0x29B1
    assert dn.crc16(b"") == 0xFFFF


def test_a_bank_code_is_recognised():
    assert dn.check(bank_qr()) == {"merchant": "KEDAI MAJU SDN BHD", "bank": "Maybank", "fixed": False}
    assert dn.check(bank_qr(_26=dn.tlv("00", dn.AID) + dn.tlv("01", "999999") + dn.tlv("02", "X1")))["bank"] == "Bank code 999999"


def test_the_amount_and_bill_number_go_in_and_nothing_else_changes():
    old, new = dn.parse(bank_qr()), dn.parse(dn.for_order(bank_qr(), "1234.5", "INV-2026/0007"))      # parse re-checks the checksum
    assert new["01"] == "12" and new["54"] == "1234.50"
    assert new["62"] == dn.tlv("01", "INV-20260007") + dn.tlv("07", "TERM01")                            # the bank's terminal label stays
    assert {k: v for k, v in new.items() if k not in ("01", "54", "62", "63")} == {k: v for k, v in old.items() if k not in ("01", "62", "63")}
    assert list(new)[:5] == ["00", "01", "26", "52", "53"] and list(new)[-1] == "63"
    assert dn.parse(dn.for_order(bank_qr(_62=None), 5, "INV-1"))["62"] == "0105INV-1" and "62" not in dn.parse(dn.for_order(bank_qr(_62=None), 5))
    full = dn.tlv("05", "A" * 25) + dn.tlv("07", "B" * 25) + dn.tlv("08", "C" * 25)
    assert dn.parse(dn.for_order(bank_qr(_62=full), 5, "INV-2026-0007-LONG"))["62"] == full             # no room: the bank's own parts win


@pytest.mark.parametrize("amt,out", [("0.005", "0.01"), ("10", "10.00"), (10.239, "10.24"), ("9999999999.99", "9999999999.99")])
def test_amount_formats_to_two_decimals_half_up(amt, out):
    assert dn.parse(dn.for_order(bank_qr(), amt))["54"] == out


@pytest.mark.parametrize("amt", ["0", "0.004", "-5", "10000000000"])
def test_bad_amounts_are_refused(amt):
    with pytest.raises(dn.QrError):
        dn.for_order(bank_qr(), amt)


def test_a_code_the_bank_sealed_is_never_changed():
    assert dn.check(bank_qr(_82="ab" * 32))["fixed"] is True
    with pytest.raises(dn.QrError, match="sealed"):
        dn.for_order(bank_qr(_82="ab" * 32), 10)


@pytest.mark.parametrize("change,why", [
    ({"_01": "12", "_54": "10.00"}, "one payment"), ({"_54": "10.00"}, "one payment"), ({"_53": "702"}, "ringgit"), ({"_58": "SG"}, "Malaysia"), ({"_26": None}, "not a DuitNow"),
    ({"_26": dn.tlv("00", dn.AID) + dn.tlv("01", "898989") + dn.tlv("02", "12345")}, "JomPAY"),
    ({"_26": dn.tlv("00", "A0000006150000") + dn.tlv("01", "01") + dn.tlv("02", "+60123456789")}, "not a DuitNow")])      # the last is what LARIS made before 2026-12-23
def test_other_codes_are_refused_with_the_reason(change, why):
    with pytest.raises(dn.QrError, match=why):
        dn.check(bank_qr(**change))


@pytest.mark.parametrize("text", ["", "hello", "https://example.com/pay?x=1", bank_qr().replace("KEDAI", "KEDAX"), bank_qr()[:-10]])
def test_broken_or_unrelated_text_is_refused(text):
    with pytest.raises(dn.QrError):
        dn.check(text)


def test_the_code_is_read_from_a_picture():
    for fmt, turn in (("PNG", 0), ("JPEG", 12), ("WEBP", 90)):
        assert dn.read_picture(picture(bank_qr(), fmt, turn)) == bank_qr(), (fmt, turn)
    assert dn.read_picture(picture("https://bank.example/app", second=bank_qr())) == bank_qr()           # a poster with another QR on it
    ready = dn.for_order(bank_qr(), "88.80", "INV-1")
    with pytest.raises(dn.QrError, match="one payment"):
        dn.read_picture(picture(ready))
    with pytest.raises(dn.QrError, match="no QR"):
        dn.read_picture(picture(None))
    with pytest.raises(dn.QrError, match="could not be opened"):
        dn.read_picture(b"not a picture")


def test_another_wallets_lasting_code_is_kept_but_never_changed():
    link = "https://wallet.example/pay/abc123"
    assert dn.describe(link) == {"merchant": "", "bank": "", "fixed": True, "duitnow": False}
    assert dn.read_picture(picture(link)) == link
    for text, name in (("https://qr.alipay.com/fkx123", "Alipay"), ("HTTPS://QR.ALIPAY.COM/FKX123", "Alipay"), ("wxp://f2f0abc", "WeChat Pay"), ("https://alipay.com.evil.example/x", "")):
        assert dn.describe(text)["bank"] == name
    sg = bank_qr(_26=dn.tlv("00", "SG.PAYNOW") + dn.tlv("01", "2"), _53="702", _58="SG")      # a supplier in Singapore
    assert dn.describe(sg)["merchant"] == "KEDAI MAJU SDN BHD" and not dn.describe(sg)["duitnow"] and dn.read_picture(picture(link, second=sg)) == sg
    jompay = bank_qr(_26=dn.tlv("00", dn.AID) + dn.tlv("01", "898989") + dn.tlv("02", "12345"))
    for bad in (jompay, dn.for_order(bank_qr(), 5), bank_qr().replace("KEDAI", "KEDAX"), "", "x" * 1001, "caf\u00e9"):
        with pytest.raises(dn.QrError):
            dn.describe(bad)
    with pytest.raises(dn.QrError, match="JomPAY"):
        dn.read_picture(picture(jompay, second=link))                                         # the wrong payment QR is not swapped for the link beside it


def test_svg_is_a_real_image_that_depends_on_the_payload():
    a, b = dn.svg(dn.for_order(bank_qr(), 1)), dn.svg(dn.for_order(bank_qr(), 2))
    assert a.startswith("<?xml") and "<svg" in a and "</svg>" in a and a != b and "<script" not in a
