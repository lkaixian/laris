"""LHDN MyInvois (src/myinvois.py): the document built from frozen invoice lines, the pre-submission check, consolidated e-invoices, credit notes, packing
and hashing, and the API client against a mocked MyInvois. No network."""
import base64
import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal as D

import httpx
import pytest

from src import myinvois as mi

NOW = datetime(2026, 7, 1, 2, 30, 5, tzinfo=timezone.utc)
SUP = {"name": "Kedai Maju Sdn Bhd", "tin": "C1234567890", "brn": "202301012345", "sst_no": "W10-1234-56789012", "msic": "47911", "msic_desc": "Retail via internet",
       "address": "12 Jalan Maju\nTaman Maju", "postcode": "81100", "city": "Johor Bahru", "state": "01", "phone": "+60123456789", "email": "hi@maju.test"}
BUY = {"name": "Ali Hardware", "tin": "C9876543210", "brn": "198701000123", "address": "5 Jalan Ali", "postcode": "50480", "city": "Kuala Lumpur", "state": "14", "phone": "+60111111111"}
LINES = [{"description": "Acrylic signboard", "qty": "3", "uom": "pcs", "unit_price": "100.00", "discount_pct": None, "amount": "300.00"},
         {"description": "Header row", "is_header": True},
         {"description": "Vinyl", "qty": "2.5", "uom": "m", "unit_price": "10.00", "discount_pct": "10", "amount": "22.50"}]


def inv(**kw):
    return mi.build(kind="invoice", doc_no="INV-2026-0001", supplier=SUP, buyer=BUY, lines=LINES, tax_total="19.35", now=NOW, **kw)


def test_the_document_has_the_required_structure_and_exact_money():
    d = inv()
    i = d["Invoice"][0]
    assert d["_D"].endswith("Invoice-2") and i["ID"][0]["_"] == "INV-2026-0001"
    assert i["IssueDate"][0]["_"] == "2026-07-01" and i["IssueTime"][0]["_"] == "02:30:05Z"
    assert i["InvoiceTypeCode"][0] == {"_": "01", "listVersionID": "1.0"} and i["DocumentCurrencyCode"][0]["_"] == "MYR"
    assert mi.totals(d) == {"net": D("322.50"), "tax": D("19.35"), "payable": D("341.85")}
    ls = i["InvoiceLine"]
    assert len(ls) == 2 and ls[0]["InvoicedQuantity"][0] == {"_": 3.0, "unitCode": "C62"} and ls[1]["InvoicedQuantity"][0]["unitCode"] == "MTR"
    assert ls[1]["AllowanceCharge"][0]["Amount"][0]["_"] == 2.5 and "AllowanceCharge" not in ls[0]          # 2.5 x 10 = 25.00, less 10% = 22.50
    taxes = [D(str(l["TaxTotal"][0]["TaxAmount"][0]["_"])) for l in ls]
    assert sum(taxes) == D("19.35")                                                                          # the lines add up to the document's SST exactly
    ids = {p["ID"][0]["schemeID"]: p["ID"][0]["_"] for p in i["AccountingSupplierParty"][0]["Party"][0]["PartyIdentification"]}
    assert ids == {"TIN": "C1234567890", "BRN": "202301012345", "SST": "W10-1234-56789012", "TTX": "NA"}
    sp = i["AccountingSupplierParty"][0]["Party"][0]
    assert sp["IndustryClassificationCode"][0]["_"] == "47911" and sp["PostalAddress"][0]["CountrySubentityCode"][0]["_"] == "01"
    assert [l["Line"][0]["_"] for l in sp["PostalAddress"][0]["AddressLine"]] == ["12 Jalan Maju", "Taman Maju"]
    assert i["AccountingCustomerParty"][0]["Party"][0]["PartyLegalEntity"][0]["RegistrationName"][0]["_"] == "Ali Hardware"
    json.dumps(d)                                                                                            # serialisable: no Decimal slipped through


def test_no_sst_means_tax_category_not_applicable_and_zero_everywhere():
    d = mi.build(kind="invoice", doc_no="X1", supplier=SUP, buyer=BUY, lines=LINES, tax_total=None, now=NOW)
    t = d["Invoice"][0]["TaxTotal"][0]
    assert mi.totals(d)["tax"] == 0 and t["TaxSubtotal"][0]["TaxCategory"][0]["ID"][0]["_"] == "06"
    assert all("Percent" not in l["TaxTotal"][0]["TaxSubtotal"][0] for l in d["Invoice"][0]["InvoiceLine"])


def test_service_tax_type_and_the_blended_rate_per_line():
    d = mi.build(kind="invoice", doc_no="X2", supplier=SUP, buyer=BUY, lines=[{"description": "Design", "qty": 1, "uom": "hour", "unit_price": "100", "amount": "100.00"}], tax_total="8.00", tax_type="02", now=NOW)
    l = d["Invoice"][0]["InvoiceLine"][0]["TaxTotal"][0]["TaxSubtotal"][0]
    assert l["Percent"][0]["_"] == 8.0 and l["TaxCategory"][0]["ID"][0]["_"] == "02"
    with pytest.raises(ValueError):
        mi.build(kind="invoice", doc_no="X", supplier=SUP, buyer=BUY, lines=LINES, tax_total="1", tax_type="09", now=NOW)


@pytest.mark.parametrize("amts,tax", [(["100.00", "100.00", "100.00"], "8.00"), (["0.01", "0.01"], "0.01"), (["33.33", "66.67", "10.00"], "8.80"), (["1.00"], "0.08"), ([], "5")])
def test_tax_allocation_always_adds_up(amts, tax):
    out = mi.allocate_tax([D(a) for a in amts], D(tax))
    assert len(out) == len(amts)
    assert not amts or sum(out) == D(tax) and all(o >= 0 for o in out)


def test_a_credit_note_needs_its_original_and_names_it():
    with pytest.raises(mi.EInvoiceError) as e:
        mi.build(kind="credit_note", doc_no="CN-1", supplier=SUP, buyer=BUY, lines=LINES, tax_total=None, now=NOW)
    assert e.value.code == "no_original"
    d = mi.build(kind="credit_note", doc_no="CN-1", supplier=SUP, buyer=BUY, lines=LINES[:1], tax_total=None, now=NOW, original={"uuid": "ABC123", "no": "INV-2026-0001"}, note="Failed reprint")
    i = d["Invoice"][0]
    assert i["InvoiceTypeCode"][0]["_"] == "02" and i["BillingReference"][0]["InvoiceDocumentReference"][0]["UUID"][0]["_"] == "ABC123" and i["Note"][0]["_"] == "Failed reprint"


def test_a_consolidated_document_is_for_the_general_public():
    lines = [{"description": "INV-1", "qty": 1, "uom": "lot", "unit_price": "50.00", "amount": "50.00"}, {"description": "INV-2", "qty": 1, "uom": "lot", "unit_price": "70.00", "amount": "70.00"}]
    d = mi.build(kind="invoice", doc_no="CONS-2026-06", supplier=SUP, buyer=None, lines=lines, tax_total="0", now=NOW, consolidated=True)
    c = d["Invoice"][0]["AccountingCustomerParty"][0]["Party"][0]
    assert {p["ID"][0]["schemeID"]: p["ID"][0]["_"] for p in c["PartyIdentification"]}["TIN"] == mi.GENERAL_PUBLIC_TIN
    assert c["PartyLegalEntity"][0]["RegistrationName"][0]["_"] == "General Public"
    assert all(l["Item"][0]["CommodityClassification"][0]["ItemClassificationCode"][0]["_"] == "004" for l in d["Invoice"][0]["InvoiceLine"]) and mi.totals(d)["payable"] == D("120.00")


def test_problems_say_what_is_missing_in_plain_words():
    assert mi.problems(SUP, BUY) == []
    assert mi.problems(SUP, {}, consolidated=True) == []                           # a consolidated document needs no buyer
    p = mi.problems({"name": "X"}, {"name": "Y"})
    assert any("Tax Identification Number" in x and x.startswith("Your business") for x in p) and any("MSIC" in x for x in p)
    assert any(x.startswith("The customer: TIN is missing") and "consolidated" in x for x in p)
    bad = mi.problems({**SUP, "msic": "4791", "state": "99", "tin": "bad tin!"}, {**BUY, "state": "00"})
    assert any("five digits" in x for x in bad) and any("state code" in x for x in bad) and any("TIN should be letters" in x for x in bad) and any("The customer: state" in x for x in bad)


def test_pack_hashes_the_exact_bytes_it_sends():
    d = inv()
    p = mi.pack(d)
    raw = base64.b64decode(p["document"])
    assert hashlib.sha256(raw).hexdigest() == p["documentHash"] and p["format"] == "JSON" and p["codeNumber"] == "INV-2026-0001"
    assert json.loads(raw) == d and b'": ' not in raw and b'", ' not in raw      # minified: no space after a colon or comma
    huge = {"Invoice": [{"ID": [{"_": "X"}], "pad": "x" * 400_000}]}
    with pytest.raises(mi.EInvoiceError) as e:
        mi.pack(huge)
    assert e.value.code == "too_big"


def test_units_default_to_one_unit():
    assert mi.unit_code("KG") == "KGM" and mi.unit_code("sheet") == "SHT" and mi.unit_code("weird") == "C62" and mi.unit_code(None) == "C62"


# ---------------------------------------------------------------- the client
class Fake:
    def __init__(self):
        self.calls, self.tokens, self.submit_resp, self.status_resp, self.token_resp = [], 0, None, None, None

    def __call__(self, req: httpx.Request):
        self.calls.append((req.method, req.url.path, dict(req.headers), req.content))
        if req.url.path == "/connect/token":
            self.tokens += 1
            return self.token_resp or httpx.Response(200, json={"access_token": f"tok{self.tokens}", "expires_in": 3600})
        if req.url.path.endswith("/documentsubmissions"):
            return self.submit_resp or httpx.Response(202, json={"submissionUid": "SUB1", "acceptedDocuments": [{"uuid": "U1", "invoiceCodeNumber": "INV-2026-0001"}], "rejectedDocuments": []})
        if req.url.path.endswith("/details"):
            return self.status_resp or httpx.Response(200, json={"status": "Valid", "longId": "LONG1"})
        if "/state/" in req.url.path:
            return self.status_resp or httpx.Response(200, json={})
        return httpx.Response(404)


def client(f, now=lambda: 0.0, production=False):
    return mi.Client("cid", "secret", production=production, http=httpx.Client(transport=httpx.MockTransport(f)), clock=now)


def test_login_is_on_behalf_of_the_business_and_cached():
    f = Fake()
    c = client(f)
    assert c.token("C1") == "tok1" and c.token("C1") == "tok1" and f.tokens == 1
    assert c.token("C2") == "tok2"                                              # another business: its own login
    m, path, h, body = f.calls[0]
    assert path == "/connect/token" and h["onbehalfof"] == "C1" and b"grant_type=client_credentials" in body and b"scope=InvoicingAPI" in body
    t = [0.0]
    c2 = client(f, now=lambda: t[0])
    c2.token("C1"); t[0] = 4000; c2.token("C1")
    assert f.tokens == 4                                                         # expired: logs in again


def test_submit_sends_the_packed_document_with_the_token():
    f = Fake()
    c = client(f)
    out = c.submit("C1", [mi.pack(inv())])
    assert out == {"submissionUid": "SUB1", "accepted": [{"uuid": "U1", "invoiceCodeNumber": "INV-2026-0001"}], "rejected": []}
    m, path, h, body = f.calls[-1]
    assert (m, path) == ("POST", "/api/v1.0/documentsubmissions") and h["authorization"] == "Bearer tok1" and h["onbehalfof"] == "C1"
    assert json.loads(body)["documents"][0]["codeNumber"] == "INV-2026-0001"


def test_the_environment_picks_the_host():
    assert mi.Client("a", "b").base == mi.SANDBOX and mi.Client("a", "b", production=True).base == mi.PRODUCTION


@pytest.mark.parametrize("status,code", [(401, "login_refused"), (403, "login_refused"), (500, "login_failed")])
def test_login_failures_are_named(status, code):
    f = Fake()
    f.token_resp = httpx.Response(status, json={})
    with pytest.raises(mi.EInvoiceError) as e:
        client(f).submit("C1", [])
    assert e.value.code == code


@pytest.mark.parametrize("status,body,code", [(429, {}, "rate_limited"), (400, {"error": {"message": "duplicate"}}, "rejected"), (500, {}, "submit_failed")])
def test_submit_failures_are_named(status, body, code):
    f = Fake()
    f.submit_resp = httpx.Response(status, json=body)
    with pytest.raises(mi.EInvoiceError) as e:
        client(f).submit("C1", [mi.pack(inv())])
    assert e.value.code == code and ("duplicate" in str(e.value) or code != "rejected")


def test_rejected_documents_come_back_with_their_reason():
    f = Fake()
    f.submit_resp = httpx.Response(202, json={"submissionUid": "S", "acceptedDocuments": [], "rejectedDocuments": [{"invoiceCodeNumber": "INV-1", "error": {"message": "bad TIN"}}]})
    assert client(f).submit("C1", [mi.pack(inv())])["rejected"][0]["error"]["message"] == "bad TIN"


def test_status_and_cancel():
    f = Fake()
    c = client(f)
    assert c.status("C1", "U1") == {"status": "Valid", "long_id": "LONG1", "errors": []}
    f.status_resp = httpx.Response(200, json={"status": "Invalid", "validationResults": {"validationSteps": [{"status": "Valid"}, {"status": "Invalid", "error": {"propertyPath": "Invoice.TaxTotal", "error": "sum mismatch"}}]}})
    assert c.status("C1", "U1")["errors"] == ["Invoice.TaxTotal sum mismatch"]
    f.status_resp = httpx.Response(404)
    with pytest.raises(mi.EInvoiceError) as e:
        c.status("C1", "NOPE")
    assert e.value.code == "not_found"
    f.status_resp = None
    c.cancel("C1", "U1", "wrong customer")
    m, path, h, body = f.calls[-1]
    assert m == "PUT" and path == "/api/v1.0/documents/state/U1/state" and json.loads(body) == {"status": "cancelled", "reason": "wrong customer"}
    f.status_resp = httpx.Response(400, json={"error": {"message": "past 72 hours"}})
    with pytest.raises(mi.EInvoiceError, match="past 72 hours"):
        c.cancel("C1", "U1", "late")


def test_a_network_failure_is_a_clean_error():
    def boom(req):
        raise httpx.ConnectError("down")
    with pytest.raises(mi.EInvoiceError) as e:
        mi.Client("a", "b", http=httpx.Client(transport=httpx.MockTransport(boom))).token("C1")
    assert e.value.code == "unreachable" and "down" not in str(e.value)


def test_tax_numbers_are_written_the_way_lhdn_wants():
    assert [mi.clean_tin(x) for x in ("og 1234567080", "SG99999999000", "C00123450", "cs00100", "IG00123", " ei00000000010", None)] == \
        ["IG1234567080", "IG99999999000", "C123450", "CS100", "IG00123", "EI00000000010", ""]


def test_2026_rules_for_the_state_and_the_company_number():
    ok = {"name": "Kedai", "tin": "C1234567890", "brn": "202001000001", "msic": "47911", "address": "1 Jalan A", "postcode": "86400", "city": "Batu Pahat", "phone": "0123456789", "state": "01"}
    assert mi.problems(ok, ok) == []
    assert "Not Applicable" in mi.problems({**ok, "state": "17"}, ok)[0] and "Not Applicable" in mi.problems(ok, {**ok, "state": "17"})[0]
    assert mi.problems(ok, {**ok, "state": "17", "country3": "SGP"}) == [] and mi.problems({**ok, "state": "17"}, {}, consolidated=True) == []
    assert "ends with 0" in mi.problems(ok, {**ok, "tin": "C1234567891"})[0] and mi.problems(ok, {**ok, "tin": "IG12345678901"}) == []


def test_lhdns_own_error_names_become_plain_words():
    f = Fake()
    c = client(f)
    for code, words in (("OperationPeriodOver", "72 hours"), ("ActiveReferencingDocuments", "refers to this one")):
        f.status_resp = httpx.Response(400, json={"error": {"code": "BadRequest", "message": "x", "details": [{"code": code}]}})
        with pytest.raises(mi.EInvoiceError, match=words):
            c.cancel("C1", "U1", "late")
    f.submit_resp = httpx.Response(422, json={"error": {"code": "DuplicateSubmission"}})
    with pytest.raises(mi.EInvoiceError, match="last 10 minutes"):
        c.submit("C1", [])
    f.submit_resp = httpx.Response(403, json={"error": {"code": "IncorrectSubmitter"}})
    with pytest.raises(mi.EInvoiceError, match="add LARIS as an intermediary"):
        c.submit("C1", [])
