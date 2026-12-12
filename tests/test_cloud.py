"""LARIS cloud (src/api/cloud.py): another installation, its licence key as the credential. No network: the providers are faked."""
import httpx
import pytest

from src import license as lic
from src.api import cloud
from support.fixtures import env, pg_url  # noqa: F401
from test_license import on, token  # noqa: F401

ASK = {"messages": [{"role": "user", "content": "hello"}], "model": "expensive", "stream": True, "max_tokens": 999999}


@pytest.fixture
def up(env, on, monkeypatch):
    monkeypatch.setenv("LARIS_CLOUD", "1")
    monkeypatch.setenv("ILMU_API_KEY", "ours")
    sent = []
    monkeypatch.setattr(cloud.httpx, "post", lambda url, **kw: sent.append((url, kw)) or httpx.Response(200, json={"ok": 1}, request=httpx.Request("POST", url)))
    env.sent = sent
    return env


def ask(e, tok, body=ASK):
    return e.c.post("/api/cloud/v1/chat/completions", json=body, headers={"Authorization": f"Bearer {tok}"})


def test_off_unless_switched_on(env, on):
    assert env.c.get("/api/cloud/license", headers={"Authorization": f"Bearer {token()}"}).status_code == 404


def test_only_a_live_licence_gets_ai_with_our_model_and_key(up):
    e = up
    assert ask(e, "nonsense").status_code == 401 and not e.sent
    assert ask(e, token(days=1, now=1000)).status_code == 402 and not e.sent
    assert ask(e, token()).status_code == 200
    url, kw = e.sent[0]
    assert kw["headers"] == {"Authorization": "Bearer ours"} and kw["json"]["model"] != "expensive" and "stream" not in kw["json"] and kw["json"]["max_tokens"] == 6000


def test_the_monthly_number_and_a_withdrawn_key_stop_it(up, monkeypatch):
    e = up
    monkeypatch.setitem(lic.PLANS["standard"], "ai_month", 1)
    tok = token()
    assert ask(e, tok).status_code == 200 and ask(e, tok).status_code == 429
    other = token()
    lid = lic.inspect(other)[0]["lid"]
    e.sql("insert into license_revocations(license_id, tenant_id, reason) select %s, id, 'x' from tenants limit 1", (lid,))
    assert ask(e, other).status_code == 402
    assert e.c.get("/api/cloud/license", headers={"Authorization": f"Bearer {other}"}).json()["revoked"] is True
