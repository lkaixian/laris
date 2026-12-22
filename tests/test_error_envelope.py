"""Every error is the same JSON envelope, and one that is worth asking again says when (a curl script, the web, desktop and phone apps all read it)."""
import psycopg

from support.fixtures import env, pg_url  # noqa: F401

from src import app as appmod


def test_a_busy_or_down_answer_says_it_can_be_retried_and_when(env):
    r = appmod._err(503, "db_unavailable", "x")
    body = r.body.decode()
    assert r.headers["retry-after"] == "10" and '"retryable":true' in body.replace(" ", "") and '"retry_after":10' in body.replace(" ", "")
    assert appmod._err(429, "too_many_attempts", "x").headers["retry-after"] == "60"


def test_a_refused_request_is_not_marked_retryable(env):
    r = appmod._err(422, "invalid_request", "x")
    assert "retry-after" not in r.headers and '"retryable":false' in r.body.decode().replace(" ", "")


def test_an_unknown_api_path_and_a_database_outage_answer_in_json(env, monkeypatch):
    r = env.c.get("/api/nope-not-here")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found" and r.json()["error"]["retryable"] is False and r.headers["x-request-id"]

    def boom(*a, **k):
        raise psycopg.OperationalError("down")
    monkeypatch.setattr(appmod.db, "tx", boom)
    r = env.c.get("/ready")
    assert r.status_code == 503
