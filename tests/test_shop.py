"""The storefront page builder: looks, starter pages, uploaded pictures and the blocks that use them (src/api/customer.py, src/shop_design.py)."""
import io

from PIL import Image

from src import shop_design
from src.api.customer import ShopPageIn, contrast
from support.fixtures import env, pg_url  # noqa: F401
from test_rfq import other_tenant

BASE = {"slug": "kedai-ali", "show_logo": False, "colors": None}


def photo(size=(2400, 1200), location=True) -> bytes:
    im, out, exif = Image.new("RGB", size, "teal"), io.BytesIO(), Image.Exif()
    if location:
        exif.get_ifd(0x8825)[1] = "N"
        exif[0x010F] = "SECRETPHONE"
    im.save(out, "JPEG", exif=exif)
    return out.getvalue()


def test_every_look_is_readable_and_every_starter_page_is_valid_once_filled_in():
    for d in shop_design.DESIGNS:
        c = d["colors"]
        assert min(contrast(c["text"], c["background"]), contrast(c["accent"], c["background"])) >= 4.5, d["id"]
        ShopPageIn(**BASE, blocks=[], look=d["look"])
    fill = lambda v, k="": (v["en"] if "en" in v else {a: fill(b, a) for a, b in v.items()}) if isinstance(v, dict) else [fill(x) for x in v] if isinstance(v, list) else v or ("x" if k in ("text", "q", "a") else v)  # noqa: E731
    for t in shop_design.templates({"phone": "012-345 6789", "email": "", "address": "", "hours": ""}):
        blocks = [b for b in fill(t["blocks"]) if b["type"] != "gallery"]  # a gallery waits for the owner's pictures
        ShopPageIn(**BASE, blocks=blocks)


def test_pictures_are_rewritten_private_and_public_only_when_on_the_page(env):
    e = env
    send = lambda data, who=e.O: e.c.post("/api/shop/pictures", files={"file": ("a.jpg", data, "image/jpeg")}, headers=who)
    assert send(photo(), e.S).status_code == 403
    for bad in (b"<svg onload=alert(1)>", b"GIF89a" + b"0" * 40, b"\x89PNG\r\n\x1a\n" + b"0" * 20):
        assert send(bad).status_code == 415
    pic, spare = send(photo()).json()["id"], send(photo((50, 50))).json()["id"]
    got = e.c.get(f"/api/shop/pictures/{pic}", headers=e.O)
    im = Image.open(io.BytesIO(got.content))
    assert im.format == "WEBP" and im.size == (1600, 800) and b"SECRETPHONE" not in got.content and not im.getexif()
    other = other_tenant(e)
    plain = e.c.get(f"/api/shop/pictures/{pic}?plain=1", headers=e.O)  # the desktop app reads no WebP
    assert plain.headers["content-type"] == "image/jpeg" and plain.content[:2] == b"\xff\xd8"
    assert e.c.get(f"/api/shop/pictures/{pic}", headers=other).status_code == 404
    blocks = [{"type": "image", "picture": pic, "title": "Our workshop", "text": "", "side": "right"}, {"type": "gallery", "title": "", "pictures": [pic]}]
    put = lambda blocks, who=e.O, **kw: e.c.put("/api/settings/shop-page", json={**BASE, "blocks": blocks, **kw}, headers=who)
    assert put(blocks, other, slug="other").status_code == 422  # someone else's picture
    assert put(blocks).status_code == 200
    public = f"/api/public/shop/kedai-ali/picture/{pic}"
    assert e.c.get(public).status_code == 404  # the shop is off
    e.c.put("/api/settings/shop", json={"enabled": True}, headers=e.O)
    assert e.c.get(public).content == got.content
    assert e.c.get(f"/api/public/shop/kedai-ali/picture/{spare}").status_code == 404  # uploaded, not on the page
    e.sql("update shop_pictures set created_at = now() - interval '2 days'")
    assert put(blocks).status_code == 200
    assert [str(x["id"]) for x in e.sql("select id from shop_pictures")] == [pic]  # the unused one is gone


def test_look_and_words_are_checked_and_an_older_app_does_not_wipe_them(env):
    e = env
    put = lambda **kw: e.c.put("/api/settings/shop-page", json={**BASE, "blocks": [], **kw}, headers=e.O)
    look = {"font": "classic", "corners": "square", "products": "list", "header": "centre"}
    assert put(look=look, tagline="Signs since 1998", notice="Closed on Friday", search=False).status_code == 200
    page = put().json()["page"]  # what desktop 0.2 sends: none of the new keys
    assert (page["look"], page["tagline"], page["notice"], page["search"]) == (look, "Signs since 1998", "Closed on Friday", False)
    for bad in ({"look": {**look, "font": "url(x)"}}, {"look": {**look, "css": "x"}}, {"tagline": "x" * 161},
                {"blocks": [{"type": "button", "text": "Go", "action": "https://evil.test"}]},
                {"blocks": [{"type": "button", "text": "Chat", "action": "whatsapp"}]},  # no phone on the page
                {"blocks": [{"type": "faq", "title": "", "items": [{"q": "Open on Sunday?", "a": ""}]}]},
                {"blocks": [{"type": "gallery", "title": "", "pictures": []}]}):
        assert put(**bad).status_code == 422, bad
    contact = {"type": "contact", "phone": "012-345 6789", "email": "", "address": "", "hours": ""}
    assert put(blocks=[{"type": "button", "text": "Chat", "action": "whatsapp"}, contact]).status_code == 200
    e.c.put("/api/settings/shop", json={"enabled": True}, headers=e.O)
    seen = e.c.get("/api/public/shop/kedai-ali").json()
    assert seen["look"] == look and seen["tagline"] == "Signs since 1998" and seen["search"] is False and seen["blocks"][0]["action"] == "whatsapp"
    import base64
    png = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode()
    assert put(banner=png).status_code == 200 and e.c.get("/api/public/shop/kedai-ali").json()["banner"] is None  # kept, not shown
    assert put(look={**look, "header": "cover"}).status_code == 200 and e.c.get("/api/public/shop/kedai-ali").json()["banner"] == png
    mine = e.c.get("/api/shop", headers=e.O).json()
    assert mine["business"] and len(mine["designs"]) >= 5 and len(mine["templates"]) == 3
    assert not any(k in seen for k in ("designs", "contact", "products"))
