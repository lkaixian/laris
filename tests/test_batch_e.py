"""LARIS 2.0 batch E: per-business customisation. Settings are stored as data and validated on the server."""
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
    assert e.c.get("/api/home-layout", headers=who).json() == {"layout": cards}
    assert e.c.get("/api/home-layout", headers=e.O).json() == {"layout": None}  # another role is untouched
    bad = ([{**cards[0], "id": "<script>"}], [{**cards[0], "size": "huge"}], [{**cards[0], "html": "<b>"}],
           [cards[0], cards[0]], [cards[1]], [])
    for layout in bad:
        assert e.c.put(url, json={"layout": layout}, headers=e.O).status_code == 422, layout
    assert e.c.get("/api/home-layout", headers=who).json() == {"layout": cards}  # refused means unchanged
    assert e.c.put(url, json={"layout": None}, headers=e.O).status_code == 200
    assert e.c.get("/api/home-layout", headers=who).json() == {"layout": None}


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
