"""Accounting export: the CSV layouts (pure) and the API against a real (PGlite) database."""
import csv
import io
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from src import accounting_export as ax
from src import pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job, pay

TODAY = pipeline.today_my()


def rows_of(text):
    return list(csv.reader(io.StringIO(text)))


INV = {"doc_no": "INV-2026-0001", "kind": "invoice", "issued_on": date(2026, 6, 3), "due_on": date(2026, 7, 3), "customer": "=Ali Hardware", "email": "a@x.test", "address": "5 Jalan Ali",
       "ssm_no": "123", "tin": "C1", "terms": "Net 30", "tax_total": "8.00", "total": "108.00", "against": None,
       "lines": [{"description": "Sign", "qty": "2", "uom": "pcs", "unit_price": "30.00", "discount_pct": None, "amount": "60.00"}, {"description": "Header", "is_header": True},
                 {"description": "Vinyl", "qty": "1", "uom": "m", "unit_price": "40.00", "discount_pct": None, "amount": "40.00"}]}
CN = {**INV, "doc_no": "CN-2026-0001", "kind": "credit_note", "lines": [{"description": "Credit: reprint", "qty": "1", "uom": "lot", "unit_price": "10.00", "amount": "10.00"}], "tax_total": "0.80", "total": "10.80", "against": "INV-2026-0001"}


def test_generic_one_row_per_line_with_sst_spread_exactly():
    r = rows_of(ax.invoices_csv([INV], "generic"))
    assert tuple(r[0]) == ax.GENERIC_HEAD and len(r) == 3                                # headers are skipped
    assert [x[ax.GENERIC_HEAD.index("SST")] for x in r[1:]] == ["4.80", "3.20"] and sum(D(x[ax.GENERIC_HEAD.index("SST")]) for x in r[1:]) == D("8.00")
    assert sum(D(x[ax.GENERIC_HEAD.index("Line Total")]) for x in r[1:]) == D("108.00")
    assert r[1][ax.GENERIC_HEAD.index("Customer")] == "'=Ali Hardware"                  # a formula in a name is defused
    assert r[1][1] == "2026-06-03" and r[1][2] == "2026-07-03"


def test_a_credit_note_is_negative():
    r = rows_of(ax.invoices_csv([CN], "generic"))
    assert r[1][ax.GENERIC_HEAD.index("Line Amount")] == "-10.00" and r[1][ax.GENERIC_HEAD.index("SST")] == "-0.80" and r[1][-1] == "INV-2026-0001"


def test_xero_layout():
    r = rows_of(ax.invoices_csv([INV], "xero", account_code="4000", tax_label="SST 8%"))
    assert tuple(r[0]) == ax.XERO_HEAD and r[0][0] == "*ContactName"
    row = dict(zip(ax.XERO_HEAD, r[1]))
    assert row["*InvoiceNumber"] == "INV-2026-0001" and row["*AccountCode"] == "4000" and row["*TaxType"] == "SST 8%" and row["*Quantity"] == "2" and row["*UnitAmount"] == "30.00"
    assert row["*InvoiceDate"] == "2026-06-03" and row["*DueDate"] == "2026-07-03" and row["Total"] == "108.00"
    nt = rows_of(ax.invoices_csv([{**INV, "tax_total": None, "total": "100.00", "due_on": None}], "xero"))
    assert dict(zip(ax.XERO_HEAD, nt[1]))["*TaxType"] == "NONE" and dict(zip(ax.XERO_HEAD, nt[1]))["*DueDate"] == "2026-06-03"       # due date defaults to the invoice date


def test_quickbooks_layout():
    r = rows_of(ax.invoices_csv([INV], "quickbooks"))
    row = dict(zip(ax.QBO_HEAD, r[1]))
    assert tuple(r[0]) == ax.QBO_HEAD and row["InvoiceNo"] == "INV-2026-0001" and row["ItemAmount"] == "60.00" and row["ItemTaxAmount"] == "4.80" and row["Terms"] == "Net 30"


def test_unknown_format_and_empty_input():
    with pytest.raises(ValueError):
        ax.invoices_csv([INV], "sap")
    assert rows_of(ax.invoices_csv([], "generic")) == [list(ax.GENERIC_HEAD)]


def test_payments_csv_negates_reversals():
    r = rows_of(ax.payments_csv([{"paid_on": date(2026, 6, 4), "invoice_no": "INV-1", "customer": "Ali", "amount": D("50"), "method": "transfer", "reference": "R1", "purpose": "deposit", "reverses": None},
                                 {"paid_on": date(2026, 6, 5), "invoice_no": "INV-1", "customer": "Ali", "amount": D("50"), "method": "transfer", "reference": None, "purpose": "deposit", "reverses": "x"}]))
    assert r[1][3] == "50.00" and r[2][3] == "-50.00" and r[2][7] == "yes"


# ---------------------------------------------------------------- API
def invoiced(e, amount="400.00", title="Sign"):
    j = hand_job(e, amount, title=title)
    r = e.c.post(f"/api/jobs/{j}/invoice", json={"due_on": str(TODAY + timedelta(days=14)), "override_reason": "tested before delivery"}, headers=e.O)
    assert r.status_code == 201, r.text
    return j, r.json()


def get(e, **kw):
    return e.c.get("/api/accounting/export", params={"from": str(TODAY - timedelta(days=1)), "to": str(TODAY), **kw}, headers=kw.pop("who", None) or e.O)


def test_api_exports_invoices_credit_notes_and_payments(env):
    e = env
    j, inv = invoiced(e, "400.00")
    assert e.c.post(f"/api/jobs/{j}/credit-notes", json={"amount": "50.00", "reason": "Failed reprint"}, headers=e.O).status_code == 201
    assert pay(e, j, "100.00", purpose="deposit", paid_on=str(TODAY)).status_code == 201
    r = get(e)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv") and "invoices-generic" in r.headers["content-disposition"]
    rows = rows_of(r.text)
    head = rows[0]
    assert [x[head.index("Invoice No")] for x in rows[1:]] == [inv["doc_no"], rows[2][0]] and rows[2][0].startswith("CN-")
    assert [D(x[head.index("Line Total")]) for x in rows[1:]] == [D("400.00"), D("-50.00")]                 # the credit note nets it
    assert rows[2][-1] == inv["doc_no"]
    x = rows_of(get(e, format="xero", account_code="4000").text)
    assert x[0][0] == "*ContactName" and dict(zip(x[0], x[1]))["*AccountCode"] == "4000"
    p = rows_of(get(e, kind="payments").text)
    assert p[0][0] == "Payment Date" and p[1][1] == inv["doc_no"] and p[1][3] == "100.00" and len(p) == 2


def test_api_period_format_and_permission_checks(env):
    e = env
    invoiced(e)
    err(get(e, format="sap"), 422, "bad_format")
    err(e.c.get("/api/accounting/export", params={"from": "2026-02-01", "to": "2026-01-01"}, headers=e.O), 422, "end_before_start")
    err(e.c.get("/api/accounting/export", params={"from": "2020-01-01", "to": "2026-01-01"}, headers=e.O), 422, "too_long")
    err(e.c.get("/api/accounting/export", params={"from": str(TODAY), "to": str(TODAY)}, headers=e.S), 403, "permission_required")
    err(e.c.get("/api/accounting/export", params={"from": str(TODAY), "to": str(TODAY), "account_code": "4000;DROP"}, headers=e.O), 422, "invalid_request")
    assert [f["key"] for f in e.c.get("/api/accounting/formats", headers=e.O).json()] == ["generic", "xero", "quickbooks"]
    empty = e.c.get("/api/accounting/export", params={"from": str(TODAY - timedelta(days=400)), "to": str(TODAY - timedelta(days=300))}, headers=e.O)
    assert len(rows_of(empty.text)) == 1                                                                  # a period with nothing: just the header


def test_other_businesses_invoices_never_appear(env):
    from test_rfq import other_tenant
    e = env
    invoiced(e)
    other = other_tenant(e)
    r = e.c.get("/api/accounting/export", params={"from": str(TODAY - timedelta(days=1)), "to": str(TODAY)}, headers=other)
    assert r.status_code == 200 and len(rows_of(r.text)) == 1


def test_sst_summary_by_month_takes_credit_notes_off():
    from datetime import date
    from decimal import Decimal as D
    from src.accounting_export import sst_summary
    rows = [{"kind": "invoice", "issued_on": date(2026, 1, 5), "tax_total": D("6.00"), "total": D("106.00")},
            {"kind": "invoice", "issued_on": date(2026, 2, 1), "tax_total": None, "total": D("50.00")},
            {"kind": "credit_note", "issued_on": date(2026, 2, 9), "tax_total": D("0.60"), "total": D("10.60")}]
    r = sst_summary(rows)
    assert [(m["month"], m["taxable"], m["not_taxed"], m["sst"]) for m in r["months"]] == [("2026-01", D("100.00"), D("0.00"), D("6.00")), ("2026-02", D("-10.00"), D("50.00"), D("-0.60"))]
    assert r["totals"]["sst"] == D("5.40") and r["totals"]["documents"] == 3
