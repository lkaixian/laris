"""Only devices the owner approved (src/devices.py): the right password is not enough, by any way of signing in."""
import re
import time

import pytest
from fastapi.testclient import TestClient

from src import auth, devices, mailer
from src.app import app
from support.fixtures import env, pg_url  # noqa: F401
from test_app_approval import PW, _ready
from test_qr_sign_in import _connected


def _browser(**kw):
    return TestClient(app, **kw)


def _sign(c, who="boss", **kw):
    auth._ACCT.clear(), auth._IPS.clear()
    return c.post("/api/login", json={"username": who, "password": PW}, **kw)


def _code(r):
    return r.status_code, r.json().get("error", {}).get("code")


def _bearer(r):
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture
def on(env, monkeypatch):
    """The owner switched it on from their own browser; a staff member was signed in at the time."""
    monkeypatch.setenv("APP_PUBLIC_URL", "http://192.168.1.20:5000")
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    monkeypatch.setattr(devices.stores, "thread", lambda f, *a: f(*a))
    env.H = _ready(env)
    env.sql("update users set password_hash=%s, username='siti' where id=%s", (auth.hash_password(PW), env.staff))
    env.siti = _browser()
    before = _bearer(_sign(env.siti, "siti"))
    env.phone = _connected(env, env.H)
    r = env.c.put("/api/settings/devices", json={"on": True}, headers=env.H)
    assert r.status_code == 200, r.text
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower() and "device_key" not in r.text
    assert env.c.get("/api/me", headers=before).status_code == 401, "everybody else is signed out"
    assert env.c.get("/api/me", headers=env.H).status_code == 200, "the owner is not"
    return env


def _list(e):
    return e.c.get("/api/settings/devices", headers=e.H).json()["devices"]


def test_a_new_device_waits_for_the_owner(on):
    assert _sign(on.c).status_code == 200, "the browser it was switched on from is known"
    assert _code(_sign(on.siti, "nobody"))[1] == _code(on.siti.post("/api/login", json={"username": "siti", "password": "wrong"}))[1] == "bad_credentials"
    assert [d["status"] for d in _list(on)].count("waiting") == 0, "a wrong password asks for nothing"
    assert _code(_sign(on.siti, "siti")) == (403, "device_waiting") == _code(_sign(on.siti, "siti"))
    waiting = [d for d in _list(on) if d["status"] == "waiting"]
    assert len(waiting) == 1 and waiting[0]["person"], "asking again is the same device"
    assert len(on.svc.outbox) >= 1 and sum("new device" in m[1] for m in on.svc.outbox) == 1, "and one email"
    did = waiting[0]["id"]
    assert on.c.post(f"/api/settings/devices/{did}", json={"approve": True}, headers=on.H).status_code == 200
    ok = _sign(on.siti, "siti")
    assert ok.status_code == 200
    assert _code(on.c.get("/api/settings/devices", headers=_bearer(ok))) == (403, "owner_only") == _code(on.c.post(f"/api/settings/devices/{did}", json={"approve": True}, headers=_bearer(ok)))
    assert _code(_sign(_browser(), "siti")) == (403, "device_waiting"), "the same person on another computer"
    assert on.c.post(f"/api/settings/devices/{did}", json={"approve": False}, headers=on.H).status_code == 200
    assert on.c.get("/api/me", headers=_bearer(ok)).status_code == 401, "refused: signed out at once"
    assert _code(_sign(on.siti, "siti")) == (403, "device_refused")
    assert on.c.delete(f"/api/settings/devices/{did}", headers=on.H).status_code == 200
    assert _code(_sign(on.siti, "siti")) == (403, "device_waiting"), "forgotten: it asks again"
    assert on.sql("select count(*) n from audit_log where event like 'device %%' or event like 'only approved%%'")[0]["n"] == 4


def test_not_yourself_and_off_again(on):
    mine = next(d for d in _list(on) if d["current"])
    assert _code(on.c.delete(f"/api/settings/devices/{mine['id']}", headers=on.H)) == (409, "would_lock_you_out") == _code(on.c.post(f"/api/settings/devices/{mine['id']}", json={"approve": False}, headers=on.H))
    assert on.c.put("/api/settings/devices", json={"on": False}, headers=on.H).json() == {"on": False}
    assert _sign(on.siti, "siti").status_code == 200


def test_the_link_in_the_email(on):
    _sign(on.siti, "siti")
    to, _, text = on.svc.outbox[-1][:3]
    assert to == "o@example.test"
    link = re.search(r"http://192\.168\.1\.20:5000/#/device/([\w-]+)", text).group(1)
    stranger = _browser()
    look = stranger.post("/api/login/device", json={"token": link}).json()
    assert look["status"] == "waiting" and look["person"] and _code(_sign(on.siti, "siti")) == (403, "device_waiting"), "opening it changes nothing"
    assert stranger.post("/api/login/device", json={"token": link, "approve": True}).json()["status"] == "approved"
    assert _sign(on.siti, "siti").status_code == 200 and stranger.post("/api/login/device", json={"token": link, "approve": False}).status_code == 404, "once"
    _sign(stranger, "siti")
    late = re.search(r"/#/device/([\w-]+)", on.svc.outbox[-1][2]).group(1)
    on.sql("update known_devices set created_at = now() - interval '8 days' where status='waiting'")
    assert stranger.post("/api/login/device", json={"token": late, "approve": True}).status_code == 404


def test_a_program_keeps_its_own_key(on):
    pc = _browser(headers={"X-Laris-Device": "new"})
    r = _sign(pc, "siti")
    key = r.json()["error"]["device_key"]
    assert "set-cookie" not in r.headers and key not in str(on.sql("select * from known_devices")), "we keep only its hash"
    on.sql("update known_devices set status='approved' where status='waiting'")
    assert _sign(pc, "siti", headers={"X-Laris-Device": key}).status_code == 200
    assert _code(_sign(pc, "siti", headers={"X-Laris-Device": key[:-1] + "!"}))[1] == "device_waiting"


def _session(phone, later=0):
    ts = int(time.time()) + later
    return phone.e.c.post("/api/app/session", json={"device_id": phone.id, "ts": ts, "sig": phone.sign(f"session\n{phone.id}\n{ts}", approval=True)})


def test_phones(on):
    """The owner's own phone was approved with the switch; a phone somebody else pairs asks like any device."""
    assert _session(on.phone).status_code == 200
    on.sql("update known_devices set status='refused' where app_device_id is not null")
    assert _code(_session(on.phone, later=1)) == (403, "device_refused")


def test_only_the_servers_own_computer_goes_free(on, monkeypatch):
    here = _browser(base_url="http://127.0.0.1:5000", client=("127.0.0.1", 1))
    assert _code(_sign(here, "siti"))[1] == "device_waiting", "not on our own service"
    monkeypatch.setattr("src.own.own", lambda: True)
    assert _sign(here, "siti").status_code == 200
    for c, h in ((here, {"X-Forwarded-For": "203.0.113.9"}), (here, {"CF-Connecting-IP": "203.0.113.9"}), (_browser(base_url="http://127.0.0.1:5000", client=("192.168.1.7", 1)), {}),
                 (_browser(base_url="http://shop.example", client=("127.0.0.1", 1)), {})):
        assert _code(_sign(c, "siti", headers=h))[1] == "device_waiting", h


def test_switching_on_needs_a_way_back_in(env, monkeypatch):
    H = _ready(env)
    monkeypatch.setattr(mailer, "enabled", lambda: False)
    assert _code(env.c.put("/api/settings/devices", json={"on": True}, headers=H)) == (409, "email_first")
    monkeypatch.setattr("src.api.devices.own", lambda: True)  # there the server itself is the way back in
    env.sql("update users set token_sha256=%s where id=%s", (auth.token_hash("a-script"), env.owner))
    assert _code(env.c.put("/api/settings/devices", json={"on": True}, headers={"Authorization": "Bearer a-script"})) == (409, "sign_in_first")
    assert env.c.put("/api/settings/devices", json={"on": True}, headers=H).status_code == 200


def test_the_cookie_over_https(env, monkeypatch):
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    H = _ready(env)
    monkeypatch.setenv("TRUST_PROXY", "1")
    r = env.c.put("/api/settings/devices", json={"on": True}, headers=H | {"X-Forwarded-Proto": "https"})
    assert r.headers["set-cookie"].startswith("__Host-laris_device=") and "secure" in r.headers["set-cookie"].lower() and "domain" not in r.headers["set-cookie"].lower()


def test_only_so_many_can_wait(on):
    for _ in range(devices.WAITING + 3):
        _sign(_browser(), "siti")
    assert on.sql("select count(*) n from known_devices where status='waiting'")[0]["n"] == devices.WAITING


def test_the_tool_on_the_server_is_the_way_back(on, capsys):
    import sys
    sys.path.insert(0, "scripts")
    import devices as tool
    _sign(on.siti, "siti")
    [d] = [x for x in _list(on) if x["status"] == "waiting"]
    code = d["id"][:8]
    assert tool.main([]) == 0
    out = capsys.readouterr().out
    assert "only approved devices may sign in" in out and code in out and "waiting" in out
    assert tool.main(["approve", "zzzz"]) == 1 and tool.main(["approve"]) == 1 and tool.main(["approve", ""]) == 1
    assert tool.main(["approve", code]) == 0 and _sign(on.siti, "siti").status_code == 200
    assert tool.main(["refuse", code]) == 0 and _code(_sign(on.siti, "siti")) == (403, "device_refused")
    assert tool.main(["remove", code]) == 0 and _code(_sign(on.siti, "siti")) == (403, "device_waiting")
    assert tool.main(["off"]) == 0 and _sign(on.siti, "siti").status_code == 200
    assert on.sql("select count(*) n from audit_log where actor='server'")[0]["n"] == 4
