"""LARIS 2.0 industry pricing templates: formula pricing is per unit of measure (per sq ft, per gram, per metre), so price scales with the size of the job;
the margin floor holds on every recipe; the rules (never the AI) set every price. Synthetic costs only."""
from decimal import Decimal as D

import pytest

from src.pricing import margin_guard, price_quote
from src.templates import load_template

COSTS = {  # synthetic cost book per uom (RM)
    "signage": {"vinyl_sqft": "4", "acrylic_sqft": "9", "acp_sqft": "6", "pvc_banner_sqft": "1.2", "led_module": "1.5", "power_supply": "30", "stainless_letter_sqft": "40"},
    "printing_3d": {"pla_filament_kg": "60", "petg_filament_kg": "75", "abs_filament_kg": "70", "resin_litre": "120", "sandpaper_pack": "8", "primer_can": "14"},
    "fabrication": {"mild_steel_tube_m": "9", "steel_plate_kg": "4.5", "stainless_sheet_sqft": "28", "aluminium_profile_m": "15", "welding_rod_kg": "18", "paint_litre": "25", "fasteners_pack": "6"},
    "printing": {"art_paper_a4": "0.08", "art_card_310": "0.35", "sticker_sheet_a4": "0.6", "toner_ink_set": "180", "lamination_sheet": "0.4", "binding_kit": "0.5"},
}
TEMPLATES = list(COSTS)


def book(key):
    return {k: (D(v), 1) for k, v in COSTS[key].items()}


def price(key, recipe, qty):
    t = load_template(key)
    return price_quote([{"item_key": recipe, "qty": qty}], book(key), t, {}), t


@pytest.mark.parametrize("key", TEMPLATES)
def test_every_recipe_prices_above_cost_and_clears_the_floor(key):
    t = load_template(key)
    assert set(COSTS[key]) <= {i["item_key"] for i in t["item_catalog"]} and {i["item_key"] for i in t["item_catalog"]} <= set(COSTS[key])   # a cost for every catalog item
    for name in t["recipes"]:
        q, _ = price(key, name, 1)
        line = q["lines"][0]
        assert line["unit_price"] > 0, name
        assert margin_guard(q, t["min_margin_pct"]) == [], name


@pytest.mark.parametrize("key,recipe", [("signage", "acrylic_signboard"), ("signage", "led_box_up_letter"), ("printing_3d", "fdm_pla_gram"), ("fabrication", "window_grille"), ("printing", "flyer_a5")])
def test_a_bigger_job_costs_proportionally_more(key, recipe):
    one, _ = price(key, recipe, 1)
    ten, _ = price(key, recipe, 10)
    u1, u10 = one["lines"][0]["unit_price"], ten["lines"][0]["unit_price"]
    assert u1 == u10                                             # the same rate per unit of measure
    assert ten["lines"][0]["qty"] * u10 == 10 * u1


def test_signage_by_area_worked_by_hand():
    # acrylic signboard per sq ft: acrylic 1.15 x 9 + vinyl 1 x 4 = 14.35; hours: machine 0.05 x 12 + labour 0.05 x 18 = 1.50; cost 15.85; +60% = 25.36
    q, _ = price("signage", "acrylic_signboard", 6)
    line = q["lines"][0]
    assert line["unit_price"] == D("25.36") and line["qty"] * line["unit_price"] == D("152.16")


def test_3d_printing_by_the_gram_worked_by_hand():
    # PLA per gram: 0.00115 kg x RM60 = 0.069; machine 0.07 h x RM6 = 0.42; cost 0.489; +80% = 0.88 (rounded to the sen)
    q, _ = price("printing_3d", "fdm_pla_gram", 120)
    line = q["lines"][0]
    assert line["unit_price"] == D("0.88") and line["qty"] * line["unit_price"] == D("105.60")


def test_hourly_services_use_the_rate_card_directly():
    q, t = price("signage", "installation", 3)
    assert q["lines"][0]["unit_price"] == D(str(t["rate_card"]["install_hour"])) == D("35")
    q, _ = price("fabrication", "welding_service", 2)
    assert q["lines"][0]["unit_price"] == D("28")


def test_templates_cover_the_languages_customers_write_in():
    for key in TEMPLATES:
        aliases = " ".join(a for i in load_template(key)["item_catalog"] for a in i["aliases"])
        assert any(ord(ch) > 0x2E80 for ch in aliases) and any(w in aliases.lower() for w in ("kertas", "pelekat", "besi", "filamen", "akrilik", "dakwat", "cat", "resin", "tiub", "kad", "pasir", "kuasa", "vinil", "huruf", "bekalan", "kimpalan", "profil", "stainless")), key
