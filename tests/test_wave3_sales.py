"""LARIS 2.0 wave 3 (enquiries and quoting) over the API, against a real (PGlite) database."""
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def test_web_form_stores_an_enquiry_only_when_on(env):
    from test_rfq import other_tenant
    e = env
    assert e.c.get("/api/settings/web-form", headers=e.O).json()["enabled"] is False
    err(e.c.get("/api/settings/web-form", headers=e.S), 403, "owner_only")
    w = e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O).json()
    assert "<svg" in w["qr_svg"] and w["url"] in w["embed"]
    path = w["url"][w["url"].index("/api/"):]
    page = e.c.get(path)
    assert page.status_code == 200 and "<form" in page.text and "x-frame-options" not in page.headers
    assert "frame-ancestors *" in page.headers["content-security-policy"]
    body = {"name": "Aina <b>", "phone": "012-345 6789", "message": "3 banners please"}
    assert e.c.post(path, data={**body, "phone": "tg:12345"}).status_code == 422
    assert e.c.post(path, data={**body, "website": "spam"}).status_code == 200
    assert e.c.post(path, data=body).status_code == 200
    rows = e.c.get("/api/inbox", headers=e.O).json()["enquiries"]
    assert [(x["channel"], x["status"], x["text"]) for x in rows] == [("web", "new", "3 banners please")]
    assert e.c.get("/api/inbox", headers=other_tenant(e)).json()["enquiries"] == []
    assert e.c.post(path, data={**body, "message": "x" * 20000}).status_code == 413
    assert e.ai.calls == 0 and e.svc.sent == [] and e.svc.outbox == []
    for _ in range(3):
        e.c.post(path, data=body)
    assert e.c.post(path, data=body).status_code == 429
    e.c.put("/api/settings/web-form", json={"enabled": False}, headers=e.O)
    assert e.c.get(path).status_code == 404


def test_web_form_speaks_the_visitors_language(env):
    from src.api.inbox import LANGS, SAY
    e = env
    assert all(len(set(v)) == len(LANGS) and all(v.values()) for v in SAY.values())
    url = e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O).json()["url"]
    path = url[url.index("/api/"):]
    en, ms, zh = (e.c.get(path, params=p, headers=h).text for p, h in (({}, {}), ({}, {"Accept-Language": "ms-MY"}), ({"lang": "zh", "about": 'Mug "<b>'}, {"Accept-Language": "ms-MY"})))
    assert '<html lang="en">' in en and ">Send<" in en and "Hantar" not in en
    assert '<html lang="ms">' in ms and ">Hantar<" in ms and "?lang=zh" in ms
    assert '<html lang="zh">' in zh and ">发送<" in zh and "?lang=ta&amp;about=Mug%20%22%3Cb%3E" in zh and "<b>" not in zh  # the product stays when the language changes
    assert '<html lang="en">' in e.c.get(path, params={"lang": "<x>"}).text
    bad = e.c.post(path, params={"lang": "zh"}, data={"name": "Aina", "message": "3 banners"})
    assert bad.status_code == 422 and SAY["e_reach"]["zh"] in bad.text and "3 banners" in bad.text
    assert SAY["gone"]["ta"] in e.c.get("/api/public/enquire/" + "x" * 20, params={"lang": "ta"}).text


def test_inbox_assignment_timer_and_draft(env):
    from test_rfq import other_tenant
    e = env
    e.stock_costs()
    path = e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O).json()["url"]
    e.c.post(path[path.index("/api/"):], data={"name": "Aina", "email": "a@example.test", "message": "10 small parts"})
    e.sql("update enquiries set created_at = now() - interval '5 hours'")
    box = e.c.get("/api/inbox", headers=e.S).json()
    waiting = lambda who=e.O: e.c.get("/api/dashboard", headers=who).json()["enquiries_waiting"]
    assert waiting() == 1 and waiting(other_tenant(e)) == 0  # Home and the menu say so
    x = box["enquiries"][0]
    assert x["late"] and x["waiting_minutes"] >= 300 and box["average_response_minutes_30d"] is None
    url = f"/api/inbox/{x['id']}"
    other = other_tenant(e)
    err(e.c.post(url, json={"action": "close"}, headers=other), 404, "not_found")
    err(e.c.post(url, json={"assigned_to": other["X-User"]}, headers=e.O), 422, "bad_assignee")
    assert e.c.post(url, json={"assigned_to": e.staff}, headers=e.O).status_code == 200
    e.ai.payload = {"items": [{"item_key": "print_part_small", "qty": 10}]}
    r = e.c.post(url + "/draft", headers=e.S)
    assert r.status_code == 201, r.text
    err(e.c.post(url + "/draft", headers=e.S), 409, "already_quoted")
    assert e.c.post(url, json={"action": "replied"}, headers=e.S).status_code == 200
    x = e.c.get("/api/inbox", headers=e.O).json()["enquiries"][0]
    assert x["assigned_to"] == e.staff and x["doc_id"] == r.json()["doc_id"] and not x["late"] and e.svc.sent == []
    assert e.c.get("/api/inbox", headers=e.O).json()["average_response_minutes_30d"] >= 300
    e.c.post(url, json={"action": "close"}, headers=e.O)
    assert e.c.get("/api/inbox", headers=e.O).json()["enquiries"] == []


def test_area_price_rush_peak_and_minimum(env):
    from datetime import date
    from decimal import Decimal as D
    from src import pricing
    e = env
    rules = {"minimum_charge": "100", "rush_pct": "20", "peak_pct": "10", "peak_from": "12-01", "peak_to": "01-15",
             "area": [{"name": "Banner", "unit": "sqft", "rate": "5", "cost": "2", "min_area": "6"}]}
    tpl = {"recipes": {}, "rate_card": {}, "item_catalog": []}
    tenant = {"price_rules": {**rules, "area": [{**rules["area"][0], "key": "area_banner"}]}}
    item = {"item_key": "area_banner", "qty": 2, "attrs": {"width": "4", "height": "2", "size_unit": "ft"}}
    q = pricing.price_quote([item], {}, tpl, tenant, rush=True, today=date(2027, 1, 2))  # season runs over the new year
    assert [l["line_total"] for l in q["lines"]] == [D("80.00"), D("16.00"), D("8.00")]
    q = pricing.price_quote([{**item, "qty": 1, "attrs": {"width": "30", "height": "30", "size_unit": "cm"}}], {}, tpl, tenant, today=date(2027, 6, 1))
    assert [l["line_total"] for l in q["lines"]] == [D("30.00"), D("70.00")] and "minimum" in q["lines"][0]["description"]

    err(e.c.put("/api/settings/price-rules", json=rules, headers=e.S), 403, "owner_only")
    assert e.c.put("/api/settings/price-rules", json={**rules, "peak_from": "13-40"}, headers=e.O).status_code == 422
    assert e.c.put("/api/settings/price-rules", json={**rules, "peak_pct": "0"}, headers=e.O).status_code == 200
    r = e.enquire([{"item_key": "area_banner", "qty": 2, "attrs": item["attrs"]}], headers=e.O)
    assert r.status_code == 201, r.text
    lines = e.c.get(f"/api/documents/{r.json()['id']}", headers=e.O).json()["lines"]
    assert [x["description"] for x in lines] == ["Banner (4 x 2 ft, 8.00 sqft)", "Minimum charge top-up"]
    assert r.json()["total"] == "100.0000" or D(r.json()["total"]) == 100
    err(e.enquire([{"item_key": "area_banner", "qty": 1}]), 422, "missing_info")  # no size: ask, never guess
    p = e.c.post("/api/price-preview", json={"rush": True, "items": [{"key": "area_banner", "qty": "10", "width": "4", "height": "2", "size_unit": "ft"}]}, headers=e.O)
    assert D(p.json()["total"]) == 480, p.text


def test_options_are_picked_on_the_accept_link(env, monkeypatch):
    from decimal import Decimal as D
    from test_accept import link
    e = env
    e.stock_costs()
    q = e.enquire([{"item_key": "print_part_small", "qty": 10}]).json()["id"]
    body = {"options": [{"kind": "tier", "name": "Better", "price": "100.00"}, {"kind": "tier", "name": "Best", "price": "250.00"},
                        {"kind": "addon", "name": "Install", "details": "same day", "price": "50.00"}]}
    err(e.c.put(f"/api/documents/{q}/options", json=body, headers=e.S), 403, "owner_only")
    ids = [o["id"] for o in e.c.put(f"/api/documents/{q}/options", json=body, headers=e.O).json()["options"]]
    base = D(e.c.get(f"/api/documents/{q}", headers=e.O).json()["doc"]["total"])
    for to in ("approved", "sent"):
        assert e.c.post(f"/api/documents/{q}/transition", json={"to": to}, headers=e.O).status_code == 200
    err(e.c.put(f"/api/documents/{q}/options", json=body, headers=e.O), 409, "locked")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    token = link(e, q)
    shown = e.c.get(f"/api/public/quote/{token}").json()
    assert [o["name"] for o in shown["options"]] == ["Better", "Best", "Install"] and "cost" not in str(shown)
    url = f"/api/public/quote/{token}/accept"
    sign = {"name": "Aina Binti Ali", "agree": True}
    err(e.c.post(url, json={**sign, "options": ids[:2]}), 422, "bad_options")  # two upgrades
    err(e.c.post(url, json={**sign, "options": ["nope"]}), 422, "bad_options")
    assert e.c.post(url, json={**sign, "options": [ids[1], ids[2]]}).status_code == 200
    assert e.c.post(url, json={**sign, "options": [ids[0]]}).status_code == 200  # a retry adds nothing
    d = e.c.get(f"/api/documents/{q}", headers=e.O).json()
    assert d["doc"]["status"] == "accepted" and D(d["doc"]["total"]) == base + 300


def test_customer_price_list_and_loyalty_tier(env):
    from decimal import Decimal as D
    from test_rfq import other_tenant
    e = env
    e.stock_costs()
    part = [{"item_key": "print_part_small", "qty": 10}]
    first = e.enquire(part, headers=e.O).json()
    cid = first["party"]["id"]
    unit = D(e.c.get(f"/api/documents/{first['id']}", headers=e.O).json()["lines"][0]["unit_price"])
    assert e.c.put("/api/settings/price-rules", json={"loyalty": [{"name": "Gold", "discount_pct": "10"}]}, headers=e.O).status_code == 200
    url = f"/api/customers/{cid}/prices"
    err(e.c.get(url, headers=e.S), 403, "owner_only")
    err(e.c.get(url, headers=other_tenant(e)), 404, "not_found")
    err(e.c.put(url, json={"tier": "Silver"}, headers=e.O), 422, "unknown_tier")
    assert e.c.put(url, json={"tier": "Gold"}, headers=e.O).status_code == 200
    line = e.c.get(f"/api/documents/{e.enquire(part, headers=e.O).json()['id']}", headers=e.O).json()["lines"][0]
    assert D(line["unit_price"]) == unit and D(line["discount_pct"]) == 10
    assert e.c.put(url, json={"tier": "Gold", "prices": {"print_part_small": "99.00"}}, headers=e.O).status_code == 200
    d = e.c.get(f"/api/documents/{e.enquire(part, headers=e.O).json()['id']}", headers=e.O).json()
    assert D(d["lines"][0]["unit_price"]) == 99 and d["lines"][0]["discount_pct"] is None and D(d["doc"]["total"]) == 990


def test_discount_limits_by_role_and_margin_floor(env):
    from decimal import Decimal as D
    e = env
    e.stock_costs()
    q = e.enquire([{"item_key": "print_part_small", "qty": 10}], headers=e.O).json()["id"]
    url = f"/api/documents/{q}/discount"
    off = lambda: e.c.get(f"/api/documents/{q}", headers=e.O).json()["lines"][0]["discount_pct"]
    assert e.c.post(url, json={"pct": "5", "reason": "regular"}, headers=e.S).status_code == 202  # default limit is 0
    assert off() is None and e.c.get(url, headers=e.O).json()["request"]["pct"] == "5"
    err(e.c.post(url + "/decide", json={"approve": True}, headers=e.S), 403, "owner_only")
    assert e.c.post(url + "/decide", json={"approve": True}, headers=e.O).status_code == 200 and D(off()) == 5
    role = e.c.get("/api/settings/discount-limits", headers=e.O).json()[0]["id"]
    e.c.put("/api/settings/discount-limits", json={"limits": {role: "90"}}, headers=e.O)
    assert e.c.post(url, json={"pct": "8"}, headers=e.S).json() == {"status": "applied"} and D(off()) == 8
    assert e.c.post(url, json={"pct": "80"}, headers=e.S).status_code == 202 and D(off()) == 8  # in the limit, under the floor
    e.c.post(url + "/decide", json={"approve": False}, headers=e.O)
    assert e.c.get(url, headers=e.O).json()["request"] is None


def test_quote_revision_history_and_diff(env, monkeypatch):
    from decimal import Decimal as D
    from test_accept import link
    e = env
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    e.stock_costs()
    q = e.enquire([{"item_key": "print_part_small", "qty": 10}], headers=e.O).json()["id"]
    for to in ("approved", "sent"):
        assert e.c.post(f"/api/documents/{q}/transition", json={"to": to}, headers=e.O).status_code == 200
    token = link(e, q)
    line = e.c.get(f"/api/documents/{q}", headers=e.O).json()["lines"][0]
    keep = {k: line[k] for k in ("id", "description", "uom", "unit_price")}
    body = {"lines": [{**keep, "qty": 20}, {"description": "Delivery", "qty": 1, "uom": "trip", "unit_price": "30"}]}
    err(e.c.post(f"/api/documents/{q}/revise", json=body, headers=e.S), 403, "owner_only")
    r = e.c.post(f"/api/documents/{q}/revise", json=body, headers=e.O)
    assert r.status_code == 201 and r.json()["doc_no"].endswith("-R2"), r.text
    new = r.json()["id"]
    assert e.c.get(f"/api/public/quote/{token}").status_code == 404  # the old link is dead
    err(e.c.post(f"/api/documents/{q}/revise", json=body, headers=e.O), 409, "not_revisable")
    v = e.c.get(f"/api/documents/{new}/versions", headers=e.S).json()
    assert [x["status"] for x in v["versions"]] == ["superseded", "draft"] and "cost" not in str(v)
    assert [x["description"] for x in v["diff"]["added"]] == ["Delivery"] and v["diff"]["removed"] == []
    assert D(v["diff"]["changed"][0]["changes"]["qty"][1]) == 20
    got = e.c.get(f"/api/documents/{new}", headers=e.O).json()
    assert D(got["doc"]["total"]) == 20 * D(line["unit_price"]) + 30 and got["provenance"]  # cost basis carried over


def test_a_quote_typed_by_hand_needs_no_model_and_no_price_list(env, monkeypatch):
    from decimal import Decimal as D

    from test_accept import link
    from test_rfq import other_tenant
    e = env
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    body = {"customer": " Puan Siti ", "lines": [{"description": "Brochure A5", "qty": 100, "uom": "pcs", "unit_price": "2.50"},
                                               {"description": "Design", "qty": 1, "uom": "job", "unit_price": "80", "discount_pct": "10", "unit_cost": "36"}]}
    err(e.c.post("/api/documents/quote", json=body, headers=e.S), 403, "owner_only")
    assert e.c.post("/api/documents/quote", json={**body, "customer": "  "}, headers=e.O).status_code == 422
    assert e.c.post("/api/documents/quote", json={**body, "lines": []}, headers=e.O).status_code == 422
    r = e.c.post("/api/documents/quote", json=body, headers=e.O)
    assert r.status_code == 201, r.text
    q = r.json()["id"]
    got = e.c.get(f"/api/documents/{q}", headers=e.O).json()
    assert got["doc"]["status"] == "draft" and D(got["doc"]["total"]) == 322 and got["doc"]["party"]["name"] == "Puan Siti"
    assert [(x["line_no"], x["line_margin"]) for x in e.sql("select line_no, line_margin from v_quote_margin where quote_id=%s", (q,))] == [(2, 36)]  # line 1: cost not known, no margin
    assert e.ai.calls == 0 and e.c.get(f"/api/documents/{q}", headers=other_tenant(e)).status_code == 404
    for to in ("approved", "sent"):
        assert e.c.post(f"/api/documents/{q}/transition", json={"to": to}, headers=e.O).status_code == 200
    assert e.c.post(f"/api/public/quote/{link(e, q)}/accept", json={"name": "Puan Siti", "agree": True}).status_code == 200


def test_price_suggestion_is_rules_only(env):
    from decimal import Decimal as D
    from src.api.quoting import suggest
    e = env
    h = [(D(p), w) for p, w in (("10", True), ("11", True), ("12", True), ("15", False), ("16", False))]
    assert suggest(h, D("12"), None)["suggested"] == D("11.00")
    assert suggest(h, D("12"), D("13.00"))["suggested"] == D("13.00")  # never under the margin floor
    assert suggest(h[:4], D("12"), None)["suggested"] is None  # too little history
    e.stock_costs()
    part = [{"item_key": "print_part_small", "qty": 10}]
    ids = [e.enquire(part, headers=e.O).json()["id"] for _ in range(6)]
    for q in ids[:5]:
        for to in ("approved", "sent", "accepted"):
            assert e.c.post(f"/api/documents/{q}/transition", json={"to": to}, headers=e.O).status_code == 200
    url = f"/api/documents/{ids[5]}/price-suggestions"
    err(e.c.get(url, headers=e.S), 403, "owner_only")
    calls = e.ai.calls
    x = e.c.get(url, headers=e.O).json()["lines"][0]
    assert x["won"] == 5 and D(x["suggested"]) == D(x["current"]).quantize(D("0.01")) and e.ai.calls == calls


def test_messages_say_what_to_do_not_what_broke(env):
    e = env
    e.stock_costs()
    r = e.c.post("/api/price-preview", json={"items": [{"key": "flying_car", "qty": 1}]}, headers=e.O)
    err(r, 422, "bad_items")
    said = r.json()["error"]["message"]
    assert "no price rule for flying car" in said and "recipe" not in said and "'" not in said
    from src.app import _err
    assert b"may have been removed" in _err(404, "not_found", "not found").body


def test_quote_in_another_currency_at_a_typed_rate(env, monkeypatch):
    from decimal import Decimal as D
    from io import BytesIO
    from pypdf import PdfReader
    from test_accept import link
    e = env
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    e.stock_costs()
    part = [{"item_key": "print_part_small", "qty": 10}]
    err(e.c.put("/api/settings/quote-currency", json={"currency": "SGD"}, headers=e.O), 422, "rate_needed")
    assert e.c.put("/api/settings/quote-currency", json={"currency": "SGD", "rate": "3.5"}, headers=e.O).status_code == 200
    q = e.enquire(part, headers=e.O).json()["id"]
    d = e.c.get(f"/api/documents/{q}", headers=e.O).json()
    assert d["doc"]["fx_currency"] == "SGD" and d["doc"]["currency"] == "MYR"  # the books stay in MYR
    myr = D(d["doc"]["total"])
    p = e.c.get(f"/api/documents/{q}/preview", headers=e.O).json()
    assert p["currency"] == "SGD" and D(p["total"]) == (D(d["lines"][0]["unit_price"]) * 10 / D("3.5")).quantize(D("0.01"), "ROUND_HALF_UP")
    assert "1 SGD = MYR 3.5" in p["terms_text"] and f"{myr:,.2f}" in p["terms_text"]
    # the owner picks the language of the papers: the PDF, the spreadsheet and the rate note all follow; the internal file stays in English
    assert e.c.post("/api/settings", json={"doc_language": "ms"}, headers=e.O).status_code == 200
    get = lambda **q_: e.c.get(f"/api/documents/{q}/export", params=q_, headers=e.O).content  # noqa: E731
    pdf = "".join(x.extract_text() for x in PdfReader(BytesIO(get(format="pdf"))).pages)
    csv = get(format="csv").decode("utf-8-sig")
    assert "Sebut Harga" in pdf and "Harga dalam SGD" in pdf and "Quotation" not in pdf and "Valid until" not in pdf
    assert csv.startswith("Sebut Harga,") and "Harga seunit (SGD)" in csv and "Subtotal" not in csv
    assert get(format="csv", variant="internal").decode("utf-8-sig").startswith("Quotation,")
    assert e.c.post("/api/settings", json={"doc_language": "en"}, headers=e.O).status_code == 200
    for to in ("approved", "sent"):
        assert e.c.post(f"/api/documents/{q}/transition", json={"to": to}, headers=e.O).status_code == 200
    err(e.c.put(f"/api/documents/{q}/currency", json={}, headers=e.O), 409, "locked")
    shown = e.c.get(f"/api/public/quote/{link(e, q)}").json()["quote"]
    assert shown["currency"] == "SGD" and shown["total"] == p["total"]


def test_stl_upload_prices_and_drafts_a_quote(env):
    import json
    from decimal import Decimal as D
    from src.print3d import samples
    e = env
    cube = samples.sample("cube")
    post = lambda path, who, data=cube, spec=None, **form: e.c.post(f"/api/print3d/{path}", files={"file": ("part (1).stl", data)},
                                                                      data={"spec": json.dumps(spec or {"quantity": 5}), **form}, headers=who)
    r = post("estimate", e.S).json()
    assert r["sample_rates"] and D(r["quote"]["price_ex_tax"]) > 0 and "cost_total" not in r["quote"] and "margin_pct" not in r["quote"]
    assert "cost_total" in post("estimate", e.O).json()["quote"]
    err(post("estimate", e.O, data=b"not an stl at all"), 422, "not_stl")
    err(post("estimate", e.O, spec={"price": 1}), 422, "bad_input")
    err(post("quote", e.O, customer="Aina"), 409, "sample_rates")
    rates = e.c.get("/api/print3d/options", headers=e.O).json()["rates"]
    err(e.c.put("/api/print3d/rates", json=rates, headers=e.S), 403, "owner_only")
    assert e.c.put("/api/print3d/rates", json={**rates, "min_order_charge": "88"}, headers=e.O).status_code == 200
    d = post("quote", e.S, customer="Aina")
    assert d.status_code == 201, d.text
    doc = e.c.get(f"/api/documents/{d.json()['doc_id']}", headers=e.O).json()
    assert doc["doc"]["status"] == "draft" and D(doc["doc"]["total"]) == 88 and "part (1).stl" in doc["lines"][0]["description"]


def test_customer_photo_to_enquiry_lines(env, monkeypatch):
    from test_api import WA_SECRET, wa_msg, wa_post

    class Ocr:
        conf = 0.93

        def ocr_image(self, data):
            return [{"text": "10 small parts", "conf": self.conf, "bbox": [0, 0, 100, 20]}]

    e, ocr = env, Ocr()
    e.stock_costs()
    e.svc.ocr = ocr
    jpg = b"\xff\xd8\xff\xe0" + b"0" * 200
    post = lambda who, data=jpg: e.c.post("/api/enquiries/read", files={"file": ("list.jpg", data)}, headers=who)
    assert post(e.S).json() == {"text": "10 small parts", "confidence": 0.93, "unsure": False}
    err(post(e.S, b"MZ not a document"), 415, "unsupported_media")
    ocr.conf = 0.3
    assert post(e.S).json()["unsure"] is True

    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.sql("update parties set contact='+60 11-1222 333' where role='customer'")
    e.ai.payload = {"items": [{"item_key": "print_part_small", "qty": 10}]}
    drafts = lambda: [d for d in e.c.get("/api/tracker", headers=e.O).json()["sent"] if d["status"] == "draft"]
    e.svc.media["P1"] = (jpg, "image/jpeg")
    wa_post(e, wa_msg(type="image", image={"id": "P1"}))
    assert drafts() == []  # unsure reading (handwriting, blur): no quote made from it
    ocr.conf = 0.93
    wa_post(e, {"entry": [{"changes": [{"value": {"messages": [{"id": "wamid.p2", "from": "60111222333", "timestamp": "2", "type": "image", "image": {"id": "P1"}}]}}]}]})
    (d,) = drafts()
    line = e.c.get(f"/api/documents/{d['id']}", headers=e.O).json()["lines"][0]
    assert line["needs_review"] and "photo" in line["review_reason"]
