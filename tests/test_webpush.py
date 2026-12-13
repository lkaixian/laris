"""Web Push: the RFC 8291 section 5 worked example, the VAPID token, and the endpoint allow-list. No network, no database."""
import json
import os
import time

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from src import webpush

# RFC 8291 section 5 (and appendix A): "When I grow up, I want to be a watermelon"
TEXT = b"When I grow up, I want to be a watermelon"
AS_PRIVATE = "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"
UA_PUBLIC = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4"
UA_PRIVATE = "q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94"
AUTH = "BTBZMqHH6r4Tts7J_aSIgg"
SALT = "DGv6ra1nlYgDCS1FRnbzlw"
BODY = ("DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN")


def test_the_rfc_8291_worked_example_matches_byte_for_byte():
    got = webpush.encrypt(TEXT, UA_PUBLIC, AUTH, as_private=AS_PRIVATE, salt=webpush.unb64u(SALT))
    assert webpush.b64u(got) == BODY


def test_a_receiver_can_decrypt_what_we_send_with_fresh_keys():
    """Decrypt the way the browser does (RFC 8291 section 3.4) with the receiver's private key: proves the format, not just one vector."""
    ua = ec.generate_private_key(ec.SECP256R1())
    ua_pub = ua.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = os.urandom(16)
    body = webpush.encrypt("Pertanyaan baharu dari Aisyah".encode(), webpush.b64u(ua_pub), webpush.b64u(auth))
    salt, rs, idlen = body[:16], int.from_bytes(body[16:20], "big"), body[20]
    as_pub, record = body[21:21 + idlen], body[21 + idlen:]
    assert rs == 4096 and idlen == 65
    shared = ua.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
    ikm = HKDF(hashes.SHA256(), 32, auth, b"WebPush: info\x00" + ua_pub + as_pub).derive(shared)
    cek = HKDF(hashes.SHA256(), 16, salt, b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(hashes.SHA256(), 12, salt, b"Content-Encoding: nonce\x00").derive(ikm)
    plain = AESGCM(cek).decrypt(nonce, record, None)
    assert plain.endswith(b"\x02") and plain[:-1].decode() == "Pertanyaan baharu dari Aisyah"
    assert webpush.encrypt(b"x", webpush.b64u(ua_pub), webpush.b64u(auth)) != webpush.encrypt(b"x", webpush.b64u(ua_pub), webpush.b64u(auth))  # a new salt and key every time


def test_too_large_a_payload_is_refused():
    with pytest.raises(ValueError):
        webpush.encrypt(b"x" * 4100, UA_PUBLIC, AUTH)


def test_vapid_token_verifies_with_the_public_key(monkeypatch):
    pub, priv = webpush.generate_keys()
    for k, v in (("VAPID_PUBLIC_KEY", pub), ("VAPID_PRIVATE_KEY", priv), ("VAPID_SUBJECT", "mailto:ops@example.com")):
        monkeypatch.setenv(k, v)
    assert webpush.configured()
    h = webpush.vapid_header("https://fcm.googleapis.com/fcm/send/abc", now=1_700_000_000)
    t = h.split("t=")[1].split(",")[0]
    head, claims, sig = t.split(".")
    assert json.loads(webpush.unb64u(head)) == {"typ": "JWT", "alg": "ES256"}
    c = json.loads(webpush.unb64u(claims))
    assert c == {"aud": "https://fcm.googleapis.com", "exp": 1_700_000_000 + 12 * 3600, "sub": "mailto:ops@example.com"} and h.endswith(f"k={pub}")
    raw = webpush.unb64u(sig)
    der = encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big"))
    ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), webpush.unb64u(pub)).verify(der, f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    assert time.time() < 2_000_000_000 and len(raw) == 64


def test_only_real_push_services_over_https_are_allowed():
    ok = ["https://fcm.googleapis.com/fcm/send/x", "https://updates.push.services.mozilla.com/wpush/v2/x", "https://web.push.apple.com/x", "https://wns2-par02p.notify.windows.com/w/?token=x"]
    bad = ["http://fcm.googleapis.com/x", "https://localhost/x", "https://127.0.0.1/x", "https://169.254.169.254/latest", "https://fcm.googleapis.com.evil.test/x", "https://evil.test/fcm.googleapis.com",
           "https://user@fcm.googleapis.com/x", "https://fcm.googleapis.com:8443/x", "https://notify.windows.com.evil.test/x", "ftp://fcm.googleapis.com/x", "", "not a url", "https://db:5432/"]
    assert all(webpush.endpoint_ok(u) for u in ok)
    assert not any(webpush.endpoint_ok(u) for u in bad)
    assert webpush.send({"endpoint": "https://localhost/x", "p256dh": UA_PUBLIC, "auth": AUTH}, {"a": 1}) == 400
