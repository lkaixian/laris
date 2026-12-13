"""Cross-border phase 1: foreign suppliers, overseas PO terms, Incoterm card, PO PDF. Flag CROSSBORDER_GUIDE."""
import pytest

from support.fixtures import env, pg_url  # noqa: F401


@pytest.fixture
def on(env, monkeypatch):
    monkeypatch.setenv("JSSEZ_CROSSBORDER_GUIDE", "1")
    return env


def supplier(e, name="Shenzhen Parts Co", **profile):
    sid = e.c.post("/api/contacts", json={"role": "supplier", "name": name}, headers=e.O).json()["id"]
    if profile:
        r = e.c.put(f"/api/suppliers/{sid}/profile", json=profile, headers=e.O)
        assert r.status_code == 200, r.text
    return sid


def spo(e, sid, **extra):
    return e.c.post("/api/chain", json={"kind": "spo", "customer_id": sid, "lines": [{"description": "LED strip", "qty": 100, "unit_price": "2.50"}], **extra}, headers=e.O)


CN = {"country": "CN", "currency": "CNY", "default_incoterm": "FOB", "loading_place": "Shenzhen", "languages": ["zh", "en"], "foreign_tax_id": "91440300XXXX"}


def test_local_supplier_unchanged_with_flag_off(env):
    sid = supplier(env)
    r = spo(env, sid)
    assert r.status_code == 201
    assert env.c.get(f"/api/suppliers/{sid}", headers=env.O).json()["is_foreign"] is False
    assert env.c.put(f"/api/suppliers/{sid}/profile", json={"country": "CN"}, headers=env.O).status_code == 404
    assert spo(env, sid, incoterm="FOB", incoterm_place="Shenzhen").status_code == 422


def test_cny_po_keeps_terms_and_renders(on):
    e = on
    sid = supplier(e, **CN)
    assert e.c.get(f"/api/suppliers/{sid}", headers=e.O).json()["is_foreign"] is True
    r = spo(e, sid)  # defaults come from the supplier profile
    assert r.status_code == 201, r.text
    d = e.c.get(f"/api/chain/{r.json()['id']}", headers=e.O).json()
    assert (d["currency"], d["incoterm"], d["incoterm_place"]) == ("CNY", "FOB", "Shenzhen")
    pdf = e.c.get(f"/api/chain/{r.json()['id']}/pdf", headers=e.O)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    assert e.c.get(f"/api/chain/{r.json()['id']}/pdf", headers=e.S).status_code == 403  # staff without cost access


def test_foreign_po_needs_term_and_place(on):
    e = on
    sid = supplier(e, country="SG", currency="SGD")
    assert spo(e, sid).status_code == 422
    assert spo(e, sid, incoterm="DAP").status_code == 422
    assert spo(e, sid, incoterm="DAP", incoterm_place="Johor Bahru <b>").status_code == 422
    assert spo(e, sid, incoterm="DAP", incoterm_place="Johor Bahru").status_code == 201


def test_bad_profile_values(on):
    e = on
    sid = supplier(e)
    for bad in ({"country": "ZZ"}, {"currency": "XXX"}, {"default_incoterm": "ABC"}, {"languages": ["english"]}):
        assert e.c.put(f"/api/suppliers/{sid}/profile", json=bad, headers=e.O).status_code == 422, bad


def test_incoterm_card(on):
    e = on
    ddp = e.c.get("/api/incoterms/DDP", headers=e.O).json()
    exw = e.c.get("/api/incoterms/EXW", headers=e.O).json()
    assert ddp["status"] == "TO VERIFY" and "dut" in str(ddp["warning"]).lower() and ddp["who"]["duties_and_taxes"] == "s"
    assert "export" in str(exw["warning"]).lower() and exw["who"]["export_clearance"] == "b"
    assert e.c.get("/api/incoterms/NOPE", headers=e.O).status_code in (404, 422)


def test_other_business_cannot_read_pdf(on):
    e = on
    sid = supplier(e, **CN)
    doc = spo(e, sid).json()["id"]
    other = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other Sdn Bhd','made_to_order',20) returning id")[0]["id"]
    uid = e.sql("insert into users(tenant_id,name,role) values (%s,'Eve','owner') returning id", (other,))[0]["id"]
    h = {"X-Role": "owner", "X-User": str(uid)}
    assert e.c.get(f"/api/chain/{doc}/pdf", headers=h).status_code == 404
    assert e.c.get(f"/api/suppliers/{sid}", headers=h).status_code == 404
