"""Monthly AI allowance per plan (src/ai_quota.py): counted from ai_calls and listings, enforced only on a licensed installation."""
import pytest

from src import ai_quota, db
from src import license as lic
from src.errors import ApiError
from support.fixtures import env, pg_url  # noqa: F401


def licensed(monkeypatch, plan):
    monkeypatch.setattr(lic, "configured", lambda: True)
    monkeypatch.setattr(lic, "status", lambda conn, tid: {"enforced": True, "plan": plan})


def tid(e):
    return e.sql("select id from tenants limit 1")[0]["id"]


def calls(e, n, kind="enquiry"):
    e.sql("insert into ai_calls (tenant_id, kind, provider, ok, ms) select %s, %s, 'ilmu', true, 10 from generate_series(1, %s)", (tid(e), kind, n))


def test_plans_rise_with_the_tier():
    p = lic.PLANS
    assert p["starter"]["ai_month"] < p["standard"]["ai_month"] < p["pro"]["ai_month"]
    assert (p["starter"]["photos_month"], p["standard"]["photos_month"], p["pro"]["photos_month"]) == (300, 1500, 5000)


def test_unlicensed_installation_is_not_limited(env):
    calls(env, 3)
    t = tid(env)  # PGlite serves one connection at a time: look this up before opening another
    with db.tx(tenant=db.ALL_TENANTS) as c:
        u = ai_quota.usage(c, t)
        assert u["limited"] is False and u["ai"] == {"used": 3, "limit": None}
        ai_quota.check(c, t, "ai")  # no raise


def test_over_the_limit_blocks_and_a_higher_plan_does_not(env, monkeypatch):
    e = env
    calls(e, lic.PLANS["starter"]["ai_month"])
    t = tid(e)
    licensed(monkeypatch, "starter")
    with db.tx(tenant=db.ALL_TENANTS) as c, pytest.raises(ApiError) as x:
        ai_quota.check(c, t, "ai")
    assert x.value.status == 429 and x.value.code == "ai_limit"
    licensed(monkeypatch, "standard")
    with db.tx(tenant=db.ALL_TENANTS) as c:
        ai_quota.check(c, t, "ai")  # the same usage is well inside the next tier


def test_usage_route_and_old_calls_do_not_count(env, monkeypatch):
    e = env
    calls(e, 2)
    e.sql("insert into ai_calls (tenant_id, kind, provider, ok, ms, at) values (%s, 'enquiry', 'ilmu', true, 10, now() - interval '40 days')", (tid(e),))
    licensed(monkeypatch, "pro")
    r = e.c.get("/api/ai/usage", headers=e.O).json()
    assert r["limited"] and r["ai"]["used"] == 2 and r["ai"]["limit"] == lic.PLANS["pro"]["ai_month"] and r["photos"]["limit"] == lic.PLANS["pro"]["photos_month"]


def test_mcp_search_stops_at_the_allowance(env, monkeypatch):
    from test_mcp import call, mcp_key, opt_in, staff_role_id
    e = env
    opt_in(e)
    key = mcp_key(e, str(staff_role_id(e)))["key"]
    calls(e, lic.PLANS["starter"]["ai_month"])  # AI messages used up: the tools people connect themselves go on working
    licensed(monkeypatch, "starter")
    ask = {"name": "search", "arguments": {"query": "filament"}}
    assert "result" in call(e, key, "tools/call", ask).json()
    u = e.c.get("/api/ai/usage", headers=e.O).json()
    assert u["tools"] == {"used": 1, "limit": 1600} and u["ai"] == {"used": 800, "limit": 800}  # twice the messages, and counted apart
    calls(e, 1599, "mcp")
    r = call(e, key, "tools/call", {"name": "search", "arguments": {"query": "filament"}}).json()
    assert r["error"]["code"] == -32000 and "AI tool lookups allowance on your plan (1600)" in r["error"]["message"]
    licensed(monkeypatch, "pro")  # the same usage is inside a higher plan
    assert "result" in call(e, key, "tools/call", {"name": "search", "arguments": {"query": "filament"}}).json()


@pytest.mark.parametrize("saved, bought, used, after", [
    (0, 0, 0, (150, 0)), (0, 0, 300, (0, 0)), (0, 0, 250, (50, 0)),       # what is left is saved, half the number at most
    (150, 500, 0, (150, 500)), (150, 500, 400, (50, 500)),                # the month's number goes first, then the saved ones
    (150, 500, 450, (0, 500)), (150, 500, 451, (0, 499)), (150, 500, 950, (0, 0)), (150, 500, 999, (0, 0))])  # bought ones go last
def test_what_a_month_leaves(saved, bought, used, after):
    assert ai_quota.close_month(300, saved, bought, used) == after


def photos(e, n, months_ago=0):
    e.sql("""insert into listings(tenant_id, image, image_mime, created_at) select %s, ''::bytea, 'image/png',
             date_trunc('month', now() at time zone 'Asia/Kuala_Lumpur') at time zone 'Asia/Kuala_Lumpur' - %s * interval '1 month' + interval '1 second' from generate_series(1, %s)""", (tid(e), months_ago, n))


def left(e):
    p = e.c.get("/api/ai/usage", headers=e.O).json()["photos"]
    return p["limit"], p["saved"], p["bought"]


def test_photos_use_the_month_then_the_saved_then_the_bought(env, monkeypatch):
    e, t = env, tid(env)
    monkeypatch.setitem(lic.PLANS["starter"], "photos_month", 10)
    e.sql("delete from listings")
    licensed(monkeypatch, "starter")
    assert left(e) == (10, 0, 0), "nothing is saved in the first month"
    e.sql("update photo_credit set month = (month - interval '2 months')::date")  # that month and the next one pass
    photos(e, 3, 2)
    photos(e, 8, 1)
    assert left(e) == (15, 5, 0)                                                   # 7 left, 5 kept; then 2 more left, 5 kept
    with db.tx(tenant=db.ALL_TENANTS) as c:
        ai_quota.add_photos(c, t, 4)
    assert left(e) == (19, 5, 4)
    photos(e, 12)
    assert left(e) == (19, 3, 4)
    photos(e, 6)
    assert left(e) == (19, 0, 1)
    with db.tx(tenant=db.ALL_TENANTS) as c:
        ai_quota.check(c, t, "photos")
    photos(e, 1)
    with db.tx(tenant=db.ALL_TENANTS) as c, pytest.raises(ApiError) as x:
        ai_quota.check(c, t, "photos")
    assert x.value.code == "ai_limit"


def test_a_smaller_plan_does_not_eat_what_was_bought(env, monkeypatch):
    e, t = env, tid(env)
    monkeypatch.setitem(lic.PLANS["starter"], "photos_month", 2)
    monkeypatch.setitem(lic.PLANS["pro"], "photos_month", 20)
    e.sql("delete from listings")
    licensed(monkeypatch, "pro")
    with db.tx(tenant=db.ALL_TENANTS) as c:
        ai_quota.add_photos(c, t, 5)
    photos(e, 15)
    licensed(monkeypatch, "starter")
    assert left(e) == (25, 0, 5)
    e.sql("update photo_credit set month = (month - interval '1 month')::date")
    e.sql("update listings set created_at = created_at - interval '1 month'")
    assert left(e) == (8, 1, 5), "the next month: the new plan's number, half of it saved, everything bought still there"
