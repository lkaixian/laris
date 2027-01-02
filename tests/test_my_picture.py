"""One's own picture: small, redrawn, seen by one's own business only."""
import base64
import io

from PIL import Image

from support.fixtures import env, pg_url  # noqa: F401


def url(fmt="JPEG", size=(900, 400), **kw):
    out = io.BytesIO()
    Image.new("RGB", size, "teal").save(out, fmt, **kw)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(out.getvalue()).decode()


def put(e, photo, who=None):
    return e.c.put("/api/me/photo", json={"photo": photo}, headers=who or e.O)


def test_a_picture_is_redrawn_small_and_shown(env):
    e = env
    exif = Image.Exif()
    exif[0x010E] = "SECRET-PLACE"
    r = put(e, url(exif=exif))
    assert r.status_code == 200, r.text
    data = base64.b64decode(r.json()["photo"].partition(",")[2])
    im = Image.open(io.BytesIO(data))
    assert im.size == (192, 192) and im.format == "JPEG" and b"SECRET-PLACE" not in data and not im.getexif()
    assert e.c.get("/api/me", headers=e.O).json()["photo"] == r.json()["photo"]
    team = {u["id"]: u["photo"] for u in e.c.get("/api/users", headers=e.O).json()}
    assert team[str(e.owner)] == r.json()["photo"] and team[str(e.staff)] is None, "nobody else's picture changed"
    assert put(e, None).json()["photo"] is None and e.c.get("/api/me", headers=e.O).json()["photo"] is None


def test_see_through_parts_turn_white(env):
    out = io.BytesIO()
    Image.new("RGBA", (300, 300), (0, 0, 0, 0)).save(out, "PNG")
    r = put(env, "data:image/png;base64," + base64.b64encode(out.getvalue()).decode())
    assert r.status_code == 200, r.text
    im = Image.open(io.BytesIO(base64.b64decode(r.json()["photo"].partition(",")[2])))
    assert min(im.getpixel((96, 96))) > 250


def test_staff_set_their_own_and_other_files_are_refused(env):
    e = env
    assert put(e, url("PNG"), e.S).status_code == 200
    assert e.sql("select count(*) as n from users where photo is not null")[0]["n"] == 1
    svg = "data:image/svg+xml;base64," + base64.b64encode(b"<svg onload=alert(1)>").decode()
    torn = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nnot a picture").decode()
    for bad in (svg, torn, "https://example.test/me.jpg"):
        assert put(e, bad).status_code == 415, bad[:30]
    assert put(e, "data:image/png;base64," + "A" * 2_760_000).status_code == 413
