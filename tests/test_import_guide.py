"""Cross-border phase 2: the import guide, landed-cost estimate, declaration worksheet, self-billed e-invoice (mocked MyInvois), reminders, isolation."""
import json
from datetime import timedelta
from decimal import Decimal as D

import pytest

from src import db, pipeline, scheduler
from support.fixtures import env, pg_url  # noqa: F401
from test_crossborder_suppliers import CN, on, spo, supplier  # noqa: F401
from test_einvoice_api import SETTINGS, Mock, sent

TODAY = pipeline.today_my()
RATES = {"duty_pct": "5", "excise_pct": "0", "sales_pct": "10", "insurance_amount": "0", "freight_amount": "0", "fx_rate": "0.62", "fx_on": str(TODAY), "fx_source": "Bank Negara midrate (typed)"}


def cn_po(e):
    sid = supplier(e, **CN)
    return sid, spo(e, sid).json()["id"]


def put(e, po, **kw):
    return e.c.put(f"/api/chain/{po}/import-file", json=kw, headers=e.O)


def test_guide_has_six_steps_every_card_to_verify_and_names_what_is_missing(on):
    e = on
    _, po = cn_po(e)
    g = e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).json()
    assert [s["key"] for s in g["steps"]] == ["before", "cost", "declare", "after", "einvoice", "records"] and g["variant"] == "CN"
    cards = [c for s in g["steps"] for c in s["cards"]]
    assert cards and all(c["status"] == "TO VERIFY" and c["source_url"].startswith("https://") and c["text"]["en"] and c["text"]["ms"] for c in cards)
    assert any(c["id"] == "my_form_e" for c in cards) and "Guidance, not legal or tax advice" in g["footer"]["en"]
    cost = g["steps"][1]
    assert cost["estimate"] is None and {"duty_pct", "fx_rate", "fx_source"} <= set(cost["missing"])  # no rate is ever assumed


def test_landed_cost_from_typed_rates_and_actuals_comparison(on):
    e = on
    _, po = cn_po(e)
    assert put(e, po, **RATES, fees_myr="10").status_code == 200
    est = e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).json()["steps"][1]["estimate"]
    # 100 x 2.50 = 250 CNY x 0.62 = 155.00; duty 7.75; sales tax 10% of 162.75 = 16.275 -> 16.28; fees 10
    assert (est["cif"], est["duty"], est["sales_tax"], est["landed"]) == ("155.00", "7.75", "16.28", "189.03") and est["rate"] == "0.620000"
    assert put(e, po, k1_ref="K1-TEST-001", cleared_on=str(TODAY), actual_duty="8.00", actual_tax="17.00").status_code == 200
    cmp_ = e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).json()["steps"][3]["comparison"]
    assert (cmp_["estimated_duty_and_tax"], cmp_["actual_duty_and_tax"], cmp_["difference"]) == ("24.03", "25.00", "0.97")


def test_input_checks(on):
    e = on
    _, po = cn_po(e)
    assert put(e, po, hs_code="12345").status_code == 422          # Malaysia: 10 digits
    assert put(e, po, hs_code="1234567890").status_code == 200
    assert put(e, po, hs_code_export="12345678").status_code == 422  # only for Singapore suppliers
    assert put(e, po, fx_rate="0.62").status_code == 422             # a rate needs its date and source
    assert put(e, po, duty_pct="-1").status_code == 422
    assert put(e, po, made_up="x").status_code == 422


def test_singapore_variant_cards_and_who_arranges(on):
    e = on
    sid = supplier(e, "Tuas Parts Pte", country="SG", currency="SGD")
    po = spo(e, sid, incoterm="EXW", incoterm_place="Tuas").json()["id"]
    assert put(e, po, hs_code_export="12345678").status_code == 200
    g = e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).json()
    ids = {c["id"] for s in g["steps"] for c in s["cards"]}
    assert g["variant"] == "SG" and {"sg_export_permit", "sg_checkpoint", "my_form_d"} <= ids and "my_form_e" not in ids
    assert g["who_arranges"]["export_clearance"] == "b" and g["incoterm_warning"]  # EXW: the buyer clears the goods out of Singapore


def test_local_po_and_other_business_get_404(on):
    e = on
    local = e.c.post("/api/contacts", json={"role": "supplier", "name": "Local Co"}, headers=e.O).json()["id"]
    lpo = spo(e, local).json()["id"]
    assert e.c.get(f"/api/chain/{lpo}/import-guide", headers=e.O).status_code == 404
    _, po = cn_po(e)
    other = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other','made_to_order',20) returning id")[0]["id"]
    uid = e.sql("insert into users(tenant_id,name,role) values (%s,'Eve','owner') returning id", (other,))[0]["id"]
    h = {"X-Role": "owner", "X-User": str(uid)}
    for m, u in (("get", "import-guide"), ("get", "declaration-pack"), ("get", "self-billed")):
        assert getattr(e.c, m)(f"/api/chain/{po}/{u}", headers=h).status_code == 404
    assert e.c.put(f"/api/chain/{po}/import-file", json={"asked_docs": True}, headers=h).status_code == 404
    assert e.sql("select count(*) n from import_files")[0]["n"] == 0


def test_staff_without_cost_access_is_refused_and_flag_off_is_404(on, monkeypatch):
    e = on
    _, po = cn_po(e)
    assert e.c.get(f"/api/chain/{po}/import-guide", headers=e.S).status_code == 403
    assert e.c.get(f"/api/chain/{po}/self-billed", headers=e.S).status_code == 403
    monkeypatch.setenv("JSSEZ_CROSSBORDER_GUIDE", "0")
    assert e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).status_code == 404


def test_declaration_worksheet_is_csv_and_defuses_formulas(on):
    e = on
    sid = supplier(e, **CN)
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": sid, "lines": [{"description": "=HYPERLINK(\"x\")", "qty": 1, "unit_price": "2"}]}, headers=e.O).json()["id"]
    r = e.c.get(f"/api/chain/{po}/declaration-pack", headers=e.O)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "does not submit customs declarations" in r.text
    assert "'=HYPERLINK" in r.text and ",=HYPERLINK" not in r.text


def test_self_billed_preview_and_one_send(on):
    e = on
    e.mock = Mock()
    e.svc.myinvois = e.mock.client
    _, po = cn_po(e)
    e.sql("update tenants set ssm_no='202301012345', address='12 Jalan Maju', issuer_phone='+60123456789'")
    e.sql("update parties set address='Shenzhen, China' where role='supplier'")
    p = e.c.get(f"/api/chain/{po}/self-billed", headers=e.O).json()
    assert not p["ready"] and any("e-invoice details" in x for x in p["problems"])
    assert e.c.put("/api/settings/einvoice", json=SETTINGS, headers=e.O).status_code == 200
    assert not e.c.get(f"/api/chain/{po}/self-billed", headers=e.O).json()["ready"]  # no clearance date yet
    put(e, po, **RATES, cleared_on="2026-03-15")
    p = e.c.get(f"/api/chain/{po}/self-billed", headers=e.O).json()
    assert p["ready"], p["problems"]
    inv = p["document"]["Invoice"][0]
    assert inv["InvoiceTypeCode"][0]["_"] == "11" and inv["DocumentCurrencyCode"][0]["_"] == "CNY" and inv["TaxExchangeRate"][0]["CalculationRate"][0]["_"] == 0.62
    ids = {x["ID"][0]["schemeID"]: x["ID"][0]["_"] for x in inv["AccountingSupplierParty"][0]["Party"][0]["PartyIdentification"]}
    assert ids["TIN"] == "91440300XXXX"  # the foreign supplier's own tax id, which fits the TIN pattern
    assert inv["InvoiceLine"][0]["Item"][0]["CommodityClassification"][0]["ItemClassificationCode"][0]["_"] == "034"
    assert inv["AccountingSupplierParty"][0]["Party"][0]["PostalAddress"][0]["Country"][0]["IdentificationCode"][0]["_"] == "CHN"
    assert float(p["totals"]["net"]) == 250 and str(p["due_on"]) == "2026-04-30"
    assert len(sent(e)) == 0  # a preview sends nothing
    assert e.c.post(f"/api/chain/{po}/self-billed/submit", headers=e.S).status_code == 403
    r = e.c.post(f"/api/chain/{po}/self-billed/submit", headers=e.O)
    assert r.status_code == 201 and r.json()["kind"] == "self_billed" and len(sent(e)) == 1
    assert e.c.post(f"/api/chain/{po}/self-billed/submit", headers=e.O).status_code == 409 and len(sent(e)) == 1


def test_generic_tin_when_supplier_has_none_and_off_when_not_connected(on, monkeypatch):
    e = on
    sid = supplier(e, "No Tax Id Ltd", country="CN", currency="CNY", default_incoterm="FOB", loading_place="Ningbo")
    po = spo(e, sid).json()["id"]
    e.sql("update tenants set ssm_no='202301012345', address='12 Jalan Maju', issuer_phone='+60123456789'")
    e.sql("update parties set address='Ningbo' where name='No Tax Id Ltd'")
    e.c.put("/api/settings/einvoice", json=SETTINGS, headers=e.O)
    put(e, po, **RATES, cleared_on=str(TODAY))
    inv = e.c.get(f"/api/chain/{po}/self-billed", headers=e.O).json()["document"]["Invoice"][0]
    assert inv["AccountingSupplierParty"][0]["Party"][0]["PartyIdentification"][0]["ID"][0]["_"] == "EI00000000030"
    monkeypatch.delenv("MYINVOIS_CLIENT_ID", raising=False)
    monkeypatch.delenv("MYINVOIS_CLIENT_SECRET", raising=False)
    r = e.c.post(f"/api/chain/{po}/self-billed/submit", headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "einvoice_off"
    assert e.sql("select count(*) n from einvoice_submissions")[0]["n"] == 0


def test_reminders_once_each(on, monkeypatch):
    e = on
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda to, subject, *a, **k: mails.append(subject) or True)
    e.sql("update users set email='owner@example.test', email_verified_at=now() where role='owner'")
    _, po = cn_po(e)
    put(e, po, est_ship_on=str(TODAY + timedelta(days=5)), est_arrival_on=str(TODAY + timedelta(days=2)), cleared_on=str(TODAY - timedelta(days=80)))
    tid = e.sql("select id from tenants")[0]["id"]

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.remind_imports(c, tid)
    assert run() == 2 and len(mails) == 2 and any("Form E" in m for m in mails) and any("self-billed" in m for m in mails) and not any("expected to arrive" in m for m in mails)  # arrival is moot once cleared
    assert run() == 0
    put(e, po, form_e_received_on=str(TODAY))
    assert run() == 0


def test_review_fixes_goods_base_tin_and_dead_po_reminders(on, monkeypatch):
    e = on
    sid = supplier(e, **{**CN, "foreign_tax_id": "91-123456"})
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": sid, "sst_rate": "8", "discount_pct": "10", "lines": [{"description": "x", "qty": 10, "unit_price": "10"}]}, headers=e.O).json()["id"]
    put(e, po, **RATES)
    est = e.c.get(f"/api/chain/{po}/import-guide", headers=e.O).json()["steps"][1]
    assert est["estimate"]["goods_myr"] == "55.80"  # (100 - 10%) = 90 CNY x 0.62, the PO's SST is not dutied as goods
    assert est["warnings"] == [] or est["currency_note"]
    e.sql("update tenants set ssm_no='202301012345', address='12 Jalan Maju', issuer_phone='+60123456789'")
    e.sql("update parties set address='Shenzhen' where role='supplier'")
    e.c.put("/api/settings/einvoice", json=SETTINGS, headers=e.O)
    put(e, po, cleared_on=str(TODAY))
    p = e.c.get(f"/api/chain/{po}/self-billed", headers=e.O).json()
    assert not p["ready"] and any("tax ID" in x for x in p["problems"])  # never silently swapped for the generic TIN
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda to, subject, *a, **k: mails.append(subject) or True)
    e.sql("update users set email='o@example.test', email_verified_at=now() where role='owner'")
    put(e, po, est_arrival_on=str(TODAY + timedelta(days=1)), cleared_on=str(TODAY - timedelta(days=80)))
    tid = e.sql("select id from tenants")[0]["id"]
    e.sql("update chain_docs set status='cancelled' where id=%s", (po,))
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert scheduler.remind_imports(c, tid) == 0 and not mails
