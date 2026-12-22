"""Sign-in approved on a paired phone: pairing, the challenge, number matching, signatures, single use."""
import base64
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from src import auth
from support.fixtures import env, pg_url  # noqa: F401

PW = "correct horse battery"


class Phone:
    def __init__(self, e, two_keys=False):
        self.e, self.key, self.id = e, ec.generate_private_key(ec.SECP256R1()), None
        self.approval = ec.generate_private_key(ec.SECP256R1()) if two_keys else None  # the key behind the fingerprint

    def sign(self, message: str, approval=False) -> str:
        key = self.approval if approval and self.approval else self.key
        return base64.b64encode(key.sign(message.encode(), ec.ECDSA(hashes.SHA256()))).decode()

    def pair(self, code, ts=None, name="Aisyah's phone"):
        ts = ts or int(time.time())
        der = self.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        body = {"code": code, "name": name, "public_key": base64.b64encode(der).decode(), "ts": ts, "sig": self.sign(f"pair\n{code}\n{ts}")}
        if self.approval:
            adder = self.approval.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
            body |= {"approval_key": base64.b64encode(adder).decode(), "approval_sig": self.sign(f"pair-approval\n{code}\n{ts}", approval=True)}
        r = self.e.c.post("/api/app/pair", json=body)
        if r.status_code == 200:
            self.id = r.json()["device_id"]
        return r

    def waiting(self, ts=None, sign_with=None):
        ts = ts or int(time.time())
        sig = (sign_with or self).sign(f"list\n{self.id}\n{ts}")
        return self.e.c.post("/api/app/challenges", json={"device_id": self.id, "ts": ts, "sig": sig})

    def answer(self, cid, choice, approve=True, ts=None):
        ts = ts or int(time.time())
        return self.e.c.post("/api/app/challenges/answer", json={"device_id": self.id, "challenge_id": cid, "choice": choice, "approve": approve, "ts": ts,
                                                                 "sig": self.sign(f"answer\n{cid}\n{choice}\n{str(approve).lower()}\n{ts}", approval=True)})


def _ready(e):
    e.sql("update users set password_hash=%s, username='boss', email='o@example.test', email_verified_at=now() where id=%s", (auth.hash_password(PW), e.owner))
    auth._ACCT.clear()
    auth._IPS.clear()
    tok = e.c.post("/api/login", json={"username": "boss", "password": PW}).json()["token"]
    return {"Authorization": "Bearer " + tok}


def _paired_and_on(e):
    H = _ready(e)
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    phone = Phone(e)
    assert phone.pair(code).status_code == 200
    assert e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).json() == {"enabled": True}
    return H, phone, code


def _ask(e):
    r = e.c.post("/api/login", json={"username": "boss", "password": PW})
    assert (r.status_code, r.json()["error"]["code"]) == (401, "app_approval_required")
    return r.json()["error"]


def _poll(e, ask):
    return e.c.post("/api/login/approval", json={"challenge": ask["challenge"], "secret": ask["secret"]})


def test_the_phone_approves_a_sign_in_once(env):
    e = env
    _, phone, _ = _paired_and_on(e)
    ask = _ask(e)
    assert _poll(e, ask).json() == {"status": "pending"}
    wait = phone.waiting().json()["challenges"]
    assert len(wait) == 1 and ask["number"] in wait[0]["options"] and len(set(wait[0]["options"])) == 3
    assert phone.answer(wait[0]["id"], ask["number"]).json() == {"status": "approved"}
    done = _poll(e, ask).json()
    assert done["status"] == "approved"
    assert e.c.get("/api/me", headers={"Authorization": "Bearer " + done["token"]}).status_code == 200
    assert _poll(e, ask).status_code == 404, "the answer is handed out once"


def test_the_wrong_number_or_a_no_refuses_the_sign_in(env):
    e = env
    _, phone, _ = _paired_and_on(e)
    ask = _ask(e)
    cid = phone.waiting().json()["challenges"][0]["id"]
    other = next(n for n in (10, 11) if n != ask["number"])
    assert phone.answer(cid, other).json() == {"status": "denied"}
    assert _poll(e, ask).status_code == 403
    ask2 = _ask(e)
    assert phone.answer(phone.waiting().json()["challenges"][0]["id"], ask2["number"], approve=False).json() == {"status": "denied"}
    assert _poll(e, ask2).status_code == 403


def test_signatures_clocks_and_secrets_are_checked(env):
    e = env
    _, phone, _ = _paired_and_on(e)
    ask = _ask(e)
    stranger = Phone(e)
    stranger.id = phone.id
    assert phone.waiting(sign_with=stranger).status_code == 401, "another key"
    assert phone.waiting(ts=int(time.time()) - 600).status_code == 401, "an old request"
    cid = phone.waiting().json()["challenges"][0]["id"]
    assert phone.answer(cid, ask["number"], ts=int(time.time()) - 600).status_code == 401
    bad = e.c.post("/api/login/approval", json={"challenge": ask["challenge"], "secret": "x" * 30})
    assert bad.status_code == 404, "the screen needs the secret it was given"
    e.sql("update app_challenges set expires_at = now() - interval '1 second'")
    assert _poll(e, ask).status_code in (404, 410) and phone.waiting().json()["challenges"] == []


def test_pairing_codes_work_once_and_expire(env):
    e = env
    H = _ready(e)
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    assert e.c.post("/api/me/app/pair", json={"password": "wrong password here"}, headers=H).status_code == 403
    assert Phone(e).pair("000000000").status_code == 404
    p1 = Phone(e)
    assert p1.pair(code).status_code == 200
    assert Phone(e).pair(code).status_code == 404, "once"
    code2 = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    e.sql("update app_pairings set expires_at = now() - interval '1 second'")
    assert Phone(e).pair(code2).status_code == 404, "expired"
    listing = e.c.get("/api/me/app", headers=H).json()
    assert [d["name"] for d in listing["devices"]] == ["Aisyah's phone"] and listing["enabled"] is False
    assert "public_key" not in str(listing)


def test_it_cannot_be_on_without_a_phone_or_beside_another_method(env):
    e = env
    H = _ready(e)
    assert e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).json()["error"]["code"] == "no_phone"
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    phone = Phone(e)
    phone.pair(code)
    assert e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).status_code == 200
    H = {"Authorization": "Bearer " + _answered_login(e, phone)}
    assert e.c.post("/api/me/2fa/setup", json={"password": PW}, headers=H).json()["error"]["code"] == "already_on"
    assert e.c.post("/api/me/2fa/email/send", json={"password": PW}, headers=H).json()["error"]["code"] == "app_in_use"
    did = e.c.get("/api/me/app", headers=H).json()["devices"][0]["id"]
    assert e.c.delete(f"/api/me/app/devices/{did}", headers=H).status_code == 200
    assert e.c.get("/api/me/app", headers=H).json() == {"enabled": False, "devices": []}, "no phone left: back to the password alone"
    assert e.c.post("/api/login", json={"username": "boss", "password": PW}).status_code == 200


def _answered_login(e, phone):
    ask = _ask(e)
    phone.answer(phone.waiting().json()["challenges"][0]["id"], ask["number"])
    return _poll(e, ask).json()["token"]


def test_a_phone_with_two_keys_answers_only_with_the_approval_key(env):
    e = env
    H = _ready(e)
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    phone = Phone(e, two_keys=True)
    assert phone.pair(code).status_code == 200
    assert e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).status_code == 200
    ask = _ask(e)
    cid = phone.waiting().json()["challenges"][0]["id"]  # listing needs only the first key
    ts = int(time.time())
    weak = e.c.post("/api/app/challenges/answer", json={"device_id": phone.id, "challenge_id": cid, "choice": ask["number"], "approve": True, "ts": ts,
                                                       "sig": phone.sign(f"answer\n{cid}\n{ask['number']}\ntrue\n{ts}")})  # the listing key must not approve
    assert weak.status_code == 401
    assert phone.answer(cid, ask["number"]).json() == {"status": "approved"}
    stranger = Phone(e, two_keys=True)
    assert stranger.pair("111111111").status_code == 404
    forged = Phone(e, two_keys=True)
    forged_body = {"code": code, "name": "x", "public_key": base64.b64encode(forged.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode(),
                   "approval_key": base64.b64encode(forged.approval.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode(),
                   "ts": ts, "sig": forged.sign(f"pair\n{code}\n{ts}"), "approval_sig": forged.sign(f"pair-approval\n{code}\n{ts}")}  # signed with the wrong key for the second proof
    assert e.c.post("/api/app/pair", json=forged_body).status_code == 401


def test_a_push_goes_to_the_registered_phone_and_a_forged_token_registration_is_refused(env, monkeypatch):
    from src import fcm
    e = env
    sent = []
    monkeypatch.setattr(fcm, "enabled", lambda: True)
    monkeypatch.setattr(fcm, "send", lambda tok, title, body, data=None: sent.append((tok, title, body, data)) or "sent")
    _, phone, _ = _paired_and_on(e)
    TOKEN = "fcm-token-" + "x" * 30
    ts = int(time.time())
    msg = f"push\n{phone.id}\n{TOKEN}\n{ts}"
    bad = e.c.post("/api/app/push-token", json={"device_id": phone.id, "token": TOKEN, "ts": ts, "sig": Phone(e).sign(msg)})  # someone else's key
    assert bad.status_code == 401
    ok = e.c.post("/api/app/push-token", json={"device_id": phone.id, "token": TOKEN, "ts": ts, "sig": phone.sign(msg)})
    assert ok.status_code == 200 and ok.json() == {"ok": True, "push": True}
    other = e.c.post("/api/app/push-token", json={"device_id": phone.id, "token": TOKEN + "!", "ts": ts, "sig": phone.sign(msg)})
    assert other.status_code == 401, "the signature covers the token itself"
    _ask(e)
    for _ in range(50):  # the push is sent from a thread, after the answer
        if sent:
            break
        time.sleep(0.05)
    assert [(x[0], x[3]) for x in sent] == [(TOKEN, {"kind": "signin"})]
    assert "number" not in sent[0][2].lower() and not any(ch.isdigit() for ch in sent[0][2]), "no number travels in a push"
