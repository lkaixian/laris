"""Money that arrives outside LARIS: the customer says they paid, the shop looks at its account and records it or says it did not arrive."""
from decimal import Decimal as D

from src import pipeline, push, scheduler
from src.logsetup import mask_path
from support.fixtures import env, pg_url  # noqa: F401
from test_api import PART
from test_rfq import JPEG

TODAY = str(pipeline.today_my())


def order(e, monkeypatch):
    """A shop with an accepted quotation and its deposit asked for -> (job id, the customer's token)."""
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.example")
    e.stock_costs()
    qid = e.enquire([PART]).json()["id"]
    for to in ("approved", "sent"):
        assert e.c.post(f"/api/documents/{qid}/transition", headers=e.O, json={"to": to}).status_code == 200
    token = e.c.post(f"/api/documents/{qid}/accept-link", headers=e.O, json={}).json()["url"].rsplit("/", 1)[1]
    assert e.c.post(f"/api/public/quote/{token}/accept", json={"name": "Puan Aminah", "agree": True}).status_code == 200
    assert e.c.get(f"/api/public/quote/{token}").json()["decided"]["order"] is True  # the same link is the order page from now on
    job = str(e.sql("select id from jobs where quote_id=%s", (qid,))[0]["id"])
    return job, token


def test_the_customer_says_paid_and_the_shop_decides(env, monkeypatch):
    e, told = env, []
    monkeypatch.setattr(push, "notify", lambda t, event, **k: told.append(event))
    job, token = order(e, monkeypatch)
    url, mine = f"/api/public/order/{token}/paid", lambda: e.c.get(f"/api/public/order/{token}").json()
    say = {"amount": "10", "method": "ewallet", "paid_on": TODAY, "reference": " TNG  123 "}
    assert e.c.post(url, data=say).status_code == 409  # nothing is asked for yet
    assert e.c.post(f"/api/jobs/{job}/proforma", headers=e.O, json={"deposit_pct": 50}).status_code in (200, 201)
    due = str(mine()["pay"]["amount"])
    say["amount"] = due
    assert e.c.post(url, data=say, files={"slip": ("x.jpg", b"<svg onload=x>", "image/jpeg")}).status_code == 415
    assert e.c.post(url, data={**say, "paid_on": "2999-01-01"}).status_code == 422 and e.c.post(url, data={**say, "method": "card"}).status_code == 422
    assert e.c.post("/api/public/order/nope/paid", data=say).status_code == 404 and token not in mask_path(url)
    assert e.c.post(url, data=say, files={"slip": ("x.jpg", JPEG, "image/jpeg")}).status_code == 201 and told[-1] == "payment_claim"
    assert e.c.post(url, data=say).status_code == 409  # a second tap
    v = mine()
    assert v["claim"]["status"] == "waiting" and D(str(v["paid"])) == 0 and v["pay"]  # said is not paid
    # the shop is told on Home and on the order, sees the picture, and says it did not arrive
    assert e.c.get("/api/dashboard", headers=e.O).json()["payments_to_check"] == 1
    k = e.c.get("/api/payment-claims", headers=e.O).json()[0]
    assert k["job_id"] == job and k["reference"] == "TNG 123" and k["has_slip"] and k["label"]
    assert e.c.get(f"/api/payment-claims/{k['id']}/slip", headers=e.O).content == JPEG
    assert e.c.post(f"/api/payment-claims/{k['id']}/refuse", headers=e.O, json={"reason": "Not in our account yet"}).status_code == 200
    assert mine()["claim"]["reason"] == "Not in our account yet" and e.c.get(f"/api/jobs/{job}/chain", headers=e.O).json()["claim"] is None
    # sent again, then accepted: a receipt that names the way it was paid, and the claim cannot be used twice
    assert e.c.post(url, data=say).status_code == 201
    c = e.c.get(f"/api/jobs/{job}/chain", headers=e.O).json()["claim"]
    pay = {"amount": due, "method": c["method"], "reference": c["reference"], "paid_on": c["paid_on"], "purpose": c["what"], "claim_id": c["id"]}
    r = e.c.post(f"/api/jobs/{job}/payments", headers=e.O, json={**pay, "idempotency_key": "claim-one-1"})
    assert r.status_code == 201 and r.json()["payment"]["method"] == "ewallet" and r.json()["receipt"]["doc_no"]
    assert e.c.post(f"/api/jobs/{job}/payments", headers=e.O, json={**pay, "amount": "1", "idempotency_key": "claim-one-2"}).status_code == 409
    v = mine()
    assert v["claim"] is None and str(v["paid"]) == due and e.c.get("/api/dashboard", headers=e.O).json()["payments_to_check"] == 0
    assert e.c.post(f"/api/payment-claims/{c['id']}/refuse", headers=e.O, json={"reason": "too late"}).status_code == 409
    assert e.c.get(f"/api/deal-docs/{r.json()['receipt']['id']}/pdf", headers=e.O).status_code == 200
    # the picture of a refused one goes after 90 days
    e.sql("update payment_claims set decided_at = now() - interval '91 days' where status='refused'")
    from src import db
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as x:
        scheduler.purge_stale(x)
    assert e.sql("select count(*) n from payment_claims where slip is not null")[0]["n"] == 0


def test_recorded_by_hand_answers_the_customer_and_other_shops_see_nothing(env, monkeypatch):
    e = env
    job, token = order(e, monkeypatch)
    e.c.post(f"/api/jobs/{job}/proforma", headers=e.O, json={"deposit_pct": 50})
    due = str(e.c.get(f"/api/public/order/{token}").json()["pay"]["amount"])
    assert e.c.post(f"/api/public/order/{token}/paid", data={"amount": due, "method": "cash", "paid_on": TODAY}).status_code == 201
    cid = e.sql("select id from payment_claims")[0]["id"]
    from test_rfq import other_tenant  # another business, signed in as its owner
    O2 = other_tenant(e)
    assert e.c.get(f"/api/payment-claims/{cid}/slip", headers=O2).status_code == 404 and e.c.get("/api/payment-claims", headers=O2).json() == []
    assert e.c.post(f"/api/payment-claims/{cid}/refuse", headers=O2, json={"reason": "not mine"}).status_code == 404
    # the owner records the cash without opening the claim: same amount, so it is the same money
    r = e.c.post(f"/api/jobs/{job}/payments", headers=e.O, json={"amount": due, "method": "cash", "paid_on": TODAY, "purpose": "deposit", "idempotency_key": "by-hand-1"})
    assert r.status_code == 201 and e.sql("select status from payment_claims")[0]["status"] == "accepted"
    for m in ("cheque", "ewallet", "transfer", "duitnow"):
        r = e.c.post(f"/api/jobs/{job}/payments", headers=e.O, json={"amount": "0.01", "method": m, "paid_on": TODAY, "purpose": "deposit", "idempotency_key": f"by-hand-{m}"})
        assert r.status_code == 201, r.text
