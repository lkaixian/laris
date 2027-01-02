"""A business's own shop website: what the zip may hold, what LARIS fills in, who sees it, and that a page gets nothing of LARIS."""
import io
import zipfile

import pytest

from src.api import shop_site as ss
from src.errors import ApiError
from support.fixtures import env, pg_url  # noqa: F401

HOME = '<h1>{{shop.name}}</h1><ul><!-- products --><li>{{product.name}}|{{ product.sizes }}|<img src="{{product.image}}"></li><!-- /products --></ul>{{shop.wrong}} {{other}}<a href="{{shop.enquiry}}">Ask</a>'


def pack(**files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for n, b in files.items():
            z.writestr(n, b)
    return out.getvalue()


def send(e, data, who=None):
    return e.c.put("/api/shop/site", files={"file": ("site.zip", data, "application/zip")}, headers=who or e.O)


def test_the_zip_only_gives_what_a_browser_can_use():
    files, left = ss.unpack(pack(**{"my-site/index.html": "x", "my-site/css/a.css": "y", "my-site/shop.php": "<?php", "my-site/.git/config": "secret", "my-site/../../evil.html": "z",
                                    "my-site/laris/shop.json": "{}", "__MACOSX/x.html": "q"}))
    assert set(files) == {"index.html", "css/a.css"} and left == ["shop.php", "laris/shop.json"]
    for bad in (b"not a zip", pack(**{"about.html": "x"}), pack(**{"a/index.html": "x", "b/style.css": "y"})):
        with pytest.raises(ApiError):
            ss.unpack(bad)
    with pytest.raises(ApiError) as x:
        ss.unpack(pack(**{"index.html": "x", "big.js": b"0" * (ss.MAX_FILE + 1)}))
    assert x.value.code == "too_large"
    with pytest.raises(ApiError):
        ss.unpack(pack(**{"index.html": "x", **{f"{n}.css": "" for n in range(ss.MAX_FILES)}}))


def test_words_are_filled_in_once_and_cannot_carry_markup():
    item = {"name": '<script>{{shop.name}}</script>', "category": "Signs & more", "sizes": ["A4", "A3"], "image": "", "enquiry": ""}
    page = '<!-- products category="signs &amp; more" limit="1" -->[{{product.name}}|{{product.sizes}}]<!-- /products -->{{shop.name}}{{product.name}}{{shop.nope}}'
    out = ss.fill(page, {"name": "A&B"}, [item, {**item, "name": "second"}, {**item, "category": "other"}])
    assert out.startswith("[&lt;script&gt;") and "second" not in out and "A4, A3" in out and out.endswith("A&amp;B{{product.name}}{{shop.nope}}")


def test_customers_see_it_only_when_the_owner_says_so(env):
    e = env
    assert e.c.get("/api/shop/site", headers=e.O).json() == {"site": None, "pages": None}
    assert send(e, pack(**{"index.html": HOME}), who=e.S).status_code == 403
    got = send(e, pack(**{"index.html": HOME, "about.html": "About", "a.css": "@import 'https://fonts.test/x.css'", "old.php": "x", "404.html": "Gone fishing"}))
    assert got.status_code == 201, got.text
    s = got.json()["site"]
    assert s["files"] == 4 and s["live"] is False and s["address"] is None
    assert s["notes"] == {"left_out": ["old.php"], "unknown": ["shop.wrong"], "outside": ["fonts.test"], "no_enquiry": True}
    seen = e.c.get(s["preview"])
    assert seen.status_code == 200 and "{{shop.name}}" not in seen.text and "{{shop.wrong}} {{other}}" in seen.text and seen.headers["cache-control"] == "no-store"
    csp = seen.headers["content-security-policy"]
    assert csp.startswith("sandbox ") and "allow-same-origin" not in csp and "form-action 'none'" in csp and "default-src 'none'" in csp
    assert e.c.put("/api/settings/shop", json={"enabled": True}, headers=e.O).status_code == 200
    name = e.sql("select shop_token from tenants where shop_token is not null")[0]["shop_token"]
    go = lambda p: e.c.get(p, follow_redirects=False)  # noqa: E731
    assert "sandbox" not in go(f"/shop/{name}/").headers["content-security-policy"] and "<h1>" in go(f"/shop/{name}/").text, "the LARIS page while the website is not shown"
    assert e.c.post("/api/shop/site/live", json={"live": True}, headers=e.S).status_code == 403
    assert e.c.post("/api/shop/site/live", json={"live": True}, headers=e.O).json()["site"]["address"] == f"/shop/{name}/"
    assert "<h1>" in go(f"/shop/{name}/").text and e.c.get(f"/api/public/shop/{name}").json() == {"site": f"/shop/{name}/"}
    assert go(f"/shop/{name}").headers["location"].endswith(f"/shop/{name}/") and go(f"/shop/{name}/about").text == "About"
    lost = go(f"/shop/{name}/nothing")
    assert lost.status_code == 404 and lost.text == "Gone fishing" and lost.headers["content-security-policy"].startswith("sandbox ")
    data = go(f"/shop/{name}/laris/shop.json")
    assert data.headers["access-control-allow-origin"] == "*" and data.json()["shop"]["name"] and data.json()["products"] == []
    assert go("/shop/nobody-here/").headers["location"] == "/#/shop/nobody-here" and go("/shop/").headers["location"] == "/#/shop/"
    # the shop is closed: only the preview still answers
    e.c.put("/api/settings/shop", json={"enabled": False}, headers=e.O)
    assert go(f"/shop/{name}/").status_code == 307 and go(s["preview"]).status_code == 200
    # a new upload takes the place of the old one as a whole
    assert send(e, pack(**{"index.html": "New"})).json()["site"]["preview"] == s["preview"] and go(s["preview"] + "about").status_code == 404
    assert e.c.delete("/api/shop/site", headers=e.O).json() == {"site": None, "pages": None} and e.sql("select count(*) n from shop_site_files")[0]["n"] == 0


def test_a_product_shows_its_picture_and_only_while_it_is_in_the_shop(env):
    e = env
    tid = e.sql("select tenant_id from users where role='owner'")[0]["tenant_id"]
    lid = e.sql("insert into listings(tenant_id,image,image_mime) values (%s,%s,'image/png') returning id", (tid, b"\x89PNG"))[0]["id"]
    x = e.sql("""insert into listing_items(listing_id,tenant_id,position,description,price,labels,sku,bbox,crop,crop_mime,status,in_shop)
                 values (%s,%s,1,'Red mug',12.34,'[]','S','[0,0,1,1]',%s,'image/png','confirmed',true) returning id""", (lid, tid, b"\x89PNG"))
    base = send(e, pack(**{"index.html": HOME})).json()["site"]["preview"]
    home = e.c.get(base).text
    assert "Red mug" in home and "12.34" not in home + e.c.get(base + "laris/shop.json").text and f'{base}laris/{x[0]["id"]}' in home
    assert e.c.get(f'{base}laris/{x[0]["id"]}').content == b"\x89PNG"
    e.sql("update listing_items set in_shop=false where id=%s", (x[0]["id"],))
    assert e.c.get(f'{base}laris/{x[0]["id"]}').status_code == 404 and e.c.get(f"{base}laris/nonsense").status_code == 404


def test_the_starter_is_a_website_with_nothing_to_correct(env):
    z = env.c.get("/api/shop/site/starter", headers=env.O).content
    notes = send(env, z).json()["site"]["notes"]
    assert set(notes) <= {"no_enquiry"}
    assert set(ss.TOKEN.findall((ss.STARTER / "index.html").read_text(encoding="utf-8"))) <= {*ss.WORDS, *ss.PRODUCT}


def test_free_takes_one_page_and_keeps_a_bigger_one_it_already_has(env, monkeypatch):
    two = pack(**{"index.html": "a", "About.HTM": "b", "style.css": "c"})
    assert send(env, two).json()["pages"] is None  # no licence key on this server: no limit
    monkeypatch.setattr(ss.lic, "configured", lambda: True)
    plan = {"plan": "free", "custom": None, "enforced": True, "read_only": False}
    monkeypatch.setattr(ss.lic, "status", lambda *a: plan)
    r = send(env, two)
    assert r.status_code == 422 and r.json()["error"]["code"] == "plan_pages" and "has 2" in r.json()["error"]["message"], r.text
    now = env.c.get("/api/shop/site", headers=env.O).json()
    assert now["pages"] == 1 and now["site"]["files"] == 3
    assert send(env, pack(**{"index.html": "a", "style.css": "c", "more.js": "d"})).status_code == 201
    assert send(env, env.c.get("/api/shop/site/starter", headers=env.O).content).status_code == 201
    plan["plan"] = "starter"
    assert send(env, two).status_code == 201


def test_a_full_plan_refuses_it(env, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(ss, "lic", SimpleNamespace(configured=lambda: True, status=lambda *a: {}, limits=lambda s: None))
    monkeypatch.setattr(ss.storage, "limit", lambda s: 10)
    r = send(env, pack(**{"index.html": "x"}))
    assert r.status_code == 413 and r.json()["error"]["code"] == "storage_full", r.text


def test_the_guides_name_the_same_words():
    from pathlib import Path
    import re
    page = (Path(__file__).parents[1] / "web/src/shopWords.ts").read_text(encoding="utf-8")
    assert re.findall(r"^  \['([a-z.]+)'", page, re.M) == [*ss.WORDS, *ss.PRODUCT]
