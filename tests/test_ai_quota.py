"""Monthly AI allowance per plan (src/ai_quota.py): counted from ai_calls and listings, enforced only on a licensed installation."""
from pathlib import Path

import pytest

from src import ai_quota, db
from src import license as lic
from src.errors import ApiError
from support.fixtures import env, pg_url  # noqa: F401
from test_api import WA_SECRET, wa_msg, wa_post


def licensed(monkeypatch, plan):
    monkeypatch.setattr(lic, "configured", lambda: True)
    monkeypatch.setattr(lic, "status", lambda conn, tid: {"enforced": True, "plan": plan, "read_only": False, "quiet": False})


def tid(e):
    return e.sql("select id from tenants limit 1")[0]["id"]


def calls(e, n, kind="enquiry"):
    e.sql("insert into ai_calls (tenant_id, kind, provider, ok, ms) select %s, %s, 'ilmu', true, 10 from generate_series(1, %s)", (tid(e), kind, n))


def test_plans_rise_with_the_tier():
    p = lic.PLANS
    assert p["starter"]["ai_month"] < p["standard"]["ai_month"] < p["pro"]["ai_month"]
    assert (p["starter"]["photos_month"], p["standard"]["photos_month"], p["pro"]["photos_month"]) == (300, 1200, 2700)
    assert [p[k]["voice_month"] for k in ("free", "starter", "standard", "pro")] == [20, 500, 1500, 3000]
    page = (Path(__file__).parent.parent / "web/src/Pricing.tsx").read_text(encoding="utf-8")
    for k in ("starter", "standard", "pro"):
        assert f"{k}: [{p[k]['ai_month']}, {p[k]['photos_month']}, {p[k]['voice_month']}]" in page, k
    assert f"voice({p['free']['voice_month']})," in page and f"= {{ starter: {p['starter']['tools_month']}, standard: {p['standard']['tools_month']}, pro: {p['pro']['tools_month']} }}" in page


def ogg(seconds, size=400):  # the last page of an Opus recording carries the number of samples, at 48 kHz
    return b"OggS" + bytes(24) + b"OpusHead" + bytes(size) + b"OggS\x00\x04" + (seconds * 48000).to_bytes(8, "little") + bytes(20)


def test_a_voice_note_is_measured_from_its_own_bytes():
    s = ai_quota.voice_seconds
    assert s(ogg(47)) == 47 and s(ogg(0, 160_000)) == 10  # a file that lies about its length counts by its size
    assert s(b"") == s(b"OggS") == s(b"OggS" + b"\xff" * 40) == 1 and s(b"ID3" + bytes(80_000)) == 10


def test_voice_minutes_are_counted_and_then_the_customer_is_asked_to_type(env, monkeypatch):
    e, told = env, []
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    monkeypatch.setattr("src.pipeline.ilmu.transcribe", lambda *a, **k: told.append("heard") or "ten small parts please")
    monkeypatch.setattr("src.push.notify", lambda t, event, **k: told.append(event))
    e.sql("update parties set contact='+60 11-1222 333' where role='customer'")
    licensed(monkeypatch, "starter")
    e.svc.media["M1"] = (ogg(90), "audio/ogg")
    n = iter(range(9))
    note = lambda: wa_post(e, wa_msg(id=f"wamid.voice{next(n)}", type="audio", audio={"id": "M1"}))
    use = lambda: e.c.get("/api/ai/usage", headers=e.O).json()["voice"]
    with monkeypatch.context() as broken:  # the enquiry fails afterwards and is rolled back: the seconds were spent all the same
        broken.setattr("src.pipeline.handle_enquiry", lambda *a, **k: 1 / 0)
        note()
    assert told.count("heard") == 1 and use() == {"used": 1, "limit": 500, "seconds": 90, "notes": 1}
    e.svc.media["M1"] = (ogg(301), "audio/ogg")
    note()
    assert told.count("heard") == 1 and "too long" in e.svc.sent[-1][2] and use()["notes"] == 1
    for n_s in (5, 15, 60):  # every second counts, nothing is rounded up
        e.svc.media["M1"] = (ogg(n_s), "audio/ogg")
        note()
    assert use() == {"used": 2, "limit": 500, "seconds": 170, "notes": 4}
    told.clear()
    e.sql("insert into usage_events (tenant_id, kind, seconds, at) values (%s, 'voice', 90000, now() - interval '40 days'), (%s, 'voice', 29830, now())", (tid(e), tid(e)))
    e.svc.media["M1"] = (ogg(5), "audio/ogg")
    note(), note()
    assert use()["seconds"] == 30000 and told.count("heard") == 0 and told.count("voice_full") == 1 and "type your request" in e.svc.sent[-1][2]
    licensed(monkeypatch, "standard")
    note()
    assert told.count("heard") == 1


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


def test_enterprise_has_no_limit_on_lookups_but_one_on_messages(env, monkeypatch):
    licensed(monkeypatch, "enterprise")
    u = env.c.get("/api/ai/usage", headers=env.O).json()
    assert u["tools"]["limit"] is None and u["ai"]["limit"] == lic.PLANS["enterprise"]["ai_month"]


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
    assert u["tools"] == {"used": 1, "limit": 2000} and u["ai"] == {"used": 800, "limit": 800}  # a number of its own, and counted apart
    calls(e, 1999, "mcp")
    r = call(e, key, "tools/call", {"name": "search", "arguments": {"query": "filament"}}).json()
    assert r["error"]["code"] == -32000 and "AI tool lookups allowance on your plan (2000)" in r["error"]["message"]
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
