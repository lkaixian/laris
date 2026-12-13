"""Cross-border phase 4: quote requests from an overseas PO, one reply per company link, the recommendation, choosing, isolation."""
from datetime import timedelta
from decimal import Decimal as D

import psycopg
import pytest

from src import db, mailer, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_crossborder_suppliers import CN, on, spo, supplier  # noqa: F401
from test_import_guide import RATES, cn_po, put
from test_suppliers_api import role

TODAY = pipeline.today_my()
REQ = {"service": "sea_lcl", "origin": "Shenzhen", "destination": "Pasir Gudang", "incoterm": "FOB", "weight_kg": "120.5", "cbm": "2.4", "packages": 6, "goods_description": "LED strip lights",
       "ready_on": str(TODAY + timedelta(days=10)), "needs_clearance": True}


@pytest.fixture
def ship(on, pg_url, monkeypatch):
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "1")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.example.test")
    on.pg = pg_url
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, html=None, category=None, attachments=None: sent.append((to, subject, text)) or True)
    on.mails = sent
    with psycopg.connect(pg_url, autocommit=True) as c:
        c.execute("insert into shipping_companies(name,country,services,status,contact_email,synthetic) values "
                  + ",".join(f"('SAMPLE Freight {n}','CN','{{sea_lcl}}','active','ops{n}@example.test',true)" for n in "ABCDEFG"))
        c.execute("insert into shipping_companies(name,country,services,status,synthetic) values ('SAMPLE NoMail','CN','{sea_lcl}','active',true)")
        c.execute("insert into shipping_companies(name,country,services,status,contact_email,synthetic) values ('SAMPLE Air Only','CN','{air}','active','air@example.test',true)")
    on.ids = {x["name"]: x["id"] for x in on.c.get("/api/shipping/directory", headers=on.O).json()["companies"]}
    return on


def ask(e, po, names, **kw):
    return e.c.post(f"/api/chain/{po}/shipping-requests", json={**REQ, **kw, "company_ids": [e.ids[f"SAMPLE Freight {n}"] for n in names]}, headers=e.O)


def token_of(e, i):
    return e.mails[i][2].split("#/shipping/quote/")[1].split()[0]


def reply(e, i, **kw):
    q = {"price": "1000", "currency": "MYR", "transit_days": 10, "valid_until": str(TODAY + timedelta(days=30)), **kw}
    return e.c.post(f"/api/public/shipping/quote/{token_of(e, i)}", json=q)


def test_request_emails_each_company_once_with_a_private_link_and_no_business_name(ship):
    e = ship
    _, po = cn_po(e)
    r = ask(e, po, "ABC")
    assert r.status_code == 201 and r.json()["sent"] == 3 and [m[0] for m in e.mails] == ["opsA@example.test", "opsB@example.test", "opsC@example.test"]
    assert all("LARIS" in m[2] for m in e.mails) and len({token_of(e, i) for i in range(3)}) == 3
    assert e.sql("select count(*) n from shipping_request_targets where token_hash like '%%'")[0]["n"] == 3
    assert not any(token_of(e, 0) in str(v) for row in e.sql("select * from shipping_request_targets") for v in row.values())  # only the hash is stored


def test_limits_and_refusals(ship):
    e = ship
    _, po = cn_po(e)
    assert ask(e, po, "ABCDEF").status_code == 422                                    # at most five
    assert e.c.post(f"/api/chain/{po}/shipping-requests", json={**REQ, "company_ids": [e.ids["SAMPLE NoMail"]]}, headers=e.O).status_code == 422
    assert e.c.post(f"/api/chain/{po}/shipping-requests", json={**REQ, "company_ids": [e.ids["SAMPLE Air Only"]]}, headers=e.O).status_code == 422  # does not list the service
    assert ask(e, po, "A", goods_description="see http://x.test").status_code == 422  # no links in free text
    assert ask(e, po, "A", weight_kg="0").status_code == 422
    local = e.c.post("/api/contacts", json={"role": "supplier", "name": "Local Co"}, headers=e.O).json()["id"]
    assert ask(e, spo(e, local).json()["id"], "A").status_code == 404                 # not an overseas PO
    assert e.c.post(f"/api/chain/{po}/shipping-requests", json={**REQ, "company_ids": [e.ids["SAMPLE Freight A"]]}, headers=role(e, "Nothing", [])).status_code == 403
    assert e.mails == []


def test_company_sees_only_its_own_request_replies_once_and_bad_links_404(ship):
    e = ship
    _, po = cn_po(e)
    ask(e, po, "AB")
    v = e.c.get(f"/api/public/shipping/quote/{token_of(e, 0)}").json()
    assert v["company"] == "SAMPLE Freight A" and v["request"]["origin"] == "Shenzhen" and not v["answered"]
    assert "tenant" not in str(v).lower() and "Shenzhen Parts" not in str(v)         # no business or supplier name
    assert reply(e, 0).status_code == 201
    assert reply(e, 0, price="1").status_code == 409                                  # the first quote stands
    assert e.c.get(f"/api/public/shipping/quote/{token_of(e, 0)}").json()["answered"]
    assert e.c.get("/api/public/shipping/quote/not-a-real-token").status_code == 404
    assert reply(e, 1, valid_until=str(TODAY - timedelta(days=1))).status_code == 422
    assert reply(e, 1, price="0").status_code == 422 and reply(e, 1, currency="XXX").status_code == 422 and reply(e, 1, notes="mail me@x.test").status_code == 422
    e.sql("update shipping_request_targets set expires_at = now() - interval '1 day' where company_name='SAMPLE Freight B'")
    assert reply(e, 1).status_code == 404 and e.c.get(f"/api/public/shipping/quote/{token_of(e, 1)}").status_code == 404


def test_recommendation_converts_with_dated_rate_ranks_and_adds_landed_cost_apart(ship):
    e = ship
    _, po = cn_po(e)
    put(e, po, **RATES)
    rid = ask(e, po, "ABC").json()["id"]
    reply(e, 0, price="1000", transit_days=20, currency="MYR")
    reply(e, 1, price="1500", transit_days=10, currency="CNY")
    reply(e, 2, price="1200", transit_days=None, currency="MYR")                      # no transit time given
    rec = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()
    by = {q["company"][-1]: q for q in rec["quotes"]}
    assert by["B"]["price_base"] is None and by["B"]["rank"] is None and "no exchange rate: not ranked" in by["B"]["flags"]
    assert e.c.put(f"/api/shipping-requests/{rid}/fx", json={"currency": "CNY", "rate": "0.62", "on": str(TODAY), "source": "typed by owner"}, headers=e.O).status_code == 200
    rec = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()
    by = {q["company"][-1]: q for q in rec["quotes"]}
    assert by["B"]["price_base"] == "930.00" and by["B"]["fx"]["rate"] == "0.62" and by["B"]["fx"]["source"] == "typed by owner"
    assert by["C"]["flags"] == ["not compared on speed"] and by["C"]["rank"] == 3 and by["A"]["reliability_note"] == "Not enough history" and "reliability" in " ".join(rec["notes"])
    assert [q["rank"] for q in rec["quotes"]] == [1, 2, 3] and by["B"]["rank"] == 1       # cheapest and fastest
    ai = by["B"]["all_in"]["landed"]
    assert ai["freight_myr"] == "930.00" and D(ai["landed"]) == D(ai["cif"]) + D(ai["duty"]) + D(ai["excise"]) + D(ai["sales_tax"]) + D(ai["fees"]) + D(ai["delivery"])
    assert rec["quotes"][0]["why"] and e.c.get(f"/api/shipping-requests/{rid}/recommendation?price=0&speed=0&reliability=0", headers=e.O).status_code == 422
    w = e.c.get(f"/api/shipping-requests/{rid}/recommendation?price=100&speed=0&reliability=0", headers=e.O).json()["quotes"]
    assert w[0]["company"].endswith("B")                                              # price only: the cheapest in ringgit


def test_expired_quote_is_listed_but_not_ranked(ship):
    e = ship
    _, po = cn_po(e)
    rid = ask(e, po, "AB").json()["id"]
    reply(e, 0)
    reply(e, 1, price="500")
    e.sql("update shipping_quotes set valid_until = current_date - 1 where price = 500")
    q = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()["quotes"]
    assert [x["rank"] for x in q] == [1, None] and q[1]["expired"]


def test_reliability_from_recorded_shipments_only_at_five_from_three_businesses(ship):
    e = ship
    _, po = cn_po(e)
    cid = e.ids["SAMPLE Freight A"]
    tid = e.sql("select id from tenants limit 1")[0]["id"]
    others = [e.sql("insert into tenants(name, trade_template, min_margin_pct) values (%s,'made_to_order',20) returning id", (f"T{i}",))[0]["id"] for i in range(2)]
    rid = ask(e, po, "AB").json()["id"]
    reply(e, 0), reply(e, 1, price="900")

    def shipments(n, on_time, tenants):
        with psycopg.connect(e.pg, autocommit=True) as c:
            c.execute("set session_replication_role = replica")  # synthetic fixture rows: no purchase order exists in the other businesses
            for i in range(n):
                t = tenants[i % len(tenants)]
                q = c.execute("insert into shipping_requests(tenant_id,po_id,service,origin,destination,weight_kg,cbm,packages,goods_description,ready_on) values (%s,%s,'sea_lcl','AA','BB',1,1,1,'xx','2030-01-01') returning id", (t, po)).fetchone()[0]
                c.execute("insert into shipments(tenant_id,request_id,company_id,service,quoted_transit_days,ship_on,delivered_on) values (%s,%s,%s,'sea_lcl',10,'2026-01-01',%s)", (t, q, cid, "2026-01-09" if i < on_time else "2026-01-20"))
    by = lambda: {q["company"][-1]: q for q in e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()["quotes"]}
    shipments(4, 3, [tid, *others])
    assert by()["A"]["reliability"] is None                                           # 4 shipments: not enough history
    shipments(1, 1, [tid])
    assert by()["A"]["reliability"] == "80.0" and by()["A"]["reliability_note"] is None  # 4 of 5 on time, from 3 businesses
    e.sql("delete from shipments where tenant_id <> %s", (tid,))
    assert by()["A"]["reliability"] is None                                           # one business alone cannot build a record


def test_choose_records_a_shipment_shows_direct_contact_and_closes_the_request(ship):
    e = ship
    _, po = cn_po(e)
    rid = ask(e, po, "AB").json()["id"]
    reply(e, 0)
    qid = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()["quotes"][0]["id"]
    assert e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": "00000000-0000-0000-0000-000000000000"}, headers=e.O).status_code == 404
    r = e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": qid}, headers=e.O)
    assert r.status_code == 200 and r.json()["contact"]["contact_email"] == "opsA@example.test" and "does not book" in r.json()["note"]
    assert e.sql("select count(*) n from shipments")[0]["n"] == 1
    assert e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": qid}, headers=e.O).status_code == 409
    assert reply(e, 1).status_code == 409                                             # a chosen request takes no more quotes


def test_other_business_cannot_see_or_change_anything_and_flag_off_is_404(ship, monkeypatch):
    e = ship
    _, po = cn_po(e)
    rid = ask(e, po, "A").json()["id"]
    reply(e, 0)
    other = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other','made_to_order',20) returning id")[0]["id"]
    uid = e.sql("insert into users(tenant_id,name,role) values (%s,'Eve','owner') returning id", (other,))[0]["id"]
    h = {"X-Role": "owner", "X-User": str(uid)}
    assert e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=h).status_code == 404
    assert e.c.put(f"/api/shipping-requests/{rid}/fx", json={"currency": "CNY", "rate": "1", "on": str(TODAY), "source": "typed"}, headers=h).status_code == 404
    assert e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": "00000000-0000-0000-0000-000000000000"}, headers=h).status_code == 404
    assert e.c.get(f"/api/chain/{po}/shipping-requests", headers=h).status_code == 404 and ask(e, po, "A").status_code == 201
    assert e.c.post(f"/api/chain/{po}/shipping-requests", json={**REQ, "company_ids": [e.ids["SAMPLE Freight A"]]}, headers=h).status_code == 404
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "0")
    assert e.c.get(f"/api/chain/{po}/shipping-requests", headers=e.O).status_code == 404


def test_choose_refuses_an_expired_quote_and_failed_mail_is_reported(ship, monkeypatch):
    e = ship
    _, po = cn_po(e)
    monkeypatch.setattr(mailer, "send", lambda *a, **k: False)
    r = ask(e, po, "A")
    assert r.json()["sent"] == 0 and r.json()["not_sent"] == ["SAMPLE Freight A"] and e.sql("select mailed_at from shipping_request_targets")[0]["mailed_at"] is None
    rid = r.json()["id"]
    tok = "tok-test-expired"
    import hashlib
    e.sql("update shipping_request_targets set token_hash=%s", (hashlib.sha256(tok.encode()).hexdigest(),))
    assert e.c.post(f"/api/public/shipping/quote/{tok}", json={"price": "100", "currency": "MYR", "transit_days": 5, "valid_until": str(TODAY + timedelta(days=5))}).status_code == 201
    e.sql("update shipping_quotes set valid_until = current_date - 1")
    qid = e.sql("select id from shipping_quotes")[0]["id"]
    assert e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": str(qid)}, headers=e.O).status_code == 409
