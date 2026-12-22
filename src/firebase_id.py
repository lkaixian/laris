"""Checks a Firebase ID token (a Google sign-in made in the browser or the app) without any Firebase library: an RS256 JWT, signed by a key
Google publishes as X.509 certificates. Needs only FIREBASE_PROJECT_ID. Nothing is accepted unless the signature, issuer, audience, expiry,
sign-in provider and a verified e-mail all check out."""
import base64
import json
import os
import re
import time

import httpx
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
SKEW = 60
_cache: dict = {"until": 0.0, "keys": {}}


class BadToken(Exception):
    pass


def project() -> str:
    return os.environ.get("FIREBASE_PROJECT_ID", "").strip()


def _fetch() -> tuple[dict, int]:
    """(kid -> PEM certificate, seconds it may be kept). Replaced in tests."""
    r = httpx.get(CERTS_URL, timeout=5)
    r.raise_for_status()
    m = re.search(r"max-age=(\d+)", r.headers.get("cache-control", ""))
    return r.json(), min(int(m.group(1)) if m else 3600, 86400)


def _key(kid: str, now: float):
    if now >= _cache["until"] or kid not in _cache["keys"]:
        try:
            certs, age = _fetch()
        except Exception as e:  # network or a bad answer: the sign-in fails, it never passes
            raise BadToken("could not fetch Google's signing keys") from e
        _cache.update(until=now + age, keys={k: x509.load_pem_x509_certificate(v.encode()).public_key() for k, v in certs.items()})
    key = _cache["keys"].get(kid)
    if not isinstance(key, rsa.RSAPublicKey):
        raise BadToken("unknown signing key")
    return key


def _b64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify(token: str, now: float | None = None) -> dict:
    """-> {"sub", "email"} for a good Google sign-in, else raises BadToken."""
    now, pid = time.time() if now is None else now, project()
    if not pid:
        raise BadToken("Google sign-in is not set up")
    try:
        head_b, body_b, sig_b = token.split(".")
        head, c = json.loads(_b64(head_b)), json.loads(_b64(body_b))
        sig = _b64(sig_b)
    except Exception as e:
        raise BadToken("not a token") from e
    if head.get("alg") != "RS256" or not isinstance(head.get("kid"), str):
        raise BadToken("wrong algorithm")
    try:
        _key(head["kid"], now).verify(sig, f"{head_b}.{body_b}".encode(), padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature as e:
        raise BadToken("bad signature") from e
    num = lambda k: c.get(k) if isinstance(c.get(k), (int, float)) else None  # noqa: E731
    sub, email = c.get("sub"), c.get("email")
    ok = (c.get("aud") == pid and c.get("iss") == f"https://securetoken.google.com/{pid}" and num("exp") and num("exp") > now
          and num("iat") is not None and num("iat") <= now + SKEW and num("auth_time") is not None and num("auth_time") <= now + SKEW
          and isinstance(sub, str) and 0 < len(sub) <= 128 and isinstance(email, str) and email and c.get("email_verified") is True
          and (c.get("firebase") or {}).get("sign_in_provider") == "google.com")
    if not ok:
        raise BadToken("token not valid for this app")
    return {"sub": sub, "email": email.lower()}
