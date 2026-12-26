"""A business's own WhatsApp Business account, and Telegram on an own server that has no public web address. Meta and Telegram are faked: no network."""
import hashlib
import hmac
import json
import time

import httpx
import pytest

from scripts import chats
from src import tgbots, tgpoll
from src.api.deps import Services
from support.fixtures import env, pg_url  # noqa: F401
from test_telegram_bots import BOT_A, TG, tge  # noqa: F401

TOKEN, SECRET, NUMBER = "EAA" + "x" * 60, "ab" * 16, "109876543210"


class Meta:
    def __init__(self):
        self.calls, self.client = [], httpx.Client(transport=httpx.MockTransport(self))

    def __call__(self, req):
        tok = req.headers.get("authorization", "")[7:]
        self.calls.append((tok, req.method, req.url.path, req.content))
        if tok != TOKEN:
            return httpx.Response(401, json={"error": {"code": 190}})
        proof = req.url.params.get("appsecret_proof")
        if proof and proof != hmac.new(SECRET.encode(), TOKEN.encode(), hashlib.sha256).hexdigest():
            return httpx.Response(400, json={"error": {"code": 100}})
        if req.method == "GET":
            return httpx.Response(200, json={"id": NUMBER, "display_phone_number": "+60 12-345 6789", "verified_name": "Kedai Ali"})
        return httpx.Response(200, json={"messages": [{"id": "wamid.OUT"}]})


@pytest.fixture
def wa(env, monkeypatch):
    for k in ("WHATSAPP_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://kedai.test")
    env.meta = Meta()
    env.svc.http = env.meta.client
    return env


def link(e, **k):
    return e.c.post("/api/settings/whatsapp/connect", json={"phone_number_id": NUMBER, "token": TOKEN, "app_secret": SECRET, **k}, headers=e.O)


def test_connect_checks_everything_with_meta_and_gives_nothing_secret_back(wa):
    e = wa
    for wrong, code in (({"token": "y" * 40}, "bad_token"), ({"app_secret": "cd" * 16}, "bad_secret"), ({"phone_number_id": "12/../me"}, "bad_number")):
        assert link(e, **wrong).json()["error"]["code"] == code
    assert e.sql("select 1 from tenant_whatsapp") == []
    r = link(e)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["number"] == "+60 12-345 6789" and d["callback"].startswith("https://kedai.test/webhooks/whatsapp/b/") and TOKEN not in r.text and SECRET not in r.text
    row = e.sql("select token_enc, secret_enc from tenant_whatsapp")[0]
    assert TOKEN not in row["token_enc"] and SECRET not in row["secret_enc"] and TOKEN not in str(e.sql("select before, after from audit_log"))
    assert link(e).json()["callback"] == d["callback"]  # connected again: what was typed at Meta stays right
    assert e.c.get("/api/settings/whatsapp", headers=e.S).status_code == 403
    assert e.c.post("/api/settings/whatsapp/disconnect", headers=e.O).json()["connected"] is False
    assert e.sql("select wa_phone_number_id from tenants where wa_phone_number_id is not null") == []


def test_messages_come_in_signed_and_answers_leave_from_that_account(wa):
    e, d = wa, link(wa).json()
    path = d["callback"].removeprefix("https://kedai.test")
    ask = {"hub.mode": "subscribe", "hub.challenge": "42"}
    assert e.c.get(path, params={**ask, "hub.verify_token": d["verify_token"]}).text == "42" and e.c.get(path, params={**ask, "hub.verify_token": "no"}).status_code == 403
    assert e.c.get("/webhooks/whatsapp/b/nobody", params=ask).status_code == 404

    def post(number, wamid, secret=SECRET):
        body = json.dumps({"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": number}, "messages": [
            {"id": wamid, "from": "60198887777", "timestamp": "1700000000", "type": "text", "text": {"body": "/help"}}]}}]}]}).encode()
        return e.c.post(path, content=body, headers={"X-Hub-Signature-256": "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}).status_code
    e.svc.send = Services.send.__get__(e.svc)  # the real sender, with Meta faked
    e.meta.calls.clear()
    assert post(NUMBER, "wamid.1", "0" * 32) == 403 and post("99999", "wamid.2") == 200 and e.meta.calls == []  # another number of the same app
    assert post(NUMBER, "wamid.3") == 200
    assert [(t, p) for t, m, p, _ in e.meta.calls if m == "POST"] == [(TOKEN, f"/v21.0/{NUMBER}/messages")]
    assert e.c.get("/api/settings/whatsapp", headers=e.O).json()["heard_at"]


@pytest.fixture
def ownserver(tge, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    monkeypatch.setenv("APP_PUBLIC_URL", "http://127.0.0.1:5000")
    for k in ("LARIS_HELPER_BOT_TOKEN", "LARIS_HELPER_WEBHOOK_SECRET"):
        monkeypatch.delenv(k, raising=False)
    tgpoll._state.clear(), tgpoll._wanted.clear()
    yield tge
    tgpoll._state.clear(), tgpoll._wanted.clear()


def test_an_own_server_fetches_its_telegram_messages_itself(ownserver, monkeypatch):
    e = ownserver
    r = e.c.post("/api/settings/telegram/connect", json={"token": BOT_A}, headers=e.O)
    assert r.status_code == 200, r.text
    assert e.tg.of("setWebhook") == [] and e.tg.of("deleteWebhook")
    assert list(tgpoll.bots()) == [BOT_A]
    tgpoll._wanted.update(tgpoll.bots())
    seen = []
    page = {"n": [{"update_id": 7, "message": {"message_id": 1, "chat": {"id": 5551}, "date": 1700000000, "text": "/help"}}, {"update_id": 8, "message": {"bad": 1}}], "code": 200}

    def answer(req):
        if req.url.path.endswith("/getUpdates"):
            seen.append(dict(req.url.params))
            return httpx.Response(page["code"], json={"ok": True, "result": page["n"]})
        return e.tg(req)
    e.svc.http = httpx.Client(transport=httpx.MockTransport(answer))
    assert tgpoll.ask(e.svc, BOT_A, None, 0) == (9, 0)  # also past the one that cannot be read
    assert "offset" not in seen[0] and tgpoll.state(BOT_A) == (True, None)
    assert e.svc.sent[-1][:2] == ("telegram", "5551")
    page.update(n=[], code=409)
    assert tgpoll.ask(e.svc, BOT_A, 9, 25) == (9, 5) and seen[-1]["offset"] == "9"
    assert e.c.get("/api/settings/telegram", headers=e.O).json()["bot"]["webhook_ok"] is False
    # the same bot links the people of the business
    h = e.c.get("/api/settings/telegram", headers=e.O).json()["helper"]
    assert h["configured"] and h["link"] == "https://t.me/bot111111"
    code = e.c.post("/api/me/telegram-link", headers=e.O).json()["code"]
    page.update(n=[{"update_id": 9, "message": {"message_id": 2, "chat": {"id": 777}, "date": 1700000000, "text": f"/start link_{code}"}}], code=200)
    tgpoll.ask(e.svc, BOT_A, 9, 0)
    assert e.sql("select 1 from users where channel_handle='tg:777'")
    assert e.c.post("/api/settings/telegram/disconnect", headers=e.O).json()["connected"] is False and tgpoll.bots() == {}


def test_the_tool_connects_both_and_never_prints_a_secret(ownserver, monkeypatch, capsys):
    e, meta = ownserver, Meta()
    monkeypatch.setattr(httpx, "Client", lambda **k: type("C", (), {"get": staticmethod(lambda u, **kw: (meta if "graph." in u else e.tg).client.get(u, **{x: y for x, y in kw.items() if x != "timeout"})),
                                                                    "post": staticmethod(lambda u, **kw: e.tg.client.post(u, **kw))})())
    e.sql("delete from users where tenant_id=%s returning id", (e.att,))
    monkeypatch.setenv("LARIS_VALUE", BOT_A)
    assert chats.main(["telegram"]) == 0
    monkeypatch.setenv("LARIS_VALUE", TOKEN), monkeypatch.setenv("LARIS_VALUE2", SECRET)
    assert chats.main(["whatsapp", "--number", NUMBER]) == 0
    out = capsys.readouterr().out
    assert "@bot111111, works" in out and "It can send, but not receive" in out and BOT_A not in out and TOKEN not in out and SECRET not in out
    assert chats.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["businesses"][0]["whatsapp"]["connected"] is True
    assert chats.main(["whatsapp", "off"]) == 0 and chats.main(["telegram", "off"]) == 0 and "not connected" in capsys.readouterr().out
    monkeypatch.setenv("LARIS_VALUE", "nonsense")
    assert chats.main(["telegram"]) == 1 and "ERROR: That does not look like a bot token" in capsys.readouterr().out


def test_a_number_brings_its_own_token():
    n = tgbots.Number("123")
    n.token = "t"
    assert n == "123" and f"/{n}/" == "/123/" and n.token == "t"


def test_one_thread_for_each_bot_and_none_for_a_bot_that_left(monkeypatch):
    here, asked = {"a": ("env", None), "b": ("helper", None)}, []
    monkeypatch.setattr(tgpoll, "on", lambda: True)
    monkeypatch.setattr(tgpoll, "bots", lambda: dict(here))
    monkeypatch.setattr(tgpoll, "ask", lambda svc, token, offset, wait: asked.append(token) or (offset, 0.05))
    monkeypatch.setattr(tgpoll, "LOOK", 0.1)

    def until(good):
        end = time.monotonic() + 15
        while not good() and time.monotonic() < end:
            time.sleep(0.05)
        assert good()
    tgpoll.start(None)
    try:
        until(lambda: {"a", "b"} <= set(asked))
        here.pop("a")
        tgpoll.look()
        until(lambda: list(tgpoll._threads) == ["b"])
        asked.clear()
        until(lambda: "b" in asked)
        assert "a" not in asked
    finally:
        tgpoll.stop()
        until(lambda: not any(t.is_alive() for t in tgpoll._threads.values()))
        tgpoll._threads.clear(), tgpoll._wanted.clear()
