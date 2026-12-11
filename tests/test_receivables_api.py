"""Receivables over the API against a real (PGlite) database: the aging report from invoices and payments, the reminder ladder sent once per level,
who may read or send, the owner's automatic switch, the scheduler, and tenant isolation."""
from datetime import timedelta

from src import pipeline, scheduler
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job, pay
from test_roles import member, role  # noqa: F401

TODAY = pipeline.today_my()


def invoiced(e, amount="1000.00", due_in=10, customer="Ali Hardware", contact="tg:555001", channel="telegram", title="Sign"):
    """A hand-made order for `customer` with a Telegram chat on file, and its invoice due in `due_in` days."""
    j = hand_job(e, amount, title=title)
    p = e.sql("insert into parties(tenant_id, role, name, contact) select tenant_id, 'customer', %s, %s from jobs where id=%s returning id", (customer, contact, j))[0]["id"]
    e.sql("update jobs set party_id=%s where id=%s", (p, j))
    r = e.c.post(f"/api/jobs/{j}/invoice", json={"due_on": str(TODAY + timedelta(days=due_in)), "override_reason": "tested before delivery"}, headers=e.O)
    assert r.status_code == 201, r.text
    return j, r.json()["id"]


def later(monkeypatch, days):
    monkeypatch.setattr(pipeline, "today_my", lambda: TODAY + timedelta(days=days))


def aging(e, who=None):
    r = e.c.get("/api/receivables/aging", headers=who or e.O)
    assert r.status_code == 200, r.text
    return r.json()


def test_aging_buckets_follow_the_clock_and_payments(env, monkeypatch):
    e = env
    j1, _ = invoiced(e, "1000.00", due_in=10, customer="Ali", title="A")
    j2, _ = invoiced(e, "500.00", due_in=1, customer="Bee", title="B")
    a = aging(e)
    assert a["totals"]["current"] == "1500.00" and a["outstanding"] == "1500.00" and a["overdue"] == "0.00"
    later(monkeypatch, 40)                                     # Ali is 30 days late, Bee 39
    a = aging(e)
    assert a["totals"]["1-30"] == "1000.00" and a["totals"]["31-60"] == "500.00" and a["overdue"] == "1500.00"
    assert [c["customer"] for c in a["customers"]] == ["Ali", "Bee"]
    assert pay(e, j1, "400.00", purpose="balance", paid_on=str(TODAY)).status_code == 201
    a = aging(e)
    assert a["totals"]["1-30"] == "600.00" and a["outstanding"] == "1100.00"
    assert pay(e, j2, "500.00", purpose="balance", paid_on=str(TODAY)).status_code == 201     # paid in full: leaves the report
    assert [i["invoice_no"] for i in aging(e)["invoices"]] != [] and len(aging(e)["invoices"]) == 1


def test_void_invoices_and_orders_without_a_total_are_not_counted(env):
    e = env
    j, inv = invoiced(e)
    assert e.c.post(f"/api/deal-docs/{inv}/void", json={"reason": "wrong customer"}, headers=e.O).status_code == 200
    assert aging(e)["outstanding"] == "0.00" and aging(e)["invoices"] == []


def test_csv_download(env):
    e = env
    invoiced(e, "250.00")
    r = e.c.get("/api/receivables/aging.csv", headers=e.O)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "aging-report.csv" in r.headers["content-disposition"]
    assert "Total outstanding,,,,,250.00" in r.text and "Ali Hardware" in r.text


def test_reminders_are_sent_once_per_level_and_logged(env, monkeypatch):
    e = env
    j, inv = invoiced(e, "1000.00", due_in=2)
    dry = e.c.post("/api/receivables/reminders/run", json={"dry_run": True}, headers=e.O).json()
    assert dry["dry_run"] and [x["status"] for x in dry["reminders"]] == ["would_send"] and e.svc.sent == []      # within 3 days of the due date: level 1
    r = e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]
    assert [(x["level"], x["status"]) for x in r] == [(1, "sent")]
    ch, to, text = e.svc.sent[-1]
    assert ch == "telegram" and to == "555001" and "Ali Hardware" in text and "1,000.00" in text
    assert e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"] == []                    # level 1 is never sent twice
    later(monkeypatch, 9)                                      # 7 days overdue: level 2
    assert [(x["level"], x["status"]) for x in e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]] == [(2, "sent")]
    assert len(e.svc.sent) == 2
    log = e.c.get(f"/api/jobs/{j}/reminders", headers=e.O).json()
    assert [(x["level"], x["status"], x["source"]) for x in log] == [(1, "sent", "manual"), (2, "sent", "manual")]
    assert any("payment reminders run: 1 sent" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())


def test_a_paid_invoice_gets_no_reminder_and_a_customer_without_a_chat_is_skipped(env, monkeypatch):
    e = env
    j, _ = invoiced(e, "300.00", due_in=1)
    assert pay(e, j, "300.00", purpose="balance", paid_on=str(TODAY)).status_code == 201
    j2, _ = invoiced(e, "100.00", due_in=1, customer="NoChat", contact="", title="B")
    res = e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]
    assert [(x["customer"], x["status"]) for x in res] == [("NoChat", "skipped")] and e.svc.sent == []


def test_a_failed_send_is_logged_and_can_be_retried(env):
    e = env
    invoiced(e, "100.00", due_in=1)
    ok = e.svc.send

    def boom(*a, **k):
        raise RuntimeError("telegram is down")
    e.svc.send = boom
    res = e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]
    assert res[0]["status"] == "failed" and "telegram is down" in res[0]["detail"]
    e.svc.send = ok
    res = e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]              # a manual run tries again
    assert res[0]["status"] == "sent"


def test_permissions(env):
    e = env
    invoiced(e)
    err(e.c.get("/api/receivables/aging", headers=e.S), 403, "permission_required")                 # staff cannot see what customers owe
    err(e.c.post("/api/receivables/reminders/run", headers=e.S), 403, "owner_only")
    err(e.c.put("/api/settings/payment-reminders", json={"enabled": True}, headers=e.S), 403, "owner_only")
    assert e.c.get("/api/receivables/aging", headers=e.O).status_code == 200


def test_the_scheduler_only_sends_when_the_owner_turned_it_on(env, monkeypatch):
    e = env
    tid = e.sql("select id from tenants")[0]["id"]
    invoiced(e, "100.00", due_in=1)
    assert e.c.get("/api/settings/payment-reminders", headers=e.O).json()["enabled"] is False
    from src import db
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert scheduler.remind_payments(c, tid, e.svc) == 0 and e.svc.sent == []                   # off by default
    assert e.c.put("/api/settings/payment-reminders", json={"enabled": True}, headers=e.O).json() == {"enabled": True}
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert scheduler.remind_payments(c, tid, e.svc) == 1 and len(e.svc.sent) == 1
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert scheduler.remind_payments(c, tid, e.svc) == 0                                         # not again
    assert e.sql("select source from payment_reminders")[0]["source"] == "scheduler"


def test_reminder_rows_cannot_be_edited_or_deleted_and_other_businesses_see_nothing(env):
    e = env
    j, _ = invoiced(e, "100.00", due_in=1)
    e.c.post("/api/receivables/reminders/run", headers=e.O)
    import psycopg
    import pytest
    for q in ("update payment_reminders set status='failed'", "delete from payment_reminders"):
        with pytest.raises(psycopg.Error):
            e.sql(q)
    from test_rfq import other_tenant
    other = other_tenant(e)
    assert e.c.get("/api/receivables/aging", headers=other).json()["invoices"] == []
    assert e.c.get(f"/api/jobs/{j}/reminders", headers=other).status_code == 404


def test_a_whatsapp_customer_is_reminded_on_whatsapp(env):
    from test_chain_api import quote_job
    e = env
    j = quote_job(e)
    q = e.sql("select quote_id from jobs where id=%s", (j,))[0]["quote_id"]
    eq = e.sql("insert into enquiries(tenant_id, party_id, channel) select tenant_id, party_id, 'whatsapp' from documents where id=%s returning id", (q,))[0]["id"]
    e.sql("update documents set enquiry_id=%s where id=%s", (eq, q))
    e.sql("update parties set contact='+60 12-345 6789' where id=(select party_id from documents where id=%s)", (q,))
    assert e.c.post(f"/api/jobs/{j}/invoice", json={"due_on": str(TODAY + timedelta(days=1)), "override_reason": "tested before delivery"}, headers=e.O).status_code == 201
    res = e.c.post("/api/receivables/reminders/run", headers=e.O).json()["reminders"]
    assert [x["status"] for x in res] == ["sent"] and e.svc.sent[-1][:2] == ("whatsapp", "60123456789")
