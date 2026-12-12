"""The plan finder (src/api/plan_finder.py): the suggestion, the remembered choice and the hidden parts."""
import pytest

from src.api.plan_finder import recommend
from support.fixtures import env, pg_url  # noqa: F401


@pytest.mark.parametrize("people,quotes,income,needs,plan", [
    (1, 10, None, [], "free"), (1, 50, None, [], "starter"), (3, 5, None, [], "starter"), (4, 5, None, [], "standard"),
    (1, 5, None, ["jobs"], "standard"), (1, 5, "over_3m", [], "standard"), (2, 5, None, ["suppliers"], "pro"), (11, 5, None, [], "pro"), (26, 5, None, [], "custom")])
def test_recommend(people, quotes, income, needs, plan):
    assert recommend(people, quotes, income, needs) == plan


def test_answers_are_kept_the_choice_can_change_and_unwanted_parts_are_hidden(env):
    e = env
    url = "/api/license/profile"
    assert e.c.get(url, headers=e.S).status_code == 403
    assert "chosen_plan" not in e.c.get("/api/license", headers=e.O).json()
    r = e.c.post(url, json={"people": 2, "quotes": 30, "needs": ["stock"]}, headers=e.O).json()["profile"]
    assert r["recommended"] == r["chosen"] == "starter"
    assert "stock" not in e.c.get("/api/me", headers=e.O).json()["hidden_screens"] and "jobs" in e.c.get("/api/me", headers=e.O).json()["hidden_screens"]
    r = e.c.put(url, json={"chosen": "pro"}, headers=e.O).json()["profile"]
    assert r["chosen"] == "pro" and r["recommended"] == "starter"
    assert e.c.get("/api/license", headers=e.O).json()["chosen_plan"] == "pro"
