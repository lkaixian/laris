"""Two-step sign-in by an e-mailed code: switching it on and off, the sign-in that asks for the code, single use, wrong tries, expiry."""
import re

from src import auth, db
from support.fixtures import env, pg_url  # noqa: F401

PW = "correct horse battery"


def _setup(e):
    e.sql("update users set password_hash=%s, username='boss', email='o@example.test', email_verified_at=now() where id=%s", (auth.hash_password(PW), e.owner))
    auth._ACCT.clear()
    auth._IPS.clear()


def _code(e):
    return re.search(r"\b(\d{6})\b", e.svc.outbox[-1][2]).group(1)


def _login(e, **extra):
    return e.c.post("/api/login", json={"username": "boss", "password": PW, **extra})


def _sign_in(e):
    """Both steps: the password asks for a code, the code finishes it."""
    _login(e)
    return {"Authorization": "Bearer " + _login(e, code=_code(e)).json()["token"]}


def _switch_on(e):
    H = {"Authorization": "Bearer " + _login(e).json()["token"]}
    assert e.c.post("/api/me/2fa/email/send", json={"password": PW}, headers=H).json()["to"] == "o***@example.test"
    assert e.c.post("/api/me/2fa/email/enable", json={"code": "000000"}, headers=H).status_code == 403
    on = e.c.post("/api/me/2fa/email/enable", json={"code": _code(e)}, headers=H).json()
    assert on["enabled"] is True and len(on["recovery_codes"]) == 8
    return H


def test_sign_in_asks_for_the_emailed_code_and_accepts_it_once(env):
    e = env
    _setup(e)
    _switch_on(e)
    first = _login(e)
    assert (first.status_code, first.json()["error"]["code"], first.json()["error"]["to"]) == (401, "email_code_required", "o***@example.test")
    code = _code(e)
    assert _login(e, code="000000").json()["error"]["code"] == "bad_code"
    ok = _login(e, code=code)
    assert ok.status_code == 200 and ok.json()["token"]
    assert _login(e, code=code).json()["error"]["code"] == "bad_code", "a code works once"


def test_five_wrong_tries_kill_the_code_and_asking_is_limited(env):
    e = env
    _setup(e)
    _switch_on(e)
    _login(e)
    code = _code(e)
    for _ in range(5):
        auth._ACCT.clear()
        auth._IPS.clear()
        assert _login(e, code="111111" if code != "111111" else "222222").status_code == 401
    auth._ACCT.clear()
    auth._IPS.clear()
    assert _login(e, code=code).json()["error"]["code"] == "bad_code", "the right code is refused once five wrong ones were tried"


def test_an_expired_code_is_refused(env):
    e = env
    _setup(e)
    _switch_on(e)
    _login(e)
    code = _code(e)
    e.sql("update email_codes set expires_at = now() - interval '1 second' where purpose='login' and used_at is null")
    assert _login(e, code=code).json()["error"]["code"] == "bad_code"


def test_switching_it_off_needs_the_password_and_a_code(env):
    e = env
    _setup(e)
    _switch_on(e)
    H = _sign_in(e)
    assert e.c.post("/api/me/2fa/email/send", json={"password": "wrong password here"}, headers=H).status_code == 403
    e.c.post("/api/me/2fa/email/send", json={"password": PW}, headers=H)
    assert e.c.post("/api/me/2fa/email/disable", json={"password": PW, "code": "000000"}, headers=H).status_code == 403
    assert e.c.post("/api/me/2fa/email/disable", json={"password": PW, "code": _code(e)}, headers=H).json() == {"enabled": False}
    assert _login(e).status_code == 200
    assert e.c.get("/api/me/2fa", headers=H).json()["email_enabled"] is False


def test_it_needs_a_verified_email_and_does_not_mix_with_the_app(env):
    e = env
    _setup(e)
    H = {"Authorization": "Bearer " + _login(e).json()["token"]}
    e.sql("update users set email_verified_at=null where id=%s", (e.owner,))
    assert e.c.post("/api/me/2fa/email/send", json={"password": PW}, headers=H).json()["error"]["code"] == "no_verified_email"
    e.sql("update users set email_verified_at=now() where id=%s", (e.owner,))
    _switch_on(e)
    H = _sign_in(e)
    assert e.c.post("/api/me/2fa/setup", json={"password": PW}, headers=H).json()["error"]["code"] == "already_on"
    assert e.c.get("/api/me/2fa", headers=H).json()["email_enabled"] is True


def test_a_reset_code_speaks_the_language_of_the_page(env):
    e = env
    _setup(e)
    ask = lambda head: (e.c.post("/api/password/forgot", json={"email": "o@example.test"}, headers=head), e.svc.outbox[-1][1])[1]  # noqa: E731
    assert ask({"Accept-Language": "zh"}) == "您的 LARIS 密码重置验证码" and ask({}) == "Your LARIS password reset code"
    e.sql("update users set language='ms' where id=%s", (e.owner,))
    assert "Kod tetapan" in ask({"Accept-Language": "zh"})  # the person's own choice comes first
