"""An enquiry that leaves out the size of a product sold by area: LARIS asks for it, then reads the answer with the first message.
The rule is plain code (pipeline.missing_info); the chat flow runs over the WhatsApp webhook against a real (PGlite) database."""
from support.fixtures import env, pg_url  # noqa: F401
from test_api import WA_SECRET, wa_msg, wa_post

RULES = {"area": [{"name": "Banner", "key": "area_banner", "unit": "sqft", "rate": "5", "cost": "2", "min_area": "6"}]}
BARE = {"item_key": "area_banner", "qty": 2, "attrs": {}}
SIZED = {"item_key": "area_banner", "qty": 2, "attrs": {"width": "4", "height": "2", "size_unit": "ft"}}


def test_the_rule_names_only_area_products_without_a_usable_size():
    from src import pipeline
    tpl = {"recipes": {"area_banner": {"description": "Banner", "uom": "pcs", "area": RULES["area"][0]}, "plain": {"description": "Plain", "uom": "pcs"}}}
    assert pipeline.missing_info(tpl, [SIZED, {"item_key": "plain", "qty": 1}]) == []
    gaps = pipeline.missing_info(tpl, [BARE, {**BARE, "qty": 5}, {"item_key": "plain", "qty": 1}])
    assert gaps == [{"item_key": "area_banner", "name": "Banner", "needs": "size"}]  # one question per product, however many lines
    for attrs in ({"width": "4", "height": "2"}, {"width": "4", "height": "2", "size_unit": "yards"}, {"width": "x", "height": "2", "size_unit": "ft"},
                  {"width": "0", "height": "2", "size_unit": "ft"}, "4 x 2 ft", None):
        assert pipeline.missing_info(tpl, [{**BARE, "attrs": attrs}]), attrs


def setup(e, monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    assert e.c.put("/api/settings/price-rules", json={"minimum_charge": "0", "rush_pct": "0", "peak_pct": "0", **RULES}, headers=e.O).status_code == 200


def say(e, wamid, text):
    msg = wa_msg(type="text", text={"body": text})
    msg["entry"][0]["changes"][0]["value"]["messages"][0]["id"] = wamid
    assert wa_post(e, msg).status_code == 200


def test_the_customer_is_asked_for_the_size_and_the_answer_completes_the_quote(env, monkeypatch):
    e = env
    setup(e, monkeypatch)
    quotes = e.sql("select count(*) n from documents where direction='out'")[0]["n"]  # the sample data already holds one
    e.ai.payload = {"items": [BARE]}
    say(e, "wamid.a1", "2 banners please")
    ch, to, body = e.svc.sent[-1]
    assert (ch, to) == ("whatsapp", "60111222333") and "Banner" in body and "width, height and unit" in body
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 0 and e.sql("select count(*) n from documents where direction='out'")[0]["n"] == quotes
    assert e.sql("select count(*) n from ai_actions where action='ask_clarification' and payload->>'reason'='missing size'")[0]["n"] == 1
    held = e.sql("select pending_info from parties where pending_info is not null")
    assert held and held[0]["pending_info"]["text"] == "2 banners please" and held[0]["pending_info"]["tries"] == 1

    e.ai.payload = {"items": [SIZED]}  # the model, given the two messages together, now finds the size
    say(e, "wamid.a2", "4 x 2 ft")
    assert "Thanks, we received your enquiry" in e.svc.sent[-1][2]
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 1
    d = e.sql("select l.description from documents d join document_lines l on l.document_id = d.id where d.direction='out' and d.enquiry_id is not null order by l.line_no")
    assert d and d[0]["description"] == "Banner (4 x 2 ft, 8.00 sqft)"
    assert e.sql("select pending_info, pending_info_at from parties where pending_info is not null") == []  # asked once, answered, cleared
    seen = e.sql("select body from messages where direction='in'")
    assert seen and "2 banners please" in seen[0]["body"] and "4 x 2 ft" in seen[0]["body"]  # kept as one enquiry


def test_asked_twice_then_a_plain_question_instead_of_a_loop(env, monkeypatch):
    e = env
    setup(e, monkeypatch)
    e.ai.payload = {"items": [BARE]}
    say(e, "wamid.b1", "banners")
    say(e, "wamid.b2", "big ones")
    assert e.sql("select count(*) n from ai_actions where action='ask_clarification' and payload->>'reason'='missing size'")[0]["n"] == 2
    assert "width, height and unit" in e.svc.sent[-1][2]
    say(e, "wamid.b3", "very big")
    assert "We quote for" in e.svc.sent[-1][2] and "width, height and unit" not in e.svc.sent[-1][2]  # the third time: what do you need?
    assert e.sql("select count(*) n from parties where pending_info is not null")[0]["n"] == 0 and e.sql("select count(*) n from enquiries")[0]["n"] == 0


def test_an_old_question_is_forgotten(env, monkeypatch):
    e = env
    setup(e, monkeypatch)
    e.ai.payload = {"items": [BARE]}
    say(e, "wamid.c1", "2 banners please")
    e.sql("update parties set pending_info_at = now() - interval '2 days' where pending_info is not null")
    e.ai.payload = {"items": [{"item_key": "area_banner", "qty": 1, "attrs": {"width": "3", "height": "3", "size_unit": "ft"}}]}
    say(e, "wamid.c2", "one banner 3 x 3 ft")
    row = e.sql("select d.id from documents d where d.direction='out'")
    assert row and e.sql("select body from messages where direction='in'")[0]["body"] == "one banner 3 x 3 ft"  # not joined to the stale first message


def test_staff_drafting_from_the_inbox_is_told_what_to_ask(env):
    e = env
    assert e.c.put("/api/settings/price-rules", json={"minimum_charge": "0", "rush_pct": "0", "peak_pct": "0", **RULES}, headers=e.O).status_code == 200
    r = e.enquire([BARE], headers=e.O)
    assert r.status_code == 422, r.text
    err = r.json()["error"]
    assert err["code"] == "missing_info" and "Banner" in err["message"] and err["missing"] == [{"item_key": "area_banner", "name": "Banner", "needs": "size"}]


def test_a_chinese_customer_on_whatsapp_is_asked_in_chinese(env, monkeypatch):
    e = env
    setup(e, monkeypatch)
    e.ai.payload = {"items": [BARE]}
    say(e, "wamid.d1", "我要两张横幅")
    body = e.svc.sent[-1][2]
    assert "Banner" in body and "宽度" in body and "4 x 2 ft" in body
    say(e, "wamid.d2", "hello")
    e.ai.payload = {"items": [SIZED]}
    say(e, "wamid.d3", "4 x 2 ft")
    assert "Thanks, we received your enquiry" in e.svc.sent[-1][2]  # an English answer gets an English reply


def test_the_owner_sees_who_has_not_answered_the_size_question(env, monkeypatch):
    e = env
    setup(e, monkeypatch)
    waiting = lambda: e.c.get("/api/dashboard", headers=e.S).json()["waiting_for_info"]
    assert waiting() == []
    e.ai.payload = {"items": [BARE]}
    say(e, "wamid.e1", "2 banners please")
    w = waiting()
    assert len(w) == 1 and w[0]["text"] == "2 banners please" and w[0]["customer"]
    e.ai.payload = {"items": [SIZED]}
    say(e, "wamid.e2", "4 x 2 ft")
    assert waiting() == []  # answered
    e.sql("update parties set pending_info='{\"text\": \"old\", \"ext\": null, \"tries\": 1}', pending_info_at = now() - interval '4 days'")
    assert waiting() == []  # too old to chase


def test_a_recipe_can_ask_for_details_the_customer_left_out():
    from src import pipeline
    from src.api import webhooks
    tpl = {"recipes": {"neon": {"description": "Neon sign", "uom": "pcs", "ask": ["colour", "delivery_date"]}, "plain": {"description": "Plain", "uom": "pcs"}}}
    assert pipeline.missing_info(tpl, [{"item_key": "plain", "qty": 1}]) == []
    assert pipeline.missing_info(tpl, [{"item_key": "neon", "qty": 1, "attrs": {"colour": "red", "delivery_date": "next week"}}]) == []
    gaps = pipeline.missing_info(tpl, [{"item_key": "neon", "qty": 1, "attrs": {"colour": " "}}, {"item_key": "neon", "qty": 2}])
    assert gaps == [{"item_key": "neon", "name": "Neon sign", "needs": "detail", "details": ["colour", "delivery_date"]}]  # one question per product
    only = pipeline.missing_info(tpl, [{"item_key": "neon", "qty": 1, "attrs": {"colour": "blue"}}])
    assert only[0]["details"] == ["delivery_date"]
    for lang in ("en", "ms", "zh", "ta"):
        text = webhooks._ask_text(lang, gaps + [{"item_key": "area_banner", "name": "Banner", "needs": "size"}])
        assert "Banner" in text and "Neon sign: colour, delivery_date" in text


def test_the_owner_can_set_what_to_ask_for_and_the_model_is_told_the_names(env):
    from src import pipeline
    e = env
    rules = {"minimum_charge": "0", "rush_pct": "0", "peak_pct": "0", "area": [{"name": "Banner", "key": "area_banner", "unit": "sqft", "rate": "5", "cost": "2", "min_area": "6", "ask": ["colour", "delivery_date"]}]}
    r = e.c.put("/api/settings/price-rules", json=rules, headers=e.O)
    assert r.status_code == 200 and r.json()["rules"]["area"][0]["ask"] == ["colour", "delivery_date"]
    bad = {**rules, "area": [{**rules["area"][0], "ask": ["Colour!"]}]}
    assert e.c.put("/api/settings/price-rules", json=bad, headers=e.O).status_code == 422
    t = e.sql("select * from tenants limit 1")[0]
    tpl = pipeline.pricing.with_rules(pipeline.load_template(t["trade_template"]), dict(t))
    assert "For area_banner put colour, delivery_date in attrs" in pipeline._items_schema(tpl)["properties"]["items"]["items"]["properties"]["item_key"]["description"]
    sized = {"item_key": "area_banner", "qty": 1, "attrs": {"width": "4", "height": "2", "size_unit": "ft"}}
    assert pipeline.missing_info(tpl, [sized])[0]["details"] == ["colour", "delivery_date"]
    assert pipeline.missing_info(tpl, [{**sized, "attrs": {**sized["attrs"], "colour": "red", "delivery_date": "Friday"}}]) == []
