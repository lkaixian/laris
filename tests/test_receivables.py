"""Receivables rules (src/receivables.py): buckets, the aging report, the reminder ladder, wording and the CSV. Pure: no database."""
from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from src import receivables as rv

TODAY = date(2026, 6, 30)


def row(no, customer, due, bal, job="j"):
    return {"job_id": job, "invoice_no": no, "customer": customer, "due_on": due, "balance": bal}


@pytest.mark.parametrize("days,b", [(None, "current"), (-5, "current"), (0, "current"), (1, "1-30"), (30, "1-30"), (31, "31-60"), (60, "31-60"),
                                    (61, "61-90"), (90, "61-90"), (91, "90+"), (400, "90+")])
def test_bucket_edges(days, b):
    assert rv.bucket(days) == b


def test_days_overdue():
    assert rv.days_overdue(None, TODAY) is None
    assert rv.days_overdue(TODAY - timedelta(days=12), TODAY) == 12
    assert rv.days_overdue(TODAY + timedelta(days=3), TODAY) == -3


def test_aging_totals_customers_and_order():
    rows = [row("INV-1", "Ali", TODAY + timedelta(days=5), "100.00"),        # not due yet
            row("INV-2", "Ali", TODAY - timedelta(days=10), "250.50"),       # 1-30
            row("INV-3", "Bee", TODAY - timedelta(days=45), "1000"),         # 31-60
            row("INV-4", "Bee", TODAY - timedelta(days=100), "75.25"),       # 90+
            row("INV-5", "Cat", None, "10.00"),                              # no due date: current
            row("INV-6", "Dan", TODAY - timedelta(days=3), "0.00")]          # paid: dropped
    rep = rv.aging(rows, TODAY)
    assert rep["totals"] == {"current": D("110.00"), "1-30": D("250.50"), "31-60": D("1000.00"), "61-90": D("0"), "90+": D("75.25")}
    assert rep["outstanding"] == D("1435.75") and rep["overdue"] == D("1325.75")
    assert [i["invoice_no"] for i in rep["invoices"]] == ["INV-4", "INV-3", "INV-2", "INV-1", "INV-5"]   # oldest debt first
    assert [c["customer"] for c in rep["customers"]] == ["Bee", "Ali", "Cat"] and rep["customers"][0]["total"] == D("1075.25")
    assert next(i for i in rep["invoices"] if i["invoice_no"] == "INV-2")["days_overdue"] == 10
    assert next(i for i in rep["invoices"] if i["invoice_no"] == "INV-1")["days_overdue"] == 0         # not negative
    assert next(i for i in rep["invoices"] if i["invoice_no"] == "INV-5")["days_overdue"] is None


def test_empty_aging():
    rep = rv.aging([], TODAY)
    assert rep["outstanding"] == 0 and rep["invoices"] == [] and rep["customers"] == []


def test_the_ladder_goes_up_once_and_never_repeats():
    assert rv.due_level(None) == 0 and rv.due_level(-10) == 0
    assert [rv.due_level(d) for d in (-4, -3, 0, 6, 7, 13, 14, 29, 30, 500)] == [0, 1, 1, 1, 2, 2, 3, 3, 4, 4]
    assert rv.next_level(-3, 0) == 1
    assert rv.next_level(-3, 1) is None                    # already sent
    assert rv.next_level(8, 1) == 2 and rv.next_level(8, 2) is None
    assert rv.next_level(40, 1) == 4                       # a customer who was never chased jumps to the right level, not through all of them
    assert rv.next_level(40, 4) is None
    assert rv.next_level(-10, 0) is None


@pytest.mark.parametrize("lang", ["en", "ms", "zh", "ta", "xx"])
def test_every_level_has_wording_in_every_language(lang):
    for lv in (1, 2, 3, 4):
        t = rv.reminder_text(lv, lang, customer="Ali", invoice_no="INV-2026-0001", amount="1234.5", due_on=date(2026, 6, 1), days=29, business="Kedai Maju")
        assert "INV-2026-0001" in t and "1,234.50" in t and "Kedai Maju" in t and "{" not in t


def test_wording_differs_by_language_and_falls_back_to_english():
    kw = dict(customer="Ali", invoice_no="INV-1", amount=10, due_on=None, days=3, business="B")
    assert rv.reminder_text(2, "ms", **kw) != rv.reminder_text(2, "en", **kw)
    assert rv.reminder_text(2, "xx", **kw) == rv.reminder_text(2, "en", **kw)
    assert "இன்வாய்ஸ் INV-1" in rv.reminder_text(2, "ta", **kw)
    assert "2026年6月1日" in rv.reminder_text(1, "zh", **{**kw, "due_on": date(2026, 6, 1)})  # the date too, not "01 Jun 2026"
    assert "lewat 3 hari" in rv.reminder_text(2, "ms", **kw)


def test_csv_has_totals_and_defuses_formulas():
    rep = rv.aging([row("INV-1", "=HYPERLINK(\"x\")", TODAY - timedelta(days=5), "10.00"), row("INV-2", "Bee", TODAY + timedelta(days=1), "5")], TODAY)
    out = rv.aging_csv(rep)
    lines = out.splitlines()
    assert lines[0] == "Invoice,Customer,Due date,Days overdue,Bucket,Balance (RM)"
    assert "'=HYPERLINK" in out and ",=HYPERLINK" not in out
    assert "Total 1-30,,,,,10.00" in out and "Total outstanding,,,,,15.00" in out
