"""Database connections are kept between requests, and nothing of one request reaches the next."""
import psycopg
import pytest

from src import db
from support.fixtures import env, pg_url  # noqa: F401


@pytest.fixture
def kept(env):
    db.reuse(True)
    yield env
    db.reuse(False)
    assert not db._idle


def pid(c):
    return id(c)


def test_the_same_connection_serves_the_next_request_with_nothing_left_over(kept):
    with db.tx("owner", "somebody", tenant=db.ALL_TENANTS) as c:
        first = pid(c)
        c.execute("select set_config('laris.tenant', '*', false), set_config('laris.role', 'owner', false)")  # for the whole session: the worst case
        c.execute("create temporary table left_behind (x int)")
        c.execute("set statement_timeout = '1s'")
    with db.tx() as c:  # names no tenant
        assert pid(c) == first
        assert c.execute("select count(*) as n from users").fetchone()["n"] == 0  # so it sees no tenant's rows
        assert c.execute("select current_setting('laris.role') r, current_setting('statement_timeout') s").fetchone() == {"r": "staff", "s": "1min"}
        assert c.execute("select to_regclass('pg_temp.left_behind') t").fetchone()["t"] is None


def test_a_failed_request_is_rolled_back_and_a_dead_connection_is_replaced(kept):
    e = kept
    with pytest.raises(RuntimeError), db.tx("owner", e.owner, tenant=db.ALL_TENANTS) as c:
        c.execute("update users set name='changed'")
        raise RuntimeError
    with pytest.raises(psycopg.Error), db.tx("owner", e.owner, tenant=db.ALL_TENANTS) as c:
        c.execute("select 1/0")
    assert e.sql("select count(*) as n from users where name='changed'")[0]["n"] == 0
    db._idle[-1][1].pgconn.finish()  # the database restarted
    assert e.c.get("/api/me", headers=e.O).status_code == 200
    assert e.c.get("/api/me", headers=e.S).json()["role"] == "staff"
    db._idle[-1] = (*db._idle[-1][:3], -1e9)  # unused for long: closed, not used
    old = db._idle[-1][1]
    assert e.c.get("/api/me", headers=e.O).status_code == 200 and old.closed
