"""Passkeys, with a made-up device that signs like a real one. The real browser is in the walk-through (docs/BUILD_LOG.md)."""
import base64
import hashlib
import json
import os
import struct

import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

from src import auth
from support.fixtures import env, pg_url  # noqa: F401

PW, SITE = "correct horse battery", "https://laris.example.test"
b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731


@pytest.fixture(autouse=True)
def _site(monkeypatch):
    monkeypatch.setenv("APP_PUBLIC_URL", SITE)


class Device:
    def __init__(self, kind="ec", counts=True):
        self.key = {"ec": lambda: ec.generate_private_key(ec.SECP256R1()), "rsa": lambda: rsa.generate_private_key(65537, 2048), "ed": ed25519.Ed25519PrivateKey.generate}[kind]()
        self.id, self.n, self.counts = os.urandom(20), 0, counts

    def _data(self, rp, flags):
        self.n += self.counts
        return hashlib.sha256(rp.encode()).digest() + bytes([flags]) + struct.pack(">I", self.n)

    def _raw(self):
        p = self.key.public_key()
        if isinstance(p, ed25519.Ed25519PublicKey):
            return p.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        n = p.public_numbers()
        return n.n.to_bytes(256, "big") if isinstance(p, rsa.RSAPublicKey) else n.x.to_bytes(32, "big") + b"\x22\x58\x20" + n.y.to_bytes(32, "big")

    def make(self, q, rp="laris.example.test", origin=SITE, flags=0x45, name="Office PC"):
        client = json.dumps({"type": "webauthn.create", "challenge": q, "origin": origin, "crossOrigin": False}).encode()
        data = self._data(rp, flags) + bytes(16) + struct.pack(">H", len(self.id)) + self.id + self._raw()
        der = self.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        return {"name": name, "id": b64(self.id), "client": b64(client), "data": b64(data), "key": b64(der)}

    def use(self, q, rp="laris.example.test", origin=SITE, flags=0x05, kind="webauthn.get", **extra):
        client = json.dumps({"type": kind, "challenge": q, "origin": origin, **extra}).encode()
        data = self._data(rp, flags)
        msg, k = data + hashlib.sha256(client).digest(), self.key
        sig = k.sign(msg, ec.ECDSA(hashes.SHA256())) if isinstance(k, ec.EllipticCurvePrivateKey) else k.sign(msg, padding.PKCS1v15(), hashes.SHA256()) if isinstance(k, rsa.RSAPrivateKey) else k.sign(msg)
        return {"id": b64(self.id), "client": b64(client), "data": b64(data), "sig": b64(sig)}


def _clear():
    auth._ACCT.clear()
    auth._IPS.clear()


def _ready(e):
    e.sql("update users set password_hash=%s, username='boss', email='o@example.test', email_verified_at=now() where id=%s", (auth.hash_password(PW), e.owner))
    _clear()
    return {"Authorization": "Bearer " + e.c.post("/api/login", json={"username": "boss", "password": PW}).json()["token"]}


def _options(e, h, **kw):
    return e.c.post("/api/me/passkeys/options", json={"password": PW, **kw}, headers=h)


def _added(e, h, d):
    r = e.c.post("/api/me/passkeys", json=d.make(_options(e, h).json()["challenge"]), headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _q(e):
    return e.c.post("/api/login/passkey/options").json()["challenge"]


def _in(e, body):
    return e.c.post("/api/login/passkey", json=body)


@pytest.mark.parametrize("kind", ["ec", "rsa", "ed"])
def test_add_and_sign_in(env, kind):
    e, d = env, Device(kind)
    h = _ready(e)
    o = _options(e, h).json()
    assert o["rp"] == {"id": "laris.example.test", "name": "LARIS"} and o["exclude"] == [] and "boss" in o["user"]["name"]
    assert e.c.post("/api/me/passkeys", json=d.make(o["challenge"]), headers=h).status_code == 201
    assert e.svc.outbox[-1][4] == "security" and "Office PC" in e.svc.outbox[-1][2]
    r = _in(e, d.use(_q(e)))
    assert r.status_code == 200 and r.json()["username"] == "boss"
    me = {"Authorization": "Bearer " + r.json()["token"]}
    row = e.c.get("/api/me/passkeys", headers=me).json()
    assert row["available"] is True and row["rows"][0]["name"] == "Office PC" and row["rows"][0]["last_used_at"]
    assert set(row["rows"][0]) == {"id", "name", "created_at", "last_used_at"} and _options(e, me).json()["exclude"] == [b64(d.id)]


def test_a_copied_site_a_replay_or_an_unchecked_person_gets_nothing(env):
    e, d = env, Device()
    _added(e, _ready(e), d)
    for bad in (dict(origin="https://laris.example.test.evil.example"), dict(rp="evil.example"), dict(flags=0x01), dict(kind="webauthn.create"), dict(crossOrigin=True)):
        assert _in(e, d.use(_q(e), **bad)).json()["error"]["code"] == "bad_passkey", bad
        _clear()
    good = d.use(_q(e))
    assert _in(e, {**good, "sig": Device().use(_q(e))["sig"]}).status_code == 401, "another key"
    _clear()
    assert _in(e, good).status_code == 200 and _in(e, good).status_code == 401, "each question once"
    _clear()
    q = _q(e)
    e.sql("update passkey_challenges set expires_at = now() - interval '1 second'")
    assert _in(e, d.use(q)).status_code == 401
    assert _in(e, d.use(b64(os.urandom(32)))).status_code == 401, "a question we never asked"
    assert _in(e, {"id": "!!", "client": "x", "data": "", "sig": ""}).status_code == 422
    _clear()
    assert _in(e, Device().use(_q(e))).json()["error"]["code"] == "unknown_passkey"


def test_a_second_copy_of_the_key_is_noticed(env):
    e, d = env, Device()
    _added(e, _ready(e), d)
    assert _in(e, d.use(_q(e))).status_code == 200
    d.n -= 1
    assert _in(e, d.use(_q(e))).status_code == 401
    synced = Device(counts=False)  # phones and password managers do not count
    _clear()
    _added(e, _ready(e), synced)
    assert _in(e, synced.use(_q(e))).status_code == 200 and _in(e, synced.use(_q(e))).status_code == 200


def test_adding_checks_the_answer_and_the_person(env):
    e, d = env, Device()
    h = _ready(e)
    assert _options(e, h, password="wrong password here").status_code == 403
    q = lambda: _options(e, h).json()["challenge"]  # noqa: E731
    post = lambda b: e.c.post("/api/me/passkeys", json=b, headers=h).status_code  # noqa: E731
    assert post(d.make(q(), origin="https://evil.example")) == 401 and post(d.make(q(), flags=0x41)) == 401
    assert post({**d.make(q()), "key": Device().make("x")["key"]}) == 401, "a public key that is not the device's"
    assert post(d.make(_q(e))) == 401, "a question asked for signing in"
    assert post(d.make(q())) == 201 and post(d.make(q())) == 409
    e.sql("update users set email_2fa=true where id=%s", (e.owner,))
    e.sql("update sessions set created_at = now() - interval '11 minutes'")
    assert _options(e, h).json()["error"]["code"] == "sign_in_again", "with two-step on, the password is not enough"


def test_it_is_both_steps_and_stops_a_waiting_reset(env):
    from src import two_step_reset
    e, d = env, Device()
    _added(e, _ready(e), d)
    e.sql("update users set email_2fa=true where id=%s", (e.owner,))
    from src import db
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        assert two_step_reset.start(c, "o@example.test")
    assert _in(e, d.use(_q(e))).status_code == 200
    assert e.sql("select count(*) n from two_step_resets where stopped_at is not null")[0]["n"] == 1


def test_a_new_password_and_removing_and_leaving(env):
    e, d, d2 = env, Device(), Device()
    h = _ready(e)
    _added(e, h, d)
    new = "another good passphrase"
    e.confirmed()
    assert e.c.post("/api/me/password", json={"current": PW, "new": new}, headers=h).status_code == 200
    assert _in(e, d.use(_q(e))).json()["error"]["code"] == "unknown_passkey", "the old password alone could have added it"
    assert e.c.post("/api/me/password", json={"current": new, "new": PW}, headers=h).status_code == 200
    e.sql("update users set email_2fa=true where id=%s", (e.owner,))
    pid = _added(e, h, d2)
    assert e.c.post("/api/me/password", json={"current": PW, "new": new}, headers=h).status_code == 200
    _clear()
    assert _in(e, d2.use(_q(e))).status_code == 200, "this one took the second step"
    gone = f"/api/me/passkeys/{pid}/remove"
    assert e.c.post(gone, json={"password": PW}, headers=h).status_code == 403
    e.sql("update users set active=false where id=%s", (e.owner,))
    assert _in(e, d2.use(_q(e))).status_code == 401, "a person who left"
    e.sql("update users set active=true where id=%s", (e.owner,))
    assert e.c.post(gone, json={"password": new}, headers=h).status_code == 200
    _clear()
    assert _in(e, d2.use(_q(e))).status_code == 401


def test_a_server_without_its_own_name_says_so(env, monkeypatch):
    e = env
    h = _ready(e)
    for url in ("http://192.168.1.7:8000", "https://192.168.1.7", "http://laris.example.test"):
        monkeypatch.setenv("APP_PUBLIC_URL", url)
        assert e.c.post("/api/login/passkey/options").json()["error"]["code"] == "no_passkeys"
        assert e.c.get("/api/me/passkeys", headers=h).json()["available"] is False
