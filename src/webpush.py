"""Web Push with the `cryptography` package only: VAPID (RFC 8292, an ES256 token) and message encryption (RFC 8291, aes128gcm).
No model is called and no payload text is logged. Keys come from VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY and VAPID_SUBJECT (scripts/gen_vapid.py)."""
import base64
import json
import os
import time
from urllib.parse import urlsplit

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

RS = 4096  # one record holds up to RS - 17 bytes of text
MAX_TEXT = RS - 17 - 1
# The server posts to the address a browser hands us, so only the real push services are allowed (no internal address can be reached this way).
PUSH_HOSTS = ("fcm.googleapis.com", "updates.push.services.mozilla.com", ".push.services.mozilla.com", "web.push.apple.com", ".push.apple.com", ".notify.windows.com")


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def endpoint_ok(url: str) -> bool:
    try:
        u = urlsplit(url)
        host = (u.hostname or "").lower()
        return u.scheme == "https" and u.port in (None, 443) and not u.username and any(host == h or (h.startswith(".") and host.endswith(h)) for h in PUSH_HOSTS)
    except ValueError:
        return False


def generate_keys() -> tuple[str, str]:
    k = ec.generate_private_key(ec.SECP256R1())
    pub = k.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return b64u(pub), b64u(k.private_numbers().private_value.to_bytes(32, "big"))


def configured() -> bool:
    return all(os.environ.get(k, "").strip() for k in ("VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"))


def _private(b64: str) -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(int.from_bytes(unb64u(b64), "big"), ec.SECP256R1())


def vapid_header(endpoint: str, now: float | None = None) -> str:
    u = urlsplit(endpoint)
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    claims = b64u(json.dumps({"aud": f"{u.scheme}://{u.netloc}", "exp": int(now or time.time()) + 12 * 3600, "sub": os.environ["VAPID_SUBJECT"]}, separators=(",", ":")).encode())
    r, s = decode_dss_signature(_private(os.environ["VAPID_PRIVATE_KEY"]).sign(f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"vapid t={head}.{claims}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}, k={os.environ['VAPID_PUBLIC_KEY']}"


def encrypt(text: bytes, ua_public: str, auth_secret: str, as_private: str | None = None, salt: bytes | None = None) -> bytes:
    """RFC 8291 section 3: the body to POST. as_private and salt are given only by the RFC's test vector."""
    if len(text) > MAX_TEXT:
        raise ValueError("payload too large")
    ua_pub = unb64u(ua_public)
    asv = _private(as_private) if as_private else ec.generate_private_key(ec.SECP256R1())
    as_pub = asv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    shared = asv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_pub))
    ikm = HKDF(algorithm=hashes.SHA256(), length=32, salt=unb64u(auth_secret), info=b"WebPush: info\x00" + ua_pub + as_pub).derive(shared)
    salt = salt or os.urandom(16)
    cek = HKDF(algorithm=hashes.SHA256(), length=16, salt=salt, info=b"Content-Encoding: aes128gcm\x00").derive(ikm)
    nonce = HKDF(algorithm=hashes.SHA256(), length=12, salt=salt, info=b"Content-Encoding: nonce\x00").derive(ikm)
    record = AESGCM(cek).encrypt(nonce, text + b"\x02", None)  # 0x02 marks the last (only) record
    return salt + RS.to_bytes(4, "big") + bytes([len(as_pub)]) + as_pub + record


def send(sub: dict, payload: dict, ttl: int = 3600) -> int:
    """POST one notification. -> the push service's status code (201 sent, 404 or 410 the device is gone). Never logs the payload."""
    if not endpoint_ok(sub["endpoint"]):
        return 400
    body = encrypt(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode(), sub["p256dh"], sub["auth"])
    headers = {"Authorization": vapid_header(sub["endpoint"]), "Content-Encoding": "aes128gcm", "Content-Type": "application/octet-stream", "TTL": str(ttl), "Urgency": "normal"}
    return httpx.post(sub["endpoint"], content=body, headers=headers, timeout=10, follow_redirects=False).status_code
