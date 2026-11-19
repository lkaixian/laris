"""DuitNow QR payloads (src/duitnow.py): checksum against the standard vector, field layout, amounts, limits, round-trip and the SVG."""
import pytest

from src import duitnow as dn


def test_crc_matches_the_standard_test_vector():
    assert dn.crc16(b"123456789") == 0x29B1
    assert dn.crc16(b"") == 0xFFFF


def mk(**kw):
    return dn.build(proxy_type="mobile", proxy_value="012-345 6789", merchant_name="Kedai Maju Sdn Bhd", city="Johor Bahru", **kw)


def test_dynamic_code_has_every_field_and_a_valid_checksum():
    p = mk(amount="1234.5", reference="INV-2026-0007")
    f = dn.parse(p)                                            # parse re-checks the CRC
    assert f["00"] == "01" and f["01"] == "12" and f["53"] == "458" and f["54"] == "1234.50" and f["58"] == "MY"
    assert f["59"] == "Kedai Maju Sdn Bhd" and f["60"] == "Johor Bahru" and f["62"] == "0113INV-2026-0007"
    inner = f["26"]
    assert inner == f"00{len(dn.AID):02d}{dn.AID}" + "010201" + "0212+60123456789"
    assert p.endswith(f"6304{dn.crc16(p[:-4].encode()):04X}")


def test_static_code_has_no_amount():
    f = dn.parse(mk())
    assert f["01"] == "11" and "54" not in f and "62" not in f


@pytest.mark.parametrize("amt,out", [("0.005", "0.01"), ("10", "10.00"), (10.239, "10.24"), ("99999999.99", "99999999.99")])
def test_amount_formats_to_two_decimals_half_up(amt, out):
    assert dn.parse(mk(amount=amt))["54"] == out


@pytest.mark.parametrize("amt", ["0", "0.004", "-5", "100000000"])
def test_bad_amounts_are_refused(amt):
    with pytest.raises(dn.QrError):
        mk(amount=amt)


def test_a_tampered_payload_fails_the_checksum():
    p = mk(amount="10")
    bad = p.replace("10.00", "99.00")
    with pytest.raises(dn.QrError, match="checksum"):
        dn.parse(bad)
    with pytest.raises(dn.QrError):
        dn.parse("hello")


def test_name_city_and_reference_are_cleaned_and_limited():
    p = dn.build(proxy_type="brn", proxy_value="202301012345", merchant_name="Kedai   Maju™ 馬来 Sdn Bhd Extra Long Name Here", city="Kuala Lumpur Wilayah Persekutuan", amount=5,
                 reference="inv/2026 0007 #$%" + "X" * 40)
    f = dn.parse(p)
    assert len(f["59"]) <= 25 and f["59"].startswith("Kedai Maju") and len(f["60"]) <= 15
    assert f["62"][4:] == ("inv20260007" + "X" * 40)[:25] and len(f["62"][4:]) == 25
    with pytest.raises(dn.QrError):
        dn.build(proxy_type="mobile", proxy_value="0123456789", merchant_name="馬来", amount=1)   # nothing a QR can carry is left


@pytest.mark.parametrize("kind,val,out", [("mobile", "0123456789", "+60123456789"), ("mobile", "+60 12-345 6789", "+60123456789"), ("mobile", "60123456789", "+60123456789"),
                                          ("nric", "900101-14-5678", "900101145678"), ("brn", "ab 123456-x", "AB123456X")])
def test_proxy_normalising(kind, val, out):
    assert dn.normalise_proxy(kind, val) == out


@pytest.mark.parametrize("kind,val", [("mobile", "12345"), ("mobile", "0223456789"), ("brn", "123"), ("email", "a@b.com")])
def test_bad_proxies_are_refused(kind, val):
    with pytest.raises(dn.QrError):
        dn.normalise_proxy(kind, val)


def test_svg_is_a_real_image_that_depends_on_the_payload():
    a, b = dn.svg(mk(amount="1")), dn.svg(mk(amount="2"))
    assert a.startswith("<?xml") and "<svg" in a and "</svg>" in a and a != b and "<script" not in a
