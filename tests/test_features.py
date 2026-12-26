"""Per-business feature switches (src/features.py)."""
from support.fixtures import env, pg_url  # noqa: F401

from src import features


def test_switching_a_part_off_hides_its_screens_and_refuses_changes(env):
    e = env
    url = "/api/settings/features"
    assert e.c.get(url, headers=e.S).status_code == 403
    assert e.c.put(url, json={"off": ["nope"]}, headers=e.O).status_code == 422
    assert e.c.get("/api/me", headers=e.O).json()["hidden_screens"] == ["shipping"]  # its switch is off on this server
    assert e.c.put(url, json={"off": ["jobs"]}, headers=e.O).json()["off"] == ["jobs"]
    assert e.c.get("/api/me", headers=e.S).json()["hidden_screens"] == ["jobs", "route", "track", "shipping"]
    r = e.c.post("/api/jobs", json={}, headers=e.O)
    assert r.status_code == 403 and r.json()["error"]["code"] == "feature_off"
    assert e.c.get("/api/jobs", headers=e.O).status_code == 200  # reading stays open
    assert e.c.put(url, json={"off": []}, headers=e.O).status_code == 200
    assert e.c.post("/api/jobs", json={}, headers=e.O).status_code != 403


def test_every_prefix_is_a_real_route():
    from src.app import app
    paths = set(app.openapi()["paths"])
    for _, prefixes in features.FEATURES.values():
        for p in prefixes:
            assert any(x == p or x.startswith(p + "/") for x in paths), p
