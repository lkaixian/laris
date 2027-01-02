"""Readiness history: weekly snapshots of the fixed readiness figures. Owner only, never edited, one per business per week, own business only."""
from datetime import date, timedelta

import psycopg
import pytest

from src import pipeline, scheduler, snapshots
from support.fixtures import env, pg_url  # noqa: F401

SNAP, HIST = "/api/insights/readiness/snapshot", "/api/insights/readiness/history"


def tid(e):
    return str(e.sql("select id from tenants order by name limit 1")[0]["id"])


def put_old(e, weeks_ago, score, replace=True):
    """A snapshot from an earlier week, through the same database function the app uses."""
    day = pipeline.today_my() - timedelta(weeks=weeks_ago)
    return e.sql("select readiness_snapshot_put(%s,%s,%s,5,10,%s::jsonb,90,80,70,%s) ok", (tid(e), day, score, '{"sst":"ok"}', replace))[0]["ok"]


def test_owner_saves_a_snapshot_that_matches_the_readiness_page(env):
    e = env
    assert e.c.post(SNAP, headers=e.S).status_code == 403 and e.c.get(HIST, headers=e.S).status_code == 403
    live = e.c.get("/api/insights/readiness", headers=e.O).json()
    r = e.c.post(SNAP, headers=e.O)
    assert r.status_code == 201
    s = r.json()
    assert (s["score"], s["done"], s["total"]) == (live["score"], live["done"], live["total"])
    assert s["checks"] == {c["key"]: c["state"] for c in live["checks"]}
    assert s["week_of"] == snapshots.week_of(pipeline.today_my()).isoformat() and date.fromisoformat(s["week_of"]).weekday() == 0
    assert e.c.get(HIST, headers=e.O).json() == [s]


def test_saving_again_in_the_same_week_replaces_only_that_weeks_row(env):
    e = env
    put_old(e, 2, 40)
    first = e.c.post(SNAP, headers=e.O).json()
    e.sql("update tenants set quote_payment_terms='30 days net' where id=%s", (tid(e),))
    second = e.c.post(SNAP, headers=e.O).json()
    rows = e.c.get(HIST, headers=e.O).json()
    assert len(rows) == 2 and rows[0]["score"] == 40 and rows[0]["on_time_pct"] == 80  # the older week is untouched
    assert rows[1] == second and second["score"] > first["score"] and second["checks"]["terms"] == "ok"
    assert [r["week_of"] for r in rows] == sorted(r["week_of"] for r in rows)


def test_a_snapshot_cannot_be_edited_or_deleted_by_the_app(env):
    e = env
    e.c.post(SNAP, headers=e.O)
    for q in ("update readiness_snapshots set score = 100", "delete from readiness_snapshots",
              "insert into readiness_snapshots(tenant_id, week_of, taken_on, score, done, total, checks) values (%s, '2020-01-06', '2020-01-06', 1, 1, 2, '{}')"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            e.sql(q, (tid(e),) if "%s" in q else ())
    assert len(e.c.get(HIST, headers=e.O).json()) == 1


def test_the_weekly_job_stores_one_snapshot_and_skips_the_rest_of_the_week(env):
    e = env
    assert e.sql("select count(*) n from readiness_snapshots")[0]["n"] == 0
    scheduler.run_once()
    rows = e.c.get(HIST, headers=e.O).json()
    assert len(rows) == 1
    e.sql("update tenants set quote_payment_terms='30 days net' where id=%s", (tid(e),))
    scheduler.run_once()  # the same week: nothing is done again, the stored row is left alone
    assert e.c.get(HIST, headers=e.O).json() == rows
    assert put_old(e, 0, 1, replace=False) is False  # the job's own call never replaces


def test_a_new_week_gets_a_new_row(env, monkeypatch):
    e = env
    scheduler.run_once()
    later = pipeline.today_my() + timedelta(weeks=1)  # not date.today(): in UTC that is still Sunday during the first hours of a Malaysian Monday
    monkeypatch.setattr(pipeline, "today_my", lambda: later)
    scheduler.run_once()
    assert len(e.c.get(HIST, headers=e.O).json()) == 2


def test_history_shows_only_this_business(env):
    e = env
    other = str(e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other Sdn Bhd','made_to_order',20) returning id")[0]["id"])
    e.sql("select readiness_snapshot_put(%s,current_date,99,9,10,'{}'::jsonb,null,null,null,true)", (other,))
    assert e.c.get(HIST, headers=e.O).json() == []
    e.c.post(SNAP, headers=e.O)
    assert [r["score"] for r in e.c.get(HIST, headers=e.O).json()] != [99]
