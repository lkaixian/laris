"""LARIS 2.0 batch E: per-business customisation. Settings are stored as data and validated on the server."""
from decimal import Decimal

from support.fixtures import env, pg_url  # noqa: F401
from test_permissions import member, role
from test_rfq import other_tenant


def test_home_layout_is_per_role_per_business_and_validated(env):
    e = env
    sales = role(e, "Sales", ["manage_contacts"])
    who = member(e, sales)
    url = f"/api/roles/{sales['id']}/home-layout"
    cards = [{"id": "work", "size": "XL", "hidden": False}, {"id": "latest", "size": "S", "hidden": True}]
    assert e.c.put(url, json={"layout": cards}, headers=who).status_code == 403
    assert e.c.put(url, json={"layout": cards}, headers=other_tenant(e)).status_code == 404
    assert e.c.put(url, json={"layout": cards}, headers=e.O).status_code == 200
    assert e.c.get("/api/home-layout", headers=who).json()["layout"] == cards
    assert e.c.get("/api/home-layout", headers=e.O).json()["layout"] is None  # another role is untouched
    bad = ([{**cards[0], "id": "<script>"}], [{**cards[0], "size": "huge"}], [{**cards[0], "html": "<b>"}],
           [cards[0], cards[0]], [cards[1]], [])
    for layout in bad:
        assert e.c.put(url, json={"layout": layout}, headers=e.O).status_code == 422, layout
    assert e.c.get("/api/home-layout", headers=who).json()["layout"] == cards  # refused means unchanged
    assert e.c.put(url, json={"layout": None}, headers=e.O).status_code == 200
    assert e.c.get("/api/home-layout", headers=who).json()["layout"] is None


def test_everybody_may_arrange_their_own_home(env):
    e = env
    sales = role(e, "Sales", ["manage_contacts"])
    who, mate = member(e, sales), member(e, sales)
    get = lambda h: e.c.get("/api/home-layout", headers=h).json()
    mine = [{"id": "numbers", "size": "M", "hidden": False}, {"id": "people", "size": "S", "hidden": True}]
    assert e.c.put("/api/me/home-layout", json={"layout": mine}, headers=who).status_code == 200
    assert get(who) == {"layout": None, "mine": mine} and get(mate)["mine"] is None and get(e.O)["mine"] is None
    for bad in ([{**mine[0], "id": "x"}], [mine[0], mine[0]], [mine[1]], []):
        assert e.c.put("/api/me/home-layout", json={"layout": bad}, headers=who).status_code == 422
    assert get(who)["mine"] == mine  # refused means unchanged
    assert e.c.put(f"/api/roles/{sales['id']}/home-layout", json={"layout": mine[:1]}, headers=e.O).status_code == 200
    assert get(who) == {"layout": mine[:1], "mine": None}  # the owner's new layout for the role is what everybody sees next
    e.c.put("/api/me/home-layout", json={"layout": mine}, headers=who)
    assert e.c.put("/api/me/home-layout", json={"layout": None}, headers=who).status_code == 200 and get(who)["mine"] is None


def test_storefront_page_is_data_checked_and_has_its_own_address(env):
    import base64
    e = env
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode()
    evil = "<img src=x onerror=alert(1)>"
    page = {"slug": "kedai-ali", "show_logo": True, "banner": png,
            "colors": {"background": "#ffffff", "text": "#111111", "accent": "#0b5cad"},
            "blocks": [{"type": "banner"}, {"type": "text", "text": evil}, {"type": "products", "title": "", "category": None}]}
    put = lambda who=e.O, **kw: e.c.put("/api/settings/shop-page", json={**page, **kw}, headers=who)
    assert put(e.S).status_code == 403
    assert put().status_code == 200
    assert e.c.get("/api/public/shop/kedai-ali").status_code == 404  # the storefront is still off
    path = e.c.put("/api/settings/shop", json={"enabled": True}, headers=e.O).json()["path"]
    assert path == "/#/shop/kedai-ali"
    got = e.c.get("/api/public/shop/kedai-ali").json()
    assert got["blocks"][1]["text"] == evil and got["banner"] == png and got["colors"]["accent"] == "#0b5cad"
    assert not any(w in str(got) for w in ("unit_cost", "margin", "price"))
    svg = "data:image/svg+xml;base64," + base64.b64encode(b"<svg onload=alert(1)>").decode()
    fake = "data:image/png;base64," + base64.b64encode(b"<script>").decode()
    big = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 500_001).decode()
    for kw, code in (({"colors": {**page["colors"], "text": "#eeeeee"}}, 422), ({"colors": {**page["colors"], "accent": "red;}body{x"}}, 422),
                     ({"blocks": [{"type": "html", "text": "x"}]}, 422), ({"blocks": [{"type": "text", "text": "x", "href": "javascript:1"}]}, 422),
                     ({"banner": svg}, 415), ({"banner": fake}, 415), ({"banner": big}, 413), ({"banner": None}, 422),
                     ({"slug": "A b"}, 422), ({"css": "x"}, 422)):
        assert put(**kw).status_code == code, kw.keys()
    other = other_tenant(e)
    assert put(other, banner=None, blocks=[]).status_code == 409  # the address is taken
    assert put(other, slug="other-shop", banner=None, blocks=[]).status_code == 200
    kept = {k: v for k, v in page.items() if k != "banner"}
    assert e.c.put("/api/settings/shop-page", json=kept, headers=e.O).json()["banner"] == png
    e.c.put("/api/settings/shop", json={"enabled": False}, headers=e.O)
    assert e.c.get("/api/public/shop/kedai-ali").status_code == 404


def test_loyalty_rules_apply_from_now_on_and_expiry_closes_only_what_is_left(env):
    from test_chain_delivery import hand_job
    from test_chain_db import pay, proforma
    e = env
    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Points Cust"}, headers=e.S).json()["id"]
    url = f"/api/contacts/{cust}/loyalty"
    rules = {"enabled": True, "points_per_rm": 1, "rm_per_point": "0.01", "min_redeem": 10}
    put = lambda **kw: e.c.put("/api/settings/loyalty", json={**rules, **kw}, headers=e.O)

    def job(amount, key):
        j = hand_job(e, "1000.00")
        e.sql("update jobs set party_id=%s where id=%s", (cust, j))
        assert proforma(e, j, deposit_pct=30).status_code == 201
        assert pay(e, j, amount, key=key).status_code == 201
        return j
    got = lambda: e.c.get(url, headers=e.O).json()

    assert put().status_code == 200
    job("100.00", "loyal-0001")
    assert got()["balance"] == 100
    assert put(points_per_order=50, expiry_months=6, levels=[{"name": "Gold", "from_points": 100, "multiplier": "1.5"}],
               rewards=[{"name": "Free mug", "points": 40}]).status_code == 200
    assert got()["balance"] == 100 and got()["level"] == "Gold"  # a new rule leaves earned points alone
    j = job("100.00", "loyal-0002")
    assert got()["balance"] == 100 + 225  # (100 paid + 50 for the order) x 1.5
    assert pay(e, j, "10.00", key="loyal-0003").status_code == 201
    assert got()["balance"] == 340  # the per-order points come once
    assert put().json()["points_per_order"] == 50  # a field left out is kept
    assert put(levels=[{"name": "x", "from_points": 0, "multiplier": "0.5"}]).status_code == 422
    assert put(rewards=[{"name": "a", "points": 1}, {"name": "A", "points": 2}]).status_code == 422
    assert e.c.post(url + "/redeem", json={"reward": "Nope"}, headers=e.O).status_code == 404
    assert e.c.post(url + "/redeem", json={"reward": "Free mug"}, headers=e.O).json()["balance"] == 300

    # 40 were spent: they count against the points that expire. The ledger cannot be edited, so a past expiry is written as its own earning.
    tid = e.sql("select tenant_id from parties where id=%s", (cust,))[0]["tenant_id"]
    e.sql("""insert into loyalty_moves(tenant_id,party_id,points,kind,expires_at) values (%s,%s,70,'earn',now() - interval '1 day')""", (tid, cust))
    assert got()["balance"] == 340 and got()["moves"][0]["points"] == -30  # 300 + 70 - the 30 not spent
    assert got()["balance"] == 340  # written off once
    assert e.sql("select count(*) as n from loyalty_moves where kind='expire'")[0]["n"] == 1

    # reversing a payment whose points have already expired does not take them twice
    assert put(enabled=False).status_code == 200
    j = job("5.00", "loyal-0004")
    paid = e.sql("select id from payments where job_id=%s", (j,))[0]["id"]
    e.sql("""insert into loyalty_moves(tenant_id,party_id,points,kind,payment_id,expires_at) values (%s,%s,5,'earn',%s,now() - interval '1 day')""", (tid, cust, paid))
    before = got()["balance"]
    assert e.c.post(f"/api/payments/{paid}/reverse", json={"reason": "wrong amount"}, headers=e.O).status_code in (200, 201)
    assert got()["balance"] == before

    # money given back takes its share of the points back, in parts and never more than were earned
    assert put(enabled=True, points_per_order=0, levels=[]).status_code == 200
    j, was = job("100.00", "loyal-0005"), before
    assert got()["balance"] == was + 100
    assert e.c.post(f"/api/jobs/{j}/invoice", json={"override_reason": "collected by hand"}, headers=e.O).status_code == 201
    back = lambda n: e.c.post(f"/api/jobs/{j}/credit-notes", json={"amount": n, "reason": "Returned goods", "refund_method": "cash"}, headers=e.O)
    owed = lambda: Decimal(e.c.get(f"/api/jobs/{j}/chain", headers=e.O).json()["balance"])
    if owed() > 0:  # the order is worth more than was paid: settle it, so that every credit below gives money back
        assert pay(e, j, str(owed()), purpose="balance", key="loyal-0006").status_code == 201
    top = got()["balance"]
    assert back("33.33").status_code == 201 and got()["balance"] == top - 34  # part of a point goes back whole
    assert e.sql("select loyalty_lifetime(%s,%s) as n", (tid, cust))[0]["n"] >= 0


def test_own_markup_and_order_size_discount_price_the_next_quote(env):
    from decimal import Decimal as D
    e = env
    e.stock_costs()
    key = next(p["key"] for p in e.c.get("/api/settings/price-rules", headers=e.O).json()["products"] if not p["by_area"])

    def price(**rules):
        assert e.c.put("/api/settings/price-rules", json=rules, headers=e.O).status_code == 200
        r = e.c.post("/api/price-preview", json={"items": [{"key": key, "qty": 10}]}, headers=e.O)
        assert r.status_code == 200, r.text
        return D(str(r.json()["total"]))
    base, double = price(markup_pct=0), price(markup_pct=100)
    assert double > base * D("1.9") and abs(double - base * 2) < D("0.20")
    assert price(markup_pct=100, volume=[{"min_subtotal": "0.01", "discount_pct": 10}]) < double
    assert price(markup_pct=100, volume=[{"min_subtotal": "999999", "discount_pct": 10}]) == double
    assert e.c.put("/api/settings/price-rules", json={"volume": [{"min_subtotal": 1, "discount_pct": 99}]}, headers=e.O).status_code == 422


def test_workflow_and_report_mail_carries_the_business_name_only_when_white_label_is_on(env):
    from src import db
    from src.api.extras import mail_brand
    e = env
    tid = e.sql("select tenant_id from users where role='owner'")[0]["tenant_id"]
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        assert mail_brand(c, tid) == "LARIS"
    assert e.c.post("/api/settings", json={"white_label": True, "display_name": "Kedai Ali"}, headers=e.O).status_code == 200
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        assert mail_brand(c, tid) == "Kedai Ali"


def test_the_owner_sets_the_look_everybody_starts_with(env):
    e = env
    org = lambda h: e.c.get("/api/me", headers=h).json()["org"]
    assert "app_backdrop" not in org(e.S)
    assert e.c.post("/api/settings", json={"app_backdrop": "brand"}, headers=e.S).status_code == 403
    out = e.c.post("/api/settings", json={"brand_color": "#E4002B", "app_backdrop": "brand", "app_glass": "ice"}, headers=e.O)
    assert out.status_code == 200 and out.json()["app_backdrop"] == "brand"
    assert (org(e.S)["brand_color"], org(e.S)["app_backdrop"], org(e.S)["app_glass"]) == ("#e4002b", "brand", "ice")
    for bad in ({"app_backdrop": "url(//x)"}, {"app_glass": "mud"}):
        assert e.c.post("/api/settings", json=bad, headers=e.O).status_code == 422
    assert e.c.post("/api/settings", json={"brand_color": None, "app_backdrop": None, "app_glass": None}, headers=e.O).status_code == 200
    assert "app_backdrop" not in org(e.S) and "app_glass" not in org(e.S)
