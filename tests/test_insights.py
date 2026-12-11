"""The Performance page's figures over the API (src/api/insights.py), against a real (PGlite) database."""
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job


def test_staff_performance_counts_done_on_time_and_overdue(env):
    e = env
    uid = e.c.get("/api/me", headers=e.S).json()["id"]
    a, b = hand_job(e, "10.00", title="A"), hand_job(e, "10.00", title="B")
    e.sql("update jobs set assignee_id=%s, status='done', done_at=now(), due_on=current_date + 1 where id=%s", (uid, a))
    e.sql("update jobs set assignee_id=%s, due_on=current_date - 3 where id=%s", (uid, b))
    me = next(p for p in e.c.get("/api/insights/staff", headers=e.O).json()["people"] if p["id"] == uid)
    assert (me["done"], me["on_time"], me["open"], me["overdue"]) == (1, 1, 1, 1)
    err(e.c.get("/api/insights/staff", headers=e.S), 403, "owner_only")
