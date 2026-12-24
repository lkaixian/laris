"""An owner who lost the phone and the recovery codes: the LARIS team starts a reset, the person is told and can stop it, and it only helps whoever has the password, after the wait."""
import re

from src import auth
from support.fixtures import env, pg_url  # noqa: F401
from test_license import fresh, on, verified_owner  # noqa: F401
from test_license_admin import admin  # noqa: F401

PW, A = "correct horse battery", "/api/admin/two-step-resets"


def _bearer(e, uid):
    tok = f"test-session-{uid}"
    e.sql("insert into sessions(token_sha256, user_id, expires_at) values (%s, %s, now() + interval '1 hour')", (auth.token_hash(tok), uid))
    return {"Authorization": "Bearer " + tok}


def _locked_out(e, admin):
    """Returns the platform admin's headers. The owner has phone approval on and no phone."""
    e.sql("update users set password_hash=%s where id=%s", (auth.hash_password(PW), admin["X-User"]))
    e.sql("""update users set password_hash=%s, username='boss', email='o@example.test', email_verified_at=now(), app_2fa=true, totp_recovery='{x}' where id=%s""",
          (auth.hash_password(PW), e.owner))
    e.sql("insert into app_devices(tenant_id, user_id, name, public_key, approval_key) select tenant_id, id, 'lost', %s, %s from users where id=%s", (b"k" * 91, b"k" * 91, e.owner))
    auth._ACCT.clear()
    auth._IPS.clear()
    return _bearer(e, admin["X-User"])


def _start(e, admin, **kw):
    return e.c.post(A, json={"email": " O@example.test ", "password": PW, **kw}, headers=admin)


def _login(e):
    return e.c.post("/api/login", json={"username": "boss", "password": PW})


def _link(e):
    return re.search(r"/two-step/stop/[\w-]+", e.svc.outbox[-1][2]).group(0)


def test_only_the_platform_admin_with_the_password(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    for who in (_bearer(e, e.S["X-User"]), _bearer(e, e.O["X-User"])):
        assert e.c.get(A, headers=who).status_code == 404 and _start(e, who).status_code == 404
    assert _start(e, admin, password="wrong password here").status_code == 403
    assert _start(e, admin, email="nobody@example.test").json()["error"]["code"] == "no_account"
    assert e.sql("select count(*) n from two_step_resets")[0]["n"] == 0 and not e.svc.outbox


def test_it_waits_then_works_once_with_the_password(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    assert _start(e, admin).status_code == 201
    m = e.svc.outbox[-1]
    assert m[0] == "o@example.test" and "/two-step/stop/" in m[2] and "48 hours" in m[2]
    assert _start(e, admin).json()["error"]["code"] == "already_started"
    row = e.c.get(A, headers=admin).json()["rows"]
    assert [(x["email"], x["ready"]) for x in row] == [("o@example.test", False)] and set(row[0]) == {"id", "email", "ready_at", "expires_at", "ready"}
    assert _login(e).json()["error"]["code"] == "app_approval_required", "nothing changes during the wait"
    e.sql("update two_step_resets set ready_at = now()")
    assert e.c.post("/api/login", json={"username": "boss", "password": "wrong password here"}).status_code == 401
    assert e.sql("select app_2fa from users where id=%s", (e.owner,))[0]["app_2fa"] is True, "a wrong password uses nothing up"
    assert _login(e).status_code == 200
    u = e.sql("select app_2fa, totp_recovery from users where id=%s", (e.owner,))[0]
    assert u == {"app_2fa": False, "totp_recovery": None} and e.sql("select count(*) n from app_devices where user_id=%s", (e.owner,))[0]["n"] == 0
    e.sql("update users set email_2fa=true where id=%s", (e.owner,))
    assert _login(e).json()["error"]["code"] == "email_code_required", "once: a new second step holds"


def test_the_link_stops_it_but_only_with_the_button(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    _start(e, admin)
    link = _link(e)
    assert "Stop it" in e.c.get(link).text
    assert len(e.c.get(A, headers=admin).json()["rows"]) == 1, "opening the link changes nothing: mail programs open links"
    assert "Two-step sign-in stays on" in e.c.post(link).text and "Nothing to stop" in e.c.post(link).text
    e.sql("update two_step_resets set ready_at = now()")
    assert _login(e).json()["error"]["code"] == "app_approval_required"
    events = {x["event"] for x in e.sql("select event from audit_log where actor='laris:team' and entity_id=%s", (e.owner,))}
    assert events == {"the LARIS team started a two-step reset", "a two-step reset was stopped from the link in the email"}, "the business can see what we did"


def test_a_sign_in_that_passes_the_second_step_stops_it(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    e.sql("update users set totp_recovery=%s where id=%s", ([auth.token_hash("ab12cd34ef")], e.owner))
    _start(e, admin)
    assert e.c.post("/api/login", json={"username": "boss", "password": PW, "code": "ab12cd34ef"}).status_code == 200
    e.sql("update two_step_resets set ready_at = now()")
    assert _login(e).json()["error"]["code"] == "app_approval_required"


def test_unused_for_a_week_it_ends_and_the_team_can_stop_it(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    _start(e, admin)
    rid = e.c.get(A, headers=admin).json()["rows"][0]["id"]
    assert e.c.post(f"{A}/{rid}/stop", headers=_bearer(e, e.owner)).status_code == 404
    assert e.c.post(f"{A}/{rid}/stop", headers=admin).json() == {"stopped": True} and e.c.post(f"{A}/{rid}/stop", headers=admin).status_code == 404
    assert _start(e, admin).status_code == 201
    e.sql("update two_step_resets set ready_at = now() - interval '8 days', expires_at = now() where stopped_at is null")
    assert _login(e).json()["error"]["code"] == "app_approval_required" and e.c.get(A, headers=admin).json()["rows"] == []
    assert _start(e, admin).status_code == 201, "a forgotten one does not block a new one"


def test_the_stop_link_is_not_in_the_log():
    from src import logsetup
    assert "s3cret" not in logsetup.PUBLIC_TOKEN.sub(r"\1...", "POST /two-step/stop/s3cret-token")


def test_no_email_no_reset(env, on, admin):
    e = env
    admin = _locked_out(e, admin)
    e.svc.mail = lambda *a, **k: False
    assert _start(e, admin).json()["error"]["code"] == "mail_failed" and e.sql("select count(*) n from two_step_resets")[0]["n"] == 0


def test_the_server_operator_lets_a_locked_out_owner_in(env, on, admin, monkeypatch, capsys):
    """`reset-owner` on an Enterprise server: scripts/create_token.py account."""
    from scripts import create_token
    e = env
    _locked_out(e, admin)
    monkeypatch.setenv("LARIS_NEW_PASSWORD", "another good passphrase")
    t = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    create_token.main(["account", str(e.owner), "boss", "--tenant", str(t)])
    assert "Two-step sign-in was on and is now off" in capsys.readouterr().out
    assert e.c.post("/api/login", json={"username": "boss", "password": "another good passphrase"}).status_code == 200
