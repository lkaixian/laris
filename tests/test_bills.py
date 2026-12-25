"""Bills to pay: from the supplier order to paid, and what the cash forecast makes of it. The real database."""
from datetime import timedelta
from decimal import Decimal as D

from src import pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_batch_b import new_vendor
from test_chain_api import err
from test_rfq import other_tenant


def test_from_the_order_to_paid(env):
    e, today = env, pipeline.today_my()
    v = new_vendor(e)
    book = lambda **kw: e.c.get("/api/bills", params=kw, headers=e.O).json()
    out = lambda: sum(D(w["out"]) for w in e.c.get("/api/cashflow", headers=e.O).json()["weeks"])
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": v, "lines": [{"description": "PLA filament", "qty": 10, "uom": "spool", "unit_price": "55.00"}]}, headers=e.O).json()
    add = lambda who=e.O, **kw: e.c.post("/api/bills", json={"po_id": po["id"], "bill_no": "INV-9", "amount": "550.00", "billed_on": str(today), **kw}, headers=who)
    before = out()
    err(add(), 409, "not_sent")
    for to in ("pending_approval", "sent"):
        assert e.c.post(f"/api/chain/{po['id']}/transition", json={"to": to}, headers=e.O).status_code == 200
    assert out() == before + 550 and [x["po_no"] for x in book()["unbilled"]] == [po["doc_no"]]
    assert e.c.post(f"/api/chain/{po['id']}/receive", json={"lines": [{"no": 1, "qty": 10}]}, headers=e.O).status_code == 201
    assert out() == before + 550  # goods in, nothing paid: the money still has to go out

    assert add(e.S).status_code == 403 and e.c.get("/api/bills", headers=e.S).status_code == 403
    err(add(billed_on=str(today + timedelta(days=1))), 422, "future_date")
    err(add(due_on=str(today - timedelta(days=1))), 422, "bad_date")
    b = add(amount="560.00", due_on=str(today + timedelta(days=5)))
    assert b.status_code == 201 and D(b.json()["more_than_ordered"]) == 10, b.text
    err(add(bill_no="inv-9"), 409, "duplicate_bill")
    assert out() == before + 560 and book()["unbilled"] == [] and D(book()["owed"]) == D(book()["due_7_days"]) == 560

    url = f"/api/bills/{b.json()['id']}"
    pay = lambda amount, key="pay-0001", who=e.O: e.c.post(url + "/payments", json={"amount": amount, "method": "transfer", "paid_on": str(today), "idempotency_key": key}, headers=who)
    err(pay("560.01"), 409, "too_much")
    assert pay("60.00").status_code == 201 and pay("60.00").status_code == 200  # pressed twice, paid once
    err(pay("61.00"), 409, "idempotency_conflict")
    assert D(book()["owed"]) == 500 and out() == before + 500
    err(e.c.post(url + "/void", json={"reason": "wrong bill"}, headers=e.O), 409, "bill_paid")
    assert pay("500.00", "pay-0002").status_code == 201
    assert book()["bills"] == [] and D(book()["owed"]) == 0 and out() == before
    (done,) = book(paid=True)["bills"]
    assert [p["amount"] for p in done["payments"]] == ["60.00", "500.00"]

    # taken back: owed again; another business never sees any of it
    assert e.c.post(f"{url}/payments/{done['payments'][1]['id']}/void", json={"reason": "cheque bounced"}, headers=e.O).status_code == 200
    assert D(book()["owed"]) == 500
    them = other_tenant(e)
    assert e.c.get("/api/bills", headers=them).json()["bills"] == [] and pay("1.00", "pay-0003", them).status_code == 404


def test_a_bill_without_an_order_and_an_order_without_a_bill(env):
    e, today = env, pipeline.today_my()
    v = new_vendor(e)
    e.c.put(f"/api/suppliers/{v}/profile", json={"payment_days": 30}, headers=e.O)
    r = e.c.post("/api/bills", json={"supplier_id": v, "bill_no": "77", "amount": "20.00", "billed_on": str(today - timedelta(days=40))}, headers=e.O)
    assert r.status_code == 201 and r.json()["due_on"] == str(today - timedelta(days=10)) and r.json()["days_late"] == 10, r.text
    assert D(e.c.get("/api/bills", headers=e.O).json()["late"]) == 20
    assert e.c.post(f"/api/bills/{r.json()['id']}/void", json={"reason": "not ours"}, headers=e.O).status_code == 200
    assert e.c.get("/api/bills", headers=e.O).json()["bills"] == []
    err(e.c.post("/api/bills", json={"bill_no": "78", "amount": "20.00", "billed_on": str(today)}, headers=e.O), 422, "bad_supplier")
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": v, "lines": [{"description": "Tape", "qty": 1, "uom": "roll", "unit_price": "5.00"}]}, headers=e.O).json()["id"]
    for to in ("pending_approval", "sent"):
        e.c.post(f"/api/chain/{po}/transition", json={"to": to}, headers=e.O)
    assert e.c.put(f"/api/bills/orders/{po}", json={"needed": False}, headers=e.O).status_code == 200
    assert e.c.get("/api/bills", headers=e.O).json()["unbilled"] == []
