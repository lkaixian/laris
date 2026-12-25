"""One order from the first message to the receipt, the way a shop and its customer go through it. Each step has its own tests elsewhere; this one is that they fit together."""
from decimal import Decimal as D

from src import duitnow, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_api import PART
from test_duitnow import bank_qr, picture

TODAY = str(pipeline.today_my())


def test_enquiry_to_receipt(env, monkeypatch):
    e = env
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.example")

    def go(method, path, who=None, code=(200, 201), **kw):
        r = e.c.request(method, "/api" + path, headers=who or e.O, **kw)
        assert r.status_code in code, (method, path, r.status_code, r.text[:300])
        return r.json()

    # the shop sets up its bank QR; a customer writes in and staff see a draft quote
    go("POST", "/settings/duitnow", files={"photo": ("qr.png", picture(bank_qr()), "image/png")})
    e.stock_costs()
    r = e.enquire([PART])
    assert r.status_code == 201, r.text
    qid = r.json()["id"]
    # the owner approves, sends, and the customer accepts on the link
    go("POST", f"/documents/{qid}/transition", json={"to": "approved"})
    go("POST", f"/documents/{qid}/transition", json={"to": "sent"})
    token = go("POST", f"/documents/{qid}/accept-link", json={})["url"].rsplit("/", 1)[1]
    assert "cost" not in e.c.get(f"/api/public/quote/{token}").text.lower()
    assert e.c.post(f"/api/public/quote/{token}/accept", json={"name": "Puan Aminah", "agree": True}).json()["job_created"]
    job = str(e.sql("select id from jobs where quote_id=%s", (qid,))[0]["id"])
    # the same link is now the customer's order page: it shows what to pay and how, and nothing about cost
    mine = lambda: go("GET", f"/public/order/{token}", who={})
    assert go("GET", f"/public/quote/{token}", who={})["decided"]["order"] is True
    assert mine()["shop"]["name"] and D(str(mine()["paid"])) == 0 and mine()["pay"] is None
    # deposit: proforma, a QR for exactly that amount, then the payment and its receipt
    pf = go("POST", f"/jobs/{job}/proforma", json={"deposit_pct": 50})
    ch = go("GET", f"/jobs/{job}/chain")
    total, dep = D(ch["total"]), D(str(pf.get("deposit_amount") or pf["extra"]["deposit_amount"]))
    assert dep == (total / 2).quantize(D("0.01")) or abs(dep - total / 2) <= D("0.01")
    qr = go("GET", f"/jobs/{job}/pay-qr", params={"amount": str(dep)})
    p = mine()["pay"]
    assert p["what"] == "deposit" and D(str(p["amount"])) == dep and p["reference"] == pf["doc_no"] and "<svg" in p["qr"]["svg"] and p["qr"]["amount_in_qr"]
    f = duitnow.parse(qr["payload"])
    assert D(f["54"]) == dep and f["26"] == duitnow.parse(bank_qr())["26"] and qr["reference"] == pf["doc_no"]
    pay = {"method": "duitnow", "paid_on": TODAY, "reference": "DN1"}
    go("POST", f"/jobs/{job}/payments", json={**pay, "amount": str(dep), "purpose": "deposit", "idempotency_key": "whole-order-deposit"})
    assert mine()["pay"] is None  # the deposit is in; the rest is asked for with the invoice
    # delivery: signed by the customer on their phone
    do = go("POST", f"/jobs/{job}/delivery-orders", json={})
    dt = go("POST", f"/deal-docs/{do['id']}/delivery-link", json={})["url"].rsplit("/", 1)[1]
    assert e.c.post(f"/api/public/delivery/{dt}/sign", json={"name": "Puan Aminah", "agree": True}).json()["status"] == "signed"
    # invoice for the rest, paid, and nothing more to collect
    inv = go("POST", f"/jobs/{job}/invoice", json={})
    qr = go("GET", f"/jobs/{job}/pay-qr")
    assert D(qr["amount"]) == total - dep and qr["reference"] == inv["doc_no"]
    p = mine()["pay"]
    assert p["what"] == "balance" and D(str(p["amount"])) == total - dep and p["reference"] == inv["doc_no"]
    go("POST", f"/jobs/{job}/payments", json={**pay, "amount": qr["amount"], "purpose": "balance", "idempotency_key": "whole-order-balance"})
    ch = go("GET", f"/jobs/{job}/chain")
    assert D(ch["balance"]) == 0 and [d["kind"] for d in ch["documents"]].count("receipt") == 2
    go("GET", f"/jobs/{job}/pay-qr", code=(409,))
    v = e.c.get(f"/api/public/order/{token}")
    assert v.json()["pay"] is None and D(str(v.json()["balance"])) == 0 and not any(w in v.text.lower() for w in ("cost", "margin", "supplier"))
    # a second link for the same order leaves the customer's own working; taking the link back closes the order page for good, also for somebody who opens the quotation again
    go("POST", f"/jobs/{job}/track-link")
    assert e.c.get(f"/api/public/order/{token}").status_code == 200
    assert e.c.delete(f"/api/jobs/{job}/track-link", headers=e.O).status_code == 200
    assert go("GET", f"/public/quote/{token}", who={})["decided"]["order"] is False and e.c.get(f"/api/public/order/{token}").status_code == 404
    for d in ch["documents"]:
        pdf = e.c.get(f"/api/deal-docs/{d['id']}/pdf", headers=e.O)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF", d["kind"]
