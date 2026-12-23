"""Sign in with Google (Firebase): the token checks, linking, the web sign-in, the desktop's code, and that two-step still applies."""
import base64
import json
import time

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID
import datetime

from src import auth, firebase_id
from support.fixtures import env, pg_url  # noqa: F401

PW = "correct horse battery"
PROJECT = "laris-test"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
OTHER = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _pem(key) -> str:
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "t")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=5)).sign(key, hashes.SHA256())
    return cert.public_bytes(serialization.Encoding.PEM).decode()


def b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def token(sub="g-1", email="o@example.test", key=KEY, **over):
    now = int(time.time())
    claims = {"aud": PROJECT, "iss": f"https://securetoken.google.com/{PROJECT}", "sub": sub, "email": email, "email_verified": True, "iat": now - 5, "auth_time": now - 5,
              "exp": now + 3000, "firebase": {"sign_in_provider": "google.com"}} | over
    claims = {k: v for k, v in claims.items() if v is not None}
    head = b64(json.dumps({"alg": over.pop("alg", "RS256"), "kid": "k1"}).encode())
    body = b64(json.dumps(claims).encode())
    sig = key.sign(f"{head}.{body}".encode(), padding.PKCS1v15(), hashes.SHA256())
    return f"{head}.{body}.{b64(sig)}"


@pytest.fixture(autouse=True)
def firebase(monkeypatch):
    monkeypatch.setenv("FIREBASE_PROJECT_ID", PROJECT)
    monkeypatch.setenv("FIREBASE_WEB_CONFIG", json.dumps({"apiKey": "public-key", "authDomain": "laris-test.firebaseapp.com", "projectId": PROJECT}))
    monkeypatch.setattr(firebase_id, "_fetch", lambda: ({"k1": _pem(KEY)}, 3600))
    firebase_id._cache.update(until=0.0, keys={})


def _ready(e):
    e.sql("update users set password_hash=%s, username='boss', email='o@example.test', email_verified_at=now() where id=%s", (auth.hash_password(PW), e.owner))
    auth._ACCT.clear()
    auth._IPS.clear()
    tok = e.c.post("/api/login", json={"username": "boss", "password": PW}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _link(e, h, t=None):
    return e.c.post("/api/me/google/link", json={"password": PW, "id_token": t or token()}, headers=h)


def test_the_token_checks():
    assert firebase_id.verify(token()) == {"sub": "g-1", "email": "o@example.test"}
    for bad in (token(key=OTHER), token(aud="someone-else"), token(iss="https://securetoken.google.com/other"), token(exp=int(time.time()) - 10),
                token(email_verified=False), token(firebase={"sign_in_provider": "password"}), token(sub=""), token(email=None), "not.a.token", "a.b"):
        with pytest.raises(firebase_id.BadToken):
            firebase_id.verify(bad)
    forged = token().split(".")
    forged[1] = b64(json.dumps({"aud": PROJECT, "sub": "admin", "email": "x@y.z"}).encode())
    with pytest.raises(firebase_id.BadToken):
        firebase_id.verify(".".join(forged))


def test_off_without_a_project(env, monkeypatch):
    monkeypatch.delenv("FIREBASE_PROJECT_ID")
    assert env.c.get("/api/auth/google").json() == {"enabled": False, "web": {}}
    assert env.c.post("/api/login/google", json={"id_token": token()}).status_code == 404


def test_link_then_sign_in(env):
    assert env.c.get("/api/auth/google").json()["enabled"] is True
    h = _ready(env)
    assert env.c.post("/api/login/google", json={"id_token": token()}).json()["error"]["code"] == "google_not_linked"
    assert env.c.post("/api/me/google/link", json={"password": "wrong password!", "id_token": token()}, headers=h).status_code == 403
    assert _link(env, h).json()["email"] == "o@example.test"
    assert env.c.get("/api/me/google", headers=h).json() == {"available": True, "linked": True, "email": "o@example.test"}
    r = env.c.post("/api/login/google", json={"id_token": token()})
    assert r.status_code == 200 and r.json()["user"]["id"] == str(env.owner) and r.json()["token"]
    assert env.c.post("/api/login/google", json={"id_token": token(sub="someone-else")}).json()["error"]["code"] == "google_not_linked"
    assert env.c.post("/api/login/google", json={"id_token": token(key=OTHER)}).json()["error"]["code"] == "bad_google_token"
    assert env.c.request("DELETE", "/api/me/google", json={"password": PW}, headers=h).json() == {"linked": False}
    assert env.c.post("/api/login/google", json={"id_token": token()}).json()["error"]["code"] == "google_not_linked"


def test_two_step_still_applies_after_google(env):
    h = _ready(env)
    _link(env, h)
    env.sql("update users set email_2fa=true where id=%s", (env.owner,))
    r = env.c.post("/api/login/google", json={"id_token": token()})
    assert r.status_code == 401 and r.json()["error"]["code"] == "email_code_required"
    import re
    code = re.search(r"\b(\d{6})\b", " ".join(str(x) for x in env.svc.outbox[-1])).group(1)
    ok = env.c.post("/api/login/google", json={"id_token": token(), "code": code})
    assert ok.status_code == 200 and ok.json()["token"]


def test_the_desktop_collects_a_google_sign_in_once(env):
    h = _ready(env)
    _link(env, h)
    start = env.c.post("/api/login/google/device").json()
    ask = {"device": start["code"], "secret": start["secret"]}
    assert env.c.post("/api/login/google", json=ask).json() == {"status": "pending"}
    assert env.c.post("/api/login/google", json={"device": start["code"], "secret": "x" * 20}).status_code == 404
    assert env.c.post("/api/login/google/device/approve", json={"code": start["code"], "id_token": token(sub="nobody")}).json()["error"]["code"] == "google_not_linked"
    assert env.c.post("/api/login/google/device/approve", json={"code": "ZZZZZZZZ", "id_token": token()}).status_code == 404
    assert env.c.post("/api/login/google/device/approve", json={"code": start["code"].lower(), "id_token": token()}).status_code == 200
    got = env.c.post("/api/login/google", json=ask)
    assert got.status_code == 200 and got.json()["token"] and got.json()["username"] == "boss"
    assert env.c.post("/api/login/google", json=ask).status_code == 404, "single use"
    assert env.c.post("/api/login/google/device/approve", json={"code": start["code"], "id_token": token()}).status_code == 404


def test_a_request_must_name_exactly_one_way(env):
    assert env.c.post("/api/login/google", json={}).status_code == 422
    assert env.c.post("/api/login/google", json={"id_token": token(), "secret": "x" * 20, "device": "ABCDEFGH"}).status_code == 422


def test_only_the_google_page_gets_the_looser_policy():
    from src import app as app_module
    csp = app_module.google_csp()
    assert "https://apis.google.com" in csp and "https://laris-test.firebaseapp.com" in csp and "frame-ancestors 'none'" in csp
    assert "apis.google.com" not in app_module.CSP and "googleapis" not in app_module.CSP, "the app's own policy stays strict"
    assert "script-src 'self' https://apis.google.com;" in csp and "unsafe-eval" not in csp and "*" not in csp.split("img-src")[0]
