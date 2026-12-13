"""Supplier Passport: the labels are fixed rules over stored rows (src/passport.py). These tests need no database."""
import json
from datetime import date, datetime, timezone

from src import passport, passport_pdf

TODAY, NOW = date(2026, 12, 5), datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)
T = {"business": "SAMPLE Sdn Bhd", "buyer_about": "Fabrication", "currency": "MYR", "einvoice_city": "Pasir Gudang", "einvoice_state": "01"}


def facts(**kw):
    f = {"ssm_no": "202301012345", "einvoice_tin": "C1234567890", "einvoice_msic": "25110", "einvoice_state": "01", "einvoice_postcode": "81700", "sst_registered": True,
         "sst_no": "J10-1", "tin_verified_on": None, "fx_currency": "SGD", "fx_rate": "3.30", "quote_payment_terms": "secret terms", "quotes": 0, "median_minutes": None,
         "dated": 0, "on_time": 0, "done": 0, "complete": 0, "esg_months": 0, "waste12": 0}
    return {**f, **kw}


def lines(**kw):
    p = passport.compose(T, facts(**kw), ["Brackets"], [], TODAY, NOW)
    return p, {i["key"]: i for g in p["groups"] for i in g["items"]}


def test_too_few_records_say_not_enough_records_never_a_number():
    for n in (0, 1, passport.MIN_RECORDS - 1):
        _, it = lines(dated=n, on_time=n, done=n, complete=n, quotes=n, median_minutes=30 if n else None)
        for k in ("on_time", "chain", "quote_turnaround"):
            assert it[k]["label"] == "insufficient" and it[k]["value"] is None and "pct" not in it[k]["data"]
            assert str(n) in it[k]["evidence"]["en"]


def test_enough_records_are_measured_with_count_and_period():
    n = passport.MIN_RECORDS
    p, it = lines(dated=n, on_time=n - 1, done=n, complete=n, quotes=n, median_minutes=90)
    assert it["on_time"]["label"] == "measured" and it["on_time"]["data"]["pct"] == 80
    assert it["on_time"]["evidence"]["en"] == f"Measured from {n} finished jobs with a due date, 2026-09-07 to 2026-12-05"
    assert it["chain"]["data"]["pct"] == 100 and it["quote_turnaround"]["value"]["en"] == "2 hours"
    assert it["on_time"]["data"]["period"] == [str(date(2026, 9, 7)), "2026-12-05"] and p["period"]["days"] == 90
    assert it["quote_turnaround"]["value"]["ms"] == "2 jam" and "daripada" in it["on_time"]["value"]["ms"]


def test_only_a_confirmed_lhdn_check_is_verified():
    _, it = lines()
    assert it["ssm"]["label"] == "self_declared" and it["tin_check"]["label"] == "not_provided"
    _, it = lines(tin_verified_on=date(2026, 12, 1))
    assert it["ssm"]["label"] == it["tin_check"]["label"] == "verified" and it["tin_check"]["data"] == {"by": "LHDN MyInvois", "on": "2026-12-01"}
    _, it = lines(ssm_no=None, tin_verified_on=date(2026, 12, 1))
    assert it["ssm"]["label"] == "not_provided"  # nothing to confirm without an SSM number
    # what the owner typed is never verified by being typed
    assert {k: v["label"] for k, v in it.items() if k in ("business", "district", "msic", "sst", "einvoice", "currencies", "about", "categories")} == dict.fromkeys(
        ("business", "district", "msic", "sst", "einvoice", "currencies", "about", "categories"), "self_declared")


def test_esg_shows_counts_only():
    _, it = lines(esg_months=4, waste12=9)
    assert it["esg_months"]["label"] == it["waste"]["label"] == "measured" and "4 of the last 12 months" in it["esg_months"]["value"]["en"]
    assert "not audited" in it["waste"]["evidence"]["en"]
    _, it = lines()
    assert it["esg_months"]["label"] == "insufficient" and it["waste"]["value"] is None


def test_nothing_private_is_in_the_passport_or_its_pdf():
    p, _ = lines(dated=9, on_time=9, done=9, complete=9, quotes=9, median_minutes=10, tin_verified_on=date(2026, 12, 1))
    blob = json.dumps(p)
    for secret in ("C1234567890", "secret terms", "3.30", "81700"):
        assert secret not in blob
    out = passport_pdf.pdf(p, {}, "en", "https://x.example/#/p/abc")
    assert out.startswith(b"%PDF") and passport_pdf.pdf(p, {}, "ms", None).startswith(b"%PDF")


def test_documents_show_type_and_validity_never_names_or_files():
    docs = [{"doc_type": "insurance", "expires_on": date(2027, 1, 1), "days_left": 27}, {"doc_type": "bank_letter", "expires_on": date(2026, 11, 1), "days_left": -34}]
    p = passport.compose(T, facts(), [], docs, TODAY, NOW)
    items = [i for g in p["groups"] if g["key"] == "documents" for i in g["items"]]
    assert [i["data"]["valid"] for i in items] == [True, False] and all(i["label"] == "self_declared" for i in items)
    assert "Expired 2026-11-01" in items[1]["value"]["en"]
