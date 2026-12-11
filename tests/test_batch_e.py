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
