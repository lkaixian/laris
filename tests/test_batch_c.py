"""LARIS 2.0 batch C (customer-facing pages) over the API."""
from support.fixtures import env, pg_url  # noqa: F401
from test_batch_b import quote, status


def order(e, qty=10):
    """An accepted-quote order for the demo customer: (job id, quote id)."""
    e.stock_costs()
    doc = quote(e, qty)
    status(e, doc, "approved")
    return e.sql("insert into jobs(tenant_id, quote_id) select tenant_id, id from documents where id=%s returning id", (doc,))[0]["id"], doc


def token(e, url):
    r = e.c.post(url, headers=e.S)
    assert r.status_code == 201, r.text
    return r.json()["path"].rsplit("/", 1)[1]


def test_tracking_link_shows_the_order_and_nothing_internal(env):
    from test_rfq import other_tenant
    e = env
    job, _ = order(e)
    e.sql("update jobs set notes='SECRET NOTE' where id=%s", (job,))
    url = f"/api/jobs/{job}/track-link"
    assert e.c.post(url, headers=other_tenant(e)).status_code == 404
    old = token(e, url)
    tok = token(e, url)
    assert e.c.get(f"/api/public/order/{old}").status_code == 404  # a new link retires the old one
    assert e.c.post(f"/api/jobs/{job}/stages", json={"stages": [{"name": "Cutting", "needs_qc": True}]}, headers=e.O).status_code == 201
    r = e.c.get(f"/api/public/order/{tok}")
    assert r.status_code == 200 and r.json()["stages"] == [{"name": "Cutting", "status": "todo"}] and r.json()["lines"]
    assert not any(w in r.text for w in ("SECRET", "cost", "margin", "price", "total", "qc_"))
    from src.logsetup import mask_path
    assert tok not in mask_path(f"/api/public/order/{tok}")
    e.sql("update customer_links set expires_at = now() - interval '1 second'")
    assert e.c.get(f"/api/public/order/{tok}").status_code == 404
    tok = token(e, url)
    assert e.c.delete(url, headers=e.S).status_code == 200 and e.c.get(f"/api/public/order/{tok}").status_code == 404


def test_account_page_is_one_customers_and_reorder_makes_one_draft(env):
    e = env
    job, doc = order(e)
    pid = e.sql("select party_id from documents where id=%s", (doc,))[0]["party_id"]
    tok = token(e, f"/api/contacts/{pid}/account-link")
    r = e.c.get(f"/api/public/account/{tok}")
    assert r.status_code == 200 and [o["id"] for o in r.json()["orders"]] == [str(job)] and r.json()["invoices"] == []
    assert not any(w in r.text for w in ("cost", "margin", "unit_price"))
    other = e.c.post("/api/contacts", json={"role": "customer", "name": "Someone else"}, headers=e.S).json()["id"]
    theirs = token(e, f"/api/contacts/{other}/account-link")
    assert e.c.get(f"/api/public/account/{theirs}").json()["orders"] == []
    assert e.c.post(f"/api/public/account/{theirs}/orders/{job}/reorder", json={}).status_code == 404
    assert e.c.get(f"/api/public/order/{tok}").status_code == 404  # an account link is not an order link
    url = f"/api/public/account/{tok}/orders/{job}/reorder"
    assert e.c.post(url, json={}).status_code == 201 and e.c.post(url, json={}).status_code == 200
    draft, = e.c.get("/api/reorder-requests", headers=e.O).json()
    new = e.sql("select status, sent_at from documents where id=%s", (draft["id"],))[0]
    assert new == {"status": "draft", "sent_at": None} and e.svc.sent == [] and e.svc.outbox == []
    q = "select description, qty, unit_price from document_lines where document_id=%s order by line_no"
    assert e.sql(q, (draft["id"],)) == e.sql(q, (doc,))
    assert e.c.get(f"/api/public/account/{tok}").json()["orders"][0]["requested"]
