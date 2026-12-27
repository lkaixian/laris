"""Every business has its own clock (tenants.time_zone, src/db.py zone): its today, opening hours and due dates. LARIS's own promises keep Malaysian time."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import psycopg
import pytest

from src import db, pipeline, scheduler, worktime
from src.api import webhooks
from support.fixtures import env, pg_url, real_today  # noqa: F401

EAST, WEST = "Pacific/Kiritimati", "Pacific/Pago_Pago"  # 25 hours apart: never the same day


def day(name):
    return datetime.now(ZoneInfo(name)).date()


@pytest.fixture
def e(env, monkeypatch):
    monkeypatch.setattr(pipeline, "today_my", real_today)  # the other tests keep one date for the whole run
    return env


def choose(e, name, who=None):
    return e.c.post("/api/settings", json={"time_zone": name}, headers=who or e.O)


def test_only_real_places_and_only_the_owner(e):
    for bad in ("Mars/Base", "UTC", "Etc/GMT+8", "localtime", "../x", ""):
        assert choose(e, bad).status_code == 422, bad
    assert choose(e, EAST, e.S).status_code == 403
    assert "time_zone" not in e.c.get("/api/me", headers=e.O).json()["org"]  # Malaysia: nothing to say
    assert choose(e, EAST).json()["time_zone"] == EAST
    assert e.c.get("/api/me", headers=e.S).json()["org"]["time_zone"] == EAST
    assert choose(e, None).json()["time_zone"] == "Asia/Kuala_Lumpur"


def test_today_is_the_business_s_own(e):
    for name in (EAST, WEST, EAST):
        choose(e, name)
        assert e.c.get("/api/stock", headers=e.O).json()["today"] == day(name).isoformat()
        assert db.tz() is db.HOME  # nothing of the last request stays behind


def test_a_quote_ends_with_the_day_of_the_business(e, pg_url):
    tid = e.sql("select tenant_id t from users where id=%s", (e.owner,))[0]["t"]
    q = e.sql("select id from documents where direction='out' and tenant_id=%s limit 1", (tid,))[0]["id"]

    def ends(name):
        with psycopg.connect(pg_url, autocommit=True) as c:  # as the owner of the database, past the rules about what a quote may become
            c.execute("set session_replication_role = replica")
            c.execute("update documents set status='sent', valid_until=%s where id=%s", (day(EAST) - timedelta(days=1), q))
        e.sql("update tenants set time_zone=%s where id=%s", (name, tid))
        scheduler.run_once()
        return e.sql("select status::text s from documents where id=%s", (q,))[0]["s"]
    assert ends(WEST) == "sent" and ends(EAST) == "expired"


def test_the_database_uses_the_same_day(e):
    tid = e.sql("select tenant_id t from users where id=%s", (e.owner,))[0]["t"]
    got = lambda c: c.execute("select current_date d, (now() at time zone current_setting('TimeZone'))::date n").fetchone()  # noqa: E731
    e.sql("update tenants set time_zone=%s where id=%s", (WEST, tid))
    with db.tx(tenant=tid) as c:
        assert set(got(c).values()) == {day(WEST)} and pipeline.today_my() == day(WEST)
    with db.tx(tenant=db.ALL_TENANTS) as c:  # LARIS's own work
        assert set(got(c).values()) == {day("Asia/Kuala_Lumpur")} and db.tz() is db.HOME


def test_opening_hours_follow_the_clock_there(e, monkeypatch):
    tid = e.sql("select tenant_id t from users where id=%s", (e.owner,))[0]["t"]
    e.sql("update tenants set time_zone='Europe/London' where id=%s", (tid,))
    cfg = {"after_hours": {"enabled": True, "message": "", "week": worktime.week_of("09:00", "17:00", range(1, 8)), "holidays": []}}
    for utc_hour, shut in ((10, False), (20, True)):  # 10:00 in London is 18:00 in Malaysia
        with db.tx(tenant=tid):
            monkeypatch.setattr(webhooks, "_now", lambda h=utc_hour: datetime(2027, 1, 13, h, tzinfo=timezone.utc).astimezone(db.tz()))
            assert bool(webhooks._closed(cfg, "en")) == shut


def test_the_night_the_clock_jumps(e):
    week = {"week": worktime.week_of("00:00", "06:00", [7]), "holidays": [], "zone": ZoneInfo("America/New_York")}
    at = lambda d: datetime(2027, 3, d, tzinfo=timezone.utc)  # noqa: E731
    assert worktime.minutes(at(6), at(9), week) == 360 and worktime.minutes(at(13), at(16), week) == 300  # 14 March 2027 has 23 hours


def test_laris_itself_keeps_malaysian_time(e):
    choose(e, WEST)
    assert e.c.get("/api/ticket-desk").json()["hours"]["open"] == "09:00"
    assert worktime.is_open(datetime(2027, 1, 13, 2, tzinfo=timezone.utc), worktime.SUPPORT)  # Wednesday, 10:00 in Malaysia
