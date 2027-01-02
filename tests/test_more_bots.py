"""Several Telegram bots for one account, each with its own words, and bots that the LARIS bot makes for somebody's own server (src/own_bots.py).
Telegram is faked. In the last tests one app plays both sides: the own server asks "larisniaga.com", which is this same app."""
import json

import httpx
import pytest

from src import license as lic
from src.api import helper_bot
from support.fixtures import env, pg_url  # noqa: F401
from test_api import PART
from test_license import on, token  # noqa: F401
from test_telegram_bots import BOT_A, BOT_B, HELPER, HSECRET, TG, connect, helper, newcode, signed, tge  # noqa: F401

BOT_C = "333333:" + "C" * 35
CLOUD = "https://cloud.test"


class Many(TG):
    """Telegram that also keeps the profile of each bot, and gives each managed bot a token of its own. What goes to our service goes to the app itself."""
    def __init__(self, e):
        super().__init__()
        self.e, self.profile, self.svc = e, {}, e.svc

    def __call__(self, req):
        if str(req.url).startswith(CLOUD):
            r = self.e.c.post(req.url.path, content=req.content, headers={"Authorization": req.headers["authorization"], "Content-Type": "application/json"})
            return httpx.Response(r.status_code, content=r.content, headers={"Content-Type": "application/json"})
        method, body = req.url.path.rsplit("/", 1)[1], json.loads(req.content or b"{}") if req.headers.get("content-type") == "application/json" else {}
        tok = req.url.path.split("/")[1][3:]
        for m, k in (("MyName", "name"), ("MyShortDescription", "short_description"), ("MyDescription", "description")):
            if method == "set" + m:
                self.profile[tok, k] = body[k]
            if method in ("get" + m, "set" + m):
                self.calls.append((tok, method, body))
                return httpx.Response(200, json={"ok": True, "result": {k: self.profile.get((tok, k), "")} if method[0] == "g" else True})
        if method == "getManagedBotToken":
            self.mtoken = f"{body['user_id']}:" + "M" * 35
        return super().__call__(req)


@pytest.fixture
def many(tge, on):
    """An account on the Enterprise plan, here on LARIS Cloud."""
    e = tge
    e.tg = Many(e)
    e.svc.http = e.tg.client
    e.key = token(plan="enterprise", org="Kedai Ali")
    e.sql("update tenants set license_token=%s where id=%s", (e.key, e.seed_t))
    e.sql("update tenants set license_token=%s where id=%s", (token(plan="pro"), e.att))
    lic.invalidate()
    return e


def add(e, tok, headers=None):
    return e.c.post("/api/settings/telegram/bots", json={"token": tok}, headers=headers or e.O)


def two(e, *more):
    for r in (connect(e), add(e, BOT_B), *(add(e, x) for x in more)):
        assert r.status_code == 200, r.text


def hook(e, tok):
    """(key, secret) of the address this bot was given last."""
    b = [b for t, b in e.tg.of("setWebhook") if t == tok][-1]
    return b["url"].rsplit("/", 1)[1], b["secret_token"]


def write(e, tok, text, chat=777, mid=1, **more):
    key, secret = hook(e, tok)
    upd = {"message": {"message_id": mid, "chat": {"id": chat}, "date": 1700000000, "text": text, **more}}
    return e.c.post(f"/webhooks/telegram/b/{key}", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": secret})


def app(e, path="", chat=5551, **more):
    return e.c.post(f"/api/telegram/app{path}", json={"init": signed(chat), **more})


def made(e, bot, uid=5551, name="acme_x_bot"):
    return e.c.post("/webhooks/telegram/helper", json={"managed_bot": {"user": {"id": uid}, "bot": {"id": bot, "username": name, "first_name": "Acme"}}},
                    headers={"X-Telegram-Bot-Api-Secret-Token": HSECRET})


def test_one_bot_per_plan_and_ten_for_enterprise(tge, monkeypatch):
    e = tge
    connect(e)
    r = add(e, BOT_B)
    assert r.status_code == 409 and r.json()["error"]["code"] == "bots_full" and e.sql("select count(*) n from telegram_more_bots")[0]["n"] == 0
    assert e.c.get("/api/settings/telegram", headers=e.O).json()["bots"] == {"most": 1, "more": []}
    monkeypatch.setenv("SIGNUP_OFF", "1")
    for i in range(9):
        assert add(e, f"{400000 + i}:" + "D" * 35).status_code == 200
    r = add(e, BOT_B)
    assert r.status_code == 409 and "10 bots" in r.json()["error"]["message"]
    assert add(e, "400003:" + "E" * 35).status_code == 200  # a new token of one that is there is not one more
    assert e.sql("select count(*) n from telegram_more_bots")[0]["n"] == 9
    assert add(e, BOT_B, e.S).status_code == 403
    assert add(e, "400004:" + "F" * 35, e.AO).json()["error"]["code"] == "bot_in_use"  # nor a bot of another business


def test_answers_go_out_through_the_bot_the_customer_wrote_to(many):
    e = many
    two(e)
    e.ai.payload = {"items": [PART]}
    assert write(e, BOT_B, "10 small parts").status_code == 200
    assert e.svc.via[-1] == BOT_B
    eid = e.sql("select id from enquiries order by created_at desc limit 1")[0]["id"]
    say = lambda: e.c.post(f"/api/inbox/{eid}/reply", json={"text": "We are on it"}, headers=e.O)  # noqa: E731
    assert say().status_code == 200 and e.svc.via[-1] == BOT_B and e.svc.sent[-1][1] == "777"  # a person answers: the same bot
    write(e, BOT_A, "10 small parts", mid=2)
    assert say().status_code == 200 and e.svc.via[-1] == BOT_A  # the customer moved to the first one
    write(e, BOT_B, "hi", mid=3)
    e.c.delete("/api/settings/telegram/bots/222222", headers=e.O)
    assert say().status_code == 200 and e.svc.via[-1] == BOT_A  # that bot is gone: the first one answers
    assert [t for t, _ in e.tg.of("deleteWebhook")] == [BOT_B] and e.sql("select count(*) n from telegram_chat_bots")[0]["n"] == 0


def test_an_erased_customer_leaves_no_chat_behind(many):
    e = many
    two(e)
    e.ai.payload = {"items": [PART]}
    write(e, BOT_B, "10 small parts")
    pid = e.sql("select id from parties where contact='777'")[0]["id"]
    assert e.sql("select chat from telegram_chat_bots") == [{"chat": "777"}]
    assert e.c.post(f"/api/parties/{pid}/erase", headers=e.O).status_code == 200
    assert e.sql("select chat from telegram_chat_bots") == []


def test_each_bot_has_words_of_its_own(many):
    e = many
    two(e)
    e.c.post("/api/settings/telegram/bot-settings", json={"welcome": "Shop hello"}, headers=e.O)
    url = "/api/settings/telegram/bots/222222"
    assert e.c.post(url, json={"welcome": "Klang hello", "language": "ms"}, headers=e.O).json()["more"][0]["welcome"] == "Klang hello"
    write(e, BOT_A, "/start"); a = e.svc.sent[-1][2]
    write(e, BOT_B, "/start", chat=778, mid=2); b = e.svc.sent[-1][2]
    assert "Shop hello" in a and "Klang hello" in b
    r = e.c.post(url, json={"welcome": ""}, headers=e.O).json()["more"][0]
    assert r["welcome"] is None and r["language"] == "ms"  # what was not sent stays
    write(e, BOT_B, "/start", chat=779, mid=3)
    assert "Shop hello" in e.svc.sent[-1][2]  # empty: the same as the shop's
    assert e.c.post(url, json={"welcome": "x"}, headers=e.S).status_code == 403 and e.c.post(url, json={"welcome": "x"}, headers=e.AO).status_code == 404
    assert "token" not in json.dumps(e.c.get("/api/settings/telegram", headers=e.O).json()["bots"])


def test_the_next_one_takes_the_place_of_the_first(many):
    e = many
    two(e, BOT_C)
    e.c.post("/api/settings/telegram/disconnect", headers=e.O)
    x = e.c.get("/api/settings/telegram", headers=e.O).json()
    assert x["bot"]["username"] == "bot222222" and [b["username"] for b in x["bots"]["more"]] == ["bot333333"]
    assert write(e, BOT_B, "/start").status_code == 200 and e.svc.via[-1] == BOT_B  # its address stays good


def test_the_page_in_telegram_lists_them_and_changes_each_one(many):
    e = many
    two(e)
    assert app(e).json()["accounts"] == [] and app(e, "/bot", id=222222).status_code == 404  # not linked: nothing to see
    helper(e, f"/start link_{newcode(e)['code']}")
    x = app(e).json()
    (a,) = x["accounts"]
    assert a["most"] == 10 and [(b["id"], b["main"]) for b in a["bots"]] == [(111111, True), (222222, False)] and "_laris3_bot" in x["link"]
    assert app(e, "/bot", id=222222).json()["words"] == {"welcome": None, "help": None, "language": None}
    r = app(e, "/bot/save", id=222222, name="Klang branch", about="Signs in Klang", words={"welcome": "Hello Klang", "language": "zh"}).json()
    assert r["name"] == "Klang branch" and r["about"] == "Signs in Klang" and r["words"]["welcome"] == "Hello Klang"
    assert not e.tg.of("setMyDescription") and [t for t, _ in e.tg.of("setMyName")] == [BOT_B]  # only what was changed
    assert e.sql("select name, welcome from telegram_more_bots") == [{"name": "Klang branch", "welcome": "Hello Klang"}]
    r = app(e, "/bot/save", id=111111, words={"welcome": "Hello all"}).json()
    assert r["main"] and r["words"]["welcome"] == "Hello all" and e.sql("select welcome from tenant_bot_settings") == [{"welcome": "Hello all"}]
    assert app(e, "/bot/save", id=222222, name="").status_code == 422
    helper(e, f"/start link_{newcode(e, e.staff)['code']}", chat=5552, mid=5)
    assert app(e, "/bot", chat=5552, id=222222).status_code == 404 and app(e, "/bot/save", chat=5552, id=222222, name="Mine").status_code == 404  # staff
    e.tg.calls.clear()
    helper(e, "/mybots", mid=6)
    b = e.tg.of("sendMessage")[-1][1]
    assert "2 of 10" in b["text"] and "@bot111111" in b["text"] and "@bot222222" in b["text"] and b["reply_markup"]["inline_keyboard"][0][0]["web_app"]


def test_one_made_in_telegram_goes_beside_the_others(many):
    e = many
    connect(e)
    helper(e, f"/start link_{newcode(e)['code']}")
    made(e, 333333)
    assert [e.sql(f"select bot_id from {t}") for t in ("tenant_telegram_bots", "telegram_more_bots")] == [[{"bot_id": 111111}], [{"bot_id": 333333}]]
    n = len(e.tg.of("setWebhook"))
    made(e, 333333)  # Telegram also reports a change of it
    assert len(e.tg.of("setWebhook")) == n


# ---- a bot for somebody's own server
@pytest.fixture
def own(many, monkeypatch):
    monkeypatch.setenv("LARIS_CLOUD", "1")
    monkeypatch.setenv("LARIS_CLOUD_URL", CLOUD)
    monkeypatch.setenv("SIGNUP_OFF", "1")  # this is what makes it an own server; it asks Telegram for messages, so it needs no web address
    many.sql("update tenants set license_token=null where id=%s", (many.att,))
    return many


def cloud(e, path, key=None, **body):
    return e.c.post(f"/api/cloud/telegram/{path}", json=body, headers={"Authorization": f"Bearer {key or e.key}"})


def test_the_laris_bot_makes_one_for_an_own_server(own):
    e = own
    r = e.c.post("/api/settings/telegram/create", headers=e.O)
    x = r.json()
    assert r.status_code == 200 and x["link"] == f"https://t.me/bot777000?start=own_{x['code']}"
    done = lambda: e.c.post("/api/settings/telegram/created", json={"code": x["code"]}, headers=e.O)  # noqa: E731
    assert done().json() == {"done": False}
    helper(e, f"/start own_{x['code']}", chat=8801)
    b = e.tg.of("sendMessage")[-1][1]
    assert "Kedai Ali" in b["text"] and b["reply_markup"]["inline_keyboard"][0][0]["url"].startswith("https://t.me/newbot/bot777000/kedaiali_laris_bot")
    helper(e, f"/start own_{x['code']}", chat=8802, mid=2)
    assert "no longer good" in e.svc.sent[-1][2]  # the link is the first person's
    made(e, 333333, uid=8802)
    assert e.sql("select count(*) n from own_server_bots")[0]["n"] == 0
    made(e, 222222, uid=8801)
    assert "is made" in e.svc.sent[-1][2]
    r = done()
    assert r.json() == {"done": True} and "M" * 35 not in r.text
    assert e.sql("select bot_id from tenant_telegram_bots") == [{"bot_id": 222222}]
    assert "M" * 35 not in json.dumps(e.sql("select * from own_server_bots") + e.sql("select * from own_server_bot_codes"), default=str)  # our service keeps no token
    made(e, 444444, uid=8801)  # one link, one bot
    assert e.sql("select count(*) n from own_server_bots")[0]["n"] == 1
    # whoever made it sees it in the LARIS bot, without a LARIS account there, and may change its name; a stranger may not
    (a,) = app(e, chat=8801).json()["accounts"]
    assert a["own"] and a["shop"] == "Kedai Ali" and a["bots"][0]["id"] == 222222
    assert app(e, "/bot/save", chat=8801, id=222222, name="Ali Signs").json()["name"] == "Ali Signs"
    assert app(e, "/bot", chat=8802, id=222222).status_code == 404
    e.sql("update own_server_bots set created_at = now() - interval '2 hours'")
    e.c.post("/api/settings/telegram/disconnect", headers=e.O)
    assert app(e, chat=8801).json()["accounts"] == []  # that server let go of it
    assert e.sql("select chat, username, name, shop from own_server_bots") == [{"chat": "", "username": "", "name": None, "shop": ""}]  # and we of the person
    n = len(e.svc.sent)
    made(e, 222222, uid=8801)
    assert len(e.svc.sent) == n


def test_links_are_for_own_servers_with_a_good_licence_only(own):
    e = own
    code = cloud(e, "new", have=[]).json()["code"]
    assert cloud(e, "result", key=token(plan="enterprise"), code=code).status_code == 410  # another licence never gets it
    assert cloud(e, "new", key=token(plan="pro"), have=[]).json()["error"]["code"] == "not_own_server"
    assert cloud(e, "new", key=token(days=1, now=1000, plan="enterprise"), have=[]).status_code == 402
    assert cloud(e, "new", key="nonsense", have=[]).status_code == 401
    e.sql("update own_server_bot_codes set expires_at = now() - interval '1 minute'")
    assert cloud(e, "result", code=code).status_code == 410
    lid = lic.inspect(e.key)[0]["lid"]
    e.sql("insert into own_server_bots(bot_id, license_id, shop, chat, username) select g, %s, 'x', '1', 'b' from generate_series(1, 10) g", (lid,))
    assert cloud(e, "new", have=list(range(1, 11))).json()["error"]["code"] == "bots_full"
    e.sql("update tenants set license_token=null")
    lic.invalidate()
    assert e.c.post("/api/settings/telegram/create", headers=e.O).status_code == 402


def test_the_command_on_the_own_server(own, monkeypatch, capsys):
    e = own
    from scripts import chats
    monkeypatch.setattr(chats.time, "sleep", lambda s: helper(e, f"/start own_{chats.CODE}", chat=8801) and made(e, 222222, uid=8801))
    start = chats.telegram_bots.start_bot
    monkeypatch.setattr(chats.telegram_bots, "start_bot", lambda ctx, http: chats.__dict__.update(CODE=(x := start(ctx, e.tg.client))["code"]) or x)
    ask, get_me = chats.telegram_bots.own_bots.ask, chats.telegram.get_me
    monkeypatch.setattr(chats.telegram_bots.own_bots, "ask", lambda c, p, b, http=None: ask(c, p, b, e.tg.client))
    monkeypatch.setattr(chats.telegram, "get_me", lambda t, client=None: get_me(t, client=e.tg.client))
    monkeypatch.setattr(chats.telegram, "set_webhook", lambda *a, **k: None)
    monkeypatch.setattr(chats.telegram, "set_commands", lambda *a, **k: None)
    monkeypatch.setattr(chats.telegram, "delete_webhook", lambda *a, **k: None)
    e.sql("delete from users where tenant_id=%s", (e.att,))  # one business on this server
    assert chats.main(["telegram", "new"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("OPEN https://t.me/bot777000?start=own_") and "@bot222222, works" in out and "M" * 35 not in out
    monkeypatch.setenv("LARIS_VALUE", BOT_C)
    assert chats.main(["telegram", "--json"]) == 0
    assert [b["username"] for b in json.loads(capsys.readouterr().out)["businesses"][0]["telegram"]["bots"]] == ["bot222222", "bot333333"]
    assert chats.main(["telegram", "off"]) == 1 and "--bot NAME" in capsys.readouterr().out
    assert chats.main(["telegram", "off", "--bot", "@bot333333"]) == 0 and e.sql("select count(*) n from telegram_more_bots")[0]["n"] == 0


def test_every_word_of_the_laris_bot_is_there_in_both_languages():
    assert helper_bot.T["en"].keys() == helper_bot.T["ms"].keys()
    assert HELPER and "/mybots" in helper_bot.PRESS
