"""LHDN MyInvois over the API against a real (PGlite) database and a mocked MyInvois: setup, the readiness check, submit once, rejection, status,
cancel, credit notes against an accepted invoice, consolidated e-invoices for walk-ins, owner-only access, tenant isolation and the immutable log."""
import json
from datetime import timedelta

import httpx
import psycopg
import pytest

from src import myinvois as mi
from src import pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job
from test_myinvois import Fake
from test_rfq import other_tenant

TODAY = pipeline.today_my()
SETTINGS = {"tin": "C1234567890", "msic": "47911", "state": "01", "postcode": "81100", "city": "Johor Bahru"}


class Mock:
    """The env's MyInvois: a Client wired to the shared Fake transport."""
    def __init__(self):
        self.f = Fake()
        self.client = mi.Client("cid", "secret", http=httpx.Client(transport=httpx.MockTransport(self.f)))


def ready(e, tin="C9876543210", amount="1000.00", customer="Ali Hardware", title="Sign", due_in=10, send=True):
    """A hand-made invoiced order whose customer has e-invoice details, and a MyInvois mock on the services."""
    if not hasattr(e, "mock"):
        e.mock = Mock()
        e.svc.myinvois = e.mock.client
        e.c.put("/api/settings/einvoice", json=SETTINGS, headers=e.O)
        e.sql("update tenants set ssm_no='202301012345', address='12 Jalan Maju', issuer_phone='+60123456789'")
    j = hand_job(e, amount, title=title)
    p = e.sql("insert into parties(tenant_id, role, name, contact, address, tin, postcode, city, state_code) select tenant_id, 'customer', %s, 'tg:1', '5 Jalan Ali', %s, '50480', 'Kuala Lumpur', '14' from jobs where id=%s returning id",
              (customer, tin, j))[0]["id"]
    e.sql("update jobs set party_id=%s where id=%s", (p, j))
    inv = e.c.post(f"/api/jobs/{j}/invoice", json={"due_on": str(TODAY + timedelta(days=due_in)), "override_reason": "tested before delivery"}, headers=e.O).json()
    return j, inv["id"], p


def sent(e):
    return [c for c in e.mock.f.calls if c[1].endswith("/documentsubmissions")]


def test_settings_are_owner_only_and_validated(env):
    e = env
    err(e.c.get("/api/settings/einvoice", headers=e.S), 403, "owner_only")
    err(e.c.put("/api/settings/einvoice", json=SETTINGS, headers=e.S), 403, "owner_only")
    for bad in ({"tin": "x"}, {"msic": "4791"}, {"state": "18"}, {"postcode": "811"}, {"tax_type": "03"}):
        err(e.c.put("/api/settings/einvoice", json={**SETTINGS, **bad}, headers=e.O), 422, "invalid_request")
    r = e.c.put("/api/settings/einvoice", json={**SETTINGS, "tin": "c1234567890"}, headers=e.O).json()
    assert r["configured"] and r["tin"] == "C1234567890" and r["production"] is False
    g = e.c.get("/api/settings/einvoice", headers=e.O).json()
    assert g["states"]["14"] == "Kuala Lumpur" and "connected" in g


def test_preview_lists_what_is_missing_then_is_ready(env):
    e = env
    j = hand_job(e, "500.00")
    inv = e.c.post(f"/api/jobs/{j}/invoice", json={"override_reason": "tested before delivery"}, headers=e.O).json()["id"]
    p = e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()
    assert p["ready"] is False and p["environment"] == "sandbox"
    assert any("Set up your e-invoice details" in x for x in p["problems"]) and any("Your business: Tax Identification Number" in x for x in p["problems"])
    assert any(x.startswith("The customer") for x in p["problems"])
    j2, inv2, _ = ready(e)
    p = e.c.get(f"/api/deal-docs/{inv2}/einvoice", headers=e.O).json()
    assert p["problems"] == [] and p["ready"] and p["totals"]["payable"] == "1000.00"
    i = p["document"]["Invoice"][0]
    assert i["ID"][0]["_"].startswith("INV-") and i["AccountingCustomerParty"][0]["Party"][0]["PartyLegalEntity"][0]["RegistrationName"][0]["_"] == "Ali Hardware"
    assert sent(e) == []                                                              # a preview sends nothing


def test_submit_sends_once_logs_it_and_a_second_try_is_refused(env):
    e = env
    j, inv, _ = ready(e)
    r = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O)
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["status"] == "submitted" and s["doc_uuid"] == "U1" and s["submission_uid"] == "SUB1" and s["kind"] == "invoice" and s["production"] is False
    assert len(sent(e)) == 1
    body = json.loads(sent(e)[0][3])["documents"][0]
    assert body["codeNumber"] == s["doc_no"] and body["format"] == "JSON"
    err(e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O), 409, "already_submitted")
    assert len(sent(e)) == 1
    row = e.sql("select document_hash, document is not null d, status from einvoice_submissions")[0]
    assert row["d"] and len(row["document_hash"]) == 64
    assert e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()["submission"]["status"] == "submitted"
    assert any("sent to LHDN (sandbox)" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())


def test_submit_is_refused_while_anything_is_missing_and_for_staff(env):
    e = env
    j, inv, p = ready(e, tin="C9876543210")
    e.sql("update parties set tin=null where id=%s", (p,))
    r = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O)
    assert r.status_code == 422 and r.json()["error"]["code"] == "einvoice_not_ready" and "TIN is missing" in r.json()["error"]["message"] and sent(e) == []
    err(e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.S), 403, "owner_only")
    err(e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.S), 403, "owner_only")
    assert e.c.put(f"/api/contacts/{p}/einvoice", json={"tin": "c9876543210", "postcode": "50480", "city": "Kuala Lumpur", "state_code": "14"}, headers=e.O).json()["tin"] == "C9876543210"
    assert e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).status_code == 201


def test_without_myinvois_credentials_nothing_is_sent(env, monkeypatch):
    e = env
    j, inv, _ = ready(e)
    e.svc.myinvois = None
    monkeypatch.delenv("MYINVOIS_CLIENT_ID", raising=False)
    monkeypatch.delenv("MYINVOIS_CLIENT_SECRET", raising=False)
    err(e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O), 409, "einvoice_off")
    assert e.sql("select count(*) n from einvoice_submissions")[0]["n"] == 0


def test_a_document_lhdn_rejects_is_logged_and_can_be_sent_again(env):
    e = env
    j, inv, _ = ready(e)
    e.mock.f.submit_resp = httpx.Response(202, json={"submissionUid": "S2", "acceptedDocuments": [], "rejectedDocuments": [{"invoiceCodeNumber": "x", "error": {"message": "TIN does not match the name"}}]})
    r = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O)
    assert r.status_code == 422 and r.json()["status"] == "rejected" and r.json()["errors"] == ["TIN does not match the name"]
    e.mock.f.submit_resp = None
    assert e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).status_code == 201                   # the rejected one no longer blocks
    assert [x["status"] for x in e.sql("select status from einvoice_submissions order by created_at")] == ["rejected", "submitted"]


def test_a_network_failure_leaves_nothing_behind_to_block_a_retry(env):
    e = env
    j, inv, _ = ready(e)
    e.mock.f.submit_resp = httpx.Response(500, json={})
    err(e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O), 502, "einvoice_submit_failed")
    assert e.sql("select count(*) n from einvoice_submissions")[0]["n"] == 0
    e.mock.f.submit_resp = None
    assert e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).status_code == 201


def test_refresh_follows_lhdn_status_and_cancel_is_final(env):
    e = env
    j, inv, _ = ready(e)
    sid = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).json()["id"]
    r = e.c.post(f"/api/einvoice/{sid}/refresh", headers=e.O).json()
    assert r["status"] == "valid" and r["long_id"] == "LONG1"
    e.mock.f.status_resp = httpx.Response(200, json={"status": "Invalid", "validationResults": {"validationSteps": [{"status": "Invalid", "error": {"propertyPath": "Invoice.ID", "error": "duplicate"}}]}})
    r = e.c.post(f"/api/einvoice/{sid}/refresh", headers=e.O).json()
    assert r["status"] == "invalid" and r["errors"] == ["Invoice.ID duplicate"]
    e.mock.f.status_resp = None
    err(e.c.post(f"/api/einvoice/{sid}/cancel", json={"reason": "x"}, headers=e.O), 422, "invalid_request")
    err(e.c.post(f"/api/einvoice/{sid}/cancel", json={"reason": "wrong customer"}, headers=e.O), 409, "not_cancellable")      # invalid documents are not cancelled
    e.mock.f.status_resp = httpx.Response(200, json={"status": "Valid", "longId": "L"})
    e.c.post(f"/api/einvoice/{sid}/refresh", headers=e.O)
    e.mock.f.status_resp = None
    c = e.c.post(f"/api/einvoice/{sid}/cancel", json={"reason": "wrong customer"}, headers=e.O)
    assert c.status_code == 200 and c.json()["status"] == "cancelled"
    assert any("cancelled at LHDN: wrong customer" in a["event"] for a in e.c.get("/api/audit", headers=e.O).json())
    with pytest.raises(psycopg.Error):
        e.sql("update einvoice_submissions set status='valid'")                        # a cancelled document stays cancelled
    assert e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).status_code == 201     # and the invoice can be re-sent


def test_a_credit_note_needs_the_invoice_accepted_first(env):
    e = env
    j, inv, _ = ready(e, amount="1000.00")
    cn = e.c.post(f"/api/jobs/{j}/credit-notes", json={"amount": "100.00", "reason": "Failed reprint"}, headers=e.O)
    assert cn.status_code == 201, cn.text
    cn = cn.json()["id"]
    p = e.c.get(f"/api/deal-docs/{cn}/einvoice", headers=e.O).json()
    assert p["ready"] is False and any("Submit the invoice first" in x for x in p["problems"])
    e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O)
    p = e.c.get(f"/api/deal-docs/{cn}/einvoice", headers=e.O).json()
    assert p["problems"] == [] and p["document"]["Invoice"][0]["InvoiceTypeCode"][0]["_"] == "02"
    assert p["document"]["Invoice"][0]["BillingReference"][0]["InvoiceDocumentReference"][0]["UUID"][0]["_"] == "U1"
    assert p["totals"]["payable"] == "100.00"
    assert e.c.post(f"/api/deal-docs/{cn}/einvoice/submit", headers=e.O).status_code == 201


def test_money_given_back_is_a_refund_note_at_lhdn(env):
    e = env
    j, inv, _ = ready(e, amount="1000.00")
    e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O)
    owed = e.c.get(f"/api/jobs/{j}/chain", headers=e.O).json()["balance"]
    assert e.c.post(f"/api/jobs/{j}/payments", json={"amount": owed, "method": "cash", "paid_on": "2026-01-02", "purpose": "balance", "idempotency_key": "all-of-it"}, headers=e.O).status_code == 201
    cn = e.c.post(f"/api/jobs/{j}/credit-notes", json={"amount": "100.00", "reason": "Returned", "refund_method": "transfer"}, headers=e.O)
    assert cn.status_code == 201, cn.text
    p = e.c.get(f"/api/deal-docs/{cn.json()['id']}/einvoice", headers=e.O).json()
    assert p["problems"] == [] and p["document"]["Invoice"][0]["InvoiceTypeCode"][0]["_"] == "04"
    assert p["document"]["Invoice"][0]["BillingReference"][0]["InvoiceDocumentReference"][0]["UUID"][0]["_"] == "U1"


def test_only_invoices_and_credit_notes_are_e_invoices(env):
    e = env
    j, inv, _ = ready(e)
    pf = e.c.post(f"/api/jobs/{j}/proforma", json={"deposit_pct": 30}, headers=e.O).json()["id"]
    err(e.c.get(f"/api/deal-docs/{pf}/einvoice", headers=e.O), 409, "not_einvoiceable")
    err(e.c.get("/api/deal-docs/00000000-0000-0000-0000-000000000001/einvoice", headers=e.O), 404, "not_found")
    e.c.post(f"/api/deal-docs/{inv}/void", json={"reason": "wrong customer"}, headers=e.O)
    err(e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O), 409, "void")


def test_consolidated_covers_walk_ins_only_and_only_once(env, monkeypatch):
    e = env
    j1, inv1, _ = ready(e, tin="C9876543210", amount="500.00", customer="Has TIN", title="A")           # has a TIN: not a walk-in
    j2, inv2, p2 = ready(e, amount="120.00", customer="Walk In", title="B")
    j3, inv3, p3 = ready(e, amount="80.00", customer="Another", title="C")
    e.sql("update parties set tin=null where id = any(%s)", ([p2, p3],))
    err(e.c.post("/api/einvoice/consolidated", json={"month": TODAY.strftime("%Y-%m")}, headers=e.O), 422, "month_not_over")
    first = TODAY.replace(day=1)
    last_month = (first - timedelta(days=1)).strftime("%Y-%m")
    err(e.c.post("/api/einvoice/consolidated", json={"month": last_month}, headers=e.O), 409, "nothing_to_consolidate")   # they were issued this month
    later = (TODAY.replace(day=1) + timedelta(days=40)).replace(day=1)
    monkeypatch.setattr(pipeline, "today_my", lambda: later)
    this_month = TODAY.strftime("%Y-%m")
    dry = e.c.post("/api/einvoice/consolidated", json={"month": this_month, "dry_run": True}, headers=e.O).json()
    assert dry["dry_run"] and [i["doc_no"] for i in dry["invoices"]] == sorted(i["doc_no"] for i in dry["invoices"]) and len(dry["invoices"]) == 2
    assert dry["totals"]["payable"] == "200.00" and dry["ready"] and sent(e) == []
    r = e.c.post("/api/einvoice/consolidated", json={"month": this_month}, headers=e.O)
    assert r.status_code == 201, r.text
    assert r.json()["kind"] == "consolidated" and r.json()["period"] == this_month and r.json()["doc_no"] == f"CONS-{this_month}"
    doc = json.loads(__import__("base64").b64decode(json.loads(sent(e)[-1][3])["documents"][0]["document"]))
    cust = doc["Invoice"][0]["AccountingCustomerParty"][0]["Party"][0]
    assert cust["PartyIdentification"][0]["ID"][0]["_"] == mi.GENERAL_PUBLIC_TIN and len(doc["Invoice"][0]["InvoiceLine"]) == 2
    err(e.c.post("/api/einvoice/consolidated", json={"month": this_month}, headers=e.O), 409, "nothing_to_consolidate")   # already covered
    assert e.c.post(f"/api/deal-docs/{inv1}/einvoice/submit", headers=e.O).status_code == 201                              # the one with a TIN goes on its own


def test_other_businesses_see_nothing_and_the_log_is_append_only(env):
    e = env
    j, inv, _ = ready(e)
    sid = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).json()["id"]
    other = other_tenant(e)
    assert e.c.get("/api/einvoice", headers=other).json() == []
    err(e.c.post(f"/api/einvoice/{sid}/refresh", headers=other), 404, "not_found")
    err(e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=other), 404, "not_found")
    assert len(e.c.get("/api/einvoice", headers=e.O).json()) == 1
    for q in ("delete from einvoice_submissions", "update einvoice_submissions set document_hash='x'", "update einvoice_submissions set doc_no='X'"):
        with pytest.raises(psycopg.Error):
            e.sql(q)


def test_a_customer_erase_clears_their_tin_and_address_parts(env):
    e = env
    j, inv, p = ready(e)
    ex = e.c.get(f"/api/parties/{p}/export", headers=e.O).json()["party"]
    assert ex["tin"] == "C9876543210" and ex["postcode"] == "50480" and ex["state_code"] == "14"          # the export includes them
    assert e.c.post(f"/api/parties/{p}/erase", headers=e.O).status_code == 200
    row = e.sql("select tin, postcode, city, state_code from parties where id=%s", (p,))[0]
    assert row == {"tin": None, "postcode": None, "city": None, "state_code": None}


def test_a_valid_e_invoice_links_to_lhdn_and_prints_its_qr_only_when_real(env, monkeypatch):
    from src import quote_pdf
    e = env
    seen, draw = [], quote_pdf.render
    monkeypatch.setattr(quote_pdf, "render", lambda kind, m, *a: seen.append(m.get("einvoice_url")) or draw(kind, m, *a))
    pdf = lambda i: e.c.get(f"/api/deal-docs/{i}/pdf", headers=e.O)
    j, inv, _ = ready(e)
    s = e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).json()
    assert s["link"] is None and pdf(inv).status_code == 200 and seen == [None]
    s = e.c.post(f"/api/einvoice/{s['id']}/refresh", headers=e.O).json()
    assert s["status"] == "valid" and s["link"] == f"https://preprod.myinvois.hasil.gov.my/{s['doc_uuid']}/share/{s['long_id']}"
    assert pdf(inv).status_code == 200 and seen[-1] is None  # a sandbox trial is not a tax record
    plain = len(pdf(inv).content)
    e.sql("update tenants set einvoice_production=true")
    j2, inv2, _ = ready(e, customer="Second Buyer", title="Sign 2")
    s2 = e.c.post(f"/api/deal-docs/{inv2}/einvoice/submit", headers=e.O).json()
    s2 = e.c.post(f"/api/einvoice/{s2['id']}/refresh", headers=e.O).json()
    r = pdf(inv2)
    assert r.status_code == 200 and seen[-1] == s2["link"] == f"https://myinvois.hasil.gov.my/{s2['doc_uuid']}/share/{s2['long_id']}" and len(r.content) > plain
