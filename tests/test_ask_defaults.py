"""Item 5: templates ask for a missing detail by default, but only for businesses with tenants.ask_defaults (new ones)."""
from src import db, pipeline, pricing
from src.templates import load_template
from support.fixtures import env, pg_url  # noqa: F401

ITEMS = [{"item_key": "nasi_ayam_set", "qty": 50, "attrs": {}}]


def gaps(flag, attrs=None):
    tpl = pricing.with_rules(load_template("fnb_catering"), {"ask_defaults": flag})
    return pipeline.missing_info(tpl, [{**ITEMS[0], "attrs": attrs or {}}])


def test_missing_detail_triggers_one_question_and_a_given_detail_none():
    g = gaps(True)
    assert [(x["item_key"], x["needs"], x["details"]) for x in g] == [("nasi_ayam_set", "detail", ["delivery_date"])]
    assert gaps(True, {"delivery_date": "2026-12-30"}) == []


def test_a_business_without_the_flag_is_unchanged():
    assert gaps(False) == [] and gaps(None) == []
    assert pricing.with_rules(load_template("fnb_catering"), {}) is not None and "ask" not in load_template("fnb_catering")["recipes"]["nasi_ayam_set"]


def test_new_businesses_get_the_flag_and_existing_rows_keep_false(env):
    with db.tx(tenant=db.ALL_TENANTS) as c:
        new = db.create_tenant(c, "Fresh Catering", "fnb_catering")
        assert c.execute("select ask_defaults from tenants where id=%s", (new,)).fetchone()["ask_defaults"] is True
        assert c.execute("select ask_defaults from tenants where id<>%s limit 1", (new,)).fetchone()["ask_defaults"] is False
    schema = pipeline._items_schema(pricing.with_rules(load_template("tailoring"), {"ask_defaults": True}))
    assert "size" in schema["properties"]["items"]["items"]["properties"]["item_key"]["description"]  # the model is told the exact attr names
