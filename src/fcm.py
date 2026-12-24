"""Firebase Cloud Messaging (HTTP v1) with `cryptography` and `httpx` only: a service account signs a short-lived JWT, Google swaps it for an
access token, and a message goes to the phone. Needs FIREBASE_SERVICE_ACCOUNT (the JSON of a service account key, or a path to it); without it
nothing is sent and the phone just looks every few seconds while its app is open. A push carries no number and no answer, only "a sign-in is waiting"; one about the business says what
kind of thing happened and never a name, an amount or a word a customer wrote, because Google carries it."""
import base64
import json
import logging
import os
import threading
import time

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

log = logging.getLogger("laris")
TOKEN_URL = "https://oauth2.googleapis.com/token"  # fixed here, never read from the key file
SEND_URL = "https://fcm.googleapis.com/v1/projects/{}/messages:send"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_lock = threading.Lock()
_access: dict = {"token": "", "until": 0.0}


def _account() -> dict | None:
    raw = os.environ.get("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        return None
    try:
        acct = json.loads(raw if raw.startswith("{") else open(raw, encoding="utf-8").read())
        return acct if acct.get("private_key") and acct.get("client_email") and acct.get("project_id") else None
    except (OSError, ValueError):
        log.warning("FIREBASE_SERVICE_ACCOUNT is not readable")
        return None


def enabled() -> bool:
    return _account() is not None


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _bearer(acct: dict, now: float) -> str:
    with _lock:
        if _access["until"] > now + 60:
            return _access["token"]
        head = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
        claims = _b64(json.dumps({"iss": acct["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": int(now), "exp": int(now) + 3600}).encode())
        key = serialization.load_pem_private_key(acct["private_key"].encode(), None)
        sig = key.sign(f"{head}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
        r = httpx.post(TOKEN_URL, data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": f"{head}.{claims}.{_b64(sig)}"}, timeout=8)
        r.raise_for_status()
        _access.update(token=r.json()["access_token"], until=now + int(r.json().get("expires_in", 3600)))
        return _access["token"]


def send(token: str, title: str, body: str, data: dict[str, str] | None = None, work: bool = False) -> str:
    """-> work: about the business, not a sign-in: quieter, and kept a day for a phone that is off. -> "sent", "gone" (the phone no longer has the app: forget its token) or "failed". Never raises."""
    acct = _account()
    if not acct:
        return "failed"
    try:
        r = httpx.post(SEND_URL.format(acct["project_id"]), timeout=8, headers={"Authorization": f"Bearer {_bearer(acct, time.time())}"},
                       json={"message": {"token": token, "notification": {"title": title, "body": body}, "data": data or {},
                                         "android": {"priority": "HIGH", "ttl": "86400s" if work else "120s", "notification": {"channel_id": "work" if work else "signins"}}}})
        if r.status_code == 200:
            return "sent"
        gone = r.status_code in (404, 410) or (r.status_code == 400 and "INVALID_ARGUMENT" in r.text and "token" in r.text.lower())
        log.warning("push not sent: %s", r.status_code)
        return "gone" if gone else "failed"
    except Exception as e:  # a push is a convenience: the sign-in must not depend on it
        log.warning("push failed: %s", type(e).__name__)
        return "failed"
