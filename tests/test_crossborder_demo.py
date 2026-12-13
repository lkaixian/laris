"""Cross-border phase 6: the synthetic overseas demo loads once, only with the switches on, and every screen works on it."""
from support.fixtures import env, pg_url  # noqa: F401


def test_demo_has_two_foreign_suppliers_and_pos_and_loads_once(env, pg_url, monkeypatch):
    e = env
    e.pg = pg_url
    assert e.c.post("/api/suppliers-demo?set=johor", headers=e.O).status_code == 201
    assert e.sql("select count(*) n from supplier_profiles where country <> 'MY'")[0]["n"] == 0  # switches off: nothing overseas is planted
    monkeypatch.setenv("JSSEZ_CROSSBORDER_GUIDE", "1")
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "1")
    e.sql("delete from shipping_companies")
    assert e.c.post("/api/suppliers-demo?set=johor", headers=e.O).status_code == 201
    assert e.c.post("/api/suppliers-demo?set=johor", headers=e.O).status_code == 201  # again: nothing doubled
    sp = e.sql("select p.name, sp.country, sp.currency, sp.default_incoterm, sp.loading_place from supplier_profiles sp join parties p on p.id=sp.supplier_id where sp.country <> 'MY' order by sp.country")
    assert [(x["country"], x["currency"], x["default_incoterm"], x["loading_place"]) for x in sp] == [("CN", "CNY", "FOB", "Shenzhen"), ("SG", "SGD", "DAP", "Johor Bahru")]
    assert all("(synthetic)" in x["name"] for x in sp)
    pos = {x["doc_no"]: x["id"] for x in e.sql("select id, doc_no from chain_docs where doc_no like 'XB-PO-%%'")}
    assert set(pos) == {"XB-PO-CN-1", "XB-PO-SG-1"}
    g = e.c.get(f"/api/chain/{pos['XB-PO-CN-1']}/import-guide", headers=e.O).json()
    assert g["variant"] == "CN" and g["steps"][1]["estimate"] is None and "duty_pct" in g["steps"][1]["missing"]  # no rate invented
    assert e.c.get(f"/api/chain/{pos['XB-PO-SG-1']}/import-guide", headers=e.O).json()["variant"] == "SG"
    d = e.c.get("/api/shipping/directory", headers=e.O).json()["companies"]
    assert [c["name"] for c in d] == [f"SAMPLE Freight {n}" for n in "ABCD"] and all(c["synthetic"] and c["licences_verified_on"] is None for c in d)
    assert all(c["stats"] is None for c in d)                                                # six shipments, but all from one business: not enough history
    assert e.sql("select count(*) n from shipments")[0]["n"] == 6
    rid = e.c.get(f"/api/chain/{pos['XB-PO-CN-1']}/shipping-requests", headers=e.O).json()["requests"]
    rid = next(x["id"] for x in rid if x["targets"])
    rec = e.c.get(f"/api/shipping-requests/{rid}/recommendation", headers=e.O).json()
    assert len(rec["quotes"]) == 4 and [q["rank"] for q in rec["quotes"]] == [1, 2, 3, 4]
    assert next(q for q in rec["quotes"] if q["company"].endswith("C"))["flags"] == ["not compared on speed"]  # the quote with no transit time is flagged and scored 0 on speed
