"""Sign-in approved on a paired phone: pairing, the challenge, number matching, signatures, single use."""
import base64
import hashlib
import re
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from src.api import deps
from src import auth
from support.fixtures import env, pg_url  # noqa: F401

PW = "correct horse battery"


class Phone:
    def __init__(self, e):
        self.e, self.key, self.id = e, ec.generate_private_key(ec.SECP256R1()), None
        self.approval = ec.generate_private_key(ec.SECP256R1())  # the key behind the fingerprint

    def sign(self, message: str, approval=False) -> str:
        key = self.approval if approval else self.key
        return base64.b64encode(key.sign(message.encode(), ec.ECDSA(hashes.SHA256()))).decode()

    def pair(self, code, ts=None, name="Aisyah's phone", agent="Dart/3.9 (dart:io)", phone=""):
        ts = ts or int(time.time())
        der = self.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        body = {"code": code, "name": name, "public_key": base64.b64encode(der).decode(), "ts": ts, "sig": self.sign(f"pair\n{code}\n{ts}")}
        adder = self.approval.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        body |= {"approval_key": base64.b64encode(adder).decode(), "approval_sig": self.sign(f"pair-approval\n{code}\n{ts}", approval=True)}
        r = self.e.c.post("/api/app/pair", json=body, headers={"User-Agent": agent, "X-Laris-Phone": phone})
        if r.status_code == 200:
            self.id = r.json()["device_id"]
        return r

    def waiting(self, ts=None, sign_with=None, agent="Dart/3.9 (dart:io)"):
        ts = ts or int(time.time())
        sig = (sign_with or self).sign(f"list\n{self.id}\n{ts}")
        return self.e.c.post("/api/app/challenges", json={"device_id": self.id, "ts": ts, "sig": sig}, headers={"User-Agent": agent})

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
    on = e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).json()
    assert on["enabled"] is True and len(set(on["recovery_codes"])) == 8
    phone.recovery = on["recovery_codes"]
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
    assert len(wait) == 1 and set(wait[0]) == {"id", "ip", "agent", "seconds"}, "the phone is never told the number"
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
    gone = f"/api/me/app/devices/{did}/remove"
    assert e.c.post(gone, json={"password": PW}, headers=H).json()["error"]["code"] == "last_phone", "removing a phone never switches the second step off"
    assert e.c.post("/api/me/app/disable", json={"password": PW}, headers=H).json() == {"enabled": False}
    assert e.c.post(gone, json={"password": "wrong password here"}, headers=H).status_code == 403
    assert e.c.post(gone, json={"password": PW}, headers=H).status_code == 200
    assert e.c.post("/api/login", json={"username": "boss", "password": PW}).status_code == 200


def _answered_login(e, phone):
    ask = _ask(e)
    phone.answer(phone.waiting().json()["challenges"][0]["id"], ask["number"])
    return _poll(e, ask).json()["token"]


def test_a_phone_with_two_keys_answers_only_with_the_approval_key(env):
    e = env
    H = _ready(e)
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    phone = Phone(e)
    assert phone.pair(code).status_code == 200
    assert e.c.post("/api/me/app/enable", json={"password": PW}, headers=H).status_code == 200
    ask = _ask(e)
    cid = phone.waiting().json()["challenges"][0]["id"]  # listing needs only the first key
    ts = int(time.time())
    weak = e.c.post("/api/app/challenges/answer", json={"device_id": phone.id, "challenge_id": cid, "choice": ask["number"], "approve": True, "ts": ts,
                                                       "sig": phone.sign(f"answer\n{cid}\n{ask['number']}\ntrue\n{ts}")})  # the listing key must not approve
    assert weak.status_code == 401
    assert phone.answer(cid, ask["number"]).json() == {"status": "approved"}
    stranger = Phone(e)
    assert stranger.pair("111111111").status_code == 404
    forged = Phone(e)
    forged_body = {"code": code, "name": "x", "public_key": base64.b64encode(forged.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode(),
                   "approval_key": base64.b64encode(forged.approval.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode(),
                   "ts": ts, "sig": forged.sign(f"pair\n{code}\n{ts}"), "approval_sig": forged.sign(f"pair-approval\n{code}\n{ts}")}  # signed with the wrong key for the second proof
    assert e.c.post("/api/app/pair", json=forged_body).status_code == 401


def test_a_recovery_code_signs_in_once_when_the_phone_is_lost(env):
    e = env
    _, phone, _ = _paired_and_on(e)
    enter = lambda code: e.c.post("/api/login", json={"username": "boss", "password": PW, "code": code})  # noqa: E731
    assert enter("0000000000").json()["error"]["code"] == "bad_code"
    H = {"Authorization": "Bearer " + enter(phone.recovery[0].upper()).json()["token"]}
    assert enter(phone.recovery[0]).status_code == 401, "once"
    assert e.c.get("/api/me/2fa", headers=H).json()["recovery_left"] == 7
    new = e.c.post("/api/me/2fa/recovery", json={"password": PW}, headers=H).json()["recovery_codes"]
    assert enter(phone.recovery[1]).status_code == 401 and enter(new[0]).status_code == 200, "new codes replace the old ones"
    assert e.c.post("/api/me/app/disable", json={"password": PW}, headers=H).status_code == 200
    assert e.c.get("/api/me/2fa", headers=H).json()["recovery_left"] == 0
    assert e.c.post("/api/me/2fa/recovery", json={"password": PW}, headers=H).json()["error"]["code"] == "not_on"


def test_an_old_session_and_the_password_cannot_weaken_the_second_step(env):
    e = env
    H, phone, _ = _paired_and_on(e)
    did = e.c.get("/api/me/app", headers=H).json()["devices"][0]["id"]
    e.sql("update sessions set created_at = now() - interval '11 minutes'")
    paths = ("/api/me/app/disable", "/api/me/app/pair", f"/api/me/app/devices/{did}/remove", "/api/me/2fa/recovery")
    for path in paths:
        assert e.c.post(path, json={"password": PW}, headers=H).json()["error"]["code"] == "sign_in_again", path
        assert e.c.post(path, json={"password": PW, "code": "0000000000"}, headers=H).json()["error"]["code"] == "bad_code", path
    assert e.c.post(paths[0], json={"password": PW, "code": phone.recovery[2]}, headers=H).status_code == 200


def test_a_new_password_ends_what_was_waiting_and_drops_a_phone_that_approves_nothing(env):
    e = env
    H, phone, _ = _paired_and_on(e)
    ask = _ask(e)
    assert phone.answer(phone.waiting().json()["challenges"][0]["id"], ask["number"]).json() == {"status": "approved"}
    code = e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]
    new = "another good passphrase"
    assert e.c.post("/api/me/password", json={"current": PW, "new": new}, headers=H).status_code == 200
    assert _poll(e, ask).status_code == 403, "approved before the change, collected after it"
    assert Phone(e).pair(code).status_code == 404
    assert phone.waiting().status_code == 200, "the phone is the second step: a new password does not switch it off"
    assert e.c.post("/api/me/app/disable", json={"password": new}, headers=H).status_code == 200
    assert e.c.post("/api/me/password", json={"current": new, "new": PW}, headers=H).status_code == 200
    assert phone.waiting().status_code == 401 and e.c.get("/api/me/app", headers=H).json()["devices"] == []


def test_a_password_reset_by_mail_keeps_the_second_step(env):
    """The connection of that route has no tenant of its own, so this also proves the clean-up reaches the rows behind row-level security."""
    e = env
    H, phone, _ = _paired_and_on(e)
    ask = _ask(e)
    phone.answer(phone.waiting().json()["challenges"][0]["id"], ask["number"])
    e.c.post("/api/password/forgot", json={"email": "o@example.test"})
    code = re.search(r"\b(\d{6})\b", e.svc.outbox[-1][2]).group(1)
    new = "another good passphrase"
    assert e.c.post("/api/password/reset", json={"email": "o@example.test", "code": code, "new_password": new}).status_code == 200
    assert _poll(e, ask).status_code == 403 and e.c.get("/api/me", headers=H).status_code == 401
    r = e.c.post("/api/login", json={"username": "boss", "password": new})
    assert r.json()["error"]["code"] == "app_approval_required", "whoever reads the mailbox still needs the phone"


def test_the_owner_resets_a_staff_member_and_the_lost_phone_goes(env):
    e = env
    H = _ready(e)
    staff = e.sql("insert into users(tenant_id, name, role, active, app_2fa) values ((select tenant_id from users where id=%s), 'Siti', 'staff', true, true) returning id, tenant_id", (e.owner,))[0]
    e.sql("insert into app_devices(tenant_id, user_id, name, public_key, approval_key) values (%s, %s, 'lost', %s, %s)", (staff["tenant_id"], staff["id"], b"k" * 91, b"k" * 91))
    assert e.c.delete(f"/api/users/{staff['id']}/2fa", headers=H).status_code == 200
    assert e.sql("select count(*) n from app_devices where user_id=%s", (staff["id"],))[0]["n"] == 0


def test_the_person_is_told_when_a_phone_is_paired(env):
    e = env
    _paired_and_on(e)
    m = [x for x in e.svc.outbox if x[4] == "security"]
    assert len(m) == 1 and m[0][0] == "o@example.test" and "Aisyah's phone" in m[0][2]
    assert e.sql("select count(*) n from audit_log where event='phone paired' and entity_id=%s", (e.owner,))[0]["n"] == 1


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


def test_the_list_says_which_phone_it_is(env):
    e, H = env, _ready(env)
    model = lambda: e.c.get("/api/me/app", headers=H).json()["devices"][0]["model"]  # noqa: E731
    code = lambda: e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"]  # noqa: E731
    old = Phone(e)
    assert old.pair(code()).status_code == 200 and model() is None, "an app of before this"
    old.waiting(agent="LARIS-Android (Samsung SM-S911B, Android 16)")
    assert model() == "Samsung SM-S911B, Android 16", "an updated app says so without pairing again"
    for odd in ("LARIS-Android (a) (b)", "LARIS-Android (" + "x" * 101 + ")", "LARIS-Android ()", "curl/8"):
        assert old.waiting(agent=odd).status_code == 200 and model() == "Samsung SM-S911B, Android 16"
    e.svc.outbox.clear()
    assert Phone(e).pair(code(), agent="LARIS-Android (Google Pixel 10, Android 16)").status_code == 200
    assert "Aisyah's phone (Google Pixel 10, Android 16)" in e.svc.outbox[-1][2]


def _connected(e, H, phone=None):
    phone = phone or Phone(e)
    der = phone.key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    r = e.c.post("/api/me/app/connect", json={"key": hashlib.sha256(der).hexdigest()}, headers=H)  # just signed in: no password again
    assert r.status_code == 200, r.text
    return phone, r.json()["code"]


def _signed(phone, what, ts=None, approval=True):
    ts = ts or int(time.time())
    return phone.e.c.post(f"/api/app/{what}", json={"device_id": phone.id, "ts": ts, "sig": phone.sign(f"{what}\n{phone.id}\n{ts}", approval=approval)})


def test_a_connected_phone_signs_in_with_its_fingerprint_key(env):
    H = _ready(env)
    key = "a" * 64
    ask = lambda **b: env.c.post("/api/me/app/connect", json={"key": key, **b}, headers=H)
    env.sql("update sessions set created_at = now() - interval '6 minutes'")
    assert ask().json()["error"]["code"] == "password_needed" and ask(password="wrong password").status_code == 403
    assert ask(password=PW).status_code == 200
    env.sql("update sessions set created_at = now()")
    phone, code = _connected(env, H)
    assert Phone(env).pair(code).status_code == 404  # caught by another app: useless without this phone's key
    assert phone.pair(code).status_code == 200
    assert Phone(env).pair(code).status_code == 404 and phone.pair(code).status_code == 404  # once
    assert _signed(phone, "session", approval=False).status_code == 401  # not without the fingerprint
    ts = int(time.time())
    r = _signed(phone, "session", ts)
    assert r.status_code == 200
    B = {"Authorization": "Bearer " + r.json()["token"]}
    assert env.c.get("/api/me", headers=B).json()["name"] and env.c.get("/api/dashboard", headers=B).status_code == 200
    assert _signed(phone, "session", ts).status_code == 401  # the same request again
    assert env.c.get("/api/me", headers=B).status_code == 200  # and refusing it ended nothing
    old, B = B, {"Authorization": "Bearer " + _signed(phone, "session", ts + 1).json()["token"]}  # unlocked again: one session per phone
    assert [env.c.get("/api/me", headers=x).status_code for x in (old, B, H)] == [401, 200, 200]
    assert env.c.get("/api/me/app", headers=H).json()["devices"][0]["signs_in"] is True
    env.sql("update users set active=false where id=%s", (env.owner,))
    assert _signed(phone, "session", ts + 2).status_code == 401
    env.sql("update users set active=true where id=%s", (env.owner,))
    assert env.c.post(f"/api/me/app/devices/{phone.id}/remove", json={"password": PW}, headers=H).status_code == 200
    assert env.c.get("/api/me", headers=B).status_code == 401  # removed: signed out at once
    assert _signed(phone, "session", ts + 3).status_code == 401


def test_a_phone_paired_by_code_cannot_sign_in_and_can_leave(env):
    H, phone, _ = _paired_and_on(env)
    r = _signed(phone, "session")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "not_connected")
    r = _signed(phone, "leave")
    assert (r.status_code, r.json()["error"]["code"]) == (409, "last_phone")
    second, code = _connected(env, H)
    assert second.pair(code).status_code == 200
    assert _signed(phone, "leave", approval=False).status_code == 401
    assert _signed(phone, "leave").status_code == 200 and phone.waiting().status_code == 401
    assert _signed(second, "session").status_code == 200


def test_installing_the_app_again_replaces_the_earlier_copy_on_that_phone_only(env):
    H, first, _ = _paired_and_on(env)  # an older app, which does not say which phone it is on
    ids = lambda: {x["id"] for x in env.c.get("/api/me/app", headers=H).json()["devices"]}
    def connect(phone_id):
        deps.HITS.clear()  # more codes than a person may ask for in 15 minutes
        p, code = _connected(env, H)
        assert p.pair(code, phone=phone_id).status_code == 200
        return p
    a = connect("a" * 64)
    twin = connect("b" * 64)  # another phone of the same make
    again = connect("a" * 64)
    assert ids() == {first.id, twin.id, again.id}
    assert a.waiting().status_code == 401 and again.waiting().status_code == 200
    odd = connect("A' or 1=1")
    connect("")
    assert {first.id, twin.id, again.id, odd.id} < ids()  # a phone that does not say replaces nothing
    other = env.sql("insert into users(tenant_id, name, role) select tenant_id, 'Other', 'staff' from users where id=%s returning id", (env.owner,))[0]["id"]
    env.sql("update app_devices set user_id=%s where id=%s", (other, twin.id))
    connect("b" * 64)
    assert twin.waiting().status_code == 200  # another person's pairing on that phone stays


def test_an_open_app_is_not_written_down_every_time(env):
    _, phone, _ = _paired_and_on(env)
    seen = lambda: env.sql("select last_seen_at from app_devices where id=%s", (phone.id,))
    assert phone.waiting().status_code == 200
    first = seen()
    assert phone.waiting().status_code == 200 and seen() == first


def test_two_people_on_one_phone_are_told_apart_and_stay_both(env):
    e, tag = env, "c" * 64
    first, second = Phone(e), Phone(e)
    second.key, second.approval = first.key, first.approval  # the same phone and server: the same keys
    H = _ready(e)
    a = first.pair(e.c.post("/api/me/app/pair", json={"password": PW}, headers=H).json()["code"], phone=tag).json()
    assert a["name"] and a["business"]
    e.c.post("/api/users", headers=H, json={"name": "Second Person", "username": "second-person", "password": "second-pass-11", "role": "staff"})
    tok = e.c.post("/api/login", json={"username": "second-person", "password": "second-pass-11"}).json()["token"]
    code = e.c.post("/api/me/app/pair", headers={"Authorization": f"Bearer {tok}"}, json={"password": "second-pass-11"}).json()["code"]
    b = second.pair(code, phone=tag).json()
    assert (b["name"], b["business"]) == ("Second Person", a["business"])
    assert first.waiting().status_code == 200 and second.waiting().status_code == 200
