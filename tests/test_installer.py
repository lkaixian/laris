"""Signing in from the LARIS Enterprise setup (src/api/installer.py): the owner allows it in the browser, and the setup gets the licence key once."""
import pytest

from src import db, license as lic
from src.api import installer
from support.fixtures import env, pg_url  # noqa: F401
from test_license import MAIL, PUB, on, token, verified_owner  # noqa: F401


@pytest.fixture
def up(env, on, monkeypatch):
    monkeypatch.setenv("LARIS_CLOUD", "1")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.test")
    installer._WAIT.clear()
    return env


def begin(e, **kw):
    r = e.c.post("/api/cloud/signin", json={"computer": "KEDAI-PC", "system": "Windows 11", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def answer(e, d):
    return e.c.post("/api/cloud/signin/answer", json={"device": d["device"]}).json()


def issued(e, tok, email=MAIL):
    with db.tx("owner", "", db.ALL_TENANTS) as c:
        c.execute("""insert into license_requests(tenant_id, requested_by, email, plan, seats, status, issued_token, issued_at, issued_license_id)
                     select tenant_id, id, %s, 'enterprise', 50, 'issued', %s, now(), %s from users where id = %s""", (email, tok, lic.inspect(tok)[0]["lid"], e.owner))
    return lic.inspect(tok)[0]["lid"]


def decide(e, d, who=None, **kw):
    return e.c.post(f"/api/license/installer/{d['code']}", json={"allow": True, **kw}, headers=who or e.O)


def let_in(monkeypatch):
    monkeypatch.setattr("src.api.app_auth.recently_proved", lambda *a: None)


def test_the_key_goes_to_the_setup_once(up, monkeypatch):
    e = up
    verified_owner(e)
    issued(e, token(days=1, now=1000, plan="enterprise"))  # ended
    issued(e, token(plan="standard"))  # for this website, not for an own server
    issued(e, token(plan="enterprise", email="other@shop.test"), "other@shop.test")
    lid = issued(e, tok := token(plan="enterprise", seats=50, org="Kedai Ali"))
    d = begin(e)
    assert d["url"] == f"https://laris.test/#/installer?code={d['code']}" and answer(e, d) == {"state": "waiting"}
    seen = e.c.get(f"/api/license/installer/{d['code'].lower()}", headers=e.O).json()
    assert seen["computer"] == "KEDAI-PC" and seen["email"] == MAIL and [x["id"] for x in seen["licences"]] == [lid] and tok not in str(seen)
    assert "password_needed" in decide(e, d, licence=lid).text and answer(e, d) == {"state": "waiting"}  # an old session is not enough
    let_in(monkeypatch)
    assert decide(e, d, licence="not-mine").status_code == 409
    assert decide(e, d, licence=lid).json()["found"] is True
    assert decide(e, d, licence=lid).status_code == 404  # one answer
    got = answer(e, d)
    assert got["state"] == "done" and got["key"] == tok and got["business"] == "Kedai Ali" and got["email"] == MAIL and got["seats"] == 50 and got["public_key"] == PUB
    assert answer(e, d) == {"state": "gone"}
    assert tok not in str(e.sql("select after from audit_log where event = 'LARIS Enterprise setup signed in'"))


def test_no_key_a_no_and_a_withdrawn_key(up, monkeypatch):
    e = up
    let_in(monkeypatch)
    d = begin(e)
    assert decide(e, d).status_code == 422  # no confirmed address
    verified_owner(e)
    lid = issued(e, token(plan="enterprise"))
    with db.tx("owner", "", db.ALL_TENANTS) as c:
        c.execute("insert into license_revocations(license_id, tenant_id, reason) select %s, tenant_id, 'test' from users where id = %s", (lid, e.owner))
    assert e.c.get(f"/api/license/installer/{d['code']}", headers=e.O).json()["licences"] == []
    assert decide(e, d).json()["found"] is False
    got = answer(e, d)
    assert got["state"] == "done" and got["key"] is None and got["email"] == MAIL and got["business"]
    d = begin(e)
    assert e.c.post(f"/api/license/installer/{d['code']}", json={"allow": False}, headers=e.O).status_code == 200 and answer(e, d) == {"state": "refused"}


def test_who_may_and_how_long(up, monkeypatch):
    e = up
    let_in(monkeypatch)
    d = begin(e, computer="  A\nB  ")
    assert e.c.get(f"/api/license/installer/{d['code']}", headers=e.S).status_code == 403 and decide(e, d, e.S).status_code == 403
    assert e.c.get(f"/api/license/installer/{d['code']}").status_code == 401
    assert e.c.get("/api/license/installer/BBBB-BBBB", headers=e.O).status_code == 404
    plain = e.c.post("/api/cloud/signin?plain=1", json={}).text
    assert dict(x.split("=", 1) for x in plain.splitlines())["every"] == "3"
    for w in installer._WAIT.values():
        w["until"] = 0
    assert answer(e, d) == {"state": "gone"} and decide(e, d).status_code == 404
    monkeypatch.setenv("LARIS_CLOUD", "0")
    assert e.c.post("/api/cloud/signin", json={}).status_code == 404 and e.c.get("/api/license/installer/BBBB-BBBB", headers=e.O).status_code == 404


def test_another_connection_is_pointed_out():
    f = installer._elsewhere
    assert f("1.2.3.4", "5.6.7.8") and not f("1.2.3.4", "1.2.3.4") and not f("1.2.3.4", "2001:db8::1") and not f("2001:db8:0:1::1", "2001:db8:0:1::2") and f("2001:db8:0:1::1", "2001:db8:0:2::1") and not f("", "1.2.3.4")


def test_a_key_for_the_address_the_owner_had_before(up, monkeypatch):
    """The key is signed for the old address, so the new server's owner gets that one; the request itself moved along (src/api/account.py)."""
    e = up
    let_in(monkeypatch)
    verified_owner(e, "new@shop.test")
    e.sql("update users set past_emails=%s where id=%s", ([MAIL], e.owner))
    lid = issued(e, tok := token(plan="enterprise"), "new@shop.test")
    d = begin(e)
    assert decide(e, d, licence=lid).json()["found"] is True
    got = answer(e, d)
    assert got["key"] == tok and got["email"] == MAIL
