"""JS-SEZ readiness check inside the customer Telegram bot (/ready, /siap, the /start button): consent first, ten questions, fixed scoring,
/forget mid-check, nothing personal stored, the owner's aggregate summary and row-level security. Telegram is faked: no network."""
import json
import time

import pytest

from src.api import chat_check, webhooks
from src.api.bot_text import CHECK
from support.fixtures import env, pg_url  # noqa: F401
from test_telegram_bots import tg_b, tge  # noqa: F401
from test_telegram_custom import biz

CHAT = 4242


@pytest.fixture
def cc(tge, monkeypatch):
    """A business bot on the seed business; every reply, with or without a keyboard, lands in e.out as (text, markup) in order."""
    e = tge
    chat_check._S.clear()
    e.key, e.sec = biz(e)
    e.out = []
    monkeypatch.setattr(e.svc, "send", lambda ch, to, text, phone_id=None: e.out.append((str(text), None)))
    monkeypatch.setattr(webhooks.telegram, "send_message", lambda to, text, reply_markup=None, **k: e.out.append((str(text), reply_markup)))
    e.mid = 0

    def say(text, chat=CHAT):
        e.mid += 1
        n = len(e.out)
        assert tg_b(e, e.key, text, e.sec, chat=chat, mid=e.mid).status_code == 200
        return e.out[n:]
    e.say = say
    return e


def labels(markup):
    return [b["text"] for row in markup["keyboard"] for b in row]


def run(e, lang, answers, district, start=None):
    """The whole check: start, the ten answers (yes / no / not_sure), then a district label or skip. -> every reply sent."""
    c = CHECK[lang]
    got = e.say(start or ("/ready" if lang == "en" else "/siap"))
    for a in answers:
        got += e.say(c[{"yes": "yes", "no": "no", "not_sure": "unsure"}[a]])
    return got + e.say(c["skip"] if district is None else c["d_" + district])


ANSWERS = ["yes", "no", "yes", "not_sure", "no", "yes", "no", "yes", "yes", "no"]  # sst..docs: 5 yes


def test_full_check_in_english_consent_first_then_ten_questions(cc):
    e = cc
    got = run(e, "en", ANSWERS, "kulai")
    assert got[0][0].startswith("Privacy notice") and got[0][1] is None  # the existing first-contact notice, before the first question
    first = got[1]
    assert first[0].startswith(CHECK["en"]["intro"]) and "Question 1 of 10" in first[0] and "Why buyers ask:" in first[0]
    assert labels(first[1]) == ["✅ Yes", "❌ No", "🤔 Not sure"]
    questions = [t for t, _ in got if "Question " in t]
    assert len(questions) == 10 and all(CHECK["en"]["q_" + k] in q for k, q in zip(chat_check.KEYS, questions))
    assert labels(got[-2][1]) == ["Johor Bahru", "Kulai", "Pontian", "Kota Tinggi", "Batu Pahat", "Muar", "Other", "⏭️ Skip"]
    result, markup = got[-1]
    assert markup == {"remove_keyboard": True} and "Your JS-SEZ readiness: 5 out of 10." in result
    # gaps in the fixed order: docs, then sst (yes), einvoice, chain ... -> docs, einvoice, chain
    assert [result.index(CHECK["en"]["fix_" + k]) for k in ("docs", "einvoice", "chain")] == sorted(result.index(CHECK["en"]["fix_" + k]) for k in ("docs", "einvoice", "chain"))
    assert CHECK["en"]["fix_terms"] not in result and "1. " + CHECK["en"]["fix_docs"] in result
    assert "https://laris.test/?src=chatcheck#/register" in result
    for text, _ in got[1:]:  # one language per message: nothing Malay in an English check
        assert not any(w in text for w in ("Soalan", "Kenapa pembeli", "Tidak pasti", "Kesediaan"))
    row, = e.sql("select lang, answers, score, district, tenant_id::text t, bot_id from chat_readiness_checks")
    assert (row["lang"], row["score"], row["district"], row["t"]) == ("en", 5, "kulai", e.seed_t)
    assert row["answers"] == dict(zip(chat_check.KEYS, ANSWERS))
    assert row["bot_id"] == e.sql("select bot_id from tenant_telegram_bots")[0]["bot_id"]
    assert not chat_check._S  # finished: nothing left in memory


def test_full_check_in_malay_from_the_start_button_district_skipped(cc):
    e = cc
    e.sql("insert into tenant_bot_settings(tenant_id, language) values (%s, 'ms')", (e.seed_t,))
    start = e.say("/start")[-1]
    assert labels(start[1])[-1] == CHECK["ms"]["button"]  # the /start keyboard offers the check, in the bot's language
    got = run(e, "ms", ["yes"] * 10, None, start=CHECK["ms"]["button"])
    assert got[0][0].startswith("Privacy notice")  # /start is not a first message: the notice comes with the first question
    assert "Soalan 1 daripada 10" in got[1][0] and labels(got[1][1]) == ["✅ Ya", "❌ Tidak", "🤔 Tidak pasti"]
    assert CHECK["ms"]["district"] in got[-2][0] and labels(got[-2][1])[-2:] == ["Lain-lain", "⏭️ Langkau"]
    result = got[-1][0]
    assert "Kesediaan JS-SEZ anda: 10 daripada 10." in result and CHECK["ms"]["none"] in result and "?src=chatcheck" in result
    for text, _ in got[1:]:
        assert not any(w in text for w in ("Question", "Why buyers ask", "Not sure", "Your JS-SEZ"))
    assert e.sql("select lang, score, district from chat_readiness_checks") == [{"lang": "ms", "score": 10, "district": None}]


def test_start_button_is_english_on_an_auto_bot_and_both_commands_are_in_the_menu(cc):
    e = cc
    assert labels(e.say("/start")[-1][1]) == [CHECK["en"]["button"]]
    assert {"ready", "siap"} <= {c["command"] for c in webhooks.telegram.COMMANDS}


def test_score_and_gap_order_are_fixed_rules():
    all_no = dict.fromkeys(chat_check.KEYS, "no")
    assert chat_check.score(all_no) == (0, ["docs", "sst", "einvoice"])
    assert chat_check.score({**all_no, "docs": "yes", "sst": "not_sure"}) == (1, ["sst", "einvoice", "chain"])  # not sure counts as a gap
    assert chat_check.score(dict.fromkeys(chat_check.KEYS, "yes")) == (10, [])
    assert sorted(chat_check.GAPS) == sorted(chat_check.KEYS) and len(chat_check.KEYS) == 10


def test_only_this_checks_buttons_count_anything_else_asks_again(cc):
    e = cc
    e.say("/ready")
    for bad in ("Ya", "maybe", "yes please", "' or 1=1 --"):  # Malay buttons do not answer an English check
        again = e.say(bad)[-1]
        assert again[0].startswith(CHECK["en"]["tap"]) and "Question 1 of 10" in again[0]
    for _ in range(10):
        e.say("yes")  # buttons match whatever the case
    assert CHECK["en"]["district"] in e.say("Penang")[-1][0]  # not a listed district: asked again
    assert not e.sql("select 1 from chat_readiness_checks")
    assert "10 out of 10" in e.say("johor bahru")[-1][0]
    assert e.sql("select district from chat_readiness_checks") == [{"district": "johor_bahru"}]


def test_require_optin_shows_the_notice_and_no_question_until_yes(cc):
    e = cc
    e.sql("insert into tenant_privacy(tenant_id, require_optin) values (%s, true) on conflict (tenant_id) do update set require_optin=true", (e.seed_t,))
    got = e.say("/ready")
    assert len(got) == 1 and got[0][0].startswith("Privacy notice") and "reply YES" in got[0][0] and not chat_check._S
    assert e.say("yes")[-1][0] == webhooks.T["en"]["agreed"]
    assert "Question 1 of 10" in e.say("/ready")[-1][0]


def test_forget_mid_check_discards_the_answers(cc):
    e = cc
    e.say("/siap")
    e.say("Ya")
    e.say("Tidak")
    reply = e.say("/forget")[-1][0]
    assert reply == webhooks.T["ms"]["forget"] + " " + CHECK["ms"]["dropped"]  # in the check's language
    assert not chat_check._S and not e.sql("select 1 from chat_readiness_checks")
    assert e.sql("select kind from data_requests") == [{"kind": "erase"}]  # the usual erase request still goes to the owner
    e.ai.fail = True
    assert not any("Soalan" in t for t, _ in e.say("Ya"))  # no longer an answer: the normal enquiry path takes it


def test_an_unfinished_check_expires_after_30_minutes(cc, monkeypatch):
    e = cc
    e.say("/ready")
    later = time.monotonic() + chat_check.TTL + 1
    monkeypatch.setattr(chat_check.time, "monotonic", lambda: later)
    e.ai.fail = True
    assert not any("Question 2" in t for t, _ in e.say("Yes")) and not chat_check._S


def test_a_retried_update_is_not_counted_twice(cc):
    e = cc
    e.say("/ready")
    e.say("Yes")
    n = len(e.out)
    assert tg_b(e, e.key, "Yes", e.sec, chat=CHAT, mid=e.mid).status_code == 200  # Telegram sends the same message again
    assert len(e.out) == n and list(chat_check._S.values())[0]["answers"] == {"sst": "yes"}


def test_nothing_personal_is_stored(cc):
    e = cc
    e.c.post(f"/webhooks/telegram/b/{e.key}", headers={"X-Telegram-Bot-Api-Secret-Token": e.sec},
             json={"message": {"message_id": 900, "chat": {"id": CHAT}, "from": {"username": "kedai_ali"}, "date": 1700000000, "text": "/ready"}})
    run(e, "en", ["yes"] * 10, "muar", start="/ready")
    rows = e.sql("select * from chat_readiness_checks")
    assert len(rows) == 1 and set(rows[0]) == {"id", "tenant_id", "bot_id", "created_at", "lang", "answers", "score", "district"}
    dump = json.dumps(rows, default=str)
    assert str(CHAT) not in dump and "kedai_ali" not in dump
    assert not e.sql("select 1 from messages where body in ('Yes', 'No', 'Not sure', '/ready')")  # the answers are never kept as chat messages
    assert not e.sql("select 1 from enquiries")


def test_rate_limit_lets_a_whole_check_through(cc):
    e = cc  # the enquiry limit is 10 messages in 10 minutes; one check is 12
    assert "10 out of 10" in run(e, "en", ["yes"] * 10, None)[-1][0]
    assert "10 out of 10" in run(e, "en", ["yes"] * 10, None)[-1][0]


def test_a_customer_is_never_held_in_a_check(cc, monkeypatch):
    e = cc
    e.say("/ready")
    t0 = time.monotonic()
    monkeypatch.setattr(chat_check.time, "monotonic", lambda: t0 + 1000)
    e.say("need 50 boxes")  # not an answer: asked again, but the clock does not restart
    monkeypatch.setattr(chat_check.time, "monotonic", lambda: t0 + chat_check.TTL + 1)
    assert not chat_check._session(next(iter(chat_check._S)))  # 30 minutes after the start, no valid answer since
    chat_check._S.clear()
    e.say("/ready")
    e.say("/start")  # /start leaves the check
    assert not chat_check._S


def test_only_the_day_of_a_check_is_stored(cc):
    run(cc, "en", ["yes"] * 10, None)
    assert cc.sql("select created_at = date_trunc('day', created_at) as day from chat_readiness_checks") == [{"day": True}]
