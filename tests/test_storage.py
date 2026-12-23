"""Database and storage: what one business uses is measured from its own rows only, the limit follows the plan, and only the owner sees it."""
import os

import psycopg
import pytest

from src import db, license as lic
from src.api import storage
from support.fixtures import env, pg_url  # noqa: F401
from test_ai_quota import licensed


@pytest.fixture(autouse=True)
def fresh():
    storage._SEEN.clear()


def look(e):
    storage._SEEN.clear()
    r = e.c.get("/api/storage", headers=e.O)
    assert r.status_code == 200, r.text
    return r.json()


def test_owner_only_and_the_plans(env, monkeypatch):
    e = env
    assert e.c.get("/api/storage", headers=e.S).status_code == 403
    a = look(e)
    assert a["limit"] is None and a["used"] == sum(a["parts"].values()) > 0 and a["rows"] > 0 and a["answer_ms"] >= 0
    assert [lic.PLANS[p]["storage_mb"] for p in ("free", "starter", "standard", "pro", "enterprise")] == [100, 1024, 3072, 5120, None]
    licensed(monkeypatch, "standard")
    assert look(e)["limit"] == 3 * 1024 ** 3


def test_only_this_business_is_counted(env):
    e, size = env, 102_400
    before = look(e)["parts"]
    mine = e.sql("select id from tenants limit 1")[0]["id"]
    with db.tx("owner", "", db.ALL_TENANTS) as c:
        other = db.create_tenant(c, "SAMPLE other shop", "made_to_order")

    def file(t):
        e.sql("insert into doc_templates(tenant_id, stage, filename, content, sha256) values (%s, 'invoice', 'SAMPLE.docx', %s, %s)", (t, os.urandom(size), "0" * 64))
    file(other)
    assert look(e)["parts"] == before, "another business's rows were counted"
    file(mine)
    now = look(e)["parts"]
    assert size <= now["files"] - before["files"] < size + 100


def test_rows_told_apart_only_by_row_security_are_left_out_without_it(env):
    """As a login that skips row level security (development) lines and messages of every business would be counted, so they are not counted at all."""
    e = env
    a = look(e)["rows"]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=psycopg.rows.dict_row, prepare_threshold=None) as c:
        assert db.rls_status(c)[0]
        assert 0 < storage.measure(c, c.execute("select id from tenants limit 1").fetchone()["id"])["rows"] < a
