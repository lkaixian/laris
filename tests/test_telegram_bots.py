"""Telegram: each business's own bot, the LARIS helper bot and account linking. Telegram is faked (httpx MockTransport): no network."""
import hashlib
import hmac
import json
import logging
import re
import time
from urllib.parse import urlencode

import httpx
import pytest

from src import db
from src.api import telegram_bots, webhooks
from support.fixtures import env, pg_url  # noqa: F401
from test_api import PART
from test_listings import lenv, photo  # noqa: F401

HELPER = "777000:" + "H" * 35
HSECRET = "helper-secret"
BOT_A = "111111:" + "A" * 35
BOT_B = "222222:" + "B" * 35
BOT_BAD = "999999:" + "X" * 35  # Telegram answers 401


class TG:
    """Records (token, method, json) and answers like Telegram. `down` = network failure."""

    def __init__(self):
        self.url, self.svc, self.may = "https://x", None, []
        self.calls, self.down, self.manage, self.mtoken = [], False, True, BOT_B  # manage: the helper's can_manage_bots; mtoken: what getManagedBotToken returns
        self.client = httpx.Client(transport=httpx.MockTransport(self))

    def __call__(self, req):
        tok, meth = re.match(r"/bot([^/]+)/(\w+)", req.url.path).groups()
        self.calls.append((tok, meth, json.loads(req.content) if req.content and req.headers.get("content-type") == "application/json" else {}))
        if self.down:
            raise httpx.ConnectError("down")
        if tok.startswith("999999"):
            return httpx.Response(401, json={"ok": False})
        if meth == "sendMessage" and self.svc:  # a message with buttons goes straight to Telegram: in the tests it counts as sent like the others
            b = self.calls[-1][2]
            self.svc.sent.append(("telegram", b["chat_id"], b["text"]))
            self.svc.via = [*getattr(self.svc, "via", []), tok]
        bid = int(tok.split(":")[0])
        res = {"getMe": {"id": bid, "username": f"bot{bid}", "first_name": "Shop", "can_manage_bots": self.manage}, "getWebhookInfo": {"url": self.url, "allowed_updates": self.may}, "getMyDescription": {"description": ""}, "getMyShortDescription": {"short_description": "by hand"},
               "sendMessage": {"chat": {"id": 1}, "message_id": 1}, "getManagedBotToken": self.mtoken, "replaceManagedBotToken": self.mtoken}.get(meth, True)
        return httpx.Response(200, json={"ok": True, "result": res})

    def of(self, meth):
        return [(t, b) for t, m, b in self.calls if m == meth]


@pytest.fixture
def tge(env, monkeypatch):
    e = env
    for k, v in {"SECRET_KEY": "test-secret-key", "APP_PUBLIC_URL": "https://laris.test", "LARIS_HELPER_BOT_TOKEN": HELPER,
                 "LARIS_HELPER_WEBHOOK_SECRET": HSECRET}.items():
        monkeypatch.setenv(k, v)
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_TENANT_ID", "TELEGRAM_WEBHOOK_SECRET"):
        monkeypatch.delenv(k, raising=False)
    telegram_bots._LIVE.clear()
    telegram_bots._HELPER.clear()
    e.tg = TG()
    e.tg.svc = e.svc
    e.svc.http = e.tg.client
    e.seed_t = str(e.sql("select id from tenants")[0]["id"])
    e.att = str(e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other Shop','made_to_order',20) returning id")[0]["id"])
    e.att_owner = str(e.sql("insert into users(tenant_id,name,role) values (%s,'Other Owner','owner') returning id", (e.att,))[0]["id"])
    e.AO = {"X-Role": "owner", "X-User": e.att_owner}
    return e


def connect(e, token=BOT_A, headers=None):
    return e.c.post("/api/settings/telegram/connect", json={"token": token}, headers=headers or e.O)


def helper(e, text, chat=5551, mid=1, secret=HSECRET, **m):
    upd = {"message": {"message_id": mid, "chat": {"id": chat}, "date": 1700000000, "text": text, **m}}
    return e.c.post("/webhooks/telegram/helper", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": secret})


def newcode(e, uid=None, headers=None):
    r = e.c.post(f"/api/users/{uid}/telegram-link" if uid else "/api/me/telegram-link", headers=headers or e.O)
    assert r.status_code == 200, r.text
    return r.json()


def handle(e, uid):
    return e.sql("select channel_handle h from users where id=%s", (uid,))[0]["h"]


def counts(e):
    return [e.sql(f"select count(*) n from {t}")[0]["n"] for t in ("messages", "enquiries", "parties", "documents", "listings")] + [e.ai.calls]


# ---------------------------------------------------------------- connect
def test_connect_stores_the_token_encrypted_and_never_returns_or_logs_it(tge, caplog):
    e = tge
    caplog.set_level(logging.DEBUG)
    r = connect(e)
    assert r.status_code == 200, r.text
    assert r.json() == {"connected": True, "username": "bot111111", "name": "Shop", "webhook_ok": True, "last_error": None, "source": "dashboard", "new_token": True}
    row = e.sql("select * from tenant_telegram_bots")[0]
    assert str(e.seed_t) == str(row["tenant_id"]) and BOT_A not in json.dumps(row, default=str) and row["token_enc"] != BOT_A
    (tok, hook), = [(t, b) for t, b in e.tg.of("setWebhook")]
    assert tok == BOT_A and hook["url"] == f"https://laris.test/webhooks/telegram/b/{row['bot_key']}" and hook["allowed_updates"] == ["message"]
    assert e.tg.of("setMyCommands")
    g = e.c.get("/api/settings/telegram", headers=e.O)
    assert g.status_code == 200 and g.json()["bot"]["source"] == "dashboard" and g.json()["helper"] == {
        "configured": True, "username": "bot777000", "link": "https://t.me/bot777000"}
    assert {s["user_id"] for s in g.json()["staff"]} >= {e.owner, e.staff} and all(s["linked"] is False for s in g.json()["staff"])
    audit = json.dumps(e.sql("select event, before, after from audit_log where event like 'telegram%%'"), default=str)
    assert "telegram bot connected" in audit
    for blob in (r.text, g.text, audit, caplog.text):
        assert BOT_A not in blob and BOT_A.split(":")[1] not in blob and row["secret_enc"] not in blob


def test_connect_refusals(tge, monkeypatch):
    e = tge
    for bad in ("nonsense", "12:short"):
        assert connect(e, bad).json()["error"]["code"] == "bad_token"
    r = connect(e, BOT_BAD)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "bad_token")
    e.tg.down = True
    r = connect(e)
    assert (r.status_code, r.json()["error"]["code"]) == (503, "telegram_unreachable")
    e.tg.down = False
    monkeypatch.delenv("APP_PUBLIC_URL")
    assert (connect(e).status_code, connect(e).json()["error"]["code"]) == (422, "public_url_unset")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.test")
    monkeypatch.delenv("SECRET_KEY")
    r = connect(e)
    assert (r.status_code, r.json()["error"]["code"]) == (422, "secret_key_unset") and not e.tg.of("setWebhook")
    assert e.sql("select count(*) n from tenant_telegram_bots")[0]["n"] == 0


def test_a_bot_belongs_to_one_business_and_the_other_is_never_touched(tge):
    e = tge
    assert connect(e).status_code == 200
    n = len(e.tg.of("setWebhook"))
    r = connect(e, BOT_A, e.AO)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "bot_in_use")
    assert "Other Shop" not in r.text and str(e.seed_t) not in r.text and len(e.tg.of("setWebhook")) == n  # webhook not hijacked
    assert connect(e, BOT_A).status_code == 200  # the same business may reconnect
    assert connect(e, BOT_B).status_code == 200  # replacing: the old bot's webhook is removed
    assert [t for t, _ in e.tg.of("deleteWebhook")] == [BOT_A]
    assert e.sql("select count(*) n from tenant_telegram_bots")[0]["n"] == 1


def test_disconnect_and_owner_only(tge):
    e = tge
    connect(e)
    for h in (e.S,):
        assert e.c.get("/api/settings/telegram", headers=h).status_code == 403
        assert connect(e, headers=h).status_code == 403
        assert e.c.post("/api/settings/telegram/disconnect", headers=h).status_code == 403
    r = e.c.post("/api/settings/telegram/disconnect", headers=e.O)
    assert r.status_code == 200 and r.json()["connected"] is False
    assert e.sql("select count(*) n from tenant_telegram_bots")[0]["n"] == 0 and e.tg.of("deleteWebhook")


def test_the_env_bot_shows_as_environment_for_its_business(tge, monkeypatch):
    e = tge
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "333333:" + "E" * 35)
    monkeypatch.setenv("TELEGRAM_TENANT_ID", e.seed_t)
    assert e.c.get("/api/settings/telegram", headers=e.O).json()["bot"]["source"] == "environment"
    assert e.c.get("/api/settings/telegram", headers=e.AO).json()["bot"]["connected"] is False


# ---------------------------------------------------------------- the business bot's webhook
def tg_b(e, key, text, secret, chat=777, mid=1):
    upd = {"message": {"message_id": mid, "chat": {"id": chat}, "date": 1700000000, "text": text}}
    return e.c.post(f"/webhooks/telegram/b/{key}", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": secret})


def test_business_bot_secret_unknown_key_and_cross_tenant(tge):
    e = tge
    assert connect(e, BOT_A, e.AO).status_code == 200  # the OTHER business owns the bot
    key = e.sql("select bot_key from tenant_telegram_bots")[0]["bot_key"]
    secret = e.tg.of("setWebhook")[0][1]["secret_token"]
    e.sql("update users set channel_handle='tg:777' where id=%s", (e.staff,))  # chat 777 is a staff member of the seeded business
    e.ai.payload = {"items": [PART]}
    assert tg_b(e, "nope", "hi", secret).status_code == 404
    assert tg_b(e, key, "10 small parts", "wrong").status_code == 403
    before = counts(e)
    seed_before = e.sql("select (select count(*) from enquiries where tenant_id=%s) a, (select count(*) from documents where tenant_id=%s) b", (e.seed_t, e.seed_t))
    assert before == counts(e)  # nothing yet
    assert tg_b(e, key, "10 small parts", secret).status_code == 200
    assert e.sql("select (select count(*) from enquiries where tenant_id=%s) a, (select count(*) from documents where tenant_id=%s) b",
                 (e.seed_t, e.seed_t)) == seed_before  # never processed for the seeded business, nor as its staff
    assert e.sql("select count(*) n from enquiries where tenant_id=%s", (e.att,))[0]["n"] == 1
    assert e.sql("select count(*) n from parties where tenant_id=%s and role='customer' and contact='777'", (e.att,))[0]["n"] == 1
    assert e.svc.via[-1] == BOT_A  # answered by that business's own bot
    assert e.svc.sent[-1][1] == "777"
    assert [t for t, _ in e.tg.of("setMessageReaction")] == [BOT_A, BOT_A]  # eyes, then the outcome, each with its own token


def test_the_legacy_endpoint_is_unchanged_and_ignores_business_bots(tge, monkeypatch):
    e = tge
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "legacy")
    r = e.c.post("/webhooks/telegram", json={"message": {"message_id": 1, "chat": {"id": 5}, "date": 1700000000, "text": "hi"}},
                 headers={"X-Telegram-Bot-Api-Secret-Token": "legacy"})
    assert r.status_code == 200
    assert e.c.post("/webhooks/telegram", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET}).status_code == 403


# ---------------------------------------------------------------- link codes
def test_link_code_shape_hash_only_single_use_and_expiry(tge):
    e = tge
    r = newcode(e, e.staff)
    code = r["code"]
    assert re.fullmatch(r"[A-HJ-NP-Z2-9]{8}", code) and r["url"] == f"https://t.me/bot777000?start=link_{code}" and r["expires_at"]
    stored = e.sql("select * from telegram_link_codes")
    assert len(stored) == 1 and stored[0]["code_hash"] == hashlib.sha256(code.encode()).hexdigest() and code not in json.dumps(stored, default=str)
    assert helper(e, f"/start link_{code}").status_code == 200
    assert handle(e, e.staff) == "tg:5551" and "Linked to" in e.svc.sent[-1][2] and e.svc.via[-1] == HELPER
    assert "/catalog" in e.svc.sent[-1][2] and "/unlink" in e.svc.sent[-1][2]
    assert e.sql("select used_at from telegram_link_codes")[0]["used_at"] is not None
    assert [x["event"] for x in e.sql("select event from audit_log where event like 'telegram linked'")] == ["telegram linked"]
    helper(e, f"/link {code}", chat=6000, mid=2)  # single use
    assert webhooks.BAD_CODE == e.svc.sent[-1][2] and handle(e, e.staff) == "tg:5551"
    code2 = newcode(e, e.owner)["code"]
    e.sql("update telegram_link_codes set expires_at = now() - interval '1 minute'")
    helper(e, f"/link {code2.lower()}", chat=6001, mid=3)  # expired (and a lower-case code is accepted when valid)
    assert webhooks.BAD_CODE == e.svc.sent[-1][2] and handle(e, e.owner) is None


def test_a_new_code_voids_the_old_one_and_codes_are_case_insensitive(tge):
    e = tge
    old, new = newcode(e, e.staff)["code"], newcode(e, e.staff)["code"]
    helper(e, f"/link {old}")
    assert handle(e, e.staff) is None
    helper(e, f"/link {new.lower()}", mid=2)
    assert handle(e, e.staff) == "tg:5551"


def test_wrong_codes_are_rate_limited_per_chat(tge):
    e = tge
    good = newcode(e, e.staff)["code"]
    for i in range(5):
        helper(e, f"/link WRONG{i}XY", mid=i + 1)
        assert e.svc.sent[-1][2] == webhooks.BAD_CODE
    helper(e, f"/link {good}", mid=9)  # the sixth try in the hour is refused even with the right code
    assert "Too many tries" in e.svc.sent[-1][2] and handle(e, e.staff) is None
    helper(e, f"/link {good}", chat=7001, mid=1)  # another chat is not affected
    assert handle(e, e.staff) == "tg:7001"


def test_link_permissions(tge):
    e = tge
    assert e.c.post(f"/api/users/{e.owner}/telegram-link", headers=e.S).status_code == 403  # staff cannot link someone else
    assert e.c.delete(f"/api/users/{e.owner}/telegram-link", headers=e.S).status_code == 403
    assert e.c.post(f"/api/users/{e.att_owner}/telegram-link", headers=e.O).status_code == 404  # another business
    assert e.c.post("/api/users/not-a-uuid/telegram-link", headers=e.O).status_code in (404, 422)
    assert newcode(e, headers=e.S)["code"]  # for themselves
    assert e.sql("select user_id::text u from telegram_link_codes")[0]["u"] == e.staff
    assert e.c.get("/api/users", headers=e.O).json()[0]["telegram_linked"] is False


def test_link_is_refused_without_a_helper_bot(tge, monkeypatch):
    e = tge
    monkeypatch.delenv("LARIS_HELPER_BOT_TOKEN")
    r = e.c.post("/api/me/telegram-link", headers=e.O)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "helper_not_configured")
    assert e.c.get("/api/settings/telegram", headers=e.O).json()["helper"] == {"configured": False, "username": None, "link": None}
    assert helper(e, "/start").status_code == 200  # token unset: nothing happens
    assert helper(e, "/start", secret="nope").status_code == 403


def test_without_a_helper_the_business_bot_links_its_own_people_only(tge, monkeypatch):
    e = tge
    monkeypatch.delenv("LARIS_HELPER_BOT_TOKEN")
    assert connect(e).status_code == 200 and connect(e, BOT_B, e.AO).status_code == 200
    mine = newcode(e, e.staff)
    assert mine["url"].startswith("https://t.me/bot111111?start=link_")
    hook = {b["url"].rsplit("/", 1)[1]: (t, b["secret_token"]) for t, b in e.tg.of("setWebhook")}

    def write(token, text, chat, mid):
        key, secret = next((k, s) for k, (t, s) in hook.items() if t == token)
        upd = {"message": {"message_id": mid, "chat": {"id": chat}, "date": 1700000000, "text": text}}
        assert e.c.post(f"/webhooks/telegram/b/{key}", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": secret}).status_code == 200
    write(BOT_B, f"/start link_{mine['code']}", 6100, 1)  # another business's bot links nobody here
    assert handle(e, e.staff) is None and e.svc.sent[-1][2] == webhooks.BAD_CODE
    write(BOT_A, f"/start link_{mine['code']}", 6100, 2)
    assert handle(e, e.staff) == "tg:6100"
    write(BOT_B, "/unlink", 6100, 3)
    assert handle(e, e.staff) == "tg:6100"
    write(BOT_A, "/unlink", 6100, 4)
    assert handle(e, e.staff) is None


def test_the_shared_bot_links_the_people_of_its_business(tge, monkeypatch):
    e = tge
    monkeypatch.delenv("LARIS_HELPER_BOT_TOKEN")
    for k, v in {"TELEGRAM_BOT_TOKEN": BOT_A, "TELEGRAM_WEBHOOK_SECRET": "s", "TELEGRAM_TENANT_ID": e.seed_t}.items():
        monkeypatch.setenv(k, v)
    assert e.c.post("/api/me/telegram-link", headers=e.AO).status_code == 409  # not that business's bot
    code = newcode(e, e.staff)["code"]
    upd = {"message": {"message_id": 1, "chat": {"id": 6200}, "date": 1700000000, "text": f"/start link_{code}"}}
    assert e.c.post("/webhooks/telegram", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": "s"}).status_code == 200
    assert handle(e, e.staff) == "tg:6200"


def test_the_bots_follow_the_server_to_its_new_address(tge, monkeypatch):
    from src import tghook
    e = tge
    monkeypatch.delenv("LARIS_HELPER_WEBHOOK_SECRET")  # then one is made from SECRET_KEY
    tghook._right.clear()
    tghook._menu.clear()
    assert connect(e).status_code == 200
    path = e.tg.of("setWebhook")[0][1]["url"].removeprefix("https://laris.test")
    e.tg.calls.clear()
    monkeypatch.setenv("APP_PUBLIC_URL", "https://new.test")
    e.tg.url = "https://laris.test" + path
    assert tghook.point(e.svc.http) == 1
    (tok, b), = e.tg.of("setWebhook")
    assert tok == BOT_A and b["url"] == "https://new.test" + path and b["drop_pending_updates"] is False
    e.tg.calls.clear()
    assert tghook.point(e.svc.http) == 0 and e.tg.calls == []  # known to be right: Telegram is not asked again
    tghook._right.clear()
    e.tg.url = "https://elsewhere.test/other"  # taken to another program: left alone
    assert tghook.point(e.svc.http) == 0
    tghook._right.clear()
    e.tg.url = ""  # the platform's own helper gets its first address here, a business's bot does not
    e.tg.calls.clear()
    assert tghook.point(e.svc.http) == 1
    (tok, b), = e.tg.of("setWebhook")
    assert tok == HELPER and b["url"] == "https://new.test/webhooks/telegram/helper" and "managed_bot" in b["allowed_updates"]
    e.tg.url, e.tg.may = b["url"], ["message", "managed_bot"]  # set before the bot had buttons: asked again for those, once
    tghook._right.clear()
    assert tghook.point(e.svc.http) == 1 and "callback_query" in e.tg.of("setWebhook")[-1][1]["allowed_updates"]
    e.tg.may = e.tg.of("setWebhook")[-1][1]["allowed_updates"]
    tghook._right.clear()
    assert tghook.point(e.svc.http) == 0
    assert {(t, x["language_code"]) for t, x in e.tg.of("setMyCommands")} >= {(HELPER, ""), (HELPER, "ms")} and len(e.tg.of("setMyDescription")) == 2
    assert helper(e, "/start", secret=b["secret_token"]).status_code == 200 and helper(e, "/start", secret="").status_code == 403
    tghook._right.clear()
    monkeypatch.setenv("APP_PUBLIC_URL", "http://127.0.0.1:5000")
    e.tg.calls.clear()
    assert tghook.point(e.svc.http) == 0 and e.tg.calls == []


def test_a_chat_linked_to_someone_else_in_the_business_is_refused(tge):
    e = tge
    helper(e, f"/link {newcode(e, e.staff)['code']}")
    helper(e, f"/link {newcode(e, e.owner)['code']}", mid=2)
    assert "already linked" in e.svc.sent[-1][2] and handle(e, e.owner) is None


def test_unlink_from_the_dashboard_and_from_the_bot(tge):
    e = tge
    e.sql("update users set channel_handle='60123456789' where id=%s", (e.owner,))
    assert e.c.delete("/api/me/telegram-link", headers=e.O).status_code == 200
    assert handle(e, e.owner) == "60123456789"  # a phone number is not a Telegram link
    helper(e, f"/link {newcode(e, e.staff)['code']}")
    assert e.c.get("/api/users", headers=e.O).json() and {u["id"]: u["telegram_linked"] for u in e.c.get("/api/users", headers=e.O).json()}[e.staff] is True
    assert e.c.delete(f"/api/users/{e.staff}/telegram-link", headers=e.O).status_code == 200 and handle(e, e.staff) is None
    helper(e, f"/link {newcode(e, e.staff)['code']}", mid=2)
    helper(e, "/unlink", mid=3)
    assert handle(e, e.staff) is None and "Disconnected" in e.svc.sent[-1][2]
    assert e.sql("select count(*) n from audit_log where event='telegram unlinked'")[0]["n"] == 2


# ---------------------------------------------------------------- what the helper bot processes
def test_the_helper_ignores_chats_that_are_not_linked(lenv, monkeypatch):
    e = lenv
    for k, v in {"LARIS_HELPER_BOT_TOKEN": HELPER, "LARIS_HELPER_WEBHOOK_SECRET": HSECRET}.items():
        monkeypatch.setenv(k, v)
    e.svc.http = TG().client
    e.svc.media["P"] = (photo(), "image/jpeg")
    before = counts(e)
    for i, kw in enumerate(({}, {"photo": [{"file_id": "P"}]})):
        assert helper(e, "/catalog shoes" if kw else "10 small parts", mid=i + 1, **kw).status_code == 200
        assert e.svc.sent[-1][2] == webhooks.NOT_LINKED and e.svc.via[-1] == HELPER
    assert helper(e, "/start", mid=5).status_code == 200 and e.svc.sent[-1][2] == webhooks.NOT_LINKED
    assert counts(e) == before and not getattr(e.svc, "dl_tokens", [])  # no row, no model call, no download
    assert e.sql("select count(*) n from audit_log where actor like 'system:%%' and event like 'inbound%%'")[0]["n"] == 0


def test_a_linked_staff_catalog_photo_through_the_helper_reaches_the_catalog_path(lenv, monkeypatch):
    e = lenv
    for k, v in {"SECRET_KEY": "k", "APP_PUBLIC_URL": "https://laris.test", "LARIS_HELPER_BOT_TOKEN": HELPER, "LARIS_HELPER_WEBHOOK_SECRET": HSECRET}.items():
        monkeypatch.setenv(k, v)
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_TENANT_ID"):
        monkeypatch.delenv(k, raising=False)
    telegram_bots._HELPER.clear()
    e.tg = TG()
    e.tg.svc = e.svc
    e.svc.http = e.tg.client
    e.svc.media["P"] = (photo(), "image/jpeg")
    helper(e, f"/start link_{newcode(e, e.staff)['code']}")
    assert helper(e, "/help", mid=2).status_code == 200 and "linked to LARIS" in e.tg.of("sendMessage")[-1][1]["text"]
    assert helper(e, "/catalog Ali shoes", mid=3, photo=[{"file_id": "P"}]).status_code == 200
    rows = e.sql("select created_by::text cb, source_channel, note from listings")
    assert rows == [{"cb": e.staff, "source_channel": "telegram", "note": "/catalog Ali shoes"}]
    assert e.sql("select count(*) n from listing_items where status='needs_review'")[0]["n"] == 2
    assert "2 product(s)" in e.svc.sent[-1][2] and e.svc.via[-1] == HELPER and e.svc.dl_tokens == [HELPER]
    assert e.tg.of("sendChatAction") or e.tg.of("setMessageReaction")
    assert all(t == HELPER for t, _ in e.tg.of("setMessageReaction"))
    # the same photo in the shop's own bot is staff work too, and only from staff
    assert connect(e).status_code == 200
    hook = e.tg.of("setWebhook")[-1][1]
    for mid, chat, rows in ((4, 5551, 2), (5, 8800, 2)):
        upd = {"message": {"message_id": mid, "chat": {"id": chat}, "date": 1700000000, "caption": "/catalog Ali shoes", "photo": [{"file_id": "P"}]}}
        assert e.c.post("/webhooks/telegram/b/" + hook["url"].rsplit("/", 1)[1], json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": hook["secret_token"]}).status_code == 200
        assert e.sql("select count(*) n from listings")[0]["n"] == rows, chat


def test_the_helper_username_is_fetched_on_a_freshly_booted_machine(tge, monkeypatch):
    # time.monotonic() counts from boot: on a new container it is under an hour, which used to make an empty cache look fresh
    monkeypatch.setattr(telegram_bots.time, "monotonic", lambda: 120.0)
    telegram_bots._HELPER.clear()
    h = tge.c.get("/api/settings/telegram", headers=tge.O).json()["helper"]
    assert h["configured"] is True and h["username"] and h["link"] == f"https://t.me/{h['username']}"


# ---------------------------------------------------------------- the LARIS bot: help desk, /newbot, the page inside Telegram, taking a bot away
def signed(uid, at=None, token=HELPER, **more):
    f = {"auth_date": str(int(at or time.time())), "query_id": "q", "user": json.dumps({"id": uid, "first_name": "A&B"}), **more}
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    return urlencode({**f, "hash": hmac.new(key, "\n".join(f"{k}={f[k]}" for k in sorted(f)).encode(), hashlib.sha256).hexdigest()})


def managed(e, bot=222222, uid=5551):
    upd = {"managed_bot": {"user": {"id": uid}, "bot": {"id": bot}}}
    return e.c.post("/webhooks/telegram/helper", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET})


def test_the_owner_links_first_and_then_gets_the_button_in_the_chat_and_on_the_page(tge):
    e = tge
    page = lambda init: e.c.post("/api/telegram/app", json={"init": init})  # noqa: E731
    assert page(signed(5551)).json()["why"] == "not_linked" and page(signed(5551)).json()["link"] is None
    helper(e, "/newbot")
    assert "Link your LARIS account first" in e.svc.sent[-1][2]
    e.tg.calls.clear()
    helper(e, f"/start link_{newcode(e)['code']}", mid=2)
    (_, b), = e.tg.of("sendMessage")
    assert "Linked to" in b["text"] and b["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"] == "https://laris.test/telegram.html"
    e.tg.calls.clear()
    helper(e, "/newbot", mid=3)
    (_, b), = e.tg.of("sendMessage")
    x = page(signed(5551)).json()
    assert x["linked"] and x["link"].startswith("https://t.me/newbot/bot777000/") and b["reply_markup"]["inline_keyboard"][0][0]["url"] == x["link"]
    managed(e)
    x = page(signed(5551)).json()
    assert x["bot"] == "bot222222" and x["link"] is None and x["why"] == "has_bot"
    helper(e, "/newbot", mid=4)
    assert "already has a bot: @bot222222" in e.svc.sent[-1][2]
    # staff see no link, and nobody gets in without Telegram's own fresh signature
    helper(e, f"/start link_{newcode(e, e.staff)['code']}", chat=5552, mid=5)
    assert page(signed(5552)).json()["why"] == "not_owner" and page(signed(5552)).json()["business"] is None
    for bad in ("", "hash=1", signed(5551, token=BOT_A), signed(5551, at=time.time() - 4000), signed(5551).replace("5551", "5552")):
        assert page(bad).status_code == 401, bad


def test_words_to_the_laris_bot_reach_the_desk_and_the_answer_goes_back(tge, monkeypatch):
    e = tge
    from src.api import deps
    deps.HITS.clear()
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.example")
    assert e.c.get("/api/ticket-desk").json()["telegram"] == "bot777000"
    for i, hi in enumerate(("/start", "hi")):  # what it is for; no report yet
        helper(e, hi, mid=i + 1)
        assert "Need help?" in e.svc.sent[-1][2]
    helper(e, "", mid=3, photo=[{"file_id": "P"}])
    assert "in words first" in e.svc.sent[-1][2] and e.sql("select count(*) n from tickets")[0]["n"] == 0
    helper(e, "How do I change my plan to Pro?", mid=4)
    t, = e.sql("select id, no, title, tg_chat, lang from tickets")
    assert t["tg_chat"] == "5551" and t["title"].startswith("How do I") and str(t["no"]) in e.svc.sent[-1][2] and str(t["id"]) in e.svc.sent[-1][2]
    n = len(e.svc.sent)
    helper(e, "thanks", mid=5)  # goes on in the same report, and the bot only reacts
    assert len(e.svc.sent) == n and e.sql("select count(*) n from ticket_messages")[0]["n"] == 2 and e.sql("select count(*) n from tickets")[0]["n"] == 1
    from src.api import tickets
    tickets._to_chat(e.svc, {"no": t["no"], "tg_chat": "5551", "lang": "ms"}, "x" * 5000, True)
    assert len(e.svc.sent) == n + 2 and e.svc.sent[-2][2].startswith("LARIS support") and "dibuka semula" in e.svc.sent[-1][2] and e.svc.via[-1] == HELPER
    assert all(x[2].startswith(f"LARIS support ({t['no']})") for x in e.svc.sent[-2:])  # either part can be answered
    tickets._to_chat(e.svc, {"no": t["no"], "tg_chat": "5551", "lang": "en"}, "Press Save.", False)
    assert "Press Save." in e.svc.sent[-1][2] and "choose Reply" in e.svc.sent[-1][2]
    # a linked person: plain words stay staff work, /support and an answer to our message go to the desk
    helper(e, f"/start link_{newcode(e)['code']}", chat=6100, mid=1)
    e.tg.calls.clear()
    helper(e, "/support", chat=6100, mid=2)
    assert e.tg.of("sendMessage")[0][1]["reply_markup"]["force_reply"] is True
    helper(e, "My invoice looks wrong", chat=6100, mid=3, reply_to_message={"message_id": 2, "text": "LARIS support\nWhat would you like to ask?"})
    helper(e, "/support and one more thing", chat=6100, mid=4)
    assert [x["body"] for x in e.sql("select m.body from ticket_messages m join tickets t on t.id=m.ticket_id where t.tg_chat='6100' order by m.id")] == ["My invoice looks wrong", "and one more thing"]


def test_the_owner_takes_the_servers_bot_away_and_gets_it_back(tge, monkeypatch):
    e = tge
    from src import tgbots
    env_bot = "333333:" + "E" * 35
    for k, v in {"TELEGRAM_BOT_TOKEN": env_bot, "TELEGRAM_TENANT_ID": e.seed_t, "TELEGRAM_WEBHOOK_SECRET": "s"}.items():
        monkeypatch.setenv(k, v)
    assert e.c.post("/api/settings/telegram/server-bot", headers=e.O).status_code == 409
    e.tg.down = True
    telegram_bots._LIVE.clear()
    assert e.c.post("/api/settings/telegram/disconnect", headers=e.O).status_code == 503  # still answering: never say it is off
    e.tg.down = False
    b = e.c.post("/api/settings/telegram/disconnect", headers=e.O).json()
    assert (b["connected"], b["server_bot"]) == (False, True) and e.tg.of("deleteWebhook")[-1][0] == env_bot
    assert e.c.get("/api/settings/channels", headers=e.O).json()["telegram_mapped"] is False
    with db.tx("staff", "t", tenant=e.seed_t) as c:
        assert tgbots.via(c, e.seed_t, "telegram") == tgbots.OFF and tgbots.shared_for(c, e.seed_t) is None
    assert e.c.post("/api/settings/telegram/server-bot", headers=e.O).json()["source"] == "environment"
    assert e.tg.of("setWebhook")[-1][1]["url"] == "https://laris.test/webhooks/telegram"
    with db.tx("staff", "t", tenant=e.seed_t) as c:
        assert tgbots.via(c, e.seed_t, "telegram") is None and tgbots.shared_for(c, e.seed_t) == env_bot


def test_a_new_token_and_a_bot_that_was_taken_away_stays_away(tge):
    e = tge
    helper(e, f"/start link_{newcode(e)['code']}")
    assert e.c.post("/api/settings/telegram/new-token", headers=e.O).status_code == 409  # no bot yet
    managed(e)
    e.tg.mtoken = "222222:" + "C" * 35
    r = e.c.post("/api/settings/telegram/new-token", headers=e.O)
    assert r.status_code == 200 and e.tg.of("replaceManagedBotToken") == [(HELPER, {"user_id": 222222})] and e.tg.mtoken not in r.text
    assert e.tg.of("setWebhook")[-1][0] == e.tg.mtoken
    n = len(e.tg.of("setWebhook"))
    managed(e)  # Telegram reports the change as well: nothing to do
    assert len(e.tg.of("setWebhook")) == n
    e.c.post("/api/settings/telegram/disconnect", headers=e.O)
    managed(e)  # a token changed in BotFather afterwards does not bring the bot back
    assert e.sql("select count(*) n from tenant_telegram_bots")[0]["n"] == 0


def test_a_link_for_a_while_ends_by_itself(tge):
    e = tge
    from src.api import helper_bot
    state = lambda: e.c.get("/api/me/telegram-link", headers=e.O).json()  # noqa: E731
    assert state() == {"linked": False, "until": None, "bot": "bot777000"}
    assert e.c.post("/api/me/telegram-link", json={"hours": 2}, headers=e.O).status_code == 422
    code = e.c.post("/api/me/telegram-link", json={"hours": 1}, headers=e.O).json()["code"]
    helper(e, f"/start link_{code}")
    assert "for 1 hour" in e.tg.of("sendMessage")[-1][1]["text"] and state()["linked"] and state()["until"]
    assert e.sql("select telegram_until between now() + interval '59 minutes' and now() + interval '61 minutes' ok from users where telegram_until is not null") == [{"ok": True}]
    assert helper_bot.lapse(e.svc) == 0 and handle(e, e.owner) == "tg:5551"
    e.sql("update users set telegram_until = now() - interval '1 second' where telegram_until is not null")
    page = e.c.post("/api/telegram/app", json={"init": signed(5551)}).json()
    assert page["linked"] is False and page["why"] == "not_linked" and state()["linked"] is False  # over at that second, before the job runs
    from src.api import ops
    with db.tx("owner", "t", tenant=e.seed_t) as c:
        assert ops.briefing_chats(c, e.seed_t) == []
    n = len(e.svc.sent)
    assert helper_bot.lapse(e.svc) == 1 and handle(e, e.owner) is None and "the time you chose is over" in e.svc.sent[n][2]
    assert helper_bot.lapse(e.svc) == 0 and len(e.svc.sent) == n + 1
    helper(e, f"/start link_{newcode(e)['code']}", mid=2)  # linked for good afterwards: the old end is gone
    assert state()["linked"] and state()["until"] is None


def test_reports_and_unlinking_from_telegram(tge, monkeypatch):
    e = tge
    from src.api import deps
    deps.HITS.clear()
    app = lambda path="", chat=5551, **more: e.c.post(f"/api/telegram/app{path}", json={"init": signed(chat), **more})  # noqa: E731
    assert app("/ticket", text="Where is my invoice?").status_code == 404  # this server has no help desk
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.example")
    e.tg.calls.clear()
    helper(e, "/link")
    (_, b), = e.tg.of("sendMessage")
    assert b["reply_markup"]["inline_keyboard"][0][0]["url"] == "https://laris.test/#/account/telegram" and "/unlink" in b["text"]
    helper(e, "/tickets", mid=2)
    assert "have not asked" in e.svc.sent[-1][2]
    assert app("/ticket", text="   ").status_code == 422
    one = app("/ticket", text="Where is my invoice?").json()["tickets"]
    assert [x["title"] for x in one] == ["Where is my invoice?"] and f"({one[0]['no']})" in e.svc.sent[-1][2]
    two = app("/ticket", text="A second question", lang="ms").json()["tickets"]
    assert len(two) == 2 and two[0]["title"] == "A second question" and "Terima kasih" in e.svc.sent[-1][2]
    helper(e, "It is number 7", mid=3, reply_to_message={"message_id": 9, "text": f"LARIS support ({one[0]['no']})\nPlease send the number."})  # into the report it answers
    assert [x["body"] for x in e.sql("select body from ticket_messages m join tickets t on t.id=m.ticket_id where t.no=%s order by m.id" % one[0]["no"])] == ["Where is my invoice?", "It is number 7"]
    helper(e, "hello from somebody else", chat=9900, mid=4, reply_to_message={"message_id": 9, "text": f"LARIS support ({one[0]['no']})\nx"})  # another chat never gets into it
    assert e.sql("select count(*) n from ticket_messages m join tickets t on t.id=m.ticket_id where t.no=%s" % one[0]["no"])[0]["n"] == 2
    e.tg.calls.clear()
    helper(e, "/tickets", mid=5)
    (_, b), = e.tg.of("sendMessage")
    assert len(b["reply_markup"]["inline_keyboard"]) == 3 and b["reply_markup"]["inline_keyboard"][0][0]["text"].startswith("🕒 ") and b["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"].endswith(f"/telegram.html?ticket={one[0]['no']}")
    assert app(chat=9901).json()["tickets"] == []
    # one question, read and answered on the page inside Telegram
    no = one[0]["no"]
    e.sql("insert into ticket_messages(ticket_id, author, body) select id, a, b from tickets, (values ('team', 'We look into it.'), ('note', 'ask Wei')) v(a, b) where no=%s" % no)
    e.sql("update tickets set status='closed' where no=%s" % no)
    x = app("/ticket/read", no=no).json()
    assert [m["author"] for m in x["messages"]] == ["sender", "sender", "team"] and "Wei" not in str(x) and "/#/ticket/" in x["link"] and x["status"] == "closed"
    x = app("/ticket/say", no=no, text="Thank you").json()
    assert x["messages"][-1]["body"] == "Thank you" and x["status"] == "open"
    for chat, path, more in ((9901, "/ticket/read", {}), (9901, "/ticket/say", {"text": "x"}), (5551, "/ticket/read", {"no": 999999})):
        assert app(path, chat=chat, **{"no": no, **more}).status_code == 404
    assert app("/ticket/say", no=no, text="  ").status_code == 422
    # a report from the website: its secret, opened in a chat, shows it there; a second chat cannot take it over
    w = e.c.post("/api/tickets", json={"app": "web", "title": "The list is empty", "text": "I saw nothing."}).json()
    key = f"/start t_{w['id'].replace('-', '')}"
    e.tg.calls.clear()
    helper(e, key, chat=9902, mid=1)
    (_, b), = e.tg.of("sendMessage")
    assert f"({w['no']})" in b["text"] and "The list is empty" in b["text"] and b["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"].endswith(f"?ticket={w['no']}")
    assert [t["no"] for t in app(chat=9902).json()["tickets"]] == [w["no"]] and e.c.get(f"/api/tickets/{w['id']}").json()["answers_by_telegram"]
    helper(e, key, chat=9903, mid=1)
    helper(e, "/start t_" + "0" * 32, chat=9903, mid=2)
    assert all("does not work" in x[2] for x in e.svc.sent[-2:]) and app(chat=9903).json()["tickets"] == []
    helper(e, f"/start link_{newcode(e)['code']}", mid=6)
    assert app("/unlink", chat=9901).json()["linked"] is False and handle(e, e.owner) == "tg:5551"  # only the chat that Telegram signed
    assert app("/unlink").json()["linked"] is False and handle(e, e.owner) is None
    assert e.c.post("/api/telegram/app/unlink", json={"init": "hash=1"}).status_code == 401


def test_telegrams_own_notices_get_no_answer(tge):
    e = tge
    helper(e, f"/start link_{newcode(e)['code']}")
    n = len(e.svc.sent), len(e.tg.calls)
    for i, notice in enumerate(({"managed_bot_created": {"bot": {"id": 222222}}}, {"write_access_allowed": {}}, {"pinned_message": {"message_id": 1}}, {"something_new": True})):
        upd = {"message": {"message_id": 50 + i, "chat": {"id": 5551}, "from": {"id": 5551}, "date": 1700000000, **notice}}
        assert e.c.post("/webhooks/telegram/helper", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET}).status_code == 200
    assert (len(e.svc.sent), len(e.tg.calls)) == n


def test_the_owner_tries_the_shops_own_bot_like_a_customer(tge):
    e = tge
    helper(e, f"/start link_{newcode(e)['code']}")
    managed(e)
    hook = e.tg.of("setWebhook")[-1][1]

    def write(text, mid, **more):
        upd = {"message": {"message_id": mid, "chat": {"id": 5551}, "from": {"id": 5551}, "date": 1700000000, "text": text, **more}}
        assert e.c.post("/webhooks/telegram/b/" + hook["url"].rsplit("/", 1)[1], json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": hook["secret_token"]}).status_code == 200
    count = lambda: e.sql("select count(*) n from enquiries where tenant_id='%s'" % e.seed_t)[0]["n"]  # noqa: E731
    before = count()
    write("/start", 1)
    assert "Staff:" not in e.tg.of("sendMessage")[-1][1]["text"]
    write("hi", 2)
    assert e.svc.sent[-1][2].startswith("👋 Hi! Send what you need") and "Staff:" not in e.svc.sent[-1][2] and count() == before
    # the shop answers from the app: what is written next, also as an answer to it, goes on in the same enquiry
    p = e.sql("select id from parties where contact='5551' or contact='tg:5551'")[0]["id"]
    eid = e.sql(f"insert into enquiries(tenant_id,party_id,channel,status,person_at) values ('{e.seed_t}','{p}','telegram','new',now()) returning id")[0]["id"]
    n, sent = count(), len(e.svc.sent)
    write("yes please", 3)
    write("and one more thing", 4, reply_to_message={"message_id": 9, "text": "Hi"})
    write("hi", 5)  # to a person, not to the program
    assert count() == n and len(e.svc.sent) == sent
    assert [x["body"] for x in e.sql(f"select body from messages where enquiry_id='{eid}' order by created_at")] == ["yes please", "and one more thing", "hi"]


def press(e, data, chat=5551, at=None, lang="en"):
    upd = {"callback_query": {"id": "77", "from": {"id": chat, "language_code": lang}, "data": data, "message": {"message_id": 9, "chat": {"id": at or chat}}}}
    return e.c.post("/webhooks/telegram/helper", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET})


def test_a_button_of_the_laris_bot_is_the_command_it_stands_for(tge, monkeypatch):
    e = tge
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.example")
    helper(e, "hi")
    (ask, mine), (sign,) = e.tg.of("sendMessage")[-1][1]["reply_markup"]["inline_keyboard"]
    assert ask["callback_data"] == "/support" and mine["callback_data"] == "/tickets" and sign["url"] == "https://laris.test/#/account/telegram"
    assert press(e, "/support").status_code == 200
    assert e.tg.of("answerCallbackQuery")[-1][1] == {"callback_query_id": "77"} and e.tg.of("sendMessage")[-1][1]["reply_markup"]["force_reply"] is True
    press(e, "/tickets", lang="ms")
    assert "belum bertanya" in e.svc.sent[-1][2] and [x[0]["callback_data"] for x in e.tg.of("sendMessage")[-1][1]["reply_markup"]["inline_keyboard"]] == ["/support"]
    n = len(e.svc.sent)
    for bad in ("/unlink", "/link abc", "hello", None, 5):  # only what our own buttons say
        assert press(e, bad).status_code == 200
    press(e, "/support", at=-100123)  # in a group: whoever pressed is not the chat
    for junk in ("x", {}, {"data": "/support"}, {"data": "/support", "from": {"id": 5551}, "message": None}):
        assert e.c.post("/webhooks/telegram/helper", json={"callback_query": junk}, headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET}).status_code == 200
    assert len(e.svc.sent) == n and e.c.post("/webhooks/telegram/helper", json={"callback_query": {}}).status_code == 403


def test_linking_is_told_in_the_readers_language_and_names_stay_as_written(tge):
    e = tge
    e.sql("update tenants set name='A <b>_*&' where id=%s returning id", (e.seed_t,))
    helper(e, f"/start link_{newcode(e)['code']}", **{"from": {"id": 5551, "language_code": "ms"}})
    b = e.tg.of("sendMessage")[-1][1]
    assert b["text"].startswith("✅ Dipautkan kepada A <b>_*& sebagai") and b["entities"][0] == {"type": "bold", "offset": 2, "length": len("Dipautkan kepada A <b>_*&")} and "parse_mode" not in b
    from src.api import helper_bot
    en, ms = helper_bot.T["en"], helper_bot.T["ms"]
    import re
    assert en.keys() == ms.keys() and all(sorted(re.findall(r"{\w+}", en[k])) == sorted(re.findall(r"{\w+}", ms[k])) and en[k].count("\x02") == en[k].count("\x03") == ms[k].count("\x02") == ms[k].count("\x03") for k in en)


def test_plain_words_from_a_linked_person_get_help_and_leave_no_enquiry(tge, monkeypatch):
    e = tge
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.example")
    helper(e, f"/start link_{newcode(e)['code']}")
    count = lambda: e.sql("select count(*) n from enquiries")[0]["n"]  # noqa: E731
    n = count()
    for i, words in enumerate(("hi", "/help", "How do I change my plan?")):
        helper(e, words, mid=10 + i)
        b = e.tg.of("sendMessage")[-1][1]
        assert b["text"].startswith("✅ You are linked to LARIS (") and b["entities"][0]["type"] == "bold"
        rows = b["reply_markup"]["inline_keyboard"]
        assert rows[0][0]["web_app"] and rows[1][0]["url"].startswith("https://t.me/newbot/") and [x["callback_data"] for x in rows[2]] == ["/support", "/tickets"]
    helper(e, "see you at 5", mid=20)
    assert "no prices" in e.svc.sent[-1][2] and "/support" in e.svc.sent[-1][2] and count() == n
    managed(e)
    helper(e, "hello", mid=21)
    assert "@bot222222" in e.tg.of("sendMessage")[-1][1]["text"] and "/newbot" not in e.tg.of("sendMessage")[-1][1]["text"]
