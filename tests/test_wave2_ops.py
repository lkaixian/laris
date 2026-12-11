"""LARIS 2.0 wave 2 operations records over the API, against a real (PGlite) database."""
from datetime import timedelta

from src import db, pipeline, scheduler
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def test_permit_renewal_reminders_once_per_threshold(env, monkeypatch):
    e = env
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda to, subject, *a, **k: mails.append((to, subject)) or True)
    e.sql("update users set email='owner@example.test', email_verified_at=now() where role='owner'")
    soon = str(pipeline.today_my() + timedelta(days=20))
    pid = e.c.post("/api/permits", json={"name": "Signboard permit", "expires_on": soon}, headers=e.O).json()["id"]
    err(e.c.get("/api/permits", headers=e.S), 403, "owner_only")
    tid = e.sql("select id from tenants")[0]["id"]

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.remind_permits(c, tid)
    assert run() == 1 and "Signboard permit" in mails[0][1]
    assert run() == 0
    assert e.c.delete(f"/api/permits/{pid}", headers=e.O).status_code == 200
    assert e.c.get("/api/permits", headers=e.O).json() == []


def test_daily_briefing_is_off_by_default_and_sent_once_a_day(env, monkeypatch):
    e = env
    tid = e.sql("select id from tenants")[0]["id"]
    monkeypatch.setenv("LARIS_HELPER_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("BRIEFING_HOUR", "0")
    e.sql("update users set channel_handle='tg:42' where role='owner'")

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.send_briefing(c, tid, e.svc)
    assert run() == 0 and e.svc.sent == []
    r = e.c.get("/api/settings/briefing", headers=e.O).json()
    assert r["enabled"] is False and r["linked"] and "Jobs overdue" in r["preview"]
    assert e.c.put("/api/settings/briefing", json={"enabled": True}, headers=e.O).status_code == 200
    assert run() == 1 and e.svc.sent[-1][:2] == ("telegram", "42")
    assert run() == 0
    err(e.c.get("/api/settings/briefing", headers=e.S), 403, "owner_only")
