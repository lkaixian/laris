"""LARIS Connect: one shop's purchase order becomes the other shop's order. Two businesses, the real database, no network."""
import json
from decimal import Decimal

import pytest

from src.api import connect
from src.fx import FxError
from support.fixtures import env, pg_url  # noqa: F401
from test_batch_b import new_vendor
from test_chain_api import err
from test_rfq import other_tenant


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "a test key, for this test only")


def buyer_order(e, v, **kw):
    """A supplier order of the first shop, sent. -> its id."""
    po = e.c.post("/api/chain", json={"kind": "spo", "customer_id": v, "lines": [{"description": "PLA filament", "qty": 10, "uom": "spool", "unit_price": "55.00"},
                                                                              {"description": "Delivery", "qty": 1, "uom": "trip", "unit_price": "20.00"}], **kw}, headers=e.O).json()["id"]
    for to in ("pending_approval", "sent"):
        assert e.c.post(f"/api/chain/{po}/transition", json={"to": to}, headers=e.O).status_code == 200
    return po


def link_of(e, v, host="https://testserver"):
    return host + e.c.post(f"/api/suppliers/{v}/portal-link", headers=e.O).json()["path"]


def test_an_order_crosses_from_one_shop_to_the_other_and_the_date_comes_back(env):
    e = env
    seller, v = other_tenant(e), new_vendor(e)
    po, link = buyer_order(e, v, discount_pct="10", sst_rate="8"), link_of(e, v)
    err(e.c.post("/api/shops", json={"supplier_link": link}, headers=e.O), 409, "own_link")
    for bad in ("https://testserver/#/customers/x-y-z-1234567890", "javascript:alert(1)//#/s/" + "a" * 32, "https://a:b@testserver/#/s/" + "a" * 32):
        err(e.c.post("/api/shops", json={"supplier_link": bad}, headers=seller), 422, "bad_link")
    assert e.c.post("/api/shops", json={"supplier_link": "https://testserver/#/s/" + "a" * 32}, headers=seller).status_code == 404
    r = e.c.post("/api/shops", json={"supplier_link": link}, headers=seller)
    assert r.status_code == 201, r.text
    shop = r.json()
    assert e.c.post("/api/shops", json={"supplier_link": link}, headers=seller).json()["id"] == shop["id"]  # pasted twice is one connection
    listed = e.c.get("/api/shops", headers=seller)
    token = link.rsplit("/", 1)[1]
    assert [x["name"] for x in listed.json()] == [shop["name"]] and token not in listed.text
    assert e.c.get("/api/shops", headers=e.O).json() == []  # the buying shop sees nothing of it
    assert token not in str(e.sql("select * from shop_links"))

    url = f"/api/shops/{shop['id']}/orders"
    o = e.c.get(url, headers=seller).json()
    assert [(x["id"], x["taken"]) for x in o] == [(po, None)]
    assert e.c.get(url, headers=e.O).status_code == 404  # another business's connection
    day = e.sql("select (current_date + 5)::text d")[0]["d"]
    err(e.c.post(f"{url}/{po}/take", json={"delivery_date": "2020-01-01"}, headers=seller), 422, "bad_date")
    t = e.c.post(f"{url}/{po}/take", json={"delivery_date": day, "note": "By lorry"}, headers=seller)
    assert t.status_code == 201, t.text
    t = t.json()
    assert t["same_total"] and Decimal(t["total"]) == Decimal("554.04")  # 570 less 10 %, plus 8 %
    mine = e.c.get(f"/api/chain/{t['id']}", headers=seller).json()
    theirs = e.c.get(f"/api/chain/{po}", headers=e.O).json()
    assert mine["status"] == "confirmed" and mine["ref"] == theirs["doc_no"] and [x["description"] for x in mine["lines"]] == ["PLA filament", "Delivery"]
    assert theirs["supplier_date"] == day and theirs["supplier_confirmed_at"]
    assert str(e.sql("select due_on from jobs where id=%s", (t["job_id"],))[0]["due_on"]) == day
    err(e.c.post(f"{url}/{po}/take", json={}, headers=seller), 409, "duplicate_po")
    assert e.c.get(url, headers=seller).json()[0]["taken"]["id"] == t["id"]
    assert e.c.delete(f"/api/shops/{shop['id']}", headers=seller).status_code == 200
    assert e.c.get("/api/shops", headers=seller).json() == [] and e.c.get(f"/api/chain/{t['id']}", headers=seller).status_code == 200


@pytest.mark.parametrize("answer,code", [(FxError("refused"), "link_refused"), (FxError("unreachable"), "no_answer"), (FxError("bad_address"), "bad_address"),
                                         ({"business": "X", "orders": [{"id": "1"}]}, "no_answer"), ([], "no_answer")])
def test_another_server_that_refuses_or_talks_nonsense(env, monkeypatch, answer, code):
    def fetch(url, body=None, cap=0):
        assert url.startswith("https://kedai.example/api/public/supplier/")
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(connect, "fetch", fetch)
    r = env.c.post("/api/shops", json={"supplier_link": "https://kedai.example/#/s/" + "a" * 32}, headers=env.O)
    assert r.json()["error"]["code"] == code and env.sql("select count(*) n from shop_links")[0]["n"] == 0


def test_nothing_is_made_here_when_the_other_server_does_not_take_the_answer(env, monkeypatch):
    e, asked = env, []
    page = {"business": "Kedai Jauh", "vendor": "x", "orders": [{"id": "6f1c1f3e-0000-4000-8000-000000000001", "doc_no": "SPO-9", "status": "sent", "total": "20.00",
            "lines": [{"description": "Cups", "qty": "4", "uom": "pcs", "unit_price": "5.00"}]}]}

    def fetch(url, body=None, cap=0):
        asked.append((url, body))
        if body is not None and len(asked) < 5:
            raise FxError("unreachable")
        return json.loads(json.dumps(page)) if body is None else {"ok": True}
    monkeypatch.setattr(connect, "fetch", fetch)
    lid = e.c.post("/api/shops", json={"supplier_link": "https://kedai.example/#/s/" + "a" * 32}, headers=e.O)
    assert lid.status_code == 201, lid.text
    lid = lid.json()["id"]
    go = lambda: e.c.post(f"/api/shops/{lid}/orders/{page['orders'][0]['id']}/take", json={}, headers=e.O)
    err(go(), 502, "no_answer")
    assert e.sql("select count(*) n from chain_docs where ref='SPO-9'")[0]["n"] == 0
    assert go().status_code == 201 and asked[-1][0].endswith("/confirm")
    page["orders"][0].update(id="6f1c1f3e-0000-4000-8000-000000000002", doc_no="SPO-10", currency="USD")
    err(go(), 409, "foreign_order")
