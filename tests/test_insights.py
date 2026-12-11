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


def test_health_score(env):
    from decimal import Decimal as D
    from src.insights import health_score
    r = health_score(outstanding=D("100"), overdue=D("25"), done_with_due=4, on_time=2, quotes_sent=0, quotes_won=0, sales=D("300"), sales_before=D("200"))
    assert r == {"score": 75, "parts": {"collections": 75, "on_time": 50, "quotes_won": None, "sales_trend": 100}}
    e = env
    hand_job(e, "50.00")
    assert "score" in e.c.get("/api/insights/health", headers=e.O).json()
    err(e.c.get("/api/insights/health", headers=e.S), 403, "permission_required")
