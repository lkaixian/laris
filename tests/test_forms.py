"""Builder forms (docs/FORMS.md): what customers see, what an answer may be, whose it is, and that nothing of it outlives its owner."""
import io
import json
import re
from types import SimpleNamespace

from openpyxl import load_workbook
from PIL import Image

from src import auth, db, license as lic, scheduler, shop_design
from src import pipeline
from src.api import deps, forms
from support.fixtures import env, pg_url  # noqa: F401
from test_rfq import other_tenant
from test_roles import member, role


def q(ident, kind, label="", **more):
    return {"id": ident, "type": kind, "label": label or f"About {ident}", **more}


EVERY = [q("q000", "short"), q("long", "long"), q("name", "choice", "Which size?", options=["A4", "<b>A3</b>"]), q("many", "choices", options=["Red", "Blue"]),
         q("date", "date"), q("numb", "number", "=Copies"), q("size", "size"), q("prod", "product"), q("pics", "photo")]
GOOD = {"q_q000": "hello", "q_long": "one\r\ntwo", "q_name": "<b>A3</b>", "q_many": ["Red", "Blue"], "q_date": "2027-01-31", "q_numb": "-2.5",
        "q_size_w": "120", "q_size_h": "60", "q_size_u": "cm", "q_prod": "anything", "name": "Aina", "phone": "012-345 6789"}


def jpeg() -> bytes:
    out, exif = io.BytesIO(), Image.Exif()
    exif[0x010E] = "SECRET-PLACE"
    Image.new("RGB", (2400, 100), "red").save(out, "JPEG", exif=exif)
    return out.getvalue()


def make(e, publish=True, **draft):
    r = e.c.post("/api/forms", json={"draft": {"title": "Banner order", "questions": EVERY, **draft}}, headers=e.O)
    assert r.status_code == 201, r.text
    f = r.json()
    return e.c.post(f"/api/forms/{f['id']}/publish", headers=e.O).json() if publish else f


def send(e, f, data, files=None):
    deps.HITS.clear()
    return e.c.post(f"/api/public/form/{f['slug']}", data=data, files=files or {"q_pics": ("", b"", "application/octet-stream")})


def count(e, table):
    return e.sql(f"select count(*) n from {table}")[0]["n"]


def test_customers_see_only_what_is_published_and_only_the_owner_makes_it(env):
    e = env
    f = make(e, publish=False)
    assert f["published"] is False and f["changed"] is True and f["url"].endswith(f"/f/{f['slug']}") and f["qr_svg"] and f["url"] in f["embed"]
    assert e.c.get(f"/f/{f['slug']}").status_code == 404 and e.c.get("/f/nothing").status_code == 404
    assert e.c.post(f"/api/forms/{f['id']}/open", json={"open": True}, headers=e.O).json()["error"]["code"] == "not_published"
    for method, url, body in (("POST", "/api/forms", {"draft": {}}), ("PUT", f"/api/forms/{f['id']}", {"draft": {}}), ("POST", f"/api/forms/{f['id']}/publish", None),
                              ("DELETE", f"/api/forms/{f['id']}", None), ("POST", "/api/forms/preview", {"draft": {}})):
        assert e.c.request(method, url, json=body, headers=e.S).status_code == 403, url
    assert e.c.get("/api/forms", headers=member(e, role(e, "Nothing", []))).status_code == 403
    assert e.c.post(f"/api/forms/{f['id']}/publish", headers=e.O).json()["changed"] is False
    page = e.c.get(f"/f/{f['slug']}")
    assert page.status_code == 200 and "&lt;b&gt;A3&lt;/b&gt;" in page.text and "<b>A3</b>" not in page.text and "<script" not in page.text
    assert "frame-ancestors *" in page.headers["content-security-policy"] and "x-frame-options" not in page.headers
    assert f'action="/api/public/form/{f["slug"]}"' in page.text and f"ref=/f/{f['slug']}" in page.text and "uses what you fill in" in page.text and "menggunakan" in page.text
    got = e.c.put(f"/api/forms/{f['id']}", json={"draft": {"title": "Changed", "accent": "#ffff00"}}, headers=e.O).json()
    assert got["changed"] is True and "Banner order" in e.c.get(f"/f/{f['slug']}").text
    assert e.c.get("/api/forms", headers=e.S).json()["forms"][0]["title"] == "Changed"
    assert e.c.post(f"/api/forms/{f['id']}/open", json={"open": False}, headers=e.O).json()["open"] is False and e.c.get(f"/f/{f['slug']}").status_code == 404
    # the preview draws an unfinished draft with the same code, and cannot send
    seen = e.c.post("/api/forms/preview", json={"draft": {"accent": "#ffff00", "questions": [{"id": "abcd", "type": "choice"}]}}, headers=e.O).json()["html"]
    assert all(x in seen for x in ('data-part="top"', 'data-part="contact"', 'data-part="abcd"', "Question 1", "<button disabled>", "color:#000000"))
    assert "action=" not in seen
    # publishing is strict and says which question
    for bad in ({"id": "abcd", "type": "short"}, {"id": "abcd", "type": "choice", "label": "x"}, {"id": "abcd", "type": "choices", "label": "x", "options": [""]}):
        e.c.put(f"/api/forms/{f['id']}", json={"draft": {"questions": [bad]}}, headers=e.O)
        r = e.c.post(f"/api/forms/{f['id']}/publish", headers=e.O)
        assert r.status_code == 422 and "Question 1" in r.json()["error"]["message"], r.text
    for bad in ({"accent": "red"}, {"extra": 1}, {"questions": [q("abcd", "short"), q("abcd", "short")]}, {"questions": [q("abcd", "choice", options=["a", "a"])]}):
        assert e.c.post("/api/forms", json={"draft": bad}, headers=e.O).status_code == 422, bad


def test_a_form_may_not_ask_for_a_secret(env):
    ask = ["Your password", "Enter your PIN", "PIN", "6-digit PIN", "OTP code", "Nombor TAC", "Kata laluan", "Nombor PIN", "No. kad kredit", "CVV码", "请输入密码", "验证码", "银行卡号",
           "கடவுச்சொல்", "பின் எண்", "Card number", "Credit card details", "One-time code"]
    fine = ["How many spins?", "Pinggan size", "Pink or blue?", "Business card", "Name card size", "Card", "Name card number of pieces", "Pin badge size", "Do you want a safety pin backing?",
            "Credit card or cash?", "IC card number", "Saiz kad nama", "名片尺寸", "会员卡号", "一次性杯子", "Tic tac toe", "Share your location pin", "அடையாள அட்டை எண்", "Kad kredit", "Shipping"]
    missed = [x for x in ask if not forms.asks_secret(forms.Question(id="abcd", type="short", label=x))]
    wrong = [x for x in fine if forms.asks_secret(forms.Question(id="abcd", type="short", label=x))]
    assert not missed and not wrong, (missed, wrong)
    assert forms.asks_secret(forms.Question(id="abcd", type="choice", label="x", options=["Send your OTP"])) and forms.asks_secret(forms.Question(id="abcd", type="short", help="your password"))
    assert not forms.asks_secret(forms.Question(id="abcd", type="choice", label="Backing", options=["Pin", "Magnet"]))
    r = env.c.post("/api/forms", json={"draft": {"questions": [q("abcd", "short", "Password")]}}, headers=env.O)
    assert r.status_code == 422 and r.json()["error"]["code"] == "asks_secret" and "Question 1" in r.json()["error"]["message"]


def test_an_answer_becomes_an_enquiry_and_a_forged_one_nothing(env):
    e = env
    f = make(e)
    before = count(e, "enquiries")
    assert send(e, f, {**GOOD, "website": "spam"}).status_code == 200 and count(e, "form_answers") == 0
    for key, value in (("q_name", "A5"), ("q_many", ["Red", "Green"]), ("q_date", "2027-02-30"), ("q_numb", "two"), ("q_size_h", ""), ("q_size_u", "km"), ("q_q000", "x" * 201),
                       ("phone", "abc"), ("name", "")):
        r = send(e, f, {**GOOD, key: value})
        assert r.status_code == 422 and 'role="alert"' in r.text and (key == "q_q000" or 'value="hello"' in r.text), (key, r.text[-300:])
    assert "Choose your pictures again" in r.text and count(e, "form_answers") == 0 and count(e, "enquiries") == before
    ok = send(e, f, GOOD, [("q_pics", ("a.jpg", jpeg(), "image/jpeg"))])
    assert ok.status_code == 200 and "Thank you" in ok.text, ok.text
    a = e.c.get(f"/api/forms/{f['id']}/answers", headers=e.S).json()
    x = a["answers"][0]
    by = {i["label"]: i for i in x["items"]}
    assert x["name"] == "Aina" and x["enquiry_id"] and a["more"] is False and by["Phone"]["value"] == "+60123456789"
    assert [by[k]["value"] for k in ("About long", "Which size?", "About many", "About size", "About prod")] == ["one\ntwo", "<b>A3</b>", "Red, Blue", "120 x 60 cm", "anything"]
    text = e.sql("select body from messages where enquiry_id=%s", (x["enquiry_id"],))[0]["body"]
    assert "Which size?: <b>A3</b>" in text and "About pics: 1 picture(s)" in text and "012" not in text
    pic = by["About pics"]["files"][0]
    got = e.c.get(f"/api/forms/files/{pic}", headers=e.S)
    assert got.headers["content-type"] == "image/webp" and b"SECRET-PLACE" not in got.content and Image.open(io.BytesIO(got.content)).size == (1600, 67)
    assert e.c.get(f"/api/forms/files/{pic}", headers=member(e, role(e, "Nothing", []))).status_code == 403
    sheet = e.c.get(f"/api/forms/{f['id']}/export", headers=e.O).content.decode("utf-8-sig")
    assert sheet.startswith("Date,Name,") and ",'=Copies," in sheet and ",'-2.5," in sheet
    for name, data in (("a.gif", b"GIF89a" + b"0" * 20), ("big.jpg", b"0" * (forms.MAX_PICTURE + 1))):
        assert send(e, f, GOOD, [("q_pics", (name, data, "image/jpeg"))]).status_code == 422, name
    assert send(e, f, GOOD, [("q_pics", ("a.jpg", jpeg(), "image/jpeg"))] * 4).status_code == 422
    # erasing the customer takes the answer and its picture, and their export showed it first
    party = e.sql("select party_id from enquiries where id=%s", (x["enquiry_id"],))[0]["party_id"]
    assert e.c.get(f"/api/parties/{party}/export", headers=e.O).json()["form_answers"][0]["name"] == "Aina"
    assert e.c.post(f"/api/parties/{party}/erase", headers=e.O).status_code == 200
    assert count(e, "form_answers") == 0 and count(e, "form_files") == 0


def test_a_plain_form_full_storage_limits_and_delete(env, monkeypatch):
    e = env
    f = make(e, to_enquiry=False, lang="ms", questions=[q("only", "short", required=True), q("pics", "photo", required=True), q("prod", "product")])
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    lid = e.sql("insert into listings(tenant_id,image,image_mime) values (%s,%s,'image/png') returning id", (tid, b"x"))[0]["id"]
    e.sql("""insert into listing_items(listing_id,tenant_id,position,description,price,labels,sku,bbox,crop,crop_mime,status,in_shop,sizes)
             values (%s,%s,1,'Red mug',12.34,'[]','S','[0,0,1,1]',%s,'image/png','confirmed',true,'["S","L"]')""", (lid, tid, b"x"))
    page = e.c.get(f"/f/{f['slug']}").text
    assert 'data-part="contact"' not in page and "Red mug (S, L)" in page and "12.34" not in page and "Hantar" in page
    one = {"q_only": "ya", "q_prod": "Red mug (S, L)"}
    assert send(e, f, one).status_code == 422 and send(e, f, {**one, "q_prod": "Gold mug"}, [("q_pics", ("a.jpg", jpeg(), "image/jpeg"))]).status_code == 422
    monkeypatch.setattr(forms, "lic", SimpleNamespace(configured=lambda: True, status=lambda *a: {}, shut=lambda *a: False, limits=lic.limits, PLANS=lic.PLANS))
    monkeypatch.setattr(forms.storage, "limit", lambda s: 10)
    forms.storage._SEEN.clear()
    r = send(e, f, one, [("q_pics", ("a.jpg", jpeg(), "image/jpeg"))])
    assert r.status_code == 422 and "Gambar tidak dapat diterima" in r.text and count(e, "form_answers") == 0
    enquiries = count(e, "enquiries")
    assert send(e, f, one).status_code == 200 and count(e, "enquiries") == enquiries and count(e, "form_answers") == 1
    deps.HITS.clear()
    codes = [e.c.post(f"/api/public/form/{f['slug']}", data=one).status_code for _ in range(31)]
    assert codes == [200] * 30 + [429]
    assert e.c.post(f"/api/public/form/{f['slug']}", content=b"x" * (forms.MAX_BODY + 1)).status_code == 413
    aid = e.c.get(f"/api/forms/{f['id']}/answers", headers=e.O).json()["answers"][0]
    assert aid["name"] == "" and aid["enquiry_id"] is None
    assert e.c.delete(f"/api/forms/answers/{aid['id']}", headers=e.S).status_code == 200 and count(e, "form_answers") == 30
    assert e.c.delete(f"/api/forms/{f['id']}", headers=e.O).status_code == 200 and count(e, "form_answers") == 0 and count(e, "forms") == 0


def test_another_business_sees_none_of_it(env):
    e = env
    f = make(e)
    assert send(e, f, GOOD, [("q_pics", ("a.jpg", jpeg(), "image/jpeg"))]).status_code == 200
    answer = e.c.get(f"/api/forms/{f['id']}/answers", headers=e.O).json()["answers"][0]
    pic = next(i for i in answer["items"] if i["files"])["files"][0]
    them = other_tenant(e)
    assert e.c.get("/api/forms", headers=them).json() == {"forms": []}
    for method, url in (("GET", f"/api/forms/{f['id']}"), ("GET", f"/api/forms/{f['id']}/answers"), ("GET", f"/api/forms/{f['id']}/export"), ("GET", f"/api/forms/files/{pic}"),
                        ("DELETE", f"/api/forms/answers/{answer['id']}"), ("DELETE", f"/api/forms/{f['id']}")):
        assert e.c.request(method, url, headers=them).status_code == 404, url
    assert count(e, "form_answers") == 1 and re.fullmatch(forms.SLUG, f["slug"])


def test_a_picture_made_to_hurt_the_server_is_refused_before_it_is_read(monkeypatch):
    def made(kind, w, h, mode="L"):
        out = io.BytesIO()
        Image.new(mode, (w, h)).save(out, kind)
        return out.getvalue()
    real = Image.Image.load
    big = []
    monkeypatch.setattr(Image.Image, "load", lambda im: (big.append(im.size), real(im))[1])
    for bad in (made("PNG", 6000, 6000), made("WEBP", 4000, 3100, "RGB"), made("JPEG", 7000, 6000), made("JPEG", 50, 50) + b"\xff\xda" * 101):
        big.clear()
        assert forms._picture(bad) is None and not big
    kept = Image.open(io.BytesIO(forms._picture(made("JPEG", 6000, 4000))))
    assert kept.format == "WEBP" and kept.size == (1600, 1067)
    assert forms._picture(made("PNG", 3000, 2000)) and forms.DECODING.total_tokens == 2


def test_pictures_are_not_read_when_the_answer_is_wrong_anyway(monkeypatch):
    monkeypatch.setattr(forms, "_picture", lambda data: 1 / 0)
    d = forms.Draft(questions=[q("pics", "photo", required=True), q("q000", "short", required=True)])
    _, items, pictures, errors = forms._read(d, {}, {"q_pics": [SimpleNamespace(file=io.BytesIO(jpeg()))]}, [], False)
    assert set(errors) == {"c_name", "c_phone", "q000"} and not pictures


def test_the_title_and_introduction_may_not_ask_for_a_secret_either(env):
    for part in ("title", "intro", "thanks", "button"):
        r = env.c.post("/api/forms", json={"draft": {part: "Type your pass\u200bword below"}}, headers=env.O)
        assert r.status_code == 422 and r.json()["error"]["code"] == "asks_secret", part


def test_one_home_counts_once():
    at = lambda ip: auth.caller(SimpleNamespace(headers={}, client=SimpleNamespace(host=ip)))  # noqa: E731
    assert at("2001:db8:1:2::5") == at("2001:db8:1:2:ffff::9") != at("2001:db8:1:3::5") and at("203.0.113.7") == at("::ffff:203.0.113.7") == "203.0.113.7" != at("::ffff:203.0.113.8")


def test_the_owner_sets_the_day_and_how_long_answers_stay_and_the_plan_is_the_most(env, monkeypatch):
    e, told, plan = env, [], {"plan": "free"}
    monkeypatch.setattr(forms, "lic", SimpleNamespace(configured=lambda: True, status=lambda *a: plan, shut=lambda *a: False, limits=lic.limits, PLANS=lic.PLANS))
    monkeypatch.setattr(forms.push, "notify", lambda tid, event, **k: told.append(event))
    assert [lic.PLANS[p]["forms_day"] for p in ("free", "starter", "standard", "pro", "enterprise")] == [100, 300, 1000, 3000, None]
    f, other = (make(e, to_enquiry=False, questions=[q("only", "short")]) for _ in range(2))
    rules = lambda who=e.O, **k: e.c.put(f"/api/forms/{f['id']}/rules", json={"keep_days": None, "day_max": None, **k}, headers=who)  # noqa: E731
    post = lambda x: send(e, x, {"q_only": "x"}).status_code  # noqa: E731
    assert (f["plan_max"], f["day_max"], f["keep_days"]) == (100, None, None) and rules(e.S).status_code == 403
    assert rules(day_max=101).json()["error"]["code"] == "over_plan" and rules(keep_days=0).status_code == 422 and rules(keep_days=3651).status_code == 422
    got = rules(day_max=2, keep_days=30).json()
    assert (got["day_max"], got["keep_days"], got["changed"]) == (2, 30, False), "it counts without publishing"
    assert [post(f), post(f), post(f), post(other)] == [200, 200, 429, 200] and not told, "a form's own limit stops that form only"
    fill = lambda n: e.sql("insert into form_answers(tenant_id, form_id, answers) select tenant_id, id, '[]' from forms, generate_series(1, %s) where id=%s", (n, other["id"]))  # noqa: E731
    fill(97)
    assert [post(other), e.c.post(f"/api/public/form/{other['slug']}", data={"q_only": "x"}).status_code] == [429, 429] and told == ["form_busy"], "100 for the whole business"
    plan["plan"] = "starter"
    assert post(other) == 200
    fill(300)
    assert post(other) == 429
    plan["plan"] = "enterprise"
    assert post(other) == 200
    # 31 days later: gone from the form that keeps them 30 days, still there on the other
    e.sql("update form_answers set at = now() - interval '31 days'")
    kept = count(e, "form_answers") - 2
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        scheduler.purge_stale(c)
    assert count(e, "form_answers") == kept


def test_products_come_with_their_picture_only_while_the_form_offers_them(env):
    e = env
    tid = e.sql("select id from tenants limit 1")[0]["id"] if not hasattr(e, "seed_t") else e.seed_t
    lid = e.sql("insert into listings(tenant_id, image, image_mime) values (%s, %s, 'image/png') returning id", (tid, b"x"))[0]["id"]
    item = lambda name, shown: e.sql("""insert into listing_items(listing_id,tenant_id,position,description,price,labels,sku,bbox,crop,crop_mime,status,in_shop,sizes)
        values (%s,%s,1,%s,12.34,'[]','S','[0,0,1,1]',%s,'image/png','confirmed',%s,'[]') returning id""", (lid, tid, name, b"PICTURE", shown))[0]["id"]  # noqa: E731
    mug, secret = item("Red <mug>", True), item("Not for sale", False)
    f, other = make(e, to_enquiry=False, questions=[q("prod", "product")]), make(e, to_enquiry=False, questions=[q("only", "short")])
    page = e.c.get(f"/f/{f['slug']}").text
    assert f'src="/f/{f["slug"]}/item/{mug}"' in page and "Red &lt;mug&gt;" in page and "12.34" not in page and "Not for sale" not in page
    got = lambda form, i: e.c.get(f"/f/{form['slug']}/item/{i}")  # noqa: E731
    assert got(f, mug).content == b"PICTURE"
    assert [got(f, secret).status_code, got(other, mug).status_code, got({"slug": "a" * 16}, mug).status_code] == [404, 404, 404]
    draft = e.c.post("/api/forms/preview", json={"draft": {"questions": [q("prod", "product")]}}, headers=e.O).json()["html"]
    assert f'data-src="/api/listings/{lid}/items/{mug}/crop"' in draft
    assert send(e, f, {"q_prod": "Red <mug>"}).status_code == 200 and send(e, f, {"q_prod": "Not for sale"}).status_code == 422
    e.c.post(f"/api/forms/{f['id']}/open", json={"open": False}, headers=e.O)
    assert got(f, mug).status_code == 404


def test_a_form_can_wear_a_shop_design_and_stays_readable(env):
    e = env
    see = lambda **d: e.c.post("/api/forms/preview", json={"draft": d}, headers=e.O)  # noqa: E731
    assert see(design="nothing").status_code == 422
    assert "background:#14181b" in see(design="night", accent="#5fd0a0").json()["html"] and "Georgia" in see(design="heritage").json()["html"]
    e.sql("update tenants set shop_page = %s::jsonb", ('{"colors": {"background": "#fff0f5", "text": "#220011", "accent": "#aa0044"}, "look": {"font": "classic", "corners": "square"}, "blocks": []}',))
    worn = see(design="shop", accent="#00ff00").json()["html"]
    assert "background:#fff0f5" in worn and "#aa0044" in worn and "#00ff00" not in worn
    for x in shop_design.DESIGNS:
        c = x["colors"]
        soft, line = forms._mix(c["text"], c["background"], .25), forms._mix(c["text"], c["background"], .45)
        assert min(forms.contrast(soft, c["background"]), forms.contrast(c["text"], c["background"])) >= 4.5 and forms.contrast(line, c["background"]) >= 3, x["id"]


def test_a_phone_number_gets_its_country_code_and_the_plus():
    good = {"60 12-345 6789": "+60123456789", "012-345 6789": "+60123456789", "+60 012 345 6789": "+60123456789", "65 9123 4567": "+6591234567", "0065 9123 4567": "+6591234567",
            "1 (415) 555-0100": "+14155550100", "": "", "60 ": "", "+60": ""}
    assert {k: forms._phone(k, "60") for k in good} == good
    assert [forms._phone(x, "60") for x in ("12-345 6789", "60 12", "call me", "60 12-345 6789 012345", "９１２３４５６７８９")] == [None] * 5
    assert forms._phone("9123 4567", "65") is None and forms._phone("09123 4567", "65") == "+6591234567" and forms._phone("012-345 6789", "") == "+60123456789"


def test_the_owner_says_what_an_answer_must_look_like(env):
    e = env
    f = make(e, to_enquiry=False, questions=[q("code", "short", check="digits"), q("mail", "short", check="email", must=[".com", "@kedai.my"]), q("call", "short", check="phone"),
                                             q("site", "short", check="link"), q("word", "long", must=["banner", "SIGN"]), q("many", "number", min=10, max=100.5), q("date", "date", check="digits", must=["x"], min=3)])
    page = e.c.get(f"/f/{f['slug']}").text
    assert "Must end with: .com, @kedai.my" in page and "From 10 to 100.5" in page and 'min="10" max="100.5"' in page and page.count("Numbers only.") == 1 and 'value="60 "' in page
    good = {"q_code": "123 456", "q_mail": "Aina@Shop.COM", "q_call": "012-345 6789", "q_site": "https://kedai.example/a?b=1", "q_word": "a big sign", "q_many": "100.5", "q_date": "2027-01-31"}
    assert send(e, f, good).status_code == 200
    kept = {x["label"]: x["value"] for x in e.c.get(f"/api/forms/{f['id']}/answers", headers=e.O).json()["answers"][0]["items"]}
    assert kept["About call"] == "+60123456789" and kept["About mail"] == "Aina@Shop.COM"
    assert send(e, f, {"q_call": "60 "}).status_code == 200, "none of them is required, so an empty form is right"
    for k, bad, says in (("q_code", "12a", "Numbers only."), ("q_mail", "aina@shop.my", "Must end with"), ("q_mail", "aina", "Check the email"), ("q_call", "12345", "Check the phone"),
                         ("q_site", "not a site", "Type a web address"), ("q_word", "a poster", "Must contain one of: banner, SIGN"), ("q_many", "9.9", "From 10 to"), ("q_many", "101", "From 10 to")):
        r = send(e, f, {**good, k: bad})
        assert r.status_code == 422 and 'class="err"' in r.text and says in r.text.split('role="alert"')[1].split("</div>")[0], (k, bad)
    r = e.c.post("/api/forms", json={"draft": {"questions": [q("many", "number", min=5, max=1)]}}, headers=e.O)
    assert r.status_code == 201 and e.c.post(f"/api/forms/{r.json()['id']}/publish", headers=e.O).json()["error"]["code"] == "unfinished"


def test_what_contact_is_needed_and_the_same_customer_is_known_however_the_number_is_written(env):
    e = env
    f = make(e, need="phone", questions=[])
    say = lambda **d: send(e, f, {"name": "Aina binti Ali", **d}).status_code  # noqa: E731
    assert [say(email="a@b.com"), say(phone="60 ", email="a@b.com"), say(phone="012-345 6789")] == [422, 422, 200]
    before = count(e, "parties")
    assert say(phone="60 12 345 6789") == 200 and count(e, "parties") == before
    both = make(e, need="both", questions=[])
    assert [send(e, both, {"name": "Aina", "phone": p, "email": m}).status_code for p, m in (("0123456789", ""), ("60", "a@b.com"), ("0123456789", "a@b.com"))] == [422, 422, 200]


def test_answers_leave_as_excel_and_pdf_too(env):
    e = env
    f = make(e, to_enquiry=False, questions=[q("only", "short"), q("many", "number"), q("long", "long")])
    assert send(e, f, {"q_only": "=1+1", "q_many": "7.5", "q_long": "\n".join("அஆ李 line" for _ in range(200))[:2000]}).status_code == 200
    assert send(e, f, {"q_only": "@cmd", "q_many": "3", "q_long": "x" * 2000}).status_code == 200
    get = lambda kind, who=e.O: e.c.get(f"/api/forms/{f['id']}/export?format={kind}", headers=who)  # noqa: E731
    ws = load_workbook(io.BytesIO(get("xlsx").content)).active
    rows = list(ws.iter_rows())
    assert [c.value for c in rows[0]] == ["Date", "Name", "Version", "About only", "About many", "About long"]
    assert (rows[2][3].value, rows[2][3].data_type, rows[2][4].value) == ("=1+1", "s", 7.5) and rows[1][3].value == "@cmd"
    pdf = get("pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-disposition"].endswith('.pdf"')
    assert get("doc").status_code == 422 and "'=1+1" in get("csv").content.decode("utf-8-sig")
    empty = make(e, to_enquiry=False, questions=[q("only", "short")])
    assert [e.c.get(f"/api/forms/{empty['id']}/export?format={k}", headers=e.O).status_code for k in ("csv", "xlsx", "pdf")] == [200] * 3


def test_save_points_and_an_answer_from_before_a_question_was_there(env):
    e = env
    one, two = q("size", "short", "Size"), q("colr", "short", "Colour")
    f = make(e, to_enquiry=False, questions=[one])
    url, opts = f"/api/forms/{f['id']}", {"headers": e.O}
    save = lambda *qs, **d: e.c.put(url, json={"draft": {**f["draft"], "questions": list(qs), **d}}, headers=e.O).status_code  # noqa: E731
    point = lambda name, who=e.O: e.c.post(url + "/versions", json={"name": name}, headers=who)  # noqa: E731
    assert f["version"] == 1 and send(e, f, {"q_size": "A4"}).status_code == 200
    assert save({**one, "label": "Which size?"}, two) == 200 and point("  Before   the sale ").status_code == 200
    made = e.c.get(url + "/versions", **opts).json()["versions"]
    assert [(x["number"], x["name"], x["live"], x["added"], x["changed"]) for x in made] == [(2, "Before the sale", False, ["Colour"], ["Which size?"]), (1, "", True, ["Size"], [])]
    assert e.c.post(url + "/publish", **opts).json()["version"] == 2, "nothing changed since the save point, so that is what is published"
    assert send(e, f, {"q_size": "A3"}).status_code == 200
    assert e.c.get(url + "/versions", **opts).json()["current"] == 2 and save(one) == 200 and e.c.get(url + "/versions", **opts).json()["current"] == 1, "exactly the first version again"
    assert save(two) == 200 and e.c.get(url + "/versions", **opts).json()["current"] is None
    # the old answer never saw the second question; the new one left it empty
    got = e.c.get(url + "/answers", **opts).json()
    assert [(x["version"], [i["id"] for i in x["items"]]) for x in got["answers"]] == [(2, ["size", "colr"]), (1, ["size"])] and [x["id"] for x in got["questions"]] == ["size", "colr"]
    assert [row.split(",", 2)[2] for row in e.c.get(url + "/export", **opts).text.splitlines()] == ["Version,Which size?,Colour", "2,A3,", "1,A4,(not asked)"]
    # going back: the old draft is handed out, and what customers see cannot be deleted
    assert [x["label"] for x in e.c.get(url + "/versions/1", **opts).json()["draft"]["questions"]] == ["Size"]
    assert e.c.delete(url + "/versions/2", **opts).status_code == 409 and len(e.c.delete(url + "/versions/1", **opts).json()["versions"]) == 1
    assert [e.c.get(url + "/versions/1", **opts).status_code, e.c.get(url + "/versions", headers=e.S).status_code, point("x", e.S).status_code, point(" ").status_code] == [404, 403, 403, 422]


def test_save_points_make_room_but_never_lose_a_named_one(env, monkeypatch):
    e = env
    monkeypatch.setattr(forms, "MAX_VERSIONS", 3)
    f = make(e, to_enquiry=False, questions=[q("only", "short")])
    url = f"/api/forms/{f['id']}"
    def step(n, name=None):
        assert e.c.put(url, json={"draft": {**f["draft"], "title": f"T{n}"}}, headers=e.O).status_code == 200
        return e.c.post(url + ("/versions" if name else "/publish"), headers=e.O, **({"json": {"name": name}} if name else {}))
    held = lambda: [x["number"] for x in e.c.get(url + "/versions", headers=e.O).json()["versions"]]  # noqa: E731
    step(2, "a"); step(3)
    assert held() == [3, 2, 1]
    step(4, "b")
    assert held() == [4, 3, 2]
    r = step(5, "c")
    assert r.status_code == 422 and r.json()["error"]["code"] == "too_many" and held() == [4, 3, 2]
    assert step(6).status_code == 200 and held()[0] == 5, "publishing is never refused for want of room"


def shop_item(e, name, sizes=(), price=None, tiers=(), shown=True, stock=None):
    tid = e.sql("select id from tenants limit 1")[0]["id"] if not hasattr(e, "seed_t") else e.seed_t
    lid = e.sql("insert into listings(tenant_id, image, image_mime) values (%s, %s, 'image/png') returning id", (tid, b"x"))[0]["id"]
    return e.sql("""insert into listing_items(listing_id,tenant_id,position,description,price,labels,sku,bbox,crop,crop_mime,status,in_shop,sizes,price_tiers,stock_qty)
        values (%s,%s,1,%s,%s,'[]','S','[0,0,1,1]',%s,'image/png','confirmed',%s,%s,%s,%s) returning id""",
                 (lid, tid, name, price, b"PICTURE", shown, json.dumps(list(sizes)), json.dumps(list(tiers)), stock))[0]["id"]


def test_answers_leave_as_json_with_the_amounts(env):
    e = env
    mug = shop_item(e, "Mug", price=12)
    f = make(e, questions=[q("prod", "product", "What?", many=True)])
    assert send(e, f, {"name": "Aina", "phone": "012-345 6789", f"q_prod:{mug}:": "6"}).status_code == 200
    r = e.c.get(f"/api/forms/{f['id']}/export?format=json", headers=e.S)
    a = r.json()["answers"][0]
    assert r.headers["content-type"] == "application/json" and a["name"] == "Aina" and a["answers"][-1]["picks"] == [{"item": str(mug), "name": "Mug", "size": None, "qty": "6"}]


def test_how_many_of_each_product_becomes_a_quote_without_a_model(env, monkeypatch):
    e = env
    shirt = shop_item(e, "T-shirt", ["S", "L"], tiers=[{"size": "S", "min_qty": 1, "price": 20}, {"size": "S", "min_qty": 50, "price": 15}])
    mug, flag = shop_item(e, "Mug <red>", price=12, stock=5), shop_item(e, "Flag", price=9)
    f = make(e, questions=[q("prod", "product", "What do you need?", many=True, required=True), q("note", "long", "Notes")])
    page = e.c.get(f"/f/{f['slug']}").text
    assert all(f'name="q_prod:{k}"' in page for k in (f"{shirt}:S", f"{shirt}:L", f"{mug}:")) and "T-shirt (L)" in page and "Mug &lt;red&gt;" in page and "12" not in re.findall(r"Mug[^/]*", page)[0]
    who = {"name": "Aina", "phone": "012-345 6789"}
    for bad, why in (({}, "Fill this in"), ({f"q_prod:{mug}:": "0"}, "Fill this in"), ({f"q_prod:{mug}:": "-2"}, "0 or more"), ({f"q_prod:{mug}:": "many"}, "0 or more"),
                     ({f"q_prod:{mug}:": "9999999"}, "0 or more"), ({f"q_prod:{mug}:XXL": "2"}, "no longer offered"), ({"q_prod:x": "2"}, "no longer offered")):
        r = send(e, f, {**who, **bad})
        assert r.status_code == 422 and why in r.text, bad
    assert count(e, "form_answers") == 0
    assert send(e, f, {**who, f"q_prod:{shirt}:S": "50", f"q_prod:{shirt}:L": "2", f"q_prod:{mug}:": "6", f"q_prod:{flag}:": "1.50", "q_note": "by Friday"}).status_code == 200
    a = e.c.get(f"/api/forms/{f['id']}/answers", headers=e.O).json()["answers"][0]
    got = next(i for i in a["items"] if i["id"] == "prod")
    assert got["value"].split("\n") == ["50 x T-shirt (S)", "2 x T-shirt (L)", "6 x Mug <red>", "1.5 x Flag"]
    e.sql("update listing_items set status='discarded' where id=%s returning id", (flag,))  # taken away between the answer and the quote
    monkeypatch.setattr(pipeline, "handle_enquiry", None)  # a model would be asked through this
    r = e.c.post(f"/api/inbox/{a['enquiry_id']}/draft", headers=e.S)
    assert r.status_code == 201, r.text
    lines = e.sql("select description, qty, unit_price, needs_review, review_reason from document_lines where document_id=%s order by line_no", (r.json()["doc_id"],))
    assert [(x["description"], float(x["qty"]), x["unit_price"] and float(x["unit_price"])) for x in lines] == [
        ("T-shirt (S)", 50, 15), ("T-shirt (L)", 2, None), ("Mug <red>", 6, 12), ("Flag", 1.5, None)]
    assert all(x["needs_review"] for x in lines) and "Notes: by Friday" in lines[0]["review_reason"] and "stock count 5 is below the 6" in lines[2]["review_reason"] and "no longer" in lines[3]["review_reason"]
    assert e.c.post(f"/api/inbox/{a['enquiry_id']}/draft", headers=e.S).json()["error"]["code"] == "already_quoted"
    # one such question in a form; the switch means nothing on another kind; an empty shop still takes words
    two = make(e, publish=False, questions=[q("aaaa", "product", many=True), q("bbbb", "product", many=True), q("cccc", "short", many=True)])
    assert two["draft"]["questions"][2]["many"] is False
    assert "Only one question" in e.c.post(f"/api/forms/{two['id']}/publish", headers=e.O).json()["error"]["message"]
    e.sql("update listing_items set in_shop=false returning id")
    assert 'name="q_prod"' in e.c.get(f"/f/{f['slug']}").text and send(e, f, {**who, "q_prod": "two flags"}).status_code == 200


def test_the_enquiry_and_its_quote_show_the_answer_and_its_pictures(env, monkeypatch):
    e = env
    f = make(e, title="Banner", questions=[q("note", "short", "What for?"), q("pics", "photo", "Your idea")])
    assert send(e, f, {"name": "Aina", "phone": "012-345 6789", "q_note": "opening"}, {"q_pics": ("a.jpg", jpeg(), "image/jpeg")}).status_code == 200
    plain = e.sql("insert into enquiries(tenant_id, party_id, channel) select tenant_id, party_id, 'web' from enquiries limit 1 returning id")[0]["id"]
    rows = {x["id"]: x for x in e.c.get("/api/inbox", headers=e.S).json()["enquiries"]}
    a = e.sql("select enquiry_id, id from form_answers")[0]
    row = rows[str(a["enquiry_id"])]
    assert row["form"] == "Banner" and row["form_items"] == [{"label": "What for?", "value": "opening"}] and row["form_photos"][0]["label"] == "Your idea"
    assert e.c.get(f"/api/forms/files/{row['form_photos'][0]['id']}", headers=e.S).status_code == 200 and "form" not in rows[str(plain)]
    doc = e.sql("""insert into documents(tenant_id, direction, kind, party_id, doc_no, status, currency, enquiry_id)
                   select tenant_id, 'out', 'quotation', party_id, 'QT-T-1', 'draft', 'MYR', id from enquiries where id=%s returning id""", (a["enquiry_id"],))[0]["id"]
    assert e.c.get(f"/api/documents/{doc}", headers=e.S).json()["form_items"] == row["form_items"]
    nobody = member(e, role(e, "Delivery", ["issue_delivery"]))
    assert "form" not in e.c.get(f"/api/documents/{doc}", headers=nobody).json()
