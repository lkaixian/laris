"""Sector packs and passport documents: the loader refuses unsourced checks, only the owner answers, answers and files never cross tenants."""
from datetime import date

import pytest

from src import sector_packs
from support.fixtures import env, pg_url  # noqa: F401
from test_public_api import other_tenant_owner

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def pack_yaml(source="{ref: 'docs/x.md', retrieved: 2026-12-12}", ev="{kind: declared}"):
    return f"""packs:
  - id: pa
    name: {{en: A, ms: A}}
    sector: {{en: A, ms: A}}
    checks:
      - {{key: ca, label: {{en: A, ms: A}}, why: {{en: A, ms: A}}, eval: {ev}, source: {source}}}
"""


def test_shipped_packs_load_and_every_check_has_a_source():
    p = sector_packs.packs()
    assert len(p) == 3 and all(c["source"]["ref"] and c["source"]["retrieved"] for x in p.values() for c in x["checks"])


@pytest.mark.parametrize("bad", [pack_yaml(source="{ref: '', retrieved: 2026-12-12}"), pack_yaml(source="{ref: 'x'}"), pack_yaml(ev="{kind: readiness, key: nope}"),
                                 pack_yaml(ev="{kind: document, type: passport}"), pack_yaml(ev="{kind: magic}")])
def test_loader_refuses_unsourced_or_unknown_checks(bad):
    with pytest.raises(sector_packs.PackError):
        sector_packs.parse(bad)


def test_ids_must_fit_what_the_database_stores():
    for bad in (pack_yaml().replace("id: pa", "id: p1"), pack_yaml().replace("key: ca", "key: c-1")):
        with pytest.raises(sector_packs.PackError):
            sector_packs.parse(bad)


def test_declared_and_document_checks_are_fixed_rules():
    pack = sector_packs.parse(pack_yaml())["pa"]
    rep = {"checks": []}
    assert sector_packs.evaluate(pack, rep, [], {}, date(2026, 12, 12))["done"] == 0
    assert sector_packs.evaluate(pack, rep, [], {"ca": {"answer": True, "answered_at": "t"}}, date(2026, 12, 12))["done"] == 1
    assert sector_packs.evaluate(pack, rep, [], {"ca": {"answer": False, "answered_at": "t"}}, date(2026, 12, 12))["done"] == 0
    doc = sector_packs.parse(pack_yaml(ev="{kind: document, type: insurance}"))["pa"]
    ok, old = {"doc_type": "insurance", "expires_on": None}, {"doc_type": "insurance", "expires_on": date(2026, 1, 1)}
    assert sector_packs.evaluate(doc, rep, [ok], {}, date(2026, 12, 12))["done"] == 1
    assert sector_packs.evaluate(doc, rep, [old], {}, date(2026, 12, 12))["done"] == 0  # expired


def test_targets_answers_and_owner_only(env):
    e = env
    pid = next(iter(sector_packs.packs()))
    assert e.c.put("/api/settings/target-sectors", json={"sectors": [pid]}, headers=e.S).status_code == 403
    assert e.c.put("/api/settings/target-sectors", json={"sectors": ["nope"]}, headers=e.O).status_code == 422
    assert e.c.put("/api/settings/target-sectors", json={"sectors": [pid, pid]}, headers=e.O).status_code == 422
    assert e.c.put("/api/settings/target-sectors", json={"sectors": list(sector_packs.packs())[:3] + [pid]}, headers=e.O).status_code == 422
    assert e.c.put("/api/settings/target-sectors", json={"sectors": [pid]}, headers=e.O).status_code == 200
    assert e.c.get("/api/sectors", headers=e.S).status_code == 403
    assert e.c.get("/api/sectors", headers=e.O).json()["targets"] == [pid]
    got = e.c.get("/api/readiness/packs", headers=e.O).json()
    assert [x["id"] for x in got] == [pid]
    assert e.c.put(f"/api/readiness/packs/{pid}/no_such", json={"answer": True}, headers=e.O).status_code == 404
    ready = next(c["key"] for c in sector_packs.packs()[pid]["checks"] if c["eval"]["kind"] == "readiness")
    assert e.c.put(f"/api/readiness/packs/{pid}/{ready}", json={"answer": True}, headers=e.O).status_code == 422  # worked out from records, not by hand


def test_database_refuses_a_fourth_sector_and_unknown_doc_type(env):
    e = env
    with pytest.raises(Exception):
        e.sql("update tenants set target_sectors=%s where id=(select tenant_id from users where id=%s)", (["a", "b", "c", "d"], e.owner))
    r = e.c.post("/api/permits", json={"name": "X", "doc_type": "passport"}, headers=e.O)
    assert r.status_code == 422


def test_another_business_never_sees_answers_or_files(env, monkeypatch):
    monkeypatch.setattr(sector_packs, "_cache", sector_packs.parse(pack_yaml()))  # the shipped packs have no yes/no check yet
    e = env
    mine = e.c.post("/api/permits", json={"name": "Bank letter", "doc_type": "bank_letter"}, headers=e.O)
    assert mine.status_code == 201
    pid = mine.json()["id"]
    up = e.c.post(f"/api/permits/{pid}/file", files={"file": ("../letter.png", PNG, "application/pdf")}, headers=e.O)
    assert up.status_code == 201 and up.json()["file_name"] == "letter.png"
    assert e.c.get(f"/api/permits/{pid}/file", headers=e.O).headers["content-type"] == "image/png"  # the bytes decide, not the header sent
    assert e.c.post(f"/api/permits/{pid}/file", files={"file": ("a.pdf", b"not a pdf", "application/pdf")}, headers=e.O).status_code == 415
    assert e.c.post(f"/api/permits/{pid}/file", files={"file": ("a.png", PNG + b"\x00" * (2 * 1024 * 1024), "image/png")}, headers=e.O).status_code in (413, 422)
    d = ("pa", "ca")
    assert e.c.put("/api/settings/target-sectors", json={"sectors": [d[0]]}, headers=e.O).status_code == 200
    r = e.c.put(f"/api/readiness/packs/{d[0]}/{d[1]}", json={"answer": True}, headers=e.O)
    assert r.status_code == 200, r.text
    other = other_tenant_owner(e)
    assert e.c.get(f"/api/permits/{pid}/file", headers=other).status_code == 404
    assert e.c.post(f"/api/permits/{pid}/file", files={"file": ("x.png", PNG, "image/png")}, headers=other).status_code == 404
    assert e.c.delete(f"/api/permits/{pid}/file", headers=other).status_code == 404
    assert [x["done"] for x in e.c.get("/api/readiness/packs", headers=e.O).json()] == [1]
    assert e.c.get("/api/readiness/packs", headers=other).json() == []
    assert e.c.get("/api/sectors", headers=other).json()["targets"] == []
    assert e.c.get("/api/permits", headers=other).json() == []
    assert e.c.get(f"/api/permits/{pid}/file", headers=e.O).status_code == 200
    cn = e.c.post("/api/permits", json={"name": "N"}, headers=e.O).json()["id"]
    assert e.c.post(f"/api/permits/{cn}/file", files={"file": ("银行信.png", PNG, "image/png")}, headers=e.O).status_code == 201
    assert e.c.get(f"/api/permits/{cn}/file", headers=e.O).status_code == 200  # a non-Latin file name must not break the header
