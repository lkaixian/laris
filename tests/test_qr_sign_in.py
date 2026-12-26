"""Signing in by scanning the QR code on the sign-in screen (src/api/app_auth.py), and the QR codes that open a page or a shop link."""
import hashlib
import time

from cryptography.hazmat.primitives import serialization

from src.api import app_auth
from support.fixtures import env, pg_url  # noqa: F401
from test_app_approval import Phone, _poll, _ready


def _connected(e, H):
    """A phone that signs in by itself, connected through the website."""
    phone = Phone(e)
    der = phone.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    code = e.c.post("/api/me/app/connect", json={"key": hashlib.sha256(der).hexdigest()}, headers=H).json()["code"]
    assert phone.pair(code).status_code == 200
    return phone


def _start(e, monkeypatch):
    seen = []
    monkeypatch.setattr(app_auth, "_scan", lambda request, what="": seen.append(what) or "<svg/>")
    r = e.c.post("/api/login/qr", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/140"})
    assert r.status_code == 200, r.text
    return r.json(), seen[-1].removeprefix("?s=")


def _scan(phone, code, approve=None, ts=None, wrong=False):
    ts = ts or int(time.time())
    message = f"qr\n{phone.id}\n{code}\n{ts}" if approve is None else f"qr-answer\n{code}\n{str(approve).lower()}\n{ts}"
    body = {"device_id": phone.id, "code": code, "ts": ts, "sig": phone.sign(message, approval=(approve is not None) != wrong)}
    return phone.e.c.post("/api/app/qr", json=body | ({} if approve is None else {"approve": approve}))


def test_the_phone_signs_the_computer_in(env, monkeypatch):
    phone = _connected(env, _ready(env))
    ask, code = _start(env, monkeypatch)
    assert _poll(env, ask).json() == {"status": "pending"} and code not in str(ask)
    look = _scan(phone, code).json()
    assert "Chrome" in look["agent"] and look["elsewhere"] is False and 0 < look["seconds"] <= 120
    assert _poll(env, ask).json() == {"status": "pending"}, "looking is not saying yes"
    assert _scan(phone, code, True, wrong=True).status_code == 401, "yes needs the key behind the fingerprint"
    assert _scan(phone, code, True).json() == {"status": "approved"}
    assert env.c.post("/api/login/approval", json={"challenge": ask["challenge"], "secret": "x" * 32}).status_code == 404, "only the screen that showed the code"
    done = _poll(env, ask).json()
    assert done["status"] == "approved" and done["username"] == "boss"
    assert env.c.get("/api/me", headers={"Authorization": "Bearer " + done["token"]}).status_code == 200
    assert _poll(env, ask).status_code == 404 and _scan(phone, code, True).status_code == 404, "once"


def test_who_cannot(env, monkeypatch):
    H = _ready(env)
    phone = _connected(env, H)
    ask, code = _start(env, monkeypatch)
    assert _scan(phone, code, False).json() == {"status": "denied"} and _poll(env, ask).json()["error"]["code"] == "denied"
    ask, code = _start(env, monkeypatch)
    only = Phone(env)  # paired with the 9 digits: a second step, not a way in
    only.pair(env.c.post("/api/me/app/pair", json={"password": "correct horse battery"}, headers=H).json()["code"])
    assert _scan(only, code, True).json()["error"]["code"] == "not_connected"
    assert _scan(phone, "A" * 22).status_code == 404 and _scan(phone, code, True, ts=int(time.time()) - 300).status_code == 401
    env.sql("update app_challenges set expires_at = now() - interval '1 second'")
    assert _scan(phone, code, True).status_code == 404 and _poll(env, ask).status_code == 410
    ask, code = _start(env, monkeypatch)
    env.sql("update app_challenges set ip='203.0.113.9' where user_id is null")
    monkeypatch.setattr(app_auth.auth, "client_ip", lambda r: "198.51.100.7")
    assert _scan(phone, code).json()["elsewhere"] is True
    env.sql("update users set active=false where id=%s", (env.owner,))
    assert _scan(phone, code, True).status_code == 404


def test_nothing_waits_in_the_list_and_a_business_sees_no_strangers(env, monkeypatch):
    H = _ready(env)
    phone = _connected(env, H)
    _start(env, monkeypatch)
    assert phone.waiting().json() == {"challenges": []}
    assert env.sql("select user_id, tenant_id, number, status from app_challenges") == [{"user_id": None, "tenant_id": None, "number": None, "status": "pending"}]


def test_codes_to_scan_need_an_address_the_app_can_use(env, monkeypatch):
    H = _ready(env)
    made = []
    monkeypatch.setattr("src.duitnow.svg", lambda text: made.append(text) or "<svg/>")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.test")
    pair = env.c.post("/api/me/app/pair", json={"password": "correct horse battery"}, headers=H).json()
    assert pair["qr"] == "<svg/>" and made[-1] == f"https://laris.test/#/scan?p={pair['code']}"
    assert env.c.get("/api/me/app/qr", headers=H).json()["qr"] and made[-1] == "https://laris.test/#/scan"
    assert env.c.post("/api/login/qr").json()["qr"] and made[-1].startswith("https://laris.test/#/scan?s=")
    monkeypatch.setenv("APP_PUBLIC_URL", "http://192.168.1.20:5000")
    assert env.c.post("/api/login/qr").json()["error"]["code"] == "no_https" == env.c.get("/api/me/app/qr", headers=H).json()["error"]["code"]
    sup = env.sql("insert into parties(tenant_id, role, name) select id, 'supplier', 'Kilang Ali' from tenants limit 1 returning id")[0]["id"]
    link = env.c.post(f"/api/suppliers/{sup}/portal-link", headers=H).json()
    assert link["qr"] and made[-1] == "http://192.168.1.20:5000" + link["path"], "a page for a browser may be plain http"
