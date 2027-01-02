"""The Performance page's figures over the API (src/api/insights.py), against a real (PGlite) database."""
from datetime import timedelta
from src import pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job


def test_staff_performance_counts_done_on_time_and_overdue(env):
    e = env
    uid = e.c.get("/api/me", headers=e.S).json()["id"]
    a, b = hand_job(e, "10.00", title="A"), hand_job(e, "10.00", title="B")
    e.sql("update jobs set assignee_id=%s, status='done', done_at=now(), due_on=current_date + 1 where id=%s", (uid, a))
    e.sql("update jobs set assignee_id=%s, due_on=current_date - 3 where id=%s", (uid, b))
    me = next(p for p in e.c.get("/api/insights/staff", headers=e.O).json()["people"] if p["id"] == uid)
    assert (me["done"], me["on_time"], me["open"], me["overdue"]) == (1, 1, 1, 1)
    err(e.c.get("/api/insights/staff", headers=e.S), 403, "owner_only")


def test_health_score(env):
    from decimal import Decimal as D
    from src.insights import health_score
    r = health_score(outstanding=D("100"), overdue=D("25"), done_with_due=4, on_time=2, quotes_sent=0, quotes_won=0, sales=D("300"), sales_before=D("200"))
    assert r == {"score": 75, "parts": {"collections": 75, "on_time": 50, "quotes_won": None, "sales_trend": 100}}
    e = env
    hand_job(e, "50.00")
    assert "score" in e.c.get("/api/insights/health", headers=e.O).json()
    err(e.c.get("/api/insights/health", headers=e.S), 403, "permission_required")


def test_won_lost_reason_is_recorded_and_counted(env):
    from test_chain_api import quote_job
    e = env
    j = quote_job(e)
    doc = e.sql("select quote_id from jobs where id=%s", (j,))[0]["quote_id"]
    assert e.c.put(f"/api/documents/{doc}/outcome-reason", json={"category": "price"}, headers=e.O).status_code == 200
    assert e.c.put(f"/api/documents/{doc}/outcome-reason", json={"category": "quality"}, headers=e.O).status_code == 422
    line = e.c.get("/api/insights/outcomes", headers=e.O).json()["summary"]
    assert [(x["category"], x["won"], x["lost"]) for x in line] == [("price", 1, 0)]


def test_customer_profile_value_frequency_and_payment(env):
    from test_receivables_api import invoiced
    e = env
    j, _ = invoiced(e, "400.00")
    pid = e.sql("select party_id from jobs where id=%s", (j,))[0]["party_id"]
    r = e.c.get(f"/api/contacts/{pid}/profile", headers=e.O).json()
    assert (r["orders"], r["value"], r["payments"]["outstanding"], r["payments"]["late"]) == (1, "400.00", "400.00", 0)
    assert "payments" not in e.c.get(f"/api/contacts/{pid}/profile", headers=e.S).json()


def ordered(e, name, *days_ago):
    """A customer with hand-made orders placed that many days ago. -> party id"""
    pid = e.sql("insert into parties(tenant_id, role, name) select id, 'customer', %s from tenants order by name, id limit 1 returning id", (name,))[0]["id"]
    for d in days_ago:
        j = hand_job(e, "100.00", title=f"{name} {d}")
        e.sql("update jobs set party_id=%s, created_at=now() - %s * interval '1 day' where id=%s", (pid, d, j))
    return str(pid)


def test_repeat_order_due(env):
    e = env
    due = ordered(e, "Due", 60, 30)       # every 30 days, last 30 days ago
    ordered(e, "NotYet", 100, 1)          # every 99 days, just ordered
    ordered(e, "Once", 200)
    assert [x["id"] for x in e.c.get("/api/insights/repeat", headers=e.S).json()] == [due]


def test_quiet_customers(env):
    e = env
    old = ordered(e, "Gone", 200)
    ordered(e, "Active", 5)
    assert [x["id"] for x in e.c.get("/api/insights/quiet", headers=e.S).json()] == [old]


def test_referral_is_saved_shown_and_erased(env):
    e = env
    pid = e.c.post("/api/contacts", json={"role": "customer", "name": "Ref Co", "referred_by": "Ali"}, headers=e.O).json()["id"]
    assert e.c.get(f"/api/contacts/{pid}", headers=e.O).json()["referred_by"] == "Ali"
    assert e.c.post(f"/api/contacts/{pid}", json={"referred_by": "Bee"}, headers=e.O).status_code == 200
    assert e.c.get(f"/api/contacts/{pid}", headers=e.O).json()["referred_by"] == "Bee"
    assert e.c.post(f"/api/parties/{pid}/erase", headers=e.O).status_code == 200
    assert e.sql("select referred_by from parties where id=%s", (pid,))[0]["referred_by"] is None


def test_lead_scoring_ranks_open_quotes(env):
    from src.insights import lead_score
    assert lead_score(read=True, earlier_orders=2, referred=True, days_since_sent=3) == 100
    assert lead_score(read=False, earlier_orders=0, referred=False, days_since_sent=60) == 0
    from test_api import seed_quote
    env.shock()
    q = seed_quote(env)
    env.sql("update documents set sent_at=now(), read_at=null where id=%s", (q,))
    r = env.c.get("/api/insights/leads", headers=env.O).json()
    assert next(x["score"] for x in r if x["id"] == str(q)) == 25


def test_upsell_suggests_what_goes_with_their_items(env):
    from src.insights import bought_together
    rows = [{"order_id": o, "party_id": p, "item": i} for o, p, i in [(1, "a", "Banner"), (2, "b", "banner"), (2, "b", "Stand"), (3, "c", "Flyer")]]
    assert bought_together(rows, "a") == [{"item": "Stand", "orders": 1}]
    pid = ordered(env, "NoQuotes", 5)
    assert env.c.get(f"/api/contacts/{pid}/upsell", headers=env.S).json() == []


def test_anomalies_duplicate_invoices_and_big_discounts(env):
    from test_receivables_api import invoiced
    from test_api import seed_quote
    e = env
    e.shock()
    q = seed_quote(e)
    e.sql("update document_lines set discount_pct=50 where document_id=%s", (q,))
    invoiced(e, "123.00", customer="Twice", title="A")
    pid = e.sql("select id from parties where name='Twice'")[0]["id"]
    j = hand_job(e, "123.00", title="B")
    e.sql("update jobs set party_id=%s where id=%s", (pid, j))
    assert e.c.post(f"/api/jobs/{j}/invoice", json={"override_reason": "tested before delivery"}, headers=e.O).status_code == 201
    r = e.c.get("/api/insights/anomalies", headers=e.O).json()
    assert [(x["name"], x["n"]) for x in r["duplicate_invoices"]] == [("Twice", 2)]
    assert any(x["id"] == str(q) for x in r["big_discounts"])
    err(e.c.get("/api/insights/anomalies", headers=e.S), 403, "permission_required")


def test_staff_performance_shows_first_answer_time_and_quotes_won(env):
    from test_chain_api import quote_job
    e = env
    uid = e.c.get("/api/me", headers=e.S).json()["id"]
    other = lambda: next(p for p in e.c.get("/api/insights/staff", headers=e.O).json()["people"] if p["id"] == uid)
    assert (other()["enquiries_answered"], other()["first_answer_minutes"], other()["quotes_sent"], other()["quotes_won"]) == (0, None, 0, 0)
    e.sql("""insert into enquiries(tenant_id, party_id, channel, status, assigned_to, created_at, responded_at)
             select tenant_id, id, 'web', 'new', %s, now() - interval '90 minutes', now() - interval '30 minutes' from parties limit 1""", (uid,))
    job = quote_job(e)  # an accepted quote that became an order
    q = e.sql("select quote_id from jobs where id=%s", (job,))[0]["quote_id"]
    e.sql("update documents set created_by=%s, sent_at=now() where id=%s", (uid, q))
    me = other()
    assert (me["enquiries_answered"], me["first_answer_minutes"]) == (1, 60)
    assert (me["quotes_sent"], me["quotes_won"]) == (1, 1)


def test_value_report_counts_enquiries_speed_after_hours_and_an_honest_estimate(env):
    from test_api import PART
    e = env
    empty = e.c.get("/api/insights/value", headers=e.O).json()
    assert empty["enquiries"] == 0 and empty["quotes_from_enquiries"] == 0 and empty["median_minutes"] is None and empty["hours_saved_estimate"] == 0
    sent_before = empty["quotes_sent"]  # the sample data already holds one sent quote, which came from no enquiry
    e.stock_costs()  # the part needs a cost on file before it can be priced
    assert e.enquire([PART]).status_code in (200, 201)
    # that enquiry came in at 22:30 Malaysia time yesterday and its quote went out 4 minutes later
    e.sql("update enquiries set created_at = ((current_date - 1)::timestamp + time '22:30') at time zone 'Asia/Kuala_Lumpur'")
    e.sql("""update documents set sent_at = (select min(created_at) from enquiries) + interval '4 minutes'
             where enquiry_id is not null and direction='out'""")
    v = e.c.get("/api/insights/value", params={"manual_minutes": 20}, headers=e.O).json()
    assert v["enquiries"] == 1 and v["after_hours_enquiries"] == 1 and v["quotes_from_enquiries"] == 1 and v["quotes_sent"] == sent_before + 1
    assert v["median_minutes"] == 4.0 and v["after_hours_quoted_within_15_min"] == 1
    assert v["hours_saved_estimate"] == round(1 * (20 - 4) / 60, 1) and v["manual_minutes"] == 20
    assert e.c.get("/api/insights/value", params={"manual_minutes": 3}, headers=e.O).json()["hours_saved_estimate"] == 0.0  # slower by hand is never "saved"
    assert "cost_alerts" in v
    err(e.c.get("/api/insights/value", headers=e.S), 403, "permission_required")
    assert e.c.get("/api/insights/value", params={"days": 0}, headers=e.O).status_code == 422


def test_readiness_is_worked_out_by_fixed_rules_and_is_owner_only(env):
    e = env
    err(e.c.get("/api/insights/readiness", headers=e.S), 403, "owner_only")
    r = e.c.get("/api/insights/readiness", headers=e.O).json()
    by = {x["key"]: x for x in r["checks"]}
    assert list(by) == ["sst", "einvoice", "quote_speed", "on_time", "chain", "terms", "pdpa", "waste", "esg", "sgd"]
    assert by["on_time"]["state"] == "no_data" and by["sgd"]["state"] == "todo" and by["sst"]["state"] == "info" and r["total"] == 9
    before = r["done"]
    e.sql("""update tenants set fx_currency='SGD', fx_rate=3.3, quote_payment_terms='50%% deposit, balance on delivery', sst_registered=true, sst_no='J10-TEST'""")
    jid = hand_job(e, "10.00", title="A")
    e.sql("update jobs set status='done', done_at=now(), due_on=current_date + 1 where id=%s", (jid,))
    r2 = e.c.get("/api/insights/readiness", headers=e.O).json()
    by = {x["key"]: x for x in r2["checks"]}
    assert by["sgd"]["state"] == by["terms"]["state"] == by["sst"]["state"] == by["on_time"]["state"] == "ok"
    assert by["on_time"]["data"]["pct"] == 100 and by["chain"]["state"] == "todo"  # no delivery order, invoice or receipt
    assert r2["total"] == 10 and r2["done"] == before + 4 and r2["score"] == round(100 * r2["done"] / 10)
    assert e.c.get("/api/dashboard", headers=e.O).json()["readiness_open"] == 10 - r2["done"]
    assert "readiness_open" not in e.c.get("/api/dashboard", headers=e.S).json()


def _items(v):
    return {i["key"]: i for g in v["groups"] for i in g["items"]}


def test_passport_link_is_owner_made_revocable_and_shows_no_money_customers_or_contacts(env):
    e = env
    err(e.c.post("/api/settings/buyer-link", headers=e.S), 403, "owner_only")
    err(e.c.get("/api/settings/passport/preview", headers=e.S), 403, "owner_only")
    assert e.c.put("/api/settings/buyer-link/about", json={"about": "Laser cutting and signage"}, headers=e.O).status_code == 200
    made = e.c.post("/api/settings/buyer-link", headers=e.O).json()
    tok = made["path"].split("/#/p/")[1]
    assert made["qr"].startswith("<?xml") or "<svg" in made["qr"]
    v = e.c.get(f"/api/public/passport/{tok}").json()
    old = e.c.get(f"/api/public/profile/{tok}").json()
    assert {**v, "generated_at": 0} == {**old, "generated_at": 0}  # the old address of issued links still works (the timestamp ticks every second)
    assert set(v) == {"business", "generated_at", "period", "min_records", "groups"}
    it = _items(v)
    assert it["about"]["label"] == "self_declared" and it["about"]["value"]["en"] == "Laser cutting and signage"
    assert it["currencies"]["value"]["en"] == "MYR"
    blob = str(v)
    for secret in ("email", "phone", "rate", "terms", "price", "cost", "margin"):
        assert secret not in {k for g in v["groups"] for i in g["items"] for k in i["data"]}, secret
    assert e.c.get("/api/settings/passport/preview", headers=e.O).json()["groups"] == v["groups"]  # the owner sees exactly what a buyer sees
    assert e.sql("select token_hash from buyer_links")[0]["token_hash"] != tok and tok not in blob
    pdf = e.c.get(f"/api/public/passport/{tok}/pdf?lang=ms")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["cache-control"] == "no-store"
    assert e.c.get(f"/api/public/passport/{tok}/pdf?lang=zh").status_code == 422
    assert e.sql("select last_used_at from buyer_links")[0]["last_used_at"] is not None
    e.sql("update buyer_links set expires_at = now() - interval '1 second'")
    err(e.c.get(f"/api/public/passport/{tok}"), 404, "not_found")  # an expired link is the same generic 404 as a wrong one
    e.sql("update buyer_links set expires_at = now() + interval '1 day'")
    err(e.c.get("/api/public/passport/nope"), 404, "not_found")
    err(e.c.get("/api/public/passport/" + "x" * 65), 404, "not_found")
    assert e.c.delete("/api/settings/buyer-link", headers=e.O).status_code == 200
    err(e.c.get(f"/api/public/passport/{tok}"), 404, "not_found")
    err(e.c.get(f"/api/public/passport/{tok}/pdf"), 404, "not_found")



def test_esg_report_multiplies_only_the_owners_own_factor_and_exports(env):
    e = env
    err(e.c.get("/api/esg", headers=e.S), 403, "owner_only")
    month = e.sql("select to_char(now() at time zone 'Asia/Kuala_Lumpur', 'YYYY-MM') as m")[0]["m"]
    post = lambda **kw: e.c.post("/api/esg", json={"month": month, "kind": "electricity", "label": "Meter", "qty": "100", "unit": "kWh", **kw}, headers=e.O)
    assert post().status_code == 201 and post(label="=HYPERLINK(1)", factor="0.5").status_code == 201
    r = e.c.get("/api/esg", headers=e.O).json()
    assert float(r["estimate_kg"]) == 50 and r["without_factor"] == 1
    assert "'=HYPERLINK(1)" in e.c.get("/api/esg/export?format=csv", headers=e.O).content.decode("utf-8-sig")
    assert e.c.get("/api/esg/export?format=pdf", headers=e.O).content[:4] == b"%PDF"
    assert e.c.delete(f"/api/esg/{r['entries'][0]['id']}", headers=e.O).status_code == 200
    err(e.c.post("/api/esg", json={"month": "2099-01", "kind": "material", "label": "x", "qty": "1", "unit": "kg"}, headers=e.O), 422, "future_date")


# ---------------------------------------------------------------- ESG readiness check, SEDG listing, the official factor (only when ticked)
def _month(back):  # relative to today: the ESG report covers only the last 365 days
    d = pipeline.today_my().replace(day=1)
    for _ in range(back):
        d = (d - timedelta(days=1)).replace(day=1)
    return d.strftime("%Y-%m")


def _esg(e, **kw):
    return e.c.post("/api/esg", json={"month": _month(2), "kind": "electricity", "label": "TNB", "qty": "1000", "unit": "kWh", **kw}, headers=e.O)


def test_esg_check_needs_three_months_of_electricity_and_a_waste_entry(env):
    e = env
    state = lambda: {x["key"]: x for x in e.c.get("/api/insights/readiness", headers=e.O).json()["checks"]}["esg"]
    assert state()["state"] == "todo"
    today = e.sql("select current_date d")[0]["d"]
    for k in range(3):
        m = (today.replace(day=1) - timedelta(days=31 * k)).strftime("%Y-%m")
        assert _esg(e, month=m).status_code == 201
    assert state()["state"] == "todo" and state()["data"]["months"] == 3          # electricity alone is not enough
    assert e.c.post("/api/waste", json={"item": "offcut", "qty": "1", "uom": "kg", "reason": "offcut"}, headers=e.O).status_code in (200, 201)
    assert state()["state"] == "ok"


def test_official_factor_is_offered_but_used_only_when_ticked(env):
    e = env
    rep = e.c.get("/api/esg", headers=e.O).json()
    assert rep["suggested_factor"]["factor"] == "0.740" and "Energy Commission" in rep["suggested_factor"]["source"]
    assert _esg(e).status_code == 201                                              # not ticked: no factor, no carbon figure
    assert _esg(e, month=_month(1), use_official_factor=True).status_code == 201
    assert _esg(e, month=_month(0), kind="material", unit="kg", use_official_factor=True).status_code == 422   # not kWh electricity
    rows = {x["month"]: x for x in e.c.get("/api/esg", headers=e.O).json()["entries"]}
    assert rows[_month(2)]["factor"] is None and rows[_month(2)]["estimate_kg"] is None
    assert rows[_month(1)]["factor_source"] == "gef-2024-peninsular" and rows[_month(1)]["estimate_kg"] == "740.0"
    csv_text = e.c.get("/api/esg/export?format=csv", headers=e.O).text
    assert "official: Energy Commission GEF 2024, provisional" in csv_text and "SEDG Basic item (code TO VERIFY)" in csv_text


def test_sedg_items_say_answered_or_empty_and_never_invent_a_code(env):
    e = env
    items = {x["key"]: x for x in e.c.get("/api/esg", headers=e.O).json()["sedg"]}
    assert all(x["code"] == "TO VERIFY" and not x["answered"] for x in items.values())
    _esg(e)
    items = {x["key"]: x for x in e.c.get("/api/esg", headers=e.O).json()["sedg"]}
    assert items["electricity"]["answered"] and not items["waste"]["answered"] and not items["carbon"]["answered"]
