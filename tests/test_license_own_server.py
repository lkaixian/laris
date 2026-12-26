"""What an own server (LARIS Enterprise) and our website each accept, and what a licence needs to keep working on an own server."""
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src import clock, license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import DAY, PUB, activate, fresh, on, status, token, verified_owner  # noqa: F401


def own(monkeypatch):
    monkeypatch.setenv("SIGNUP_OFF", "1")  # what the installers set
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)


def test_the_key_in_a_release_cannot_be_replaced_by_a_setting(monkeypatch, tmp_path):
    (tmp_path / "ours.key").write_text(PUB)
    monkeypatch.setattr(lic, "KEYFILE", tmp_path / "ours.key")
    monkeypatch.setenv("LICENSE_PUBLIC_KEY", "A" * 43 + "=")
    assert lic.inspect(token())[1] is None
    assert lic.inspect(token(key=Ed25519PrivateKey.generate()))[0] is None


def test_an_own_server_takes_only_an_enterprise_key(env, on, monkeypatch):
    own(monkeypatch)
    verified_owner(env)
    r = activate(env, token(plan="pro"))
    assert r.status_code == 422 and r.json()["error"]["code"] == "website_license"
    assert activate(env, token(plan="enterprise", seats=50)).status_code == 200


def test_there_is_no_free_plan_on_an_own_server(env, on, monkeypatch):
    own(monkeypatch)
    monkeypatch.setenv("FREE_TIER", "1")
    s = status(env)
    assert s["status"] == "missing" and s["read_only"] is True


def test_an_own_server_without_internet_keeps_working_but_not_with_its_clock_set_back(env, on, monkeypatch):
    own(monkeypatch)
    verified_owner(env)
    assert activate(env, token(plan="enterprise", seats=50)).status_code == 200

    def later(days):
        on.ntp, on.sys = None, time.time() + days * DAY  # no time server can be reached
        clock.reset()
        lic.invalidate()
        return status(env)

    assert later(60)["status"] == "active"
    assert later(1)["status"] == "clock_unverified"  # 59 days behind the time it has already seen
