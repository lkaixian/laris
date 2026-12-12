"""The owner's summary of the chat readiness checks (GET /api/jssez/chat-checks/summary): aggregates only, owner only, own business only."""
import json

from src.api import chat_check
from support.fixtures import env, pg_url  # noqa: F401
from test_chat_check import ANSWERS, cc, run  # noqa: F401
from test_telegram_bots import tge  # noqa: F401

SUMMARY = "/api/jssez/chat-checks/summary"


def test_summary_gives_only_aggregates_to_the_owner_and_holds_row_level_security(cc):
    e = cc
    run(e, "en", ANSWERS, "kulai")
    run(e, "ms", ["no"] * 10, "kulai", start="/siap")
    run(e, "en", ["yes"] * 10, None)
    e.sql("insert into chat_readiness_checks(tenant_id, lang, answers, score, district) values (%s, 'en', %s, 0, 'muar')",
          (e.att, json.dumps(dict.fromkeys(chat_check.KEYS, "no"))))  # another business's check
    assert e.c.get(SUMMARY, headers=e.S).status_code == 403
    s = e.c.get(SUMMARY, headers=e.O).json()
    assert set(s) == {"count", "avg_score", "no_share_pct", "by_district", "by_month"}
    assert s["count"] == 3 and s["avg_score"] == 5.0  # (5 + 0 + 10) / 3; the other business's row is not counted
    assert s["no_share_pct"]["sst"] == 33 and s["no_share_pct"]["einvoice"] == 67 and s["no_share_pct"]["on_time"] == 33  # not sure is not a no
    assert s["by_district"] == [{"key": "kulai", "count": "<5", "avg_score": None}, {"key": "skipped", "count": "<5", "avg_score": None}]  # small groups are hidden
    assert len(s["by_month"]) == 1 and s["by_month"][0]["count"] == "<5"
    assert "answers" not in json.dumps(s) and "id" not in {k for d in s["by_district"] for k in d}
    other = e.c.get(SUMMARY, headers=e.AO).json()
    assert (other["count"], other["by_district"]) == (1, [{"key": "muar", "count": "<5", "avg_score": None}])


def test_summary_with_no_checks(cc):
    s = cc.c.get(SUMMARY, headers=cc.O).json()
    assert s == {"count": 0, "avg_score": None, "no_share_pct": dict.fromkeys(chat_check.KEYS), "by_district": [], "by_month": []}


def test_a_group_of_five_is_shown_and_four_is_not(cc):
    e = cc
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    for i in range(9):
        e.sql("insert into chat_readiness_checks(tenant_id, lang, answers, score, district) values (%s, 'en', %s, 10, %s)",
              (tid, json.dumps(dict.fromkeys(chat_check.KEYS, "yes")), "muar" if i < 5 else "kulai"))
    by = {d["key"]: d for d in e.c.get(SUMMARY, headers=e.O).json()["by_district"]}
    assert by["muar"]["count"] == 5 and by["muar"]["avg_score"] is not None and by["kulai"] == {"key": "kulai", "count": "<5", "avg_score": None}
