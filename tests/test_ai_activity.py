"""The AI tab's activity: one counted row per model call, the owner sees all of it and staff only their own, and no text is ever kept."""
import json

from support.fixtures import env, pg_url  # noqa: F401

MSG = "who is zain@bakti.my, call 012-345 6789"


def ask(e, who):
    e.ai.payload = {"intent": "help", "query": None}
    assert e.c.post("/api/assistant", json={"message": MSG}, headers=who).status_code == 200


def test_activity_is_counted_scoped_by_role_and_holds_no_text(env):
    e = env
    ask(e, e.S)
    ask(e, e.O)
    ask(e, e.O)
    a = e.c.get("/api/ai/activity", headers=e.O).json()
    assert a["scope"] == "all" and a["totals"]["calls"] == 3 and a["totals"]["failed"] == 0
    assert a["by_kind"] == {"assistant": 3} and a["totals"]["masked"] == {"EMAIL": 3, "PHONE": 3}
    assert {x["person"] for x in a["recent"]} <= {x["name"] for x in e.sql("select name from users")}
    s = e.c.get("/api/ai/activity", headers=e.S).json()
    assert s["scope"] == "own" and s["totals"]["calls"] == 1 and len(s["recent"]) == 1
    dump = json.dumps(e.sql("select * from ai_calls"), default=str)
    assert "bakti" not in dump and "345 6789" not in dump


def test_a_failed_call_is_counted_as_failed(env):
    e = env
    e.ai.fail = True
    assert e.c.post("/api/assistant", json={"message": MSG}, headers=e.S).status_code == 200  # the Assistant falls back to keywords
    a = e.c.get("/api/ai/activity", headers=e.O).json()
    assert a["totals"]["calls"] == 1 and a["totals"]["failed"] == 1


def test_the_list_can_be_filtered_and_paged_while_the_totals_stay_whole(env):
    e = env
    for _ in range(3):
        ask(e, e.O)
    e.ai.fail = True
    ask(e, e.O)
    get = lambda **q: e.c.get("/api/ai/activity", params=q, headers=e.O).json()  # noqa: E731
    whole = get()
    assert whole["totals"]["calls"] == 4 and len(whole["recent"]) == 4 and whole["more"] is False
    bad = get(failed="true")
    assert len(bad["recent"]) == 1 and not bad["recent"][0]["ok"] and bad["totals"]["calls"] == 4  # the totals do not shrink with the filter
    assert len(get(kind="assistant")["recent"]) == 4 and get(kind="enquiry")["recent"] == []
    p1, p2 = get(limit=3), get(limit=3, offset=3)
    assert len(p1["recent"]) == 3 and p1["more"] is True and len(p2["recent"]) == 1 and p2["more"] is False
    assert not {x["at"] for x in p1["recent"]} & {x["at"] for x in p2["recent"]} or len({x["at"] for x in whole["recent"]}) < 4  # pages do not repeat rows
    assert e.c.get("/api/ai/activity", params={"limit": 5000}, headers=e.O).status_code == 422


def test_a_failed_model_call_is_kept_even_when_the_route_answers_502_and_rolls_back(env):
    e = env
    docs = e.sql("select count(*) n from documents")[0]["n"]
    e.ai.fail = True
    assert e.c.post("/api/documents/ingest", data={"text": "t"}, headers=e.S).status_code == 502
    assert e.sql("select count(*) n from documents")[0]["n"] == docs  # the request itself was rolled back
    a = e.c.get("/api/ai/activity", headers=e.O).json()
    assert a["totals"]["calls"] == 1 and a["totals"]["failed"] == 1 and a["by_kind"] == {"supplier_doc": 1}
    assert a["recent"][0]["ok"] is False and a["recent"][0]["person"] is not None
