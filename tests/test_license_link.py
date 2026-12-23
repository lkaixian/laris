"""LARIS Enterprise: the licence service link and its 14 days of grace (src/cloud.py, src/license.py)."""
import httpx

from src import cloud, license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import activate, on, status, token, verified_owner  # noqa: F401


def answer(monkeypatch, revoked=False, fail=False):
    def get(url, **kw):
        if fail:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json={"revoked": revoked, "expires_at": 1}, request=httpx.Request("GET", url))
    monkeypatch.setattr(cloud.httpx, "get", get)


def test_an_offline_enterprise_key_has_no_link_to_keep(env, on):
    verified_owner(env)
    assert activate(env, token(plan="enterprise", seats=50)).status_code == 200
    s = status(env)
    assert s["status"] == "active" and s["plan"] == "enterprise" and s["link"] is None


def test_fourteen_days_without_an_answer_pauses_changes_until_one_comes(env, on, monkeypatch):
    e = env
    monkeypatch.setenv("LARIS_CLOUD_URL", "https://licence.example")
    verified_owner(e)
    activate(e, token(plan="enterprise", seats=50))
    assert status(e)["link"] == {"last_ok": None, "days_left": 14, "last_error": None}
    answer(monkeypatch, fail=True)
    cloud.check_licences()
    lic.invalidate()
    s = status(e)
    assert s["status"] == "active" and s["link"]["days_left"] == 14 and s["link"]["last_error"] == "ConnectError"
    e.sql("update license_link set last_ok_at = now() - interval '10 days'")
    lic.invalidate()
    assert status(e)["status"] == "active" and status(e)["link"]["days_left"] in (4, 5)
    e.sql("update license_link set last_ok_at = now() - interval '15 days'")
    lic.invalidate()
    s = status(e)
    assert s["status"] == "check_required" and s["read_only"] is True
    assert e.c.post("/api/contacts", json={"name": "x"}, headers=e.O).status_code == 402
    answer(monkeypatch)  # the service answers again
    cloud.check_licences()
    lic.invalidate()
    assert status(e)["status"] == "active" and status(e)["link"]["days_left"] == 14


def test_a_withdrawn_enterprise_key_is_invalid_at_once(env, on, monkeypatch):
    monkeypatch.setenv("LARIS_CLOUD_URL", "https://licence.example")
    verified_owner(env)
    activate(env, token(plan="enterprise", seats=50))
    answer(monkeypatch, revoked=True)
    cloud.check_licences()
    lic.invalidate()
    assert status(env)["status"] == "invalid"


def test_other_plans_never_wait_for_the_service(env, on, monkeypatch):
    monkeypatch.setenv("LARIS_CLOUD_URL", "https://licence.example")
    verified_owner(env)
    activate(env, token(plan="pro"))
    answer(monkeypatch, fail=True)
    cloud.check_licences()
    env.sql("update license_link set last_ok_at = now() - interval '40 days'")
    lic.invalidate()
    assert status(env)["status"] == "active" and status(env)["link"] is None
