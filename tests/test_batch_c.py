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


def test_booking_takes_a_slot_once_and_shows_no_one_elses_details(env):
    from datetime import date, timedelta
    from test_rfq import other_tenant
    e = env
    on = e.c.put("/api/settings/booking", json={"enabled": True}, headers=e.O).json()
    base = f"/api/public/book/{on['path'].rsplit('/', 1)[1]}"
    when = f"{date.today() + timedelta(days=3)}T10:00"
    assert e.c.post("/api/booking/slots", json={"starts_at": when, "minutes": 30, "weeks": 2}, headers=e.S).json()["added"] == 2
    free = e.c.get(base).json()["slots"]
    assert len(free) == 2 and free[0]["starts_at"] and set(free[0]) == {"id", "starts_at", "minutes"}
    url = f"{base}/{free[0]['id']}"
    assert e.c.post(url, json={"name": "Aina"}).status_code == 422
    assert e.c.post(url, json={"name": "Aina", "phone": "012-3456789"}).status_code == 201
    assert e.c.post(url, json={"name": "Other", "phone": "012-0000000"}).status_code == 409
    r = e.c.get(base)
    assert len(r.json()["slots"]) == 1 and "Aina" not in r.text and "012-" not in r.text
    assert e.c.delete(f"/api/booking/slots/{free[1]['id']}", headers=other_tenant(e)).status_code == 404
    mine = e.c.get("/api/booking", headers=e.S).json()["slots"][0]
    assert mine["name"] == "Aina" and mine["phone"] == "012-3456789"
    assert e.c.put("/api/settings/booking", json={"enabled": False}, headers=e.O).status_code == 200
    assert e.c.get(base).status_code == 404


def test_review_request_goes_once_and_only_when_switched_on(env, monkeypatch):
    from src import db, scheduler
    from test_chain_delivery import link, mk_do, ready_hand, sign
    e = env
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    monkeypatch.setattr(scheduler, "followup_hours_ok", lambda now: True)
    tid = e.sql("select tenant_id from users where role='owner'")[0]["tenant_id"]

    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Review Cust", "contact": "tg:555"}, headers=e.S).json()["id"]

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.ask_reviews(c, tid, e.svc)

    def deliver(**kw):
        job = ready_hand(e)
        e.sql("update jobs set party_id=%s where id=%s", (cust, job))
        assert sign(e, link(e, mk_do(e, job)["id"]), **kw).status_code == 200
        return job

    deliver()
    assert run() == 0  # off by default
    body = {"enabled": True, "url": "https://g.page/r/shop/review"}
    assert e.c.put("/api/settings/review-request", json={"enabled": True}, headers=e.O).status_code == 422
    assert e.c.put("/api/settings/review-request", json=body, headers=e.O).status_code == 200
    assert run() == 0  # nothing signed before the switch went on is asked
    deliver()
    before = len(e.svc.sent)
    assert run() == 1 and run() == 0 and len(e.svc.sent) == before + 1 and body["url"] in e.svc.sent[-1][2]
    deliver()
    assert run() == 0  # a regular customer is asked once, not after every order
    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Second Cust", "email": "rev@example.test"}, headers=e.S).json()["id"]  # no Telegram: by email
    deliver(problems="scratched")
    assert run() == 0  # they reported a problem
    deliver()
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda *a, **k: mails.append(a) or True)
    assert run() == 1 and mails[0][0] == "rev@example.test" and body["url"] in mails[0][2] and len(e.svc.sent) == before + 1
    seen = e.c.get("/api/settings/review-request", headers=e.O).json()
    assert (seen["sent"], seen["missed"]) == (2, 0) and seen["last_at"] and "{u}" in seen["message"]


def test_points_are_earned_on_payment_reversed_and_never_overspent(env):
    import psycopg
    import pytest
    from test_chain_api import hand_job, pay, proforma
    e = env
    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Points Cust"}, headers=e.S).json()["id"]
    rules = {"enabled": True, "points_per_rm": 1, "rm_per_point": "0.05", "min_redeem": 100}
    assert e.c.put("/api/settings/loyalty", json=rules, headers=e.O).status_code == 200
    job = hand_job(e, "1000.00")
    e.sql("update jobs set party_id=%s where id=%s", (cust, job))
    assert proforma(e, job, deposit_pct=30).status_code == 201
    assert pay(e, job, "300.50", key="loyalty-key-1").status_code == 201
    url = f"/api/contacts/{cust}/loyalty"
    got = e.c.get(url, headers=e.S).json()
    assert got["balance"] == 300 and got["worth"] == "15.00"
    err = lambda r, code: r.json()["error"]["code"] == code
    assert err(e.c.post(url + "/redeem", json={"points": 50, "note": "x"}, headers=e.O), "below_minimum")
    assert err(e.c.post(url + "/redeem", json={"points": 301, "note": "x"}, headers=e.O), "not_enough")
    assert e.c.post(url + "/redeem", json={"points": 100, "note": "off next order"}, headers=e.O).json() == {"balance": 200, "worth": "5.00"}
    paid = e.sql("select id from payments where job_id=%s", (job,))[0]["id"]
    assert e.c.post(f"/api/payments/{paid}/reverse", json={"reason": "wrong amount"}, headers=e.O).status_code in (200, 201)
    assert e.c.get(url, headers=e.O).json()["balance"] == -100  # spent points of a reversed payment show as owed
    with pytest.raises(psycopg.Error):
        e.sql("delete from loyalty_moves")
    tok = token(e, f"/api/contacts/{cust}/account-link")
    assert e.c.get(f"/api/public/account/{tok}").json()["points"] == {"balance": -100, "worth": "0.00", "min_redeem": 100}


def test_shop_shows_only_opted_in_products_and_no_price(env):
    from test_rfq import JPEG, other_tenant
    e = env
    tid = e.sql("select tenant_id from users where role='owner'")[0]["tenant_id"]
    lid = e.sql("insert into listings(tenant_id,image,image_mime) values (%s,%s,'image/jpeg') returning id", (tid, JPEG))[0]["id"]
    ids = [e.sql("""insert into listing_items(listing_id,tenant_id,position,description,price,labels,sku,bbox,crop,status)
                    values (%s,%s,%s,%s,12.34,'["SECRETLABEL"]','SKU9','[0,0,1,1]',%s,'confirmed') returning id""", (lid, tid, n, d, JPEG))[0]["id"]
           for n, d in ((1, "Red mug"), (2, "Hidden mug"))]
    assert e.c.put(f"/api/catalog/items/{ids[0]}/shop", json={"shown": True}, headers=other_tenant(e)).status_code == 404
    assert e.c.put(f"/api/catalog/items/{ids[0]}/shop", json={"shown": True}, headers=e.O).status_code == 200
    on = e.c.put("/api/settings/shop", json={"enabled": True}, headers=e.O).json()
    slug = on["path"].rsplit("/", 1)[1]
    r = e.c.get(f"/api/public/shop/{slug}")
    assert [x["description"] for x in r.json()["items"]] == ["Red mug"] and r.json()["enquiry_url"] is None
    assert not any(w in r.text for w in ("12.34", "SECRETLABEL", "SKU9", "Hidden"))
    assert e.c.get(f"/api/public/shop/{slug}/image/{ids[0]}").content == JPEG
    assert e.c.get(f"/api/public/shop/{slug}/image/{ids[1]}").status_code == 404
    e.c.put("/api/settings/shop-page", json={"slug": "red-mugs", "show_logo": False, "colors": None, "blocks": []}, headers=e.O)
    assert e.c.get(f"/api/public/shop/red-mugs/image/{ids[0]}").content == JPEG  # the chosen address shows the pictures too
    assert e.c.get(f"/api/public/shop/red-mugs/image/{ids[1]}").status_code == 404
    e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O)
    url = e.c.get(f"/api/public/shop/{slug}").json()["enquiry_url"]
    assert "Red mug &lt;b&gt;" in e.c.get(url, params={"about": "Red mug <b>"}).text
    e.c.put("/api/settings/shop", json={"enabled": False}, headers=e.O)
    assert e.c.get(f"/api/public/shop/{slug}").status_code == 404 and e.c.get(f"/api/public/shop/{slug}/image/{ids[0]}").status_code == 404
    assert e.c.get(f"/api/public/shop/red-mugs/image/{ids[0]}").status_code == 404


def test_driver_route_keeps_the_hand_set_order(env, monkeypatch):
    from test_chain_delivery import mk_do, ready_hand
    from test_rfq import other_tenant
    e = env
    a, b = ready_hand(e, title="Sign A"), ready_hand(e, title="Sign B")
    mk_do(e, a), mk_do(e, b)
    stops = lambda h: [x["job_id"] for x in e.c.get("/api/route", headers=h).json()]
    assert stops(e.O) == [a, b]
    assert e.c.put("/api/route", json={"job_ids": [b, a]}, headers=e.O).status_code == 200 and stops(e.O) == [b, a]
    other = other_tenant(e)
    e.c.put("/api/route", json={"job_ids": [a, b]}, headers=other)
    assert stops(e.O) == [b, a] and stops(other) == []
    assert not any(w in e.c.get("/api/route", headers=e.O).text for w in ("total", "price", "cost"))


def test_documents_show_only_on_a_link_made_for_them(env):
    e = env
    job, _ = order(e)
    url = f"/api/jobs/{job}/track-link"
    plain = token(e, url)
    assert "documents" not in e.c.get(f"/api/public/order/{plain}").json()
    assert e.c.post(url + "?documents=true", headers=e.S).status_code == 403  # staff without record_payments cannot share money
    tok = e.c.post(url + "?documents=true", headers=e.O).json()["path"].rsplit("/", 1)[1]
    r = e.c.get(f"/api/public/order/{tok}").json()
    assert r["documents"][0]["kind"] == "quotation" and "balance" in r
    pdf = e.c.get(f"/api/public/order/{tok}/documents/{r['documents'][0]['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert e.c.get(f"/api/public/order/{tok}/documents/{job}/pdf").status_code == 404
