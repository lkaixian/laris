"""SST return worksheet: taxable periods and deadlines, the figures matching the invoices to the cent, credit notes taken off, CSV safety, the PDF label,
the owner-only endpoints and the 7-day reminder. Nothing here files anything: there is no JKDM / MySST API."""
import csv
import io
from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from pypdf import PdfReader

from src import db, mailer, pipeline, scheduler, sst_return
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job

TODAY = pipeline.today_my()


# ---------------------------------------------------------------- periods and deadlines
@pytest.mark.parametrize("day,parity,span", [
    (date(2026, 1, 15), 1, (date(2026, 1, 1), date(2026, 2, 28))), (date(2026, 2, 28), 1, (date(2026, 1, 1), date(2026, 2, 28))),
    (date(2026, 3, 1), 1, (date(2026, 3, 1), date(2026, 4, 30))), (date(2028, 2, 29), 1, (date(2028, 1, 1), date(2028, 2, 29))),
    (date(2026, 1, 15), 2, (date(2025, 12, 1), date(2026, 1, 31))), (date(2026, 2, 3), 2, (date(2026, 2, 1), date(2026, 3, 31))),
    (date(2026, 12, 31), 2, (date(2026, 12, 1), date(2027, 1, 31)))])
def test_a_taxable_period_is_two_months_and_never_overlaps(day, parity, span):
    assert sst_return.period_of(day, parity) == span
    s, e = span
    assert sst_return.period_of(s, parity) == span and sst_return.period_of(e, parity) == span
    assert sst_return.period_of(e + timedelta(days=1), parity)[0] == e + timedelta(days=1)   # the next period starts the day after


def test_the_deadline_is_the_end_of_the_month_after_the_period():
    assert sst_return.deadline(date(2026, 2, 28)) == date(2026, 3, 31)
    assert sst_return.deadline(date(2026, 12, 31)) == date(2027, 1, 31)
    assert sst_return.deadline(date(2028, 1, 31)) == date(2028, 2, 29)


def test_next_deadline_is_the_earliest_one_not_yet_passed():
    assert sst_return.next_deadline(1, date(2026, 3, 28))["end"] == date(2026, 2, 28)          # Jan-Feb is due 31 March
    assert sst_return.next_deadline(1, date(2026, 3, 31))["end"] == date(2026, 2, 28)          # the day itself still counts
    assert sst_return.next_deadline(1, date(2026, 4, 1))["end"] == date(2026, 4, 30)           # Jan-Feb is overdue: the next one is Mar-Apr, due 31 May
    p = sst_return.recent_periods(2, date(2026, 1, 10), 3)
    assert [(x["start"], x["ended"]) for x in p] == [(date(2025, 12, 1), False), (date(2025, 10, 1), True), (date(2025, 8, 1), True)]


# ---------------------------------------------------------------- the figures
def row(no, day, net, tax, kind="invoice", customer="Ali", against=None):
    net, tax = D(net), D(tax)
    return {"doc_no": no, "kind": kind, "issued_on": day, "customer": customer, "tax_total": tax or None, "total": net + tax, "against": against}


START, END = date(2026, 1, 1), date(2026, 2, 28)


def test_the_worksheet_adds_up_to_the_cent_and_names_every_invoice():
    rows = [row("INV-1", date(2026, 1, 5), "1000.00", "80.00"), row("INV-2", date(2026, 1, 20), "333.33", "26.67"), row("INV-3", date(2026, 2, 2), "250.00", "0"),
            row("INV-4", date(2026, 2, 10), "500.00", "30.00"), row("CN-1", date(2026, 2, 12), "100.00", "8.00", kind="credit_note", against="INV-1"),
            row("CN-2", date(2026, 2, 13), "20.00", "0", kind="credit_note", against="INV-3"),
            row("OUT-A", date(2025, 12, 31), "999.00", "79.92"), row("OUT-B", date(2026, 3, 1), "999.00", "79.92")]   # outside the period: not counted
    w = sst_return.worksheet(rows, START, END, "02")
    assert w["tax_type"] == "Service tax" and w["layout"] == "TO VERIFY" and "file on MySST yourself" in w["label"]
    rates = {g["rate"]: g for g in w["sections"]}
    assert set(rates) == {"6", "8"}
    assert rates["8"]["net"] == D("1333.33") and rates["8"]["tax"] == D("106.67") and [d["doc_no"] for d in rates["8"]["documents"]] == ["INV-1", "INV-2"]
    assert rates["6"]["net"] == D("500.00") and rates["6"]["tax"] == D("30.00")
    assert [d["doc_no"] for d in w["not_taxed"]["documents"]] == ["INV-3"] and w["not_taxed"]["net"] == D("250.00")
    t = w["totals"]
    assert t["taxable_sales"] == D("1833.33") and t["tax_charged"] == D("136.67")
    assert t["credit_notes_taxed"] == D("100.00") and t["credit_notes_tax"] == D("8.00") and t["credit_notes_untaxed"] == D("20.00")
    assert t["taxable_after_credit"] == D("1733.33") and t["tax_payable"] == D("128.67") and t["not_taxed_after_credit"] == D("230.00")
    # every figure is the sum of the documents behind it
    assert sum(d["net"] for g in w["sections"] for d in g["documents"]) == t["taxable_sales"]
    assert sum(d["tax"] for g in w["sections"] for d in g["documents"]) == t["tax_charged"]
    assert [d["against"] for d in w["credit_notes"]["documents"]] == ["INV-1", "INV-3"]


def test_the_rate_is_snapped_only_when_cent_rounding_explains_the_gap():
    assert sst_return._rate(D("100.00"), D("8.00")) == D(8) and sst_return._rate(D("100.00"), D("6.00")) == D(6)
    assert sst_return._rate(D("12.50"), D("1.00")) == D(8)            # 8% of 12.50 is exactly 1.00
    assert sst_return._rate(D("100.00"), D("7.00")) == D("7.00")      # not a standard rate and not rounding: shown as it is
    assert sst_return._rate(D("3333.33"), D("200.00")) == D(6)


def test_an_empty_period_is_all_zero():
    w = sst_return.worksheet([], START, END)
    assert w["sections"] == [] and w["totals"]["tax_payable"] == D("0.00") and w["not_taxed"]["documents"] == []


def test_the_csv_matches_the_worksheet_and_cannot_run_a_formula():
    rows = [row("INV-1", date(2026, 1, 5), "100.00", "8.00", customer="=HYPERLINK(\"http://x\")"), row("CN-1", date(2026, 1, 9), "10.00", "0.80", kind="credit_note", against="INV-1")]
    w = sst_return.worksheet(rows, START, END)
    out = list(csv.reader(io.StringIO(sst_return.csv_text(w))))
    assert out[0][0].startswith("Prepared from LARIS records") and "TO VERIFY" in out[1][0]
    body = [r for r in out if r and r[2:3] in (["INV-1"], ["CN-1"])]
    assert body[0][4].startswith("'=") or not body[0][4].startswith("=")      # the guard defuses a leading "="
    assert body[1][6:] == ["-10.00", "-0.80"]                                 # a credit note is negative
    last = {r[0]: r for r in out if r and r[0].startswith(("Taxable sales after", "SST to declare"))}
    assert last["SST to declare (after credit notes)"][7] == "7.20" and last["Taxable sales after credit notes"][6] == "90.00"


def test_the_pdf_carries_the_label_the_period_and_every_invoice():
    rows = [row(f"INV-{i:03}", date(2026, 1, 1) + timedelta(days=i % 50), "100.00", "8.00") for i in range(60)]
    text = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(sst_return.pdf(sst_return.worksheet(rows, START, END), "Kedai Ali", "en"))).pages)
    assert "Prepared from LARIS records for you to file on MySST yourself. Check with your tax agent." in text
    assert "TO VERIFY" in text and "2026-01-01" in text and "INV-000" in text and "INV-059" in text and "Kedai Ali" in text
    assert "480.00" in text and "6,000.00" in text                              # SST charged and taxable sales: 60 x 8.00 and 60 x 100.00
    ms = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(sst_return.pdf(sst_return.worksheet(rows, START, END), "Kedai Ali", "ms"))).pages)
    assert "failkan sendiri di MySST" in ms


# ---------------------------------------------------------------- the API over real rows
def doc(e, kind, no, net, tax, day, against=None):
    j = hand_job(e, "1.00", title=no)
    e.sql("""insert into deal_docs(tenant_id, job_id, kind, doc_no, lines, subtotal, tax_total, total, layout_snapshot, issued_at, extra)
             select tenant_id, id, %s, %s, '[]'::jsonb, %s, %s, %s, '{}'::jsonb, %s::date + time '10:00', %s::jsonb from jobs where id=%s""",
          (kind, no, D(net), D(tax) or None, D(net) + D(tax), day, '{"invoice_no": "%s"}' % against if against else "{}", j))


def test_the_endpoints_need_the_owner_and_a_chosen_period(env):
    e = env
    for path in ("/api/gov/sst", "/api/gov/sst/worksheet", "/api/gov/sst/worksheet.csv", "/api/gov/sst/worksheet.pdf"):
        err(e.c.get(path, headers=e.S), 403, "owner_only")
    err(e.c.put("/api/gov/sst", json={"parity": 1}, headers=e.S), 403, "owner_only")
    err(e.c.get("/api/gov/sst/worksheet", headers=e.O), 409, "sst_period_not_set")
    assert e.c.put("/api/gov/sst", json={"parity": 3}, headers=e.O).status_code == 422
    s = e.c.put("/api/gov/sst", json={"parity": 1}, headers=e.O).json()
    assert s["parity"] == 1 and len(s["periods"]) == 6 and s["next_deadline"]["deadline"] >= str(TODAY) and s["last_prepared"] is None
    err(e.c.get("/api/gov/sst/worksheet", params={"start": "2026-02-01"}, headers=e.O), 422, "not_a_period_start")


def test_the_worksheet_totals_equal_the_invoices_in_the_database(env):
    e = env
    e.c.put("/api/gov/sst", json={"parity": 1}, headers=e.O)
    e.sql("update tenants set einvoice_tax_type='02'")
    doc(e, "invoice", "INV-A", "1000.00", "80.00", "2026-01-05")
    doc(e, "invoice", "INV-B", "333.33", "26.67", "2026-02-27")
    doc(e, "invoice", "INV-C", "50.00", "0", "2026-02-01")
    doc(e, "credit_note", "CN-A", "100.00", "8.00", "2026-02-10", against="INV-A")
    doc(e, "invoice", "INV-OUT", "1.00", "0.08", "2026-03-01")
    w = e.c.get("/api/gov/sst/worksheet", params={"start": "2026-01-01"}, headers=e.O).json()
    assert w["period"] == {"from": "2026-01-01", "to": "2026-02-28"}
    db_tax = e.sql("""select sum(case when kind='credit_note' then -tax_total else tax_total end) t from deal_docs where kind in ('invoice','credit_note')
                      and issued_at::date between '2026-01-01' and '2026-02-28'""")[0]["t"]
    assert D(w["totals"]["tax_payable"]) == db_tax == D("98.67")
    assert D(w["totals"]["taxable_after_credit"]) == D("1233.33") and D(w["totals"]["not_taxed_sales"]) == D("50.00")
    csv_r = e.c.get("/api/gov/sst/worksheet.csv", params={"start": "2026-01-01"}, headers=e.O)
    assert csv_r.status_code == 200 and "INV-A" in csv_r.text and "INV-OUT" not in csv_r.text
    pdf_r = e.c.get("/api/gov/sst/worksheet.pdf", params={"start": "2026-01-01", "lang": "ms"}, headers=e.O)
    assert pdf_r.status_code == 200 and pdf_r.content[:4] == b"%PDF"
    assert e.c.get("/api/gov/sst", headers=e.O).json()["last_prepared"]                    # an export records that it was prepared
    assert e.sql("select count(*) n from audit_log where event like 'SST worksheet%%'")[0]["n"] == 2


def test_the_default_period_is_the_latest_one_that_has_ended(env):
    e = env
    e.c.put("/api/gov/sst", json={"parity": 2}, headers=e.O)
    w = e.c.get("/api/gov/sst/worksheet", headers=e.O).json()
    assert date.fromisoformat(w["period"]["to"]) < TODAY


# ---------------------------------------------------------------- the reminder
def test_the_owner_is_reminded_7_days_before_the_deadline_once(env, monkeypatch):
    e = env
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda to, subject, text, *a, **k: mails.append((to, subject, text)) or True)
    e.sql("update users set email='owner@example.test', email_verified_at=now() where role='owner'")
    tid = e.sql("select id from tenants")[0]["id"]
    deadline = sst_return.next_deadline(1, TODAY)["deadline"]
    e.sql("update tenants set sst_registered=true, sst_no='W10-1', sst_period_parity=1")

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.remind_sst(c, tid)
    days = (deadline - TODAY).days
    assert run() == (1 if days <= 7 else 0)
    if days > 7:
        monkeypatch.setattr(scheduler.pipeline, "today_my", lambda: deadline - timedelta(days=7))
        assert run() == 1
        assert run() == 0                                   # once per deadline
        monkeypatch.setattr(scheduler.pipeline, "today_my", lambda: deadline - timedelta(days=8))
        e.sql("update tenants set sst_reminded_for=null")
        assert run() == 0                                   # eight days out: too early
    assert mails and "SST return" in mails[0][1] and f"{deadline.day} {deadline:%b %Y}" in " ".join(mails[0][2].split())
    e.sql("update tenants set sst_period_parity=null, sst_reminded_for=null")
    assert run() == 0                                       # no chosen period: nothing to remind about
    e.sql("update tenants set sst_period_parity=1, sst_registered=false")
    assert run() == 0                                       # not SST registered


def test_the_reminder_mail_says_nothing_is_filed_for_you():
    subject, text, html = mailer.sst_mail(date(2026, 1, 1), date(2026, 2, 28), date(2026, 3, 31), 7)
    assert "7 days" in subject and "file the return on MySST yourself" in text
