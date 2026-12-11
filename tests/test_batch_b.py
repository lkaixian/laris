"""LARIS 2.0 batch B (stock, supplier portal, production) over the API, against a real (PGlite) database."""
from decimal import Decimal as D

from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def new_item(e, key="pla_black", uom="kg", **kw):
    r = e.c.post("/api/stock/items", json={"item_key": key, "name": key, "uom": uom, **kw}, headers=e.S)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def new_vendor(e, name="SAMPLE Vendor"):
    r = e.c.post("/api/contacts", json={"role": "supplier", "name": name}, headers=e.O)
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def stock(e, iid, headers=None):
    return next(x for x in e.c.get("/api/stock", headers=headers or e.O).json()["items"] if x["id"] == iid)


def test_reorder_suggestion_becomes_a_draft_po_once(env):
    from test_rfq import other_tenant
    e = env
    v = new_vendor(e)
    p = e.c.post("/api/products", json={"name": "PLA", "base_uom": "kg", "item_key": "pla_black"}, headers=e.O).json()["id"]
    r = e.c.put("/api/offers", json={"supplier_id": v, "product_id": p, "pack_label": "box", "pack_size": 5, "tiers": [[1, "200.00"], [4, "180.00"]], "lead_days": 3}, headers=e.O)
    assert r.status_code == 200, r.text
    iid = new_item(e, reorder_point=4, reorder_qty=12)
    s = stock(e, iid)["suggestion"]
    assert D(s["qty"]) == 12 and s["offer"]["packs"] == 3 and D(s["offer"]["pack_price"]) == 200
    assert stock(e, iid, e.S)["suggestion"]["offer"] is None  # staff see no supplier price
    url = f"/api/stock/items/{iid}/reorder"
    err(e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.S), 403, "owner_only")
    assert e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=other_tenant(e)).status_code == 404
    po = e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.O)
    assert po.status_code == 201, po.text
    d = e.c.get(f"/api/chain/{po.json()['id']}", headers=e.O).json()
    assert d["status"] == "draft" and D(d["total"]) == 600 and e.svc.outbox == [] and e.svc.sent == []
    err(e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.O), 409, "already_ordered")
    x = stock(e, iid)
    assert x["suggestion"] is None and x["open_po"]["doc_no"] == d["doc_no"] and x["open_po"]["expected_on"]


def move(e, iid, action, qty, status=200, **kw):
    r = e.c.post(f"/api/stock/items/{iid}/move", json={"action": action, "qty": qty, **kw}, headers=e.S)
    assert r.status_code == status, r.text
    return r.json()


def test_ledger_by_place_and_batch_never_goes_below_zero(env):
    import psycopg
    import pytest
    from test_rfq import other_tenant
    e = env
    iid = new_item(e)
    move(e, iid, "receive", "10", batch="A", expires_on="2027-01-31")
    move(e, iid, "receive", "5", batch="B")
    move(e, iid, "use", "11", 409, batch="A")
    move(e, iid, "use", "1", 409, batch="nope")
    place = e.c.post("/api/stock/locations", json={"name": "Workshop"}, headers=e.S).json()["id"]
    move(e, iid, "transfer", "4", batch="A", to_location_id=place)
    move(e, iid, "count", "2", batch="B")
    x = stock(e, iid)
    assert D(x["on_hand"]) == 12 and [(l["location"], l["batch"], D(l["qty"]), l["expires_on"]) for l in x["lots"]] == [
        ("Main store", "A", D(6), "2027-01-31"), ("Workshop", "A", D(4), "2027-01-31"), ("Main store", "B", D(2), None)]
    assert sum(D(m["qty"]) for m in e.c.get(f"/api/stock/items/{iid}/moves", headers=e.S).json()) == 12
    assert e.c.post(f"/api/stock/items/{iid}/move", json={"action": "use", "qty": 1, "batch": "A"}, headers=other_tenant(e)).status_code == 404
    with pytest.raises(psycopg.Error):
        e.sql("update stock_moves set qty = 99")


def test_goods_received_on_a_reorder_go_into_stock(env):
    e = env
    v = new_vendor(e)
    iid = new_item(e, reorder_point=5, reorder_qty=8)
    po = e.c.post(f"/api/stock/items/{iid}/reorder", json={"vendor_id": v, "qty": 8, "unit_price": "3.50"}, headers=e.O).json()["id"]
    for to in ("pending_approval", "sent"):
        assert e.c.post(f"/api/chain/{po}/transition", json={"to": to}, headers=e.O).status_code == 200
    r = e.c.post(f"/api/chain/{po}/receive", json={"lines": [{"no": 1, "qty": 3}]}, headers=e.S)
    assert r.status_code == 201, r.text
    x = stock(e, iid)
    assert D(x["on_hand"]) == 3 and x["lots"][0]["batch"] == r.json()["note"]["doc_no"] and x["open_po"]


def quote(e, qty=10):
    r = e.enquire([{"item_key": "print_part_small", "qty": qty}], headers=e.O)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def status(e, doc, to):
    r = e.c.post(f"/api/documents/{doc}/transition", json={"to": to}, headers=e.O)
    assert r.status_code == 200, r.text


def test_approving_a_quote_reserves_and_cancelling_releases(env):
    e = env
    e.stock_costs()
    iid = new_item(e, "pla_1kg_black")
    move(e, iid, "receive", "0.1")
    a, b = quote(e), quote(e)
    assert D(stock(e, iid)["reserved"]) == 0
    status(e, a, "approved")
    need = D(stock(e, iid)["reserved"])
    used = e.sql("select sum(l.qty * b.qty_consumed) n from document_lines l join line_cost_basis b on b.out_line_id=l.id join cost_items c on c.id=b.cost_item_id "
                 "where l.document_id=%s and c.item_key='pla_1kg_black'", (a,))[0]["n"]
    assert need == used.quantize(D("0.001")) and need > 0
    status(e, b, "approved")
    x = stock(e, iid)
    assert D(x["reserved"]) == 2 * need and D(x["available"]) == D("0.1") - 2 * need and D(x["on_hand"]) == D("0.1")
    status(e, a, "cancelled")
    assert D(stock(e, iid)["reserved"]) == need


def test_starting_the_job_takes_the_materials_once_oldest_first(env):
    e = env
    e.stock_costs()
    iid = new_item(e, "pla_1kg_black")
    box = new_item(e, "packaging_box", "pcs")
    move(e, iid, "receive", "0.3", batch="late", expires_on="2030-01-01")
    move(e, iid, "receive", "0.3", batch="soon", expires_on="2029-01-01")
    move(e, iid, "receive", "9", batch="old", expires_on="2020-01-01")
    doc = quote(e)  # 10 parts: 0.5 kg and 10 boxes, none of the boxes on the shelf
    status(e, doc, "approved")
    job = e.sql("insert into jobs(tenant_id, quote_id) select tenant_id, id from documents where id=%s returning id", (doc,))[0]["id"]
    for to in ("doing", "todo", "doing", "done"):
        r = e.c.post(f"/api/jobs/{job}", json={"status": to}, headers=e.O)
        assert r.status_code == 200, r.text
    x = stock(e, iid)
    assert D(x["reserved"]) == 0 and [(l["batch"], D(l["qty"])) for l in x["lots"]] == [("old", D(9)), ("late", D("0.1"))]
    assert D(stock(e, box)["on_hand"]) == 0
    got = {m["uom"]: (m["state"], D(m["qty"]), D(m["short"])) for m in e.c.get(f"/api/stock/jobs/{job}", headers=e.S).json()}
    assert got == {"kg": ("used", D("0.5"), D(0)), "pcs": ("used", D(10), D(10))}


def test_barcode_is_saved_unique_and_camera_allowed(env):
    e = env
    a, b = new_item(e, barcode="955000111"), new_item(e, "other", "pcs")
    assert stock(e, a)["barcode"] == "955000111"
    r = e.c.put(f"/api/stock/items/{b}", json={"name": "other", "barcode": "955000111"}, headers=e.S)
    assert r.status_code == 409, r.text
    assert "camera=(self)" in e.c.get("/health").headers["permissions-policy"]


def test_scorecard_comes_from_orders_deliveries_and_price_history(env):
    e = env
    v = new_vendor(e)
    p = e.c.post("/api/products", json={"name": "PLA", "base_uom": "kg", "item_key": "pla_black"}, headers=e.O).json()["id"]
    offer = {"supplier_id": v, "product_id": p, "tiers": [[1, "10.00"]], "lead_days": 2}
    oid = e.c.put("/api/offers", json=offer, headers=e.O).json()["id"]
    e.sql("insert into offer_history(tenant_id,offer_id,month,price_per_base) select tenant_id, id, (date_trunc('month', current_date) - interval '2 months')::date, 8 "
          "from supplier_offers where id=%s", (oid,))
    iid = new_item(e, reorder_point=5)
    for late in (False, True):
        po = e.c.post(f"/api/stock/items/{iid}/reorder", json={"vendor_id": v, "qty": 2}, headers=e.O).json()["id"]
        for to in ("pending_approval", "sent"):
            e.c.post(f"/api/chain/{po}/transition", json={"to": to}, headers=e.O)
        if late:
            e.sql("update chain_docs set expected_on = current_date - 3 where id=%s", (po,))
        url = f"/api/chain/{po}/receive"
        assert e.c.post(url, json={"lines": [{"no": 1, "qty": 2, "defective": 3}]}, headers=e.S).status_code == 422
        assert e.c.post(url, json={"lines": [{"no": 1, "qty": 2, "defective": 0 if late else "0.5"}]}, headers=e.S).status_code == 201
    assert D(stock(e, iid)["on_hand"]) == D("3.5")
    c = next(x for x in e.c.get("/api/suppliers/scorecards", headers=e.O).json() if x["id"] == v)
    assert (c["orders"], c["on_time"], c["on_time_pct"], c["lines"], c["defective_lines"], c["price_changes"], c["price_change_pct"]) == (2, 1, 50, 2, 1, 1, 25.0)
    err(e.c.get("/api/suppliers/scorecards", headers=e.S), 403, "permission_required")


def test_supplier_price_change_drafts_a_repriced_revision(env):
    e = env
    e.stock_costs()
    old = quote(e)
    assert e.c.get("/api/quotes/outdated", headers=e.O).json() == []
    err(e.c.post(f"/api/documents/{old}/reprice", headers=e.O), 409, "nothing_to_reprice")
    v = new_vendor(e)
    p = e.c.post("/api/products", json={"name": "PLA", "base_uom": "kg", "item_key": "pla_1kg_black"}, headers=e.O).json()["id"]
    oid = e.c.put("/api/offers", json={"supplier_id": v, "product_id": p, "tiers": [[1, "100.00"]]}, headers=e.O).json()["id"]
    assert e.c.post(f"/api/offers/{oid}/to-cost-book", headers=e.O).status_code == 200
    q = e.c.get("/api/quotes/outdated", headers=e.O).json()
    assert [x["quote_id"] for x in q] == [old]
    line = q[0]["lines"][0]
    assert D(line["new_price"]) > D(line["price"])
    err(e.c.get("/api/quotes/outdated", headers=e.S), 403, "permission_required")
    err(e.c.post(f"/api/documents/{old}/reprice", headers=e.S), 403, "owner_only")
    r = e.c.post(f"/api/documents/{old}/reprice", headers=e.O)
    assert r.status_code == 201, r.text
    new = e.c.get(f"/api/documents/{r.json()['id']}", headers=e.O).json()
    assert new["doc"]["status"] == "draft" and D(new["lines"][0]["unit_price"]) == D(line["new_price"])
    assert e.c.get(f"/api/documents/{old}", headers=e.O).json()["doc"]["status"] == "cancelled"
    assert e.c.get("/api/quotes/outdated", headers=e.O).json() == [] and e.svc.sent == [] and e.svc.outbox == []


def test_supplier_portal_shows_only_their_own_and_changes_nothing_without_the_owner(env):
    from src import logsetup
    from test_rfq import other_tenant
    e = env
    v, other = new_vendor(e), new_vendor(e, "SAMPLE Other Vendor")
    p = e.c.post("/api/products", json={"name": "PLA", "base_uom": "kg", "item_key": "pla_black"}, headers=e.O).json()["id"]
    oid = e.c.put("/api/offers", json={"supplier_id": v, "product_id": p, "tiers": [[1, "50.00"]]}, headers=e.O).json()["id"]
    theirs = e.c.put("/api/offers", json={"supplier_id": other, "product_id": p, "tiers": [[1, "31.37"]]}, headers=e.O).json()["id"]
    iid = new_item(e)
    po = e.c.post(f"/api/stock/items/{iid}/reorder", json={"vendor_id": v, "qty": 2}, headers=e.O).json()["id"]
    link = f"/api/suppliers/{v}/portal-link"
    err(e.c.post(link, headers=e.S), 403, "owner_only")
    assert e.c.post(link, headers=other_tenant(e)).status_code == 404
    tok = e.c.post(link, headers=e.O).json()["path"].rsplit("/", 1)[1]
    url = f"/api/public/supplier/{tok}"
    assert e.sql("select token_hash from supplier_links")[0]["token_hash"] != tok
    assert tok not in logsetup.mask_path(url + "/prices")
    assert e.c.get(url).json()["orders"] == []  # still a draft
    err(e.c.post(f"{url}/orders/{po}/confirm", json={}), 404, "not_found")
    for to in ("pending_approval", "sent"):
        e.c.post(f"/api/chain/{po}/transition", json={"to": to}, headers=e.O)
    r = e.c.get(url)
    assert r.headers["cache-control"] == "no-store" and "31.37" not in r.text and "Other Vendor" not in r.text and "margin" not in r.text and "Reorder of" not in r.text
    assert [o["id"] for o in r.json()["orders"]] == [po] and [o["id"] for o in r.json()["offers"]] == [oid]
    assert e.c.post(f"{url}/orders/{po}/confirm", json={"delivery_date": "2020-01-01"}).status_code == 422
    day = e.sql("select (current_date + 3)::text d")[0]["d"]
    assert e.c.post(f"{url}/orders/{po}/confirm", json={"delivery_date": day, "note": "ok"}).status_code == 200
    d = e.c.get(f"/api/chain/{po}", headers=e.O).json()
    assert d["supplier_date"] == day and d["supplier_confirmed_at"]
    err(e.c.post(url + "/prices", json={"offer_id": theirs, "min_packs": 1, "price": "1"}), 404, "not_found")
    assert e.c.post(url + "/prices", json={"offer_id": oid, "min_packs": 1, "price": "1", "note": "x" * 5000}).status_code == 413
    for price in ("60", "55.50"):
        assert e.c.post(url + "/prices", json={"offer_id": oid, "min_packs": 1, "price": price}).status_code == 201
    stored = "select tiers->0->>'price' p from supplier_offers where id=%s"
    assert D(e.sql(stored, (oid,))[0]["p"]) == 50
    waiting = e.c.get("/api/portal-updates", headers=e.O).json()
    assert [(D(u["old_price"]), D(u["price"])) for u in waiting] == [(D(50), D("55.50"))]
    err(e.c.get("/api/portal-updates", headers=e.S), 403, "permission_required")
    err(e.c.post(f"/api/portal-updates/{waiting[0]['id']}/decide", json={"approve": True}, headers=e.S), 403, "owner_only")
    assert e.c.post(f"/api/portal-updates/{waiting[0]['id']}/decide", json={"approve": True}, headers=e.O).status_code == 200
    assert D(e.sql(stored, (oid,))[0]["p"]) == D("55.50")
    e.sql("update supplier_links set expires_at = now() - interval '1 second'")
    assert e.c.get(url).status_code == 404
    tok2 = e.c.post(link, headers=e.O).json()["path"].rsplit("/", 1)[1]
    assert e.c.get(f"/api/public/supplier/{tok2}").status_code == 200
    e.c.delete(link, headers=e.O)
    assert e.c.get(f"/api/public/supplier/{tok2}").status_code == 404
    assert [e.c.get("/api/public/supplier/nope").status_code for _ in range(70)][-1] == 429


def manual_job(e, title="SAMPLE sign"):
    r = e.c.post("/api/jobs", json={"title": title}, headers=e.O)
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def test_quality_check_holds_back_the_stages_after_it_and_the_job(env):
    from test_rfq import JPEG, other_tenant
    e = env
    job = manual_job(e)
    url = f"/api/jobs/{job}/stages"
    r = e.c.post(url, json={"stages": [{"name": "make"}, {"name": "check", "needs_qc": True}, {"name": "pack"}]}, headers=e.S)
    assert r.status_code == 201, r.text
    make, check, pack = (x["id"] for x in e.c.get(url, headers=e.S).json())
    assert e.c.post(f"/api/stages/{make}", data={"action": "done"}, headers=e.S).status_code == 200
    err(e.c.post(f"/api/stages/{pack}", data={"action": "start"}, headers=e.S), 409, "qc_pending")
    err(e.c.post(f"/api/jobs/{job}", json={"status": "done"}, headers=e.O), 409, "qc_pending")
    err(e.c.post(f"/api/stages/{check}", data={"action": "done"}, headers=e.S), 422, "qc_needed")
    bad = e.c.post(f"/api/stages/{check}", data={"action": "done", "qc_result": "pass"}, files={"photo": ("a.jpg", b"not a picture", "image/jpeg")}, headers=e.S)
    err(bad, 415, "unsupported_media")
    r = e.c.post(f"/api/stages/{check}", data={"action": "done", "qc_result": "fail", "note": "chipped"}, files={"photo": ("a.jpg", JPEG, "image/jpeg")}, headers=e.S)
    assert r.json() == {"status": "doing"}, r.text
    assert e.c.get(f"/api/stages/{check}/photo", headers=e.S).content == JPEG
    assert e.c.get(f"/api/stages/{check}/photo", headers=other_tenant(e)).status_code == 404
    assert e.c.post(f"/api/stages/{check}", data={"action": "done", "qc_result": "pass"}, headers=e.S).json() == {"status": "done"}
    err(e.c.delete(f"/api/stages/{make}", headers=e.S), 409, "started")
    assert e.c.post(f"/api/stages/{pack}", data={"action": "done"}, headers=e.S).status_code == 200
    assert e.c.post(f"/api/jobs/{job}", json={"status": "done"}, headers=e.O).status_code == 200


def test_a_day_cannot_be_booked_past_its_hours(env):
    from test_rfq import other_tenant
    e = env
    job = manual_job(e)
    r = e.c.post("/api/capacity/resources", json={"name": "Printer 1", "kind": "machine", "hours_per_day": 8}, headers=e.S)
    assert r.status_code == 201, r.text
    book = {"resource_id": r.json()["id"], "job_id": job, "day": "2027-03-01", "hours": "5"}
    assert e.c.post("/api/capacity/bookings", json=book, headers=e.S).status_code == 201
    err(e.c.post("/api/capacity/bookings", json=book, headers=e.S), 409, "over_capacity")
    assert e.c.post("/api/capacity/bookings", json={**book, "hours": "3"}, headers=e.S).status_code == 201
    assert e.c.post("/api/capacity/bookings", json={**book, "day": "2027-03-02"}, headers=e.S).status_code == 201
    plan = e.c.get("/api/capacity?start=2027-03-01", headers=e.S).json()
    assert len(plan["days"]) == 7 and sum(D(b["hours"]) for b in plan["bookings"] if b["day"] == "2027-03-01") == 8
    assert e.c.post("/api/capacity/bookings", json=book, headers=other_tenant(e)).status_code == 404
    assert e.c.delete(f"/api/capacity/bookings/{plan['bookings'][0]['id']}", headers=e.S).status_code == 200


def test_forecast_is_the_average_of_recent_use(env):
    e = env
    iid = new_item(e)
    new_item(e, "unused", "pcs")
    assert e.c.get("/api/stock/forecast", headers=e.S).json() == []
    move(e, iid, "receive", "100")
    move(e, iid, "use", "12")
    f = e.c.get("/api/stock/forecast", headers=e.S).json()
    assert [(x["weeks"], D(x["per_week"]), D(x["weeks_left"])) for x in f] == [(1, D(12), D("7.3"))]
    # a use two weeks ago
    e.sql("insert into stock_moves(tenant_id,stock_item_id,location_id,qty,kind,created_at) select tenant_id, stock_item_id, location_id, -3, 'use', now() - interval '15 days' "
          "from stock_moves where stock_item_id=%s and kind='receive'", (iid,))
    x = e.c.get("/api/stock/forecast", headers=e.S).json()[0]
    assert [D(w) for w in x["weekly"]] == [3, 0, 12] and D(x["per_week"]) == 5 and x["lead_days"] is None
