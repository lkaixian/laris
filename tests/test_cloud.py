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
    assert ask(e, token(days=1, now=1000, plan="enterprise")).status_code == 402 and not e.sent
    assert ask(e, token()).status_code == 403 and not e.sent  # a website plan has its AI on the website
    assert ask(e, token(plan="enterprise")).status_code == 200
    url, kw = e.sent[0]
    assert kw["headers"] == {"Authorization": "Bearer ours", "X-ILMU-No-Capture": "true"} and kw["json"]["model"] != "expensive" and "stream" not in kw["json"] and kw["json"]["max_tokens"] == 6000


def test_the_monthly_number_and_a_withdrawn_key_stop_it(up, monkeypatch):
    e = up
    monkeypatch.setitem(lic.PLANS["enterprise"], "ai_month", 1)
    tok = token(plan="enterprise")
    assert ask(e, tok).status_code == 200 and ask(e, tok).status_code == 429
    other = token(plan="enterprise")
    lid = lic.inspect(other)[0]["lid"]
    e.sql("insert into license_revocations(license_id, tenant_id, reason) select %s, id, 'x' from tenants limit 1", (lid,))
    assert ask(e, other).status_code == 402
    assert e.c.get("/api/cloud/license", headers={"Authorization": f"Bearer {other}"}).json()["revoked"] is True


class Flare:
    """Cloudflare as its API reference describes it: tunnels and DNS records in memory."""
    def __init__(self):
        self.tunnels, self.dns, self.calls, self.fail = {}, {}, [], None

    def __call__(self, method, url, headers, timeout, json=None, params=None):
        path = url.removeprefix("https://api.cloudflare.com/client/v4")
        self.calls.append((method, path, json))
        assert headers == {"Authorization": "Bearer cf-secret"}
        if self.fail and self.fail(method, path):
            return httpx.Response(403, json={"success": False, "errors": [{"code": 10000, "message": "SECRET DETAIL"}]})
        out = None
        if path == "/accounts/acc/cfd_tunnel" and method == "POST":
            i = f"tunnel-{len(self.calls)}"
            self.tunnels[i] = json
            out = {"id": i}
        elif path.endswith("/token"):
            out = "run-token-of-" + path.split("/")[-2]
        elif path.startswith("/accounts/acc/cfd_tunnel/") and method == "DELETE":
            if not path.endswith("/connections"):
                del self.tunnels[path.split("/")[-1]]
        elif path == "/zones/zone/dns_records" and method == "POST":
            self.dns[f"r{len(self.calls)}"] = json
        elif path == "/zones/zone/dns_records":
            out = [{"id": k, **v} for k, v in self.dns.items() if v["name"] == params["name"]]
        else:
            del self.dns[path.split("/")[-1]]
        return httpx.Response(200, json={"success": True, "errors": [], "result": out})


@pytest.fixture
def flare(up, monkeypatch):
    from src import stores, tunnels
    f = Flare()
    monkeypatch.setattr(tunnels.httpx, "request", f)
    for k, v in (("STORE_DOMAIN", "laris.test"), ("SECRET_KEY", "x"), ("CLOUDFLARE_ACCOUNT_ID", "acc"), ("CLOUDFLARE_ZONE_ID", "zone"), ("CLOUDFLARE_API_TOKEN", "cf-secret")):
        monkeypatch.setenv(k, v)
    stores.shut_all()
    return f


def test_an_own_server_gets_an_address_of_ours_and_gives_it_back(up, flare):
    c, h = up.c, {"Authorization": f"Bearer {token(plan='enterprise')}"}
    assert c.get("/api/cloud/address", headers=h).json() == {"address": None}
    r = c.put("/api/cloud/address", headers=h, json={"name": "Kedai-Ali"})
    assert r.status_code == 200 and r.json()["address"] == "kedai-ali.laris.test" and r.json()["token"].startswith("run-token-of-tunnel-"), r.text
    assert "cf-secret" not in r.text and r.headers["cache-control"] == "no-store"
    (tid, made), = flare.tunnels.items()
    assert made["config_src"] == "local"  # where it leads is decided on the business's computer
    assert list(flare.dns.values()) == [{"type": "CNAME", "name": "kedai-ali.laris.test", "content": f"{tid}.cfargotunnel.com", "proxied": True}]
    assert c.put("/api/cloud/address", headers=h, json={"name": "kedai-ali"}).json() == r.json() and len(flare.tunnels) == 1  # asked twice: the same one
    assert c.put("/api/cloud/address", headers=h, json={"name": "another"}).json()["error"]["code"] == "has_address"
    other = {"Authorization": f"Bearer {token(plan='enterprise', email='other@example.test')}"}
    assert c.put("/api/cloud/address", headers=other, json={"name": "kedai-ali"}).json()["error"]["code"] == "address_taken"
    assert c.get("/api/door/kedai-ali").json()["url"] == "https://kedai-ali.laris.test"
    assert c.delete("/api/cloud/address", headers=other).json() == {"ok": False} and flare.tunnels
    assert c.delete("/api/cloud/address", headers=h).json() == {"ok": True}
    assert not flare.tunnels and not flare.dns
    assert c.get("/api/door/kedai-ali").status_code == 404


def test_addresses_are_only_for_own_servers_with_a_good_licence(up, flare):
    c = up.c
    put = lambda t, n="kedai-ali": c.put("/api/cloud/address", headers={"Authorization": f"Bearer {t}"}, json={"name": n})  # noqa: E731
    assert put("nonsense").status_code == 401
    assert put(token(plan="pro")).json()["error"]["code"] == "not_own_server"
    good = token(plan="enterprise")
    for bad in ("admin", "a.b", "-ab", "x" * 41, "Ünal"):
        assert put(good, bad).status_code == 422, bad
    assert not flare.calls


def test_a_step_cloudflare_refuses_leaves_nothing_behind(up, flare):
    c, h = up.c, {"Authorization": f"Bearer {token(plan='enterprise')}"}
    flare.fail = lambda m, p: m == "POST" and p.endswith("/dns_records")
    r = c.put("/api/cloud/address", headers=h, json={"name": "kedai-ali"})
    assert r.status_code == 502 and "SECRET" not in r.text and not flare.tunnels and not flare.dns
    flare.fail = None
    assert c.get("/api/cloud/address", headers=h).json() == {"address": None}
    assert c.put("/api/cloud/address", headers=h, json={"name": "kedai-ali"}).status_code == 200


def test_the_script_on_the_own_server_asks_with_its_own_licence_key(up, flare, monkeypatch, on):
    from scripts import anywhere
    monkeypatch.setenv("LARIS_CLOUD_URL", "https://laris.test")
    ours = anywhere.httpx.request  # Cloudflare's stand-in; what goes to the licence service goes to the app itself
    monkeypatch.setattr(anywhere.httpx, "request", lambda m, url, **kw: up.c.request(m, url[len("https://laris.test"):], headers=kw["headers"], json=kw["json"])
                        if url.startswith("https://laris.test") else ours(m, url, **kw))
    assert anywhere.main("take", "kedai-ali").startswith("ERROR: activate your licence key")
    up.sql("update tenants set license_token=%s", (token(plan="enterprise"),))
    host, key = anywhere.main("take", "kedai-ali").splitlines()
    assert host == "kedai-ali.laris.test" and key.startswith("run-token-of-")
    assert anywhere.main("take", "other-name").startswith("ERROR: This licence already has the address kedai-ali.")
    assert anywhere.main("back") == "ok" and not flare.tunnels
    monkeypatch.delenv("LARIS_CLOUD_URL")
    assert anywhere.main("back").startswith("ERROR: this server was set up without")


def test_an_own_server_saves_photo_reads_too(up, monkeypatch):
    from src import db
    e = up
    monkeypatch.setitem(lic.PLANS["enterprise"], "photos_month", 10)
    p = {"lid": lic.inspect(token(plan="enterprise"))[0]["lid"]}
    saved = lambda: cloud._saved(conn, p, 10)  # noqa: E731
    with db.tx(tenant=db.ALL_TENANTS) as conn:
        at = lambda n: conn.execute("select extract(epoch from date_trunc('month', now()) - %s * interval '1 month')::bigint n", (n,)).fetchone()["n"]  # noqa: E731
        p["issued_at"] = at(0)
        assert saved() == 0, "a new licence has nothing saved"
        p["issued_at"] = at(2)
        assert saved() == 5
        conn.execute("insert into cloud_usage(license_id, month, kind, calls) values (%s, (date_trunc('month', now()) - interval '1 month')::date, 'photo', 13)", (p["lid"],))
        assert saved() == 2
