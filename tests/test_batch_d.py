"""LARIS 2.0 batch D over the API."""
from datetime import date, timedelta
from decimal import Decimal as D

from support.fixtures import env, pg_url  # noqa: F401
from test_batch_c import order


def party_of(e, doc):
    return e.sql("select party_id from documents where id=%s", (doc,))[0]["party_id"]


def test_credit_limit_holds_the_order_until_the_owner_releases_it(env):
    from test_rfq import other_tenant
    e = env
    job, doc = order(e)
    url = f"/api/contacts/{party_of(e, doc)}/credit"
    assert e.c.put(url, json={"credit_limit": "1.00", "payment_terms_days": 14}, headers=e.S).status_code == 403
    assert e.c.put(url, json={"credit_limit": "1.00"}, headers=other_tenant(e)).status_code == 404
    assert e.c.put(url, json={"credit_limit": "1.00", "payment_terms_days": 14}, headers=e.O).status_code == 200
    assert D(e.c.get(url, headers=e.O).json()["owed"]) > 1
    assert e.c.get(f"/api/jobs/{job}/credit", headers=e.O).json()["held"]
    r = e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "credit_hold"
    assert e.c.post(f"/api/jobs/{job}/delivery-orders", json={}, headers=e.O).json()["error"]["code"] == "credit_hold"
    assert e.c.post(f"/api/jobs/{job}/credit-release", headers=e.O).status_code == 200
    assert e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=e.O).status_code == 200
    inv = e.c.post(f"/api/jobs/{job}/invoice", json={"override_reason": "collected at the counter"}, headers=e.O)
    assert inv.status_code == 201, inv.text
    assert e.sql("select extra->>'due_on' d from deal_docs where kind='invoice'")[0]["d"] > str(date.today() + timedelta(days=12))


def test_recurring_invoice_is_raised_once_a_period_and_sends_nothing(env):
    from src import db, scheduler
    e = env
    _, doc = order(e)
    body = {"party_id": str(party_of(e, doc)), "title": "Monthly upkeep", "amount": "250.00", "next_on": str(date.today())}
    assert e.c.post("/api/recurring", json=body, headers=e.S).status_code == 403
    rid = e.c.post("/api/recurring", json=body, headers=e.O).json()["id"]
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    run = lambda: scheduler.recurring(c, tid)
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert run() == 0  # not automatic until the owner says so
    assert e.c.post(f"/api/recurring/{rid}", json={"auto": True}, headers=e.O).status_code == 200
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert run() == 1 and run() == 0
    inv = e.sql("select d.total, j.recurring_on from deal_docs d join jobs j on j.id=d.job_id where d.kind='invoice'")
    assert [x["total"] for x in inv] == [D("250.00")] and e.svc.sent == [] and e.svc.outbox == []
    assert e.c.post(f"/api/recurring/{rid}/run", headers=e.O).json()["error"]["code"] == "not_due"
