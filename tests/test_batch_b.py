"""LARIS 2.0 batch B (stock, supplier portal, production) over the API, against a real (PGlite) database."""
from decimal import Decimal as D

from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def new_item(e, key="pla_black", uom="kg", **kw):
    r = e.c.post("/api/stock/items", json={"item_key": key, "name": key, "uom": uom, **kw}, headers=e.S)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def new_vendor(e, name="SAMPLE Vendor"):
    r = e.c.post("/api/contacts", json={"role": "supplier", "name": name}, headers=e.O)
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def stock(e, iid, headers=None):
    return next(x for x in e.c.get("/api/stock", headers=headers or e.O).json()["items"] if x["id"] == iid)


def test_reorder_suggestion_becomes_a_draft_po_once(env):
    from test_rfq import other_tenant
    e = env
    v = new_vendor(e)
    p = e.c.post("/api/products", json={"name": "PLA", "base_uom": "kg", "item_key": "pla_black"}, headers=e.O).json()["id"]
    r = e.c.put("/api/offers", json={"supplier_id": v, "product_id": p, "pack_label": "box", "pack_size": 5, "tiers": [[1, "200.00"], [4, "180.00"]], "lead_days": 3}, headers=e.O)
    assert r.status_code == 200, r.text
    iid = new_item(e, reorder_point=4, reorder_qty=12)
    s = stock(e, iid)["suggestion"]
    assert D(s["qty"]) == 12 and s["offer"]["packs"] == 3 and D(s["offer"]["pack_price"]) == 200
    assert stock(e, iid, e.S)["suggestion"]["offer"] is None  # staff see no supplier price
    url = f"/api/stock/items/{iid}/reorder"
    err(e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.S), 403, "owner_only")
    assert e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=other_tenant(e)).status_code == 404
    po = e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.O)
    assert po.status_code == 201, po.text
    d = e.c.get(f"/api/chain/{po.json()['id']}", headers=e.O).json()
    assert d["status"] == "draft" and D(d["total"]) == 600 and e.svc.outbox == [] and e.svc.sent == []
    err(e.c.post(url, json={"vendor_id": v, "qty": 12}, headers=e.O), 409, "already_ordered")
    x = stock(e, iid)
    assert x["suggestion"] is None and x["open_po"]["doc_no"] == d["doc_no"] and x["open_po"]["expected_on"]
    assert e.c.post(f"/api/stock/items/{iid}/count", json={"on_hand": -1}, headers=e.S).status_code == 422
    assert e.c.post(f"/api/stock/items/{iid}/count", json={"on_hand": "2.5"}, headers=e.S).status_code == 200
    assert D(stock(e, iid)["on_hand"]) == D("2.5")
