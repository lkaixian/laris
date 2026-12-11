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
