"""Accounting hand-off: the month's invoices and payments as CSV files an accountant can load into their software. Pure: rows in, CSV text out.

Honest scope: this is FILE export, not a live connection. Two layouts follow the importers' published column names (Xero "Sales Invoices" import,
QuickBooks Online invoice import). The third, `generic`, is one tidy row per invoice line with plain column names that SQL Account, AutoCount and Bukku
import wizards can map (their wizards let you point each of your columns at their field once, then reuse the mapping). Their own fixed templates have
not been checked here, so those three are marked "map on first import". A real two-way sync with any of them is not built.
Every text cell goes through the formula-injection guard (src/safe.py). Money is Decimal to the cent. SST is spread over the invoice's lines in
proportion to their value, to the cent (the frozen lines carry only the document's SST total)."""
import csv
import io
from datetime import date
from decimal import Decimal

from .myinvois import allocate_tax, q
from .safe import safe

FORMATS = {
    "generic": {"label": "Generic CSV (map the columns in SQL Account, AutoCount or Bukku on first import)", "mapped": True},
    "xero": {"label": "Xero: Sales Invoices import", "mapped": False},
    "quickbooks": {"label": "QuickBooks Online: invoice import", "mapped": False},
}
GENERIC_HEAD = ("Invoice No", "Invoice Date", "Due Date", "Customer", "Customer SSM", "Customer TIN", "Line", "Description", "Qty", "UOM", "Unit Price", "Discount %",
                "Line Amount", "SST", "Line Total", "Currency", "Credit Note Against")
XERO_HEAD = ("*ContactName", "EmailAddress", "POAddressLine1", "*InvoiceNumber", "Reference", "*InvoiceDate", "*DueDate", "Total", "InventoryItemCode", "*Description",
             "*Quantity", "*UnitAmount", "Discount", "*AccountCode", "*TaxType", "Currency")
QBO_HEAD = ("InvoiceNo", "Customer", "InvoiceDate", "DueDate", "Terms", "Memo", "Item(Product/Service)", "ItemDescription", "ItemQuantity", "ItemRate", "ItemAmount",
            "ItemTaxCode", "ItemTaxAmount", "Currency")
PAYMENT_HEAD = ("Payment Date", "Invoice No", "Customer", "Amount", "Method", "Reference", "Purpose", "Reversal")


def _d(x):
    return x.isoformat() if isinstance(x, date) else (str(x) if x else "")


def _lines(inv: dict) -> list[dict]:
    """The invoice's real lines with their share of the SST: [{line, description, qty, uom, unit_price, discount_pct, amount, tax, total}]."""
    real = [l for l in inv["lines"] if not l.get("is_header")]
    amounts = [q(l.get("amount") or 0) for l in real]
    taxes = allocate_tax(amounts, q(inv.get("tax_total") or 0))
    return [{"line": i, "description": l.get("description") or "", "qty": l.get("qty"), "uom": l.get("uom") or "", "unit_price": l.get("unit_price"),
             "discount_pct": l.get("discount_pct"), "amount": a, "tax": t, "total": a + t} for i, (l, a, t) in enumerate(zip(real, amounts, taxes), 1)]


def _write(head, rows) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(head)
    for r in rows:
        w.writerow([safe(c) if isinstance(c, str) else c for c in r])
    return buf.getvalue()


def _money(x) -> Decimal:
    """A Decimal to the cent, kept a number (not text) so the formula guard never touches a negative amount."""
    return q(x)


def invoices_csv(invoices: list[dict], fmt: str = "generic", *, account_code: str = "200", tax_label: str = "SST", no_tax_label: str = "NONE", currency: str = "MYR") -> str:
    """invoices: [{doc_no, kind (invoice|credit_note), issued_on, due_on, customer, email, address, ssm_no, tin, terms, lines, tax_total, total, against}].
    A credit note's amounts are negated, so it nets off the invoice in the ledger."""
    if fmt not in FORMATS:
        raise ValueError(f"unknown format {fmt!r}")
    rows = []
    for inv in invoices:
        sign = Decimal(-1) if inv.get("kind") == "credit_note" else Decimal(1)
        for l in _lines(inv):
            amt, tax, tot = l["amount"] * sign, l["tax"] * sign, l["total"] * sign
            if fmt == "generic":
                rows.append([inv["doc_no"], _d(inv["issued_on"]), _d(inv.get("due_on")), inv["customer"] or "", inv.get("ssm_no") or "", inv.get("tin") or "", l["line"], l["description"],
                             l["qty"] if l["qty"] is not None else "", l["uom"], l["unit_price"] if l["unit_price"] is not None else "", l["discount_pct"] if l["discount_pct"] is not None else "",
                             _money(amt), _money(tax), _money(tot), currency, inv.get("against") or ""])
            elif fmt == "xero":
                rows.append([inv["customer"] or "", inv.get("email") or "", inv.get("address") or "", inv["doc_no"], inv.get("against") or "", _d(inv["issued_on"]), _d(inv.get("due_on") or inv["issued_on"]),
                             _money(q(inv["total"]) * sign), "", l["description"], l["qty"] if l["qty"] is not None else 1,
                             l["unit_price"] if l["unit_price"] is not None else _money(amt), l["discount_pct"] if l["discount_pct"] is not None else "",
                             account_code, tax_label if tax else no_tax_label, currency])
            else:
                rows.append([inv["doc_no"], inv["customer"] or "", _d(inv["issued_on"]), _d(inv.get("due_on")), inv.get("terms") or "", inv.get("against") or "", l["description"][:100], l["description"],
                             l["qty"] if l["qty"] is not None else 1, l["unit_price"] if l["unit_price"] is not None else _money(amt), _money(amt),
                             tax_label if tax else no_tax_label, _money(tax), currency])
    return _write({"generic": GENERIC_HEAD, "xero": XERO_HEAD, "quickbooks": QBO_HEAD}[fmt], rows)


def payments_csv(payments: list[dict]) -> str:
    """payments: [{paid_on, invoice_no, customer, amount, method, reference, purpose, reverses}]. A reversal is exported as a negative amount."""
    return _write(PAYMENT_HEAD, [[_d(p["paid_on"]), p.get("invoice_no") or "", p.get("customer") or "", _money(-q(p["amount"]) if p.get("reverses") else p["amount"]), p["method"],
                                  p.get("reference") or "", p["purpose"], "yes" if p.get("reverses") else ""] for p in payments])


def sst_summary(invoices: list[dict]) -> dict:
    """The SST figures for a return: per month of issue, sales with SST, sales without, and the SST charged. Credit notes are taken off.
    Rows are invoices_csv's: {kind, issued_on, tax_total, total}. Invoice (accrual) basis: service tax filed on money received needs the payments instead."""
    zero = Decimal("0.00")
    months: dict[str, dict] = {}
    for inv in invoices:
        sign = Decimal(-1) if inv.get("kind") == "credit_note" else Decimal(1)
        tax = q(inv.get("tax_total") or 0)
        m = months.setdefault(inv["issued_on"].strftime("%Y-%m"), {"taxable": zero, "not_taxed": zero, "sst": zero, "documents": 0})
        m["taxable" if tax else "not_taxed"] += (q(inv["total"]) - tax) * sign
        m["sst"] += tax * sign
        m["documents"] += 1
    totals = {k: sum((m[k] for m in months.values()), 0 if k == "documents" else zero) for k in ("taxable", "not_taxed", "sst", "documents")}
    return {"months": [{"month": k, **months[k]} for k in sorted(months)], "totals": totals}
