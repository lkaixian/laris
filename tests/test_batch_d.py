"""LARIS 2.0 batch D over the API."""
from datetime import date, datetime, timedelta

from src import pipeline
from decimal import Decimal as D

from support.fixtures import env, pg_url  # noqa: F401
from test_batch_c import order


def party_of(e, doc):
    return e.sql("select party_id from documents where id=%s", (doc,))[0]["party_id"]


def test_credit_limit_holds_the_order_until_the_owner_releases_it(env):
    from test_rfq import other_tenant
    e = env
    job, doc = order(e)
    url = f"/api/contacts/{party_of(e, doc)}/credit"
    assert e.c.put(url, json={"credit_limit": "1.00", "payment_terms_days": 14}, headers=e.S).status_code == 403
    assert e.c.put(url, json={"credit_limit": "1.00"}, headers=other_tenant(e)).status_code == 404
    assert e.c.put(url, json={"credit_limit": "1.00", "payment_terms_days": 14}, headers=e.O).status_code == 200
    assert D(e.c.get(url, headers=e.O).json()["owed"]) > 1
    assert e.c.get(f"/api/jobs/{job}/credit", headers=e.O).json()["held"]
    r = e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "credit_hold"
    assert e.c.post(f"/api/jobs/{job}/delivery-orders", json={}, headers=e.O).json()["error"]["code"] == "credit_hold"
    assert e.c.post(f"/api/jobs/{job}/credit-release", headers=e.O).status_code == 200
    assert e.c.post(f"/api/jobs/{job}", json={"status": "doing"}, headers=e.O).status_code == 200
    inv = e.c.post(f"/api/jobs/{job}/invoice", json={"override_reason": "collected at the counter"}, headers=e.O)
    assert inv.status_code == 201, inv.text
    assert e.sql("select extra->>'due_on' d from deal_docs where kind='invoice'")[0]["d"] > str(date.today() + timedelta(days=12))


def test_recurring_invoice_is_raised_once_a_period_and_sends_nothing(env, monkeypatch):
    from src import db, scheduler
    e = env
    _, doc = order(e)
    body = {"party_id": str(party_of(e, doc)), "title": "Monthly upkeep", "amount": "250.00", "next_on": str(date.today())}
    assert e.c.post("/api/recurring", json=body, headers=e.S).status_code == 403
    rid = e.c.post("/api/recurring", json=body, headers=e.O).json()["id"]
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    run = lambda: scheduler.recurring(c, tid)
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert run() == 0  # not automatic until the owner says so
    assert e.c.post(f"/api/recurring/{rid}", json={"auto": True}, headers=e.O).status_code == 200
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert run() == 1 and run() == 0
    inv = e.sql("select d.total, j.recurring_on from deal_docs d join jobs j on j.id=d.job_id where d.kind='invoice'")
    assert [x["total"] for x in inv] == [D("250.00")] and e.svc.sent == [] and e.svc.outbox == []
    assert e.c.post(f"/api/recurring/{rid}/run", headers=e.O).json()["error"]["code"] == "not_due"
    from src.api import finance  # one that cannot be issued does not hold back the others
    more = [e.c.post("/api/recurring", json={**body, "title": t}, headers=e.O).json()["id"] for t in ("Bad", "Good")]
    e.sql("update recurring_invoices set auto=true where id = any(%s::uuid[])", (more,))
    real = finance.raise_invoice

    def one_bad(ctx, x):
        real(ctx, x)
        if str(x) == more[0]:
            ctx.conn.execute("select 1/0")
    monkeypatch.setattr(finance, "raise_invoice", one_bad)
    with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
        assert run() == 1
    assert [x["title"].split(" (")[0] for x in e.sql("select title from jobs where recurring_id = any(%s::uuid[])", (more,))] == ["Good"]
    assert e.c.post(f"/api/parties/{body['party_id']}/erase", headers=e.O).status_code == 200
    assert e.sql("select active, auto from recurring_invoices where id=%s", (rid,))[0] == {"active": False, "auto": False}


def test_bank_statement_suggests_the_order_and_records_only_on_confirm(env):
    e = env
    job, _ = order(e)
    e.sql("update jobs set order_total=118.50 where id=%s", (job,))
    csv_ = b"Account 123\nDate,Description,Debit,Credit\n01/12/2026,TRANSFER,,\"118.50\"\n02/12/2026,FEE,2.00,\n03/12/2026,OTHER,,9.99\n"
    up = lambda h: e.c.post("/api/bank/preview", files={"file": ("s.csv", csv_, "text/csv")}, headers=h)
    assert up(e.S).status_code == 403
    rows = up(e.O).json()
    assert [r["amount"] for r in rows] == ["118.50", "9.99"] and rows[0]["matches"][0]["job_id"] == str(job) and rows[1]["matches"] == []
    assert e.sql("select count(*) n from payments")[0]["n"] == 0
    pay = {"amount": rows[0]["amount"], "method": "transfer", "paid_on": rows[0]["date"], "purpose": "balance", "idempotency_key": rows[0]["key"]}
    assert e.c.post(f"/api/jobs/{job}/payments", json=pay, headers=e.O).status_code == 201
    assert e.c.post(f"/api/jobs/{job}/payments", json=pay, headers=e.O).status_code == 200  # the same line again is the same payment
    assert up(e.O).json()[0]["recorded"] and e.sql("select count(*) n from payments")[0]["n"] == 1


def test_cash_flow_buckets_money_in_and_out_by_week(env):
    from src.api.finance import forecast
    today = date(2026, 12, 11)
    w = forecast(today, D("100"), [(None, D("10")), (today - timedelta(days=40), D("5")), (today + timedelta(days=8), D("20")), (today + timedelta(days=90), D("999"))],
                 [(today, D("30"))], D("1"))
    assert [(x["in"], x["out"], x["closing"]) for x in w[:2]] == [(D("15"), D("31"), D("84")), (D("20"), D("1"), D("103"))] and len(w) == 8
    e = env
    job, _ = order(e)
    e.sql("update jobs set order_total=300, due_on=current_date + 3 where id=%s", (job,))
    assert e.c.get("/api/cashflow", headers=e.S).status_code == 403
    r = e.c.get("/api/cashflow", headers=e.O)
    assert r.status_code == 200 and D(r.json()["weeks"][0]["in"]) == 300 and r.json()["weeks"][0]["closing"] is None


def test_profitability_sets_quoted_cost_against_what_was_spent(env):
    e = env
    job, _ = order(e)
    body = {"spent_on": str(date.today()), "category": "other", "amount": "12.50", "job_id": str(job)}
    assert e.c.post("/api/expenses", json={**body, "job_id": str(job)[:-4] + "0000"}, headers=e.O).status_code == 422
    assert e.c.post("/api/expenses", json=body, headers=e.O).status_code == 201
    assert e.c.get("/api/profitability", headers=e.S).status_code == 403
    x, = [r for r in e.c.get("/api/profitability", headers=e.O).json() if r["job_id"] == str(job)]
    assert D(x["actual_cost"]) == D("12.50") and D(x["quoted_cost"]) > 0
    assert x["actual_profit"] is None and x["materials_missing"]  # only the transport is in: no profit is claimed
    v = e.c.post("/api/contacts", json={"role": "supplier", "name": "SAMPLE Vendor"}, headers=e.O).json()["id"]
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": v, "lines": [{"description": "PLA", "qty": 1, "uom": "kg", "unit_price": "30.00"}]}, headers=e.O).json()["id"]
    e.sql("update chain_docs set job_id=%s, status='sent' where id=%s", (job, po))
    assert e.c.post("/api/bills", json={"po_id": po, "bill_no": "B1", "amount": "30.00", "billed_on": str(date.today())}, headers=e.O).status_code == 201
    x, = [r for r in e.c.get("/api/profitability", headers=e.O).json() if r["job_id"] == str(job)]
    assert D(x["actual_cost"]) == D("42.50") and not x["materials_missing"]
    assert D(x["actual_profit"]) == D(x["sales"]) - D("42.50") and D(x["quoted_profit"]) == D(x["sales"]) - D(x["quoted_cost"])


def test_receipt_photo_proposes_a_cost_and_records_nothing(env):
    class Ocr:
        def ocr_image(self, b):
            return [{"text": "KEDAI ABC TOTAL 45.90", "conf": 0.9, "bbox": [0, 0, 9, 9]}]
    e = env
    e.svc.ocr = Ocr()
    e.ai.payload = {"amount": 45.9, "spent_on": "2026-12-01", "merchant": "Kedai ABC", "category": "nonsense"}
    up = lambda body, h: e.c.post("/api/expenses/propose-from-receipt", files={"image": ("r.png", body, "image/png")}, headers=h)
    assert up(b"\x89PNG\r\n\x1a\n0000", e.S).status_code == 403
    assert up(b"MZ not a picture", e.O).status_code == 415
    r = up(b"\x89PNG\r\n\x1a\n0000", e.O)
    assert r.json() == {"amount": "45.90", "spent_on": "2026-12-01", "note": "Kedai ABC", "category": "other"}, r.text
    assert e.sql("select count(*) n from expenses")[0]["n"] == 0


def test_a_large_quote_needs_each_sign_off_and_a_delegate_can_give_one(env):
    from test_batch_b import quote, status
    e = env
    e.stock_costs()
    doc = quote(e)
    levels = {"levels": [{"min_total": "1.00", "user_id": e.owner}, {"min_total": "999999.00", "user_id": e.staff}]}
    assert e.c.put("/api/settings/approval-levels", json=levels, headers=e.S).status_code == 403
    assert e.c.put("/api/settings/approval-levels", json=levels, headers=e.O).status_code == 200
    r = e.c.post(f"/api/documents/{doc}/transition", json={"to": "approved"}, headers=e.O)
    assert r.status_code == 403 and "sign-off" in r.text, r.text
    assert e.c.post(f"/api/documents/{doc}/signoff", headers=e.S).status_code == 409  # staff sits at level 2 only
    today = str(pipeline.today_my())  # the app counts days in Malaysia time
    assert e.c.post("/api/approval-delegations", json={"to_user": e.staff, "starts_on": today, "ends_on": today}, headers=e.O).status_code == 201
    assert [p["level"] for p in e.c.get("/api/approvals/setup", headers=e.S).json()["pending"]] == [1]
    assert e.c.post(f"/api/documents/{doc}/signoff", headers=e.S).status_code == 201
    e.sql("update document_lines set qty = qty + 1 where document_id=%s and not is_header", (doc,))
    assert e.sql("select count(*) n from document_signoffs")[0]["n"] == 0  # a changed quote is signed again
    assert e.c.post(f"/api/documents/{doc}/signoff", headers=e.O).status_code == 201
    status(e, doc, "approved")


def test_service_worker_file_is_never_held_stale():
    import asyncio
    from src.app import DIST, SPA
    if not (DIST / "sw.js").is_file():
        return  # the web app is not built here
    r = asyncio.run(SPA(directory=DIST, html=True).get_response("sw.js", {"type": "http", "method": "GET", "headers": []}))
    assert r.headers["Cache-Control"] == "no-cache"


def test_pdf_report_is_off_until_switched_on_and_goes_once_a_period(env, monkeypatch):
    from src import db
    from src.api import extras

    class Noon(extras.datetime):
        @classmethod
        def now(cls, tz=None):
            return super().now(tz).replace(hour=12)
    monkeypatch.setattr(extras, "datetime", Noon)
    e = env
    assert extras.last_period("weekly", date(2026, 12, 11)) == (date(2026, 11, 30), date(2026, 12, 6))
    assert extras.last_period("monthly", date(2026, 12, 11)) == (date(2026, 11, 1), date(2026, 11, 30))
    e.sql("update users set email='boss@example.test' where id=%s", (e.owner,))
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return extras.send_owner_report(c, tid, e.svc)
    assert run() == 0 and e.svc.outbox == []
    assert e.c.put("/api/settings/pdf-report", json={"every": "weekly"}, headers=e.S).status_code == 403
    assert e.c.put("/api/settings/pdf-report", json={"every": "weekly"}, headers=e.O).status_code == 200
    assert run() == 1 and run() == 0
    assert e.svc.outbox[0][0] == "boss@example.test" and e.svc.attached[0][0]["content"].startswith(b"%PDF")
    assert e.c.get("/api/reports/owner.pdf", headers=e.O).content.startswith(b"%PDF")


def test_price_list_preview_reads_the_columns_and_the_mapped_rows_wait_for_review(env):
    e = env
    up = lambda name, data: e.c.post("/api/import/price-list/preview", files={"file": (name, data, "text/csv")}, headers=e.S)
    count = lambda t: e.sql(f"select count(*) n from {t}")[0]["n"]
    docs, costs = count("documents"), count("cost_items")
    r = up("p.csv", b"Product,Unit,Price\nPLA black,kg,50\n\nBox,pcs,1.50\n")
    assert r.json() == {"rows": [["Product", "Unit", "Price"], ["PLA black", "kg", "50"], ["Box", "pcs", "1.50"]], "more": False}, r.text
    assert up("p.exe", b"MZ\x00\x00").status_code == 415
    assert count("documents") == docs
    body = {"supplier": "Kedai Plastik", "lines": [{"description": "PLA black", "qty": "1", "uom": "kg", "unit_price": "50"}]}
    d = e.c.post("/api/documents/manual", json=body, headers=e.S)
    assert d.status_code == 201 and count("cost_items") == costs, d.text


def test_setup_wizard_steps_save_for_the_owner_only(env):
    e = env
    body = {"display_name": "Kedai Baru", "address": "1 Jalan Satu", "doc_language": "ms"}
    assert e.c.post("/api/settings", json=body, headers=e.S).status_code == 403
    assert e.c.post("/api/settings", json=body, headers=e.O).status_code == 200
    assert e.c.post("/api/contacts", json={"role": "customer", "name": "First", "contact": None}, headers=e.O).status_code == 201
    assert e.c.get("/api/settings", headers=e.O).json()["doc_language"] == "ms"


def test_a_workflow_rule_is_off_until_switched_on_and_acts_only_when_approved(env):
    e = env
    job, _ = order(e)
    body = {"trigger": "large_order", "threshold": "1.00", "action": "raise_priority"}
    assert e.c.post("/api/workflow/rules", json=body, headers=e.S).status_code == 403
    rid = e.c.post("/api/workflow/rules", json=body, headers=e.O).json()["id"]
    check = lambda: e.c.post("/api/workflow/check", headers=e.O).json()["new"]
    assert check() == 0
    assert e.c.post(f"/api/workflow/rules/{rid}", json={"enabled": True}, headers=e.O).status_code == 200
    assert check() == 0  # an order from before the switch is left alone
    e.sql("update jobs set created_at = now() + interval '1 second' where id=%s", (job,))
    assert check() == 1 and check() == 0
    prio = lambda: e.sql("select priority from jobs where id=%s", (job,))[0]["priority"]
    run, = e.c.get("/api/workflow", headers=e.O).json()["waiting"]
    assert prio() == "normal"
    assert e.c.post(f"/api/workflow/runs/{run['id']}", json={"approve": True}, headers=e.O).status_code == 200
    assert prio() == "high" and e.c.post(f"/api/workflow/runs/{run['id']}", json={"approve": True}, headers=e.O).status_code == 404


def test_white_label_is_the_owners_switch_and_off_by_default(env):
    e = env
    assert not e.c.get("/api/me", headers=e.S).json()["org"].get("white_label")
    assert e.c.post("/api/settings", json={"white_label": True}, headers=e.S).status_code == 403
    assert e.c.post("/api/settings", json={"white_label": True}, headers=e.O).status_code == 200
    assert e.c.get("/api/me", headers=e.S).json()["org"]["white_label"] is True
    assert e.c.post("/api/settings", json={"white_label": None}, headers=e.O).json()["white_label"] is False


def test_branches_sort_orders_inside_one_business_only(env, pg_url):
    from test_rfq import other_tenant
    e = env
    job, _ = order(e)
    bid = e.c.post("/api/branches", json={"name": "Ipoh"}, headers=e.O).json()["id"]
    them = other_tenant(e)
    assert e.c.get("/api/branches", headers=them).json()["branches"] == []
    assert e.c.put(f"/api/jobs/{job}/branch", json={"branch_id": bid}, headers=them).status_code in (404, 422)
    assert e.c.put(f"/api/jobs/{job}/branch", json={"branch_id": bid}, headers=e.S).status_code == 200
    got = e.c.get("/api/branches", headers=e.O).json()
    assert [(t["branch_id"], t["orders"]) for t in got["totals"]] == [(bid, 1)] and D(got["totals"][0]["value"]) > 0
    assert "value" not in e.c.get("/api/branches", headers=e.S).json()["totals"][0]
    assert e.c.delete(f"/api/branches/{bid}", headers=e.O).status_code == 200
    assert e.sql("select branch_id from jobs where id=%s", (job,))[0]["branch_id"] is None
