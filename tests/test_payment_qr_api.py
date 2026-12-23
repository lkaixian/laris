"""DuitNow pay-by-QR over the API: the saved QRs (owner only, validated, 5 at most), a supplier's bank details and QRs, the QR for an order's balance or part of it, never more than is owed."""
from datetime import timedelta
from decimal import Decimal as D

from src import duitnow, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job, pay
from test_duitnow import bank_qr, picture

TODAY = pipeline.today_my()


U = "/api/settings/duitnow"


def setup(e, qr=None, who=None, url=U, label=None):
    return e.c.post(url, files={"photo": ("qr.png", picture(qr or bank_qr()), "image/png")}, data={"label": label} if label else {}, headers=who or e.O)


def other(n):
    """A different shop account at Touch 'n Go."""
    return bank_qr(_26=duitnow.tlv("00", duitnow.AID) + duitnow.tlv("01", "890053") + duitnow.tlv("02", f"TNG{n}"))


def test_setup_is_owner_only_and_validated(env):
    e = env
    off = {"configured": False, "max": 5, "codes": []}
    assert e.c.get(U, headers=e.O).json() == off
    err(setup(e, who=e.S), 403, "owner_only")
    err(setup(e, qr=duitnow.for_order(bank_qr(), 5)), 422, "bad_duitnow_qr")
    err(e.c.post(U, files={"photo": ("a.png", b"nonsense", "image/png")}, headers=e.O), 422, "bad_duitnow_qr")
    assert e.c.get(U, headers=e.O).json() == off
    r = setup(e)
    assert r.status_code == 201, r.text
    c = r.json()["codes"][0]
    assert (c["label"], c["merchant"], c["bank"], c["as_is"], c["fixed"], c["duitnow"], c["text"]) == ("Maybank", "KEDAI MAJU SDN BHD", "Maybank", False, False, True, None) and "<svg" in c["svg"]
    assert r.json() == e.c.get(U, headers=e.O).json()
    assert any("payment QR added for your business (Maybank" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())
    one = f"{U}/{c['id']}"
    err(e.c.put(one, json={"as_is": True}, headers=e.S), 403, "owner_only")
    err(e.c.delete(one, headers=e.S), 403, "owner_only")
    err(e.c.put(one, json={}, headers=e.O), 422, "empty")
    assert e.c.put(one, json={"label": " Counter "}, headers=e.O).json()["codes"][0]["label"] == "Counter"
    assert e.c.delete(one, headers=e.O).json() == off
    err(e.c.delete(one, headers=e.O), 404, "not_found")


def test_five_at_most_no_doubles_and_an_order_can_pick_one(env):
    e = env
    setup(e)
    err(setup(e), 409, "duplicate")
    for n in range(4):
        assert setup(e, qr=other(n), label=f"Wallet {n}").status_code == 201
    err(setup(e, qr=other(9)), 409, "too_many")
    codes = e.c.get(U, headers=e.O).json()["codes"]
    assert [c["label"] for c in codes] == ["Maybank", "Wallet 0", "Wallet 1", "Wallet 2", "Wallet 3"] and codes[1]["bank"] == "Touch 'n Go eWallet"
    j = hand_job(e, "50.00")
    get = lambda **p: e.c.get(f"/api/jobs/{j}/pay-qr", params=p, headers=e.O)
    assert get().json()["bank"] == "Maybank"
    f = duitnow.parse(get(code=codes[3]["id"]).json()["payload"])
    assert f["26"] == duitnow.parse(other(2))["26"] and f["54"] == "50.00"
    err(get(code="00000000-0000-0000-0000-000000000001"), 404, "not_found")


def test_a_suppliers_bank_details_and_codes(env):
    e = env
    sid, sid2 = (str(x["id"]) for x in e.sql("select id from parties where role='supplier' order by name limit 2"))
    cust = str(e.sql("select id from parties where role='customer' limit 1")[0]["id"])
    P = f"/api/suppliers/{sid}/payment"
    assert e.c.get(f"/api/suppliers/{sid}", headers=e.O).json()["certs"] == []                  # a supplier with no profile yet: the page reads these as lists
    assert e.c.get(P, headers=e.O).json() == {"bank_details": None, "max": 5, "codes": []}
    err(e.c.get(P, headers=e.S), 403, "permission_required")
    for r in (e.c.put(P, json={"bank_details": "x"}, headers=e.S), setup(e, who=e.S, url=P + "/codes")):
        err(r, 403, "owner_only")
    err(e.c.get(f"/api/suppliers/{cust}/payment", headers=e.O), 404, "not_found")
    err(setup(e, url=f"/api/suppliers/{cust}/payment/codes"), 404, "not_found")
    assert e.c.put(P, json={"bank_details": "Maybank\n5140 1234"}, headers=e.O).json()["bank_details"] == "Maybank\n5140 1234"
    assert any("bank details changed for" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())
    link = "https://wallet.example/pay/abc123"
    assert setup(e, url=P + "/codes").status_code == 201 and setup(e, qr=link, url=P + "/codes", label="TNG wallet").status_code == 201
    a, b = e.c.get(P, headers=e.O).json()["codes"]
    assert a["bank"] == "Maybank" and (b["label"], b["text"], b["as_is"], b["duitnow"]) == ("TNG wallet", link, True, False)
    assert e.c.get(U, headers=e.O).json()["codes"] == []                                       # a supplier's code is never offered to a customer
    err(e.c.get(f"/api/jobs/{hand_job(e, '50.00')}/pay-qr", params={"code": a["id"]}, headers=e.O), 409, "duitnow_off")
    err(e.c.delete(f"{U}/{a['id']}", headers=e.O), 404, "not_found")
    err(e.c.delete(f"/api/suppliers/{sid2}/payment/codes/{a['id']}", headers=e.O), 404, "not_found")
    assert setup(e).status_code == 201                                                         # the same code may be the business's own
    assert "5140" not in e.c.get(f"/api/suppliers/{sid}", headers=e.O).text                    # only the payment route carries the account
    assert len(e.c.delete(f"{P}/codes/{a['id']}", headers=e.O).json()["codes"]) == 1


def test_the_banks_own_code_when_the_amount_cannot_be_added(env):
    e = env
    j = hand_job(e, "50.00")
    c = setup(e).json()["codes"][0]
    assert e.c.put(f"{U}/{c['id']}", json={"as_is": True}, headers=e.O).json()["codes"][0]["as_is"] is True
    q = e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.O).json()
    assert q["payload"] == bank_qr() and q["amount_in_qr"] is False and q["amount"] == "50.00"
    for qr in (bank_qr(_82="ab" * 32), "https://wallet.example/pay/abc123"):
        c = setup(e, qr=qr).json()["codes"][-1]
        assert c["fixed"] is True
        q = e.c.get(f"/api/jobs/{j}/pay-qr", params={"code": c["id"]}, headers=e.O).json()
        assert q["payload"] == qr and q["amount_in_qr"] is False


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
    assert f["59"] == q["merchant"] and "MBBQR1234567890" in f["26"] and q["amount_in_qr"]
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
    assert q["reference"] == inv["doc_no"] and duitnow.parse(q["payload"])["62"].startswith(f"01{len(inv['doc_no']):02d}{inv['doc_no']}")
    err(e.c.get(f"/api/jobs/{j}/pay-qr", headers=e.S), 403, "permission_required")
    err(e.c.get("/api/jobs/00000000-0000-0000-0000-000000000001/pay-qr", headers=e.O), 404, "not_found")
