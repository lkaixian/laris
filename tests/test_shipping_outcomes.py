"""Cross-border phase 5: shipment outcomes and fair reviews."""
from datetime import timedelta

import psycopg
import pytest

from src import mailer, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_crossborder_suppliers import on  # noqa: F401
from test_import_guide import cn_po
from test_shipping_quotes import REQ, TODAY, ask, reply, ship, token_of  # noqa: F401


def chosen(e, names="A", po=None, **q):
    po = po or cn_po(e)[1]
    rid = ask(e, po, names).json()["id"]
    n = len(e.mails) - len(names)
    reply(e, n, **q)
    qid = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()["quotes"][0]["id"]
    assert e.c.post(f"/api/shipping-requests/{rid}/choose", json={"quote_id": qid}, headers=e.O).status_code == 200
    return rid


def out(e, rid, **kw):
    b = {"ship_on": str(TODAY), "delivered_on": str(TODAY), "total_paid": "1000", "currency": "MYR", **kw}
    return e.c.put(f"/api/shipping-requests/{rid}/outcome", json=b, headers=e.O)


def test_outcome_records_once_validates_dates_and_flags_extra_charges(ship):
    e = ship
    rid = chosen(e, price="1000", transit_days=10)
    assert out(e, rid, delivered_on=str(TODAY + timedelta(days=1))).status_code == 422                    # not in the future
    assert out(e, rid, ship_on=str(TODAY), delivered_on=str(TODAY - timedelta(days=1))).status_code == 422
    assert out(e, rid, ship_on="2020-01-01").status_code == 422                                           # not before the request
    r = out(e, rid, total_paid="1100", problems=["late"], rating=2, review="Late and extra fees")
    assert r.status_code == 200 and r.json()["extra_charges"] is True and r.json()["counted"]
    o = e.c.get(f"/api/shipping-requests/{rid}/outcome", headers=e.O).json()
    assert "extra_charges" in o["shipment"]["problems"] and o["review"]["rating"] == 2
    assert out(e, rid).status_code == 409                                                                  # numbers cannot be edited afterwards
    assert e.sql("select count(*) n from shipment_reviews")[0]["n"] == 1
    assert any("feedback" in m[1].lower() for m in e.mails)


def test_review_text_rules_and_choose_first(ship):
    e = ship
    _, po = cn_po(e)
    rid = ask(e, po, "A").json()["id"]
    assert out(e, rid).status_code == 409                                                                  # nothing chosen yet
    rid = chosen(e, "B", po=po)
    assert out(e, rid, review="visit http://x.test").status_code == 422
    assert out(e, rid, rating=6).status_code == 422


def test_figures_only_at_five_from_three_businesses_and_domain_match_excluded(ship):
    e = ship
    cid = e.ids["SAMPLE Freight A"]
    others = [e.sql("insert into tenants(name, trade_template, min_margin_pct) values (%s,'made_to_order',20) returning id", (f"T{i}",))[0]["id"] for i in range(2)]
    def add(n, tenant=None, excluded=False):
        with psycopg.connect(e.pg, autocommit=True) as c:
            c.execute("set session_replication_role = replica")  # a synthetic fixture only: no purchase order exists in the other businesses
            for _ in range(n):
                row = c.execute("select tenant_id, po_id from shipping_requests limit 1").fetchone()
                t = tenant or row[0]
                rid = c.execute("insert into shipping_requests(tenant_id,po_id,service,origin,destination,weight_kg,cbm,packages,goods_description,ready_on) values (%s,%s,'sea_lcl','AA','BB',1,1,1,'xx','2030-01-01') returning id", (t, row[1])).fetchone()[0]
                c.execute("insert into shipments(tenant_id,request_id,company_id,service,quoted_transit_days,ship_on,delivered_on,excluded) values (%s,%s,%s,'sea_lcl',10,'2026-01-01','2026-01-08',%s)", (t, rid, cid, excluded))
    rid = chosen(e, "A")
    out(e, rid, rating=5, review="Good service")
    def stats():
        return next(c for c in e.c.get("/api/shipping/directory", headers=e.O).json()["companies"] if c["id"] == cid)["stats"]
    assert stats() is None                                                                                 # 1 shipment: not enough history
    add(4, excluded=True)
    assert stats() is None                                                                                 # excluded shipments never count
    add(4)
    assert stats() is None                                                                                 # 5 shipments but from one business: a record cannot be built alone
    with psycopg.connect(e.pg, autocommit=True) as c:
        c.execute("set session_replication_role = replica")
        for k, t in enumerate(others):
            c.execute("update shipments set tenant_id=%s where id = (select id from shipments where not excluded and request_id <> %s order by id limit 1 offset %s)", (t, rid, k))
    st = stats()
    assert st["n"] == 5 and st["on_time_pct"] == 100.0 and st["rating_avg"] is None and st["rating_n"] == 1  # too few ratings for an average
    assert st["reviews"][0]["text"] == "Good service" and "tenant" not in str(st).lower() and "month" not in st["reviews"][0]


def test_same_email_domain_is_excluded(ship):
    e = ship
    e.sql("update shipping_companies set contact_email='boss@samebiz.test' where name='SAMPLE Freight A'")
    e.sql("update users set email='me@samebiz.test' where role='owner'")
    e.ids = {x["name"]: x["id"] for x in e.c.get("/api/shipping/directory", headers=e.O).json()["companies"]}
    rid = chosen(e, "A")
    assert out(e, rid, rating=1, review="Bad").json()["counted"] is False
    assert e.sql("select excluded from shipments")[0]["excluded"] is True and len([m for m in e.mails if "feedback" in m[1].lower()]) == 0


def test_hide_is_admin_only_keeps_the_rating_and_company_replies_once(ship, monkeypatch):
    e = ship
    rid = chosen(e, "A")
    out(e, rid, rating=1, review="Rude staff")
    vid = e.sql("select id from shipment_reviews")[0]["id"]
    assert e.c.post(f"/api/admin/shipping/reviews/{vid}/hide", json={"hidden": True, "reason": "abusive"}, headers=e.O).status_code == 404
    tok = [m for m in e.mails if "feedback" in m[1].lower()][0][2].split("#/shipping/reply/")[1].split()[0]
    v = e.c.get(f"/api/public/shipping/reply/{tok}").json()
    assert v["rating"] == 1 and v["text"] == "Rude staff" and "Shenzhen" not in str(v)
    assert e.c.post(f"/api/public/shipping/reply/{tok}", json={"text": "We are sorry about this"}).status_code == 201
    assert e.c.post(f"/api/public/shipping/reply/{tok}", json={"text": "Another"}).status_code == 409
    assert e.c.post("/api/public/shipping/reply/nope", json={"text": "hello there"}).status_code == 404
    with psycopg.connect(e.pg, autocommit=True) as c:
        c.execute("update users set email='admin@example.test', email_verified_at=now() where role='owner'")
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "admin@example.test")
    assert e.c.post(f"/api/admin/shipping/reviews/{vid}/hide", json={"hidden": True, "reason": "abusive"}, headers=e.O).status_code == 200
    row = e.sql("select rating, hidden_at from shipment_reviews")[0]
    assert row["rating"] == 1 and row["hidden_at"]                                                         # text hidden, number untouched
    assert e.c.get(f"/api/public/shipping/reply/{tok}").status_code == 404


def test_other_business_cannot_read_or_write_outcome(ship):
    e = ship
    rid = chosen(e, "A")
    other = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other','made_to_order',20) returning id")[0]["id"]
    uid = e.sql("insert into users(tenant_id,name,role) values (%s,'Eve','owner') returning id", (other,))[0]["id"]
    h = {"X-Role": "owner", "X-User": str(uid)}
    assert e.c.get(f"/api/shipping-requests/{rid}/outcome", headers=h).status_code == 404
    assert out(e, rid).status_code == 200
    assert e.c.put(f"/api/shipping-requests/{rid}/outcome", json={"ship_on": str(TODAY), "delivered_on": str(TODAY), "total_paid": "1", "currency": "MYR"}, headers=h).status_code == 404
