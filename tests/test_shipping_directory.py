"""Cross-border phase 3: the shipping company directory. Platform-admin only to change; businesses read active companies only; public applications queue for the admin."""
import psycopg
import pytest

from support.fixtures import env, pg_url  # noqa: F401
from test_suppliers_api import role

GOOD = {"name": "Harbour Test Freight", "country": "CN", "services": ["sea_lcl"], "lanes": ["Shenzhen to Pasir Gudang"], "website": "https://example.test", "contact_email": "ops@example.test",
        "licences": ["Test licence 1"], "languages": ["en", "zh"]}


@pytest.fixture
def ship(env, pg_url, monkeypatch):
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "1")
    env.pg = pg_url
    return env


def admin(e, monkeypatch):
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "admin@example.test")
    with psycopg.connect(e.pg, autocommit=True) as c:
        c.execute("update users set email='admin@example.test', email_verified_at=now() where role='owner'")


def test_empty_by_default_and_flag_off_is_404(env, monkeypatch):
    assert env.c.get("/api/shipping/directory", headers=env.O).status_code == 404
    monkeypatch.setenv("JSSEZ_CROSSBORDER_SHIPPING", "1")
    assert env.c.get("/api/shipping/directory", headers=env.O).json()["companies"] == []  # no invented companies


def test_only_the_platform_admin_can_change_anything(ship, monkeypatch):
    e = ship
    for m, u, b in (("post", "/api/admin/shipping/companies", GOOD), ("get", "/api/admin/shipping", None), ("post", "/api/admin/shipping/demo", None), ("post", "/api/admin/shipping/import", {"csv": "name,country\n"})):
        r = getattr(e.c, m)(u, headers=e.O, **({"json": b} if b is not None else {}))
        assert r.status_code == 404, (u, r.status_code)  # an ordinary owner, and the page does not advertise itself
    admin(e, monkeypatch)
    assert e.c.post("/api/admin/shipping/companies", json=GOOD, headers=e.O).status_code == 201


def test_lifecycle_verify_pause_and_what_a_business_sees(ship, monkeypatch):
    e = ship
    admin(e, monkeypatch)
    cid = e.c.post("/api/admin/shipping/companies", json=GOOD, headers=e.O).json()["id"]
    assert e.c.get("/api/shipping/directory", headers=e.O).json()["companies"] == []  # new = paused
    assert e.c.post(f"/api/admin/shipping/companies/{cid}/verify", json={"confirm": False}, headers=e.O).status_code == 422
    assert e.c.post(f"/api/admin/shipping/companies/{cid}/verify", json={"confirm": True}, headers=e.O).status_code == 200
    assert e.c.post(f"/api/admin/shipping/companies/{cid}/status", json={"status": "active"}, headers=e.O).status_code == 200
    d = e.c.get("/api/shipping/directory", headers=e.O).json()["companies"]
    assert len(d) == 1 and d[0]["licences_verified_on"] and d[0]["name"] == GOOD["name"] and "status" not in d[0]
    for view in ("recommended", "community"):
        got = e.c.get("/api/shipping/directory?view=" + view, headers=e.O).json()
        assert (got["view"], len(got["companies"]), bool(got["basis"])) == (view, 1, True)
    assert e.c.get("/api/shipping/directory", headers=e.O).json()["view"] == "recommended", "the default"
    assert e.c.get("/api/shipping/directory?view=paid", headers=e.O).json()["error"]["code"] == "bad_view"
    # staff without manage_contacts cannot read it; editing the licence claims withdraws the verification
    assert e.c.get("/api/shipping/directory", headers=role(e, "Nothing", [])).status_code == 403
    assert e.c.put(f"/api/admin/shipping/companies/{cid}", json={**GOOD, "licences": ["Another licence"]}, headers=e.O).status_code == 200
    assert e.c.get("/api/shipping/directory", headers=e.O).json()["companies"][0]["licences_verified_on"] is None
    assert e.c.post(f"/api/admin/shipping/companies/{cid}/status", json={"status": "paused"}, headers=e.O).status_code == 200
    assert e.c.get("/api/shipping/directory", headers=e.O).json()["companies"] == []
    log = e.c.get("/api/admin/shipping", headers=e.O).json()["log"]
    assert len(log) >= 4


def test_validation_and_csv_import(ship, monkeypatch):
    e = ship
    admin(e, monkeypatch)
    for bad in ({"country": "ZZ"}, {"website": "http://plain.test"}, {"website": "javascript:alert(1)"}, {"services": ["teleport"]}, {"contact_email": "nope"}, {"languages": ["english"]}, {"x": 1}):
        assert e.c.post("/api/admin/shipping/companies", json={**GOOD, **bad}, headers=e.O).status_code == 422, bad
    csv_text = "name,country,services,lanes,website,licences\nOne Freight,CN,sea_fcl;air,Ningbo > JB,https://one.test,Lic A;Lic B\nBad Row,ZZ,air,,,\nTwo Freight,SG,road_sg_jb,,,\n"
    r = e.c.post("/api/admin/shipping/import", json={"csv": csv_text}, headers=e.O).json()
    assert r["created"] == 2 and len(r["errors"]) == 1 and r["errors"][0]["line"] == 3 and "Bad Row" not in str(r)
    assert all(x["status"] == "paused" and x["licences_verified_on"] is None for x in e.c.get("/api/admin/shipping", headers=e.O).json()["companies"])


def test_public_application_queue_and_protections(ship, monkeypatch):
    e = ship
    app = {**GOOD, "contact_phone": None}
    app.pop("contact_phone")
    r = e.c.post("/api/public/shipping/apply", json=app)
    assert r.status_code == 202
    for bad in ({"name": "Visit www.spam.test now"}, {"handles": "<script>x</script>"}, {"contact_name": "call 0123456789"}, {"contact_phone": "0123456789"}):
        assert e.c.post("/api/public/shipping/apply", json={**app, **bad, "contact_email": "x@example.test"}).status_code == 422, bad
    assert e.c.post("/api/public/shipping/apply", json={**app, "contact_email": "other@example.test"}).status_code == 202
    assert e.c.post("/api/public/shipping/apply", json={**app, "contact_email": "third@example.test"}).status_code == 202
    assert e.c.post("/api/public/shipping/apply", json={**app, "contact_email": "fourth@example.test"}).status_code == 429  # per network
    assert e.c.get("/api/shipping/directory", headers=e.O).json()["companies"] == []  # applying publishes nothing
    admin(e, monkeypatch)
    q = e.c.get("/api/admin/shipping", headers=e.O).json()["applications"]
    assert len(q) == 3
    r = e.c.post(f"/api/admin/shipping/applications/{q[0]['id']}/decide", json={"approve": True}, headers=e.O).json()
    assert r["company_id"] and e.c.get("/api/shipping/directory", headers=e.O).json()["companies"] == []  # approved = created paused and unverified
    assert e.c.post(f"/api/admin/shipping/applications/{q[0]['id']}/decide", json={"approve": False}, headers=e.O).status_code == 404
    assert e.c.post(f"/api/admin/shipping/applications/{q[1]['id']}/decide", json={"approve": False, "note": "not enough detail"}, headers=e.O).status_code == 200


def test_demo_samples_are_synthetic_and_idempotent(ship, monkeypatch):
    e = ship
    admin(e, monkeypatch)
    assert e.c.post("/api/admin/shipping/demo", headers=e.O).json()["created"] == 4
    assert e.c.post("/api/admin/shipping/demo", headers=e.O).json()["created"] == 0
    d = e.c.get("/api/shipping/directory", headers=e.O).json()["companies"]
    assert [x["name"] for x in d] == [f"SAMPLE Freight {k} (synthetic)" for k in "ABCD"] and all(x["synthetic"] and x["licences_verified_on"] is None for x in d)


def test_applications_and_log_are_unreadable_by_a_business(ship, pg_url):
    e = ship
    assert e.c.post("/api/public/shipping/apply", json={**GOOD}).status_code == 202
    from src import db
    tid = str(e.sql("select id from tenants")[0]["id"])
    with db.tx("owner", e.owner, tenant=tid) as c:  # a session scoped to one business sees none of it: the policy is system_only
        assert c.execute("select count(*) n from shipping_applications").fetchone()["n"] == 0
        assert c.execute("select count(*) n from shipping_companies").fetchone()["n"] == 0
    with psycopg.connect(pg_url, autocommit=True) as c:
        assert c.execute("select count(*) from shipping_applications").fetchone()[0] == 1
