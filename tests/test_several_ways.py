"""Several ways of two-step sign-in at once, and the owner asking everybody for it."""
import re
import time

import pytest
from cryptography.fernet import Fernet

from src import auth, totp
from support.fixtures import env, pg_url  # noqa: F401

PW = "correct horse battery"


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", Fernet.generate_key().decode())


def _ready(e):
    for who, name in ((e.owner, "boss"), (e.staff, "ali")):
        e.sql("update users set password_hash=%s, username=%s, email=%s, email_verified_at=now() where id=%s", (auth.hash_password(PW), name, name + "@example.test", who))
    return _head(_in(e))


def _in(e, name="boss", **kw):
    auth._ACCT.clear(), auth._IPS.clear()
    return e.c.post("/api/login", json={"username": name, "password": PW, **kw})


def _head(r):
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def _err(r):
    return r.json()["error"]


def _mailed(e):
    return re.search(r"\b\d{6}\b", e.svc.outbox[-1][2])[0]


def _now(secret, ahead=0):
    return totp.code_at(secret, int(time.time()) // 30 + ahead)


def _email_on(e, h, **kw):
    r = e.c.post("/api/me/2fa/email/send", json={"password": PW, **kw}, headers=h)
    assert r.status_code == 200, r.text
    return e.c.post("/api/me/2fa/email/enable", json={"code": _mailed(e)}, headers=h).json()


def _totp_on(e, h, **kw):
    r = e.c.post("/api/me/2fa/setup", json={"password": PW, **kw}, headers=h)
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    return secret, e.c.post("/api/me/2fa/enable", json={"code": _now(secret, -1)}, headers=h).json()


def test_two_ways_at_once_and_any_of_them_signs_in(env):
    e = env
    h = _ready(e)
    kept = _email_on(e, h)["recovery_codes"]
    secret, second = _totp_on(e, h)
    assert len(kept) == 8 and second["recovery_codes"] == [], "the codes the person kept go on working"
    ask = _err(_in(e))
    assert ask["code"] == "totp_required" and ask["methods"] == ["totp", "email"], "the stronger one is asked, the other is offered"
    sent = len(e.svc.outbox)
    other = _err(_in(e, use="email"))
    assert other["code"] == "email_code_required" and len(e.svc.outbox) == sent + 1
    mailed = _mailed(e)
    assert _in(e, code=mailed).status_code == 200 and _in(e, code=mailed).status_code == 401, "once"
    now = _now(secret)
    assert _in(e, code=now).status_code == 200 and _in(e, code=now).status_code == 401, "an authenticator code once too"
    assert _in(e, code=kept[0]).status_code == 200
    wrong = _in(e, code="000000", use="email")
    assert wrong.status_code == 401 and _err(wrong)["code"] == "bad_code" and _err(wrong)["methods"] == ["totp", "email"]
    assert _err(_in(e, use="app"))["code"] == "totp_required", "a way that is not on is never asked"


def test_guesses_kill_the_mailed_code_also_beside_an_authenticator(env):
    e = env
    h = _ready(e)
    _email_on(e, h), _totp_on(e, h)
    _in(e, use="email")
    good = _mailed(e)
    for n in range(8):
        assert _in(e, code=f"{n:06d}" if f"{n:06d}" != good else "999999").status_code == 401
    assert _in(e, code=good).status_code == 401, "too many wrong tries"


def test_a_password_alone_cannot_add_a_way_round_the_one_that_is_on(env):
    e = env
    h = _ready(e)
    secret, _ = _totp_on(e, h)
    e.sql("update sessions set created_at = now() - interval '1 hour'")
    for path in ("/api/me/2fa/email/send", "/api/me/app/enable", "/api/me/app/pair", "/api/me/2fa/disable"):
        assert _err(e.c.post(path, json={"password": PW}, headers=h))["code"] == "sign_in_again", path
        assert _err(e.c.post(path, json={"password": PW, "code": "000000"}, headers=h))["code"] == "bad_code", path
    assert e.c.post("/api/me/2fa/email/send", json={"password": PW, "code": _now(secret)}, headers=h).status_code == 200, "a code of the way that is on is proof"


def test_switching_one_off_leaves_the_other_and_its_recovery_codes(env):
    e = env
    h = _ready(e)
    kept = _email_on(e, h)["recovery_codes"]
    _totp_on(e, h)
    assert e.c.post("/api/me/2fa/disable", json={"password": PW}, headers=h).json() == {"enabled": False}
    assert _err(_in(e))["code"] == "email_code_required" and _in(e, code=kept[0]).status_code == 200
    assert e.c.post("/api/me/2fa/email/disable", json={"password": PW, "code": kept[1]}, headers=h).status_code == 200
    assert _in(e).status_code == 200 and e.c.get("/api/me/2fa", headers=h).json()["recovery_left"] == 0


def test_the_owner_asks_everybody(env):
    e = env
    h, S = _ready(e), "/api/settings/two-step"
    ali = _head(_in(e, "ali"))
    assert _err(e.c.put(S, json={"required": True}, headers=h))["code"] == "own_first", "nobody shuts themselves out"
    assert e.c.put(S, json={"required": True}, headers=ali).status_code == 403
    _totp_on(e, h)
    said = e.c.put(S, json={"required": True}, headers=h).json()
    assert said["required"] and said["mine"] and len(said["without"]) == said["people"] - 1 == 1
    # who has none can open the set-up and nothing else, also in a session from before
    assert e.c.get("/api/me", headers=ali).json()["two_step_needed"] is True
    for m, path in (("get", "/api/tracker"), ("get", "/api/contacts"), ("post", "/api/me/telegram-link"), ("put", "/api/me/photo")):
        assert _err(getattr(e.c, m)(path, headers=ali, **({"json": {"photo": None}} if m == "put" else {})))["code"] == "two_step_needed", path
    _totp_on(e, ali)
    me = e.c.get("/api/me", headers=ali).json()
    assert "two_step_needed" not in me and e.c.get("/api/tracker", headers=ali).status_code == 200
    # the last way stays while it is asked for
    r = e.c.post("/api/me/2fa/disable", json={"password": PW}, headers=ali)
    assert _err(r)["code"] == "two_step_required" and e.c.get("/api/me/2fa", headers=ali).json()["enabled"] is True, "nothing was changed"
    _email_on(e, ali)
    assert e.c.post("/api/me/2fa/disable", json={"password": PW}, headers=ali).status_code == 200, "with another way on it may go"
    assert e.c.put(S, json={"required": False}, headers=h).json()["required"] is False


def test_the_business_that_issues_licences_always_asks(env, monkeypatch):
    """That account reaches every other one: a start of LARIS switches the rule on, and nobody can switch it off. Other businesses choose."""
    from src import db
    from src.api import auth_routes
    e = env
    h, S = _ready(e), "/api/settings/two-step"

    def start():
        with db.tx("owner", "bootstrap", tenant=db.ALL_TENANTS) as c:
            return auth_routes.team_needs_two_step(c)
    asked = lambda: e.c.get("/api/me", headers=h).json().get("two_step_needed", False)
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    assert start() is False and not asked()
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "somebody.else@example.com")
    assert start() is False and not asked()
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        mail = c.execute("select email from users where role='owner' and email_verified_at is not null limit 1").fetchone()["email"]
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", f" {mail.upper()} ")
    assert start() is True and asked() and start() is False
    assert _err(e.c.get("/api/tracker", headers=h))["code"] == "two_step_needed"
    _totp_on(e, h)
    assert e.c.get("/api/tracker", headers=h).status_code == 200
    assert _err(e.c.put(S, json={"required": False}, headers=h))["code"] == "team_two_step" and e.c.get(S, headers=h).json()["required"] is True
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "somebody.else@example.com")
    assert e.c.put(S, json={"required": False}, headers=h).json()["required"] is False
