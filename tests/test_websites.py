"""LARIS Websites (src/api/websites.py, src/site_doc.py): a draft customers never see, publishing, several pages, sharing a draft, save points, and the older editor beside it."""
from src import license as lic, site_doc
from support.fixtures import env, pg_url  # noqa: F401
from test_shop import photo

ABOUT = {"id": "ab12", "name": "About us", "address": "about", "place": "menu", "description": "Who we are <b>", "blocks": [{"type": "text", "text": "Since 1998 <script>"}]}


def api(e, how, path, body=None, who=None, ok=200):
    got = e.c.request(how, "/api" + path, json=body, headers=who or e.O)
    assert got.status_code == ok, got.text
    return got.json()


def test_nothing_shows_before_publish_and_the_pages_have_their_own_addresses(env):
    e = env
    assert e.c.get("/api/website", headers=e.S).status_code == 403
    first = api(e, "GET", "/website")
    assert (first["changed"], first["published"], first["open"], first["address"], first["preview"]) == (False, False, False, None, None) and first["designs"] and first["forms"] == []
    api(e, "PUT", "/website/address", {"slug": "kedai-ali"})
    api(e, "PUT", "/settings/shop", {"enabled": True})
    site = {**first["draft"], "tagline": "Signs that last", "footer": "SSM 1234", "blocks": [{"type": "heading", "text": "Hello"}], "pages": [ABOUT, {**ABOUT, "id": "hid1", "address": "secret-sale", "name": "Sale", "place": "none"}]}
    now = api(e, "PUT", "/website", {"draft": site})
    assert now["changed"] and now["address"].endswith("/shop/kedai-ali/")
    seen = lambda page="", key="kedai-ali", ok=200: api(e, "GET", f"/public/shop/{key}?page={page}", ok=ok)  # noqa: E731
    assert seen()["tagline"] == "" and seen("about", ok=404)["error"]["code"] == "not_found"
    assert api(e, "POST", "/website/publish")["changed"] is False
    assert seen()["tagline"] == "Signs that last" and [p["address"] for p in seen()["pages"]] == ["about", "secret-sale"] and seen("about")["page"]["name"] == "About us"
    go = lambda p: e.c.get("/shop/kedai-ali/" + p, follow_redirects=False)  # noqa: E731
    page = go("about")
    assert page.status_code == 200 and "<title>About us · " in page.text and 'content="Who we are &lt;b&gt;"' in page.text and "&lt;script&gt;" in page.text and "<script>" not in page.text.split('id="root"')[1]
    assert 'rel="canonical"' in page.text and "noindex" in go("secret-sale").text and go("nothing").status_code == 404 and "secret-sale" not in go("").text
    api(e, "PUT", "/settings/shop", {"enabled": False})
    assert go("about").headers["location"] == "/#/shop/kedai-ali" and seen(ok=404)


def test_a_draft_is_shared_by_a_link_that_can_be_stopped(env):
    e = env
    pic = e.c.post("/api/shop/pictures", files={"file": ("a.jpg", photo((60, 60)), "image/jpeg")}, headers=e.O).json()["id"]
    site = {"cover": pic, "look": {"header": "cover"}, "blocks": [{"type": "text", "text": "Not for everybody yet"}]}
    api(e, "PUT", "/website", {"draft": site})
    link = api(e, "POST", "/website/preview", {"on": True})["preview"]
    key = link.rstrip("/").rsplit("/", 1)[1]
    got = api(e, "GET", f"/public/shop/{key}")
    assert got["draft"] and got["blocks"][0]["text"] == "Not for everybody yet" and e.c.get(got["banner"]).status_code == 200
    page = e.c.get(f"/shop/{key}/", follow_redirects=False)
    assert "noindex" in page.text and page.headers["cache-control"] == "no-store"
    assert api(e, "POST", "/website/preview", {"on": True})["preview"] == link, "the same link while it is shared"
    assert api(e, "POST", "/website/preview", {"on": False})["preview"] is None and e.c.get(f"/api/public/shop/{key}").status_code == 404
    assert api(e, "POST", "/website/preview", {"on": True})["preview"] != link, "a stopped link stays dead"


def test_publishing_says_what_is_missing_and_free_has_one_page(env, monkeypatch):
    e = env
    gone = "11111111-1111-4111-8111-111111111111"
    site = {"colors": {"background": "#ffffff", "text": "#eeeeee", "accent": "#000000"}, "pages": [{**ABOUT, "name": "", "blocks": [{"type": "form", "form": gone}, {"type": "links", "links": ["https://evil.test/facebook.com"]}]}],
            "blocks": [{"type": "heading", "text": " "}, {"type": "button", "text": "Chat", "action": "whatsapp"}, {"type": "image", "picture": gone}, {"type": "button", "text": "Go", "action": "page", "page": "nope"}, {"type": "hours"}]}
    api(e, "PUT", "/website", {"draft": site})
    bad = api(e, "POST", "/website/publish", ok=422)["error"]["problems"]
    assert {(x["page"], x["section"], x["code"]) for x in bad} == {("home", -1, "contrast"), ("ab12", -1, "name"), ("home", 0, "text"), ("home", 1, "phone"), ("home", 2, "picture"), ("home", 3, "page"), ("home", 4, "rows"),
                                                                  ("ab12", 0, "form"), ("ab12", 1, "links")}
    for wrong in ({"pages": [ABOUT, {**ABOUT, "id": "zz99"}]}, {"pages": [{**ABOUT, "address": "laris"}]}, {"blocks": [{"type": "html", "text": "<b>"}]}, {"blocks": [{"type": "text", "text": "x"}] * 21}):
        api(e, "PUT", "/website", {"draft": wrong}, ok=422)
    monkeypatch.setattr("src.api.websites.most_pages", lambda ctx: lic.PLANS["free"]["site_pages"])
    api(e, "PUT", "/website", {"draft": {"pages": [ABOUT]}})
    assert api(e, "POST", "/website/publish", ok=422)["error"]["code"] == "plan_pages"


def test_save_points_and_the_older_editor(env):
    e = env
    api(e, "PUT", "/website", {"draft": {"blocks": [{"type": "text", "text": "one"}], "pages": [ABOUT]}})
    api(e, "POST", "/website/publish")
    api(e, "PUT", "/website", {"draft": {"blocks": [{"type": "text", "text": "two"}]}})
    got = api(e, "POST", "/website/versions", {"name": "Before the sale"})
    assert [(v["number"], v["name"], v["live"], v["removed"], v["changed"]) for v in got["versions"]] == [(2, "Before the sale", False, ["About us"], [""]), (1, "", True, [], [])] and got["current"] == 2
    assert api(e, "GET", "/website/versions/1")["draft"]["blocks"][0]["text"] == "one"
    # LARIS Desktop saves the front page straight to customers: the other pages stay, and the unpublished draft becomes a save point
    api(e, "PUT", "/website", {"draft": {"blocks": [{"type": "text", "text": "three"}]}})
    api(e, "PUT", "/settings/shop-page", {"slug": None, "show_logo": False, "colors": None, "blocks": [{"type": "text", "text": "from the desktop"}]})
    now = api(e, "GET", "/website")
    assert not now["changed"] and now["draft"]["blocks"][0]["text"] == "from the desktop" and now["draft"]["pages"][0]["name"] == "About us"
    assert api(e, "GET", "/website/versions/3")["draft"]["blocks"][0]["text"] == "three"
    assert api(e, "DELETE", "/website/versions/3")["current"] is None and api(e, "GET", "/website/versions/3", ok=404)


def test_links_lead_only_to_the_sites_a_shop_uses():
    yes = ("https://www.instagram.com/ali", "https://shopee.com.my/ali?x=1", "https://maps.app.goo.gl/abc")
    no = ("http://instagram.com/x", "https://instagram.com.evil.test/", "https://me@instagram.com/", "https://instagram.com:8443/", "javascript:alert(1)", "https://notinstagram.com/", "https://instagram.com/a b", "https://[::1")
    assert all(site_doc.link_name(x) for x in yes) and not any(site_doc.link_name(x) for x in no)
