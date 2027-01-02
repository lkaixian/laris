"""Confirm it's you (src/api/account.py): what a signed-in session alone may not change, every way to confirm, and a new sign-in email that takes the licence along."""
import json
import re

import pytest

from src import auth, license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_app_approval import _paired_and_on
from test_license import MAIL, fresh, on, token  # noqa: F401

PW, NEW = "correct horse battery", "new.owner@shop.test"


def _reset():
    auth._ACCT.clear()
    auth._IPS.clear()


def _in(e, username="boss", **more):
    _reset()
    return {"Authorization": "Bearer " + e.c.post("/api/login", json={"username": username, "password": PW, **more}).json()["token"]}


@pytest.fixture
def boss(env):
    env.sql("update users set password_hash=%s, username='boss', email=%s, email_verified_at=now() where id=%s", (auth.hash_password(PW), MAIL, env.owner))
    return env, _in(env)


def _code(e, n=-1):
    return re.search(r"\b(\d{6})\b", e.svc.outbox[n][2]).group(1)


def _err(r):
    return r.json()["error"]["code"]


def _confirm(e, h):
    assert e.c.post("/api/me/confirm/start", json={"way": "email"}, headers=h).status_code == 200
    r = e.c.post("/api/me/confirm", json={"code": _code(e)}, headers=h)
    assert r.status_code == 200, r.text


def _change(e, h, new=NEW):
    r = e.c.post("/api/me/email", json={"email": new, "password": PW}, headers=h)
    assert r.status_code == 200, r.text
    assert e.svc.outbox[-1][0] == new
    return e.c.post("/api/me/email/confirm", json={"email": new, "code": _code(e)}, headers=h)


def test_a_session_alone_changes_no_account_or_bank_details(boss):
    e, h = boss
    e.sql("update tenants set address='1 Jalan Lama', bank_details='Maybank 1' where id=(select tenant_id from users where id=%s)", (e.owner,))
    asks = [("post", "/api/me/password", {"current": PW, "new": "another phrase 22"}), ("post", "/api/me/email", {"email": NEW, "password": PW}),
            ("post", "/api/settings", {"address": "2 Jalan Baru"}), ("post", "/api/settings", {"bank_details": "CIMB 2"}),
            ("post", f"/api/users/{e.owner}", {"password": "another phrase 22"}), ("delete", f"/api/users/{e.staff}/2fa", None),
            ("delete", "/api/settings/billplz", None), ("delete", "/api/settings/stripe", None), ("delete", f"/api/settings/duitnow/{e.owner}", None)]
    for m, path, body in asks:
        r = getattr(e.c, m)(path, headers=h, **({"json": body} if body else {}))
        assert (r.status_code, _err(r)) == (403, "confirm_needed"), (path, r.text)
        assert r.json()["error"]["methods"] == ["email"] and r.json()["error"]["to"] == "o***@shop.test"
    assert e.c.post("/api/settings/duitnow", files={"photo": ("q.png", b"x", "image/png")}, headers=h).json()["error"]["code"] == "confirm_needed"
    assert e.sql("select address, bank_details from tenants where id=(select tenant_id from users where id=%s)", (e.owner,)) == [{"address": "1 Jalan Lama", "bank_details": "Maybank 1"}]
    # what is not about who is paid, an unchanged field, and a first address do not ask
    assert e.c.post("/api/settings", json={"quote_validity_days": 14, "address": "1 Jalan Lama"}, headers=h).status_code == 200
    e.sql("update tenants set ssm_no=null where id=(select tenant_id from users where id=%s)", (e.owner,))
    assert e.c.post("/api/settings", json={"ssm_no": "2026"}, headers=h).status_code == 200
    _confirm(e, h)
    for m, path, body in asks[2:4] + asks[:1]:
        assert getattr(e.c, m)(path, headers=h, json=body).status_code == 200, path


def test_a_confirmation_is_for_one_sign_in_and_runs_out(boss):
    e, h = boss
    other = _in(e)
    _confirm(e, h)
    ask = lambda head: e.c.post("/api/settings", json={"bank_details": "CIMB 2"}, headers=head).status_code  # noqa: E731
    assert ask(other) == 403
    e.sql("update sessions set confirmed_at = now() - interval '11 minutes' where confirmed_at is not null")
    assert ask(h) == 403


def test_wrong_codes_and_an_api_token(boss):
    e, h = boss
    e.c.post("/api/me/confirm/start", json={"way": "email"}, headers=h)
    code = _code(e)
    for _ in range(5):
        _reset()
        assert _err(e.c.post("/api/me/confirm", json={"code": "000000" if code != "000000" else "111111"}, headers=h)) == "bad_code"
    _reset()
    assert e.c.post("/api/me/confirm", json={"code": code}, headers=h).status_code == 403, "five wrong tries kill the code"
    assert _err(e.c.post("/api/me/confirm/start", json={"way": "app"}, headers=h)) == "not_on"
    _reset()
    assert _err(e.c.post("/api/me/confirm", json={"password": PW}, headers=h)) == "bad_code", "the password is not a second proof while there is an address"
    e.sql("update users set token_sha256=%s, token_expires_at=null where id=%s", (auth.token_hash("t" * 40), e.owner))
    api = {"Authorization": "Bearer " + "t" * 40}
    assert _err(e.c.post("/api/settings", json={"bank_details": "X"}, headers=api)) == "session_needed"
    assert _err(e.c.post("/api/me/confirm", json={"code": "123456"}, headers=api)) in ("bad_code", "session_needed")


def test_without_an_address_the_password_is_asked_again(boss):
    e, _ = boss
    e.sql("update users set password_hash=%s, username='ann', email=null where id=%s", (auth.hash_password(PW), e.staff))
    h = _in(e, "ann")
    change = lambda: e.c.post("/api/me/password", json={"current": PW, "new": "another phrase 22"}, headers=h)  # noqa: E731
    assert change().json()["error"]["methods"] == ["password"]
    assert e.c.post("/api/me/confirm", json={"password": "wrong wrong wrong"}, headers=h).status_code == 403
    assert e.c.post("/api/me/confirm", json={"password": PW}, headers=h).status_code == 200 and change().status_code == 200


def test_the_licence_goes_with_the_owner(boss, on):
    e, h = boss
    tok = token()
    assert e.c.post("/api/license", json={"key": tok}, headers=h).status_code == 200
    later = token(plan="pro")  # issued to the old address, not accepted yet
    e.sql("""insert into license_requests(tenant_id, requested_by, email, plan, seats, status, issued_token, issued_at, issued_license_id)
             select tenant_id, id, %s, 'pro', 10, 'issued', %s, now(), %s from users where id=%s""", (MAIL, later, lic.inspect(later)[0]["lid"], e.owner))
    _confirm(e, h)
    done = _change(e, h)
    assert done.status_code == 200 and done.json() == {"email": NEW, "licence": True}
    assert e.svc.outbox[-1][0] == MAIL and "n***@shop.test" in e.svc.outbox[-1][2] and NEW not in e.svc.outbox[-1][2], "the old address is told"
    lic.invalidate()
    s = e.c.get("/api/license", headers=h).json()
    assert s["status"] == "active" and s["plan"] == "standard" and s["offer"]["plan"] == "pro"
    assert e.sql("select license_email from tenants where license_email is not null") == [{"license_email": NEW}]
    assert e.c.post("/api/license", json={"key": tok}, headers=h).status_code == 200, "the same key, signed for the old address, can be entered again"
    assert e.c.post("/api/license/accept-offer", headers=h).status_code == 200
    assert e.sql("select license_email, license_plan from tenants where license_email is not null") == [{"license_email": NEW, "license_plan": "pro"}]
    _reset()
    assert e.c.post("/api/login", json={"username": MAIL, "password": PW}).status_code == 401
    assert _in(e, NEW) and "shop.test" not in json.dumps([x for x in e.sql("select before, after from audit_log where event like 'sign-in email%%'")]).replace("***@shop.test", "")


def test_the_first_address_stays_first(boss):
    """src/api/cloud.py names the folder of the off-site copies after it."""
    e, h = boss
    _confirm(e, h)
    for new in (NEW, MAIL, "third@shop.test"):
        assert _change(e, h, new).status_code == 200
    assert e.sql("select email, past_emails from users where id=%s", (e.owner,)) == [{"email": "third@shop.test", "past_emails": [MAIL, NEW]}]


def test_somebody_elses_key_is_still_refused(boss, on):
    e, h = boss
    _confirm(e, h)
    assert _change(e, h).status_code == 200
    assert e.c.post("/api/license", json={"key": token(email="stranger@shop.test")}, headers=h).status_code == 422
    # whoever has the old address now, in another account, gets nothing from this one having had it
    e.sql("update users set password_hash=%s, username='ann', role='owner', role_id=null, email=%s, email_verified_at=now() where id=%s", (auth.hash_password(PW), "ann@shop.test", e.staff))
    assert e.c.post("/api/license", json={"key": token()}, headers=_in(e, "ann")).status_code == 422


def test_the_code_is_for_that_address_and_the_address_must_be_free(boss, monkeypatch):
    e, h = boss
    e.sql("update users set email='taken@shop.test', email_verified_at=now() where id=%s", (e.staff,))
    ask = lambda mail, pw=PW: e.c.post("/api/me/email", json={"email": mail, "password": pw}, headers=h)  # noqa: E731
    assert _err(ask("Taken@Shop.test")) == "email_taken" and _err(ask(MAIL.upper())) == "same_email" and _err(ask(NEW, "wrong wrong wrong")) == "bad_credentials"
    _reset()
    _confirm(e, h)
    assert ask(NEW).status_code == 200
    r = e.c.post("/api/me/email/confirm", json={"email": "other@shop.test", "code": _code(e)}, headers=h)
    assert _err(r) == "bad_code" and e.sql("select email from users where id=%s", (e.owner,)) == [{"email": MAIL}]
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL.title())  # the account that issues licences would lock itself out
    assert _err(ask(NEW)) == "issuer_email"


def test_an_old_reset_code_dies_with_the_old_address(boss):
    e, h = boss
    _confirm(e, h)
    e.c.post("/api/password/forgot", json={"email": MAIL})
    old = _code(e)
    assert _change(e, h).status_code == 200
    for mail in (MAIL, NEW):
        assert e.c.post("/api/password/reset", json={"email": mail, "code": old, "new_password": "another phrase 22"}).status_code == 400


def test_the_phone_confirms_a_change_and_that_never_signs_anyone_in(env):
    e = env
    got = _paired_and_on(e)
    phone = next(x for x in (got if isinstance(got, tuple) else (got,)) if hasattr(x, "answer"))
    a = e.c.post("/api/login", json={"username": "boss", "password": PW}).json()["error"]
    phone.answer(a["challenge"], a["number"])
    h = {"Authorization": "Bearer " + e.c.post("/api/login/approval", json={"challenge": a["challenge"], "secret": a["secret"]}).json()["token"]}
    change = lambda: e.c.post("/api/settings", json={"bank_details": "CIMB 2"}, headers=h)  # noqa: E731
    assert change().json()["error"]["methods"] == ["app"]
    assert _err(e.c.post("/api/me/confirm/start", json={"way": "email"}, headers=h)) == "not_on", "a mailbox is weaker than the way that is on"
    q = e.c.post("/api/me/confirm/start", json={"way": "app"}, headers=h).json()
    poll = lambda: e.c.post("/api/me/confirm/approval", json={"challenge": q["challenge"]}, headers=h)  # noqa: E731
    assert poll().json() == {"status": "pending"} and phone.waiting().json()["challenges"][0]["purpose"] == "confirm"
    assert phone.answer(q["challenge"], q["number"]).json()["status"] == "approved"
    assert e.c.post("/api/login/approval", json={"challenge": q["challenge"], "secret": h["Authorization"][7:]}).status_code == 404
    assert poll().json()["status"] == "approved" and change().status_code == 200
    assert poll().status_code == 404, "once"
    e.sql("update sessions set confirmed_at=null")
    e.sql("update tenants set bank_details='Maybank 1' where id=(select tenant_id from users where id=%s)", (e.owner,))
    q = e.c.post("/api/me/confirm/start", json={"way": "app"}, headers=h).json()
    phone.answer(q["challenge"], (q["number"] + 1) % 100)
    assert _err(poll()) == "denied" and change().status_code == 403
