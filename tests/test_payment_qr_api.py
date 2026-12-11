"""DuitNow pay-by-QR over the API: setup (owner only, validated), the QR for an order's balance or part of it, never more than is owed."""
from datetime import timedelta
from decimal import Decimal as D

from src import duitnow, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job, pay

TODAY = pipeline.today_my()


def setup(e, **kw):
    return e.c.put("/api/settings/duitnow", json={"proxy_type": "mobile", "proxy_value": "012-345 6789", **kw}, headers=e.O)


def test_setup_is_owner_only_and_validated(env):
    e = env
    assert e.c.get("/api/settings/duitnow", headers=e.O).json()["configured"] is False
    err(e.c.put("/api/settings/duitnow", json={"proxy_type": "mobile", "proxy_value": "0123456789"}, headers=e.S), 403, "owner_only")
    err(e.c.put("/api/settings/duitnow", json={"proxy_type": "mobile", "proxy_value": "12345"}, headers=e.O), 422, "bad_duitnow_id")
    err(e.c.put("/api/settings/duitnow", json={"proxy_type": "email", "proxy_value": "a@b.com"}, headers=e.O), 422, "bad_duitnow_id")
    err(e.c.put("/api/settings/duitnow", json={"proxy_type": "mobile", "proxy_value": "0123456789", "mcc": "12"}, headers=e.O), 422, "invalid_request")
    r = setup(e, city="Johor Bahru", mcc="5999")
    assert r.status_code == 200 and r.json()["proxy_value"] == "+60123456789"
    g = e.c.get("/api/settings/duitnow", headers=e.O).json()
    assert g["configured"] and g["city"] == "Johor Bahru" and g["mcc"] == "5999"
    assert any("DuitNow ID set (mobile)" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())


def test_qr_for_the_balance_a_part_and_the_limits(env):
    e = env
    j = hand_job(e, "1000.00")
    err(e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O), 409, "duitnow_off")
    setup(e)
    r = e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O)
    assert r.status_code == 200, r.text
    q = r.json()
    f = duitnow.parse(q["payload"])
    assert q["amount"] == "1000.00" and f["54"] == "1000.00" and f["58"] == "MY" and "<svg" in q["svg"]
    assert f["59"] == q["merchant"] and "+60123456789" in f["26"]
    part = e.c.get(f"/api/jobs/{j}/pay-qr", params={"amount": "300"}, headers=e.O).json()
    assert duitnow.parse(part["payload"])["54"] == "300.00" and part["balance"] == "1000.00"
    err(e.c.get(f"/api/jobs/{j}/pay-qr", params={"amount": "1000.01"}, headers=e.O), 422, "too_much")
    err(e.c.get(f"/api/jobs/{j}/pay-qr", params={"amount": "0"}, headers=e.O), 422, "invalid_request")
    assert pay(e, j, "400.00", purpose="deposit", paid_on=str(TODAY)).status_code == 201
    after = e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O).json()
    assert D(after["amount"]) == D("600.00") and duitnow.parse(after["payload"])["54"] == "600.00"        # only what is still owed
    assert pay(e, j, "600.00", purpose="balance", paid_on=str(TODAY)).status_code == 201
    err(e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O), 409, "nothing_due")


def test_the_invoice_number_is_the_reference_and_staff_cannot_use_it(env):
    e = env
    j = hand_job(e, "250.00")
    setup(e)
    inv = e.c.post(f"/api/jobs/{j}/invoice", json={"due_on": str(TODAY + timedelta(days=5)), "override_reason": "tested before delivery"}, headers=e.O).json()
    q = e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O).json()
    assert q["reference"] == inv["doc_no"] and duitnow.parse(q["payload"])["62"] == f"01{len(inv['doc_no']):02d}{inv['doc_no']}"
    err(e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.S), 403, "permission_required")
    err(e.c.get("/api/jobs/00000000-0000-0000-0000-000000000001/pay-qr", headers=e.O), 404, "not_found")
