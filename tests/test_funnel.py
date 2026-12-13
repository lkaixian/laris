"""Item 6: onboarding funnel. A business's own next step, the platform admin's aggregate with small groups hidden, who may ask."""
from src import funnel
from support.fixtures import env, pg_url  # noqa: F401

ADMIN = "admin@laris.test"


def admin(e, monkeypatch):
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", ADMIN)
    e.sql("update users set email=%s, email_verified_at=now() where id=%s", (ADMIN, e.owner))


def test_next_step_is_the_first_milestone_not_reached():
    assert funnel.next_step({k: 1 for k in funnel.MILESTONES}) is None
    assert funnel.next_step({"signup": 1, "price_rule": 1, "enquiry": None, "quote": 1}) == "enquiry"
    assert funnel.next_step({}) == "signup"


def test_milestones_come_from_the_records_and_next_follows_them(env):
    e = env
    got = e.c.get("/api/onboarding/next", headers=e.O).json()
    assert "signup" in got["reached"] and got["next"] in funnel.MILESTONES and got["next"] not in got["reached"]
    assert e.c.get("/api/onboarding/next", headers=e.S).status_code == 403  # owner only
    e.sql("update tenants set price_rules_first_at=null")
    assert "price_rule" not in e.c.get("/api/onboarding/next", headers=e.O).json()["reached"]
    key = next(p["key"] for p in e.c.get("/api/settings/price-rules", headers=e.O).json()["products"] if not p["by_area"])
    rules = {"volume": [{"min_subtotal": 1000, "discount_pct": 3}]}
    assert e.c.put("/api/settings/price-rules", json=rules, headers=e.O).status_code == 200
    first = e.sql("select price_rules_first_at f from tenants")[0]["f"]
    assert first and "price_rule" in e.c.get("/api/onboarding/next", headers=e.O).json()["reached"]
    e.c.put("/api/settings/price-rules", json={"volume": [{"min_subtotal": 2000, "discount_pct": 3}]}, headers=e.O)
    assert e.sql("select price_rules_first_at f from tenants")[0]["f"] == first  # set once, never moved


def test_admin_funnel_hides_groups_under_five_and_never_shows_names(env, monkeypatch):
    e = env
    admin(e, monkeypatch)
    j = e.c.get("/api/admin/funnel", headers=e.O).json()
    assert j["businesses"] == "<5" and all(s["reached"] == "<5" for s in j["steps"]) and [s["key"] for s in j["steps"]] == list(funnel.MILESTONES)
    for i in range(5):
        t = e.sql("insert into tenants(name, trade_template, min_margin_pct) values (%s,'made_to_order',20) returning id", (f"Biz {i}",))[0]["id"]
        e.sql("insert into users(tenant_id, name, role) values (%s,'U','owner')", (t,))
        e.sql("update tenants set price_rules_first_at=now() where id=%s", (t,)) if i < 2 else None
    j = e.c.get("/api/admin/funnel", headers=e.O).json()
    steps = {s["key"]: s["reached"] for s in j["steps"]}
    assert j["businesses"] == 5 and steps["signup"] == 5 and steps["price_rule"] == "<5" and steps["payment"] == "<5"  # the seeded business is synthetic, so left out; 2 reached price rules: hidden
    assert "Biz" not in e.c.get("/api/admin/funnel", headers=e.O).text


def test_funnel_is_404_for_everyone_but_the_platform_admin(env, monkeypatch):
    e = env
    assert e.c.get("/api/admin/funnel", headers=e.O).status_code == 404  # no LICENSE_ISSUER_EMAIL set
    admin(e, monkeypatch)
    assert e.c.get("/api/admin/funnel", headers=e.S).status_code == 404
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "someone@else.test")
    assert e.c.get("/api/admin/funnel", headers=e.O).status_code == 404
