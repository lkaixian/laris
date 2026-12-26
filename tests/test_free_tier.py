"""Free plan (LARIS 2.0 priority 7): with FREE_TIER=1 a business with no licence runs free (1 user, 20 quotes sent a month, a small AI allowance) instead of
read-only. Off by default. A paid licence has no quote limit; an expired one is never downgraded to free."""
import time

import pytest

from src import license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import DAY, activate, fresh, on, status, token, verified_owner  # noqa: F401
from test_quotes import approved, send


@pytest.fixture
def free(on, monkeypatch):
    monkeypatch.setenv("FREE_TIER", "1")
    return on


def test_plans_list_the_free_plan_with_its_limit(env):
    plans = {p["key"]: p for p in env.c.get("/api/license/plans").json()["plans"]}
    assert [p["price"] for p in env.c.get("/api/license/plans", headers={"Accept-Language": "ms"}).json()["plans"]][0] == "Percuma"
    assert plans["free"] == {"key": "free", "name": "Free", "seats": 1, "quotes_month": 20, "price": "Free"}
    assert plans["pro"]["quotes_month"] is None and plans["pro"]["price"] == "RM 499 / month"


def test_the_numbers_are_the_requirement(env):
    assert lic.PLANS["free"]["quotes_month"] == 20 and lic.PLANS["free"]["seats"] == 1
    assert all(p["quotes_month"] is None for k, p in lic.PLANS.items() if k != "free")


def test_off_by_default_an_enforced_business_with_no_licence_is_still_read_only(env, on):
    e = env
    s = status(e)
    assert s["status"] == "missing" and s["read_only"] is True and s["plan"] is None and s["quotes"]["limit"] is None


def test_unenforced_installations_have_no_limit_at_all(env, monkeypatch):
    monkeypatch.setenv("FREE_TIER", "1")                       # no licence key configured: nothing is enforced, so nothing is limited
    q = status(env)["quotes"]
    assert q["limit"] is None and q["plan"] is None


def test_with_the_flag_a_business_without_a_licence_is_free_and_can_work(env, free):
    e = env
    s = status(e)
    assert s["status"] == "free" and s["plan"] == "free" and s["seats"] == 1 and s["read_only"] is False and s["days_left"] is None
    seeded = e.sql("select count(*) n from documents where direction='out' and sent_at >= date_trunc('month', now())")[0]["n"]    # the demo data already has quotes sent this month
    assert s["quotes"]["limit"] == 20 and s["quotes"]["used"] == seeded and s["quotes"]["plan"] == "free"
    assert e.c.post("/api/jobs", json={"title": "Writes work on the free plan", "amount": "10.00"}, headers=e.O).status_code == 201
    from src import ai_quota
    from src import db
    with db.tx("owner", e.owner, tenant=db.ALL_TENANTS) as c:
        tid = c.execute("select id from tenants").fetchone()["id"]
        u = ai_quota.usage(c, tid)
    assert u["limited"] and u["ai"]["limit"] == 100 and u["photos"]["limit"] == 10


def test_the_free_plan_stops_at_its_quotes_then_a_paid_licence_lifts_it(env, free, monkeypatch):
    e = env
    base = e.sql("select count(*) n from documents where direction='out' and sent_at >= date_trunc('month', now())")[0]["n"]
    monkeypatch.setitem(lic.PLANS["free"], "quotes_month", base + 2)      # two more than the demo data already sent keeps the test short; the real number is checked above
    lic.invalidate()
    d = [approved(e, email=f"c{i}@shop.test") for i in range(4)]
    assert send(e, d[0]).status_code == 200 and send(e, d[1]).status_code == 200
    assert status(e)["quotes"]["used"] == base + 2
    r = send(e, d[2])
    assert r.status_code == 402 and r.json()["error"]["code"] == "quote_limit" and f"Free plan includes {base + 2} quotes" in r.json()["error"]["message"]
    assert e.sql("select status from documents where id=%s", (d[2],))[0]["status"] == "approved"              # nothing was sent, nothing moved
    t = e.c.post(f"/api/documents/{d[2]}/transition", json={"to": "sent"}, headers=e.O)                       # the other way to send is gated too
    assert t.status_code == 402 and t.json()["error"]["code"] == "quote_limit"
    assert send(e, d[0]).status_code == 200                                                                   # a resend of a sent quote is free
    verified_owner(e)
    assert activate(e, token(plan="standard")).status_code == 200
    assert status(e)["status"] == "active" and status(e)["quotes"]["limit"] is None
    assert send(e, d[2]).status_code == 200 and send(e, d[3]).status_code == 200


def test_an_expired_paid_licence_is_not_downgraded_to_free(env, free):
    e = env
    e.sql("update tenants set license_token=%s", (token(days=1, now=int(time.time()) - 3 * DAY),))
    lic.invalidate()
    s = status(e)
    assert s["status"] == "expired" and s["read_only"] is True and s["plan"] != "free"


def test_the_free_plan_has_one_seat(env, free):
    e = env
    e.sql("update users set active=false where role='staff'")                    # one active user: the owner
    verified_owner(e)
    r = e.c.post("/api/invites", json={"email": "new@shop.test", "role": "staff"}, headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "seat_limit"
