import random
from decimal import Decimal as D

import pytest

from src.landed_cost import estimate, q


def test_worked_example_cny_fob_with_form_e():
    # worked by hand: goods 10,000 CNY at 0.62 = 6,200.00; insurance 100 CNY = 62.00; freight 2,000 CNY = 1,240.00 -> CIF 7,502.00
    # duty 5% = 375.10; excise 0; sales tax 10% of 7,877.10 = 787.71; fees 150, delivery 300 -> 7,502 + 375.10 + 787.71 + 450 = 9,114.81
    r = estimate(goods=10000, insurance=100, freight=2000, rate="0.62", duty_pct=5, sales_pct=10, fees=150, delivery=300, qty=500)
    assert (r["cif"], r["duty"], r["excise"], r["sales_tax"], r["landed"]) == (D("7502.00"), D("375.10"), D("0.00"), D("787.71"), D("9114.81"))
    assert r["per_unit"] == D("18.2296")


def test_worked_example_with_excise():
    # SGD goods 1,000 at 3.40 = 3,400.00, no insurance or freight: duty 10% = 340.00; excise 20% of 3,740 = 748.00; sales tax 10% of 4,488 = 448.80
    r = estimate(goods=1000, rate="3.40", duty_pct=10, excise_pct=20, sales_pct=10)
    assert (r["duty"], r["excise"], r["sales_tax"], r["landed"]) == (D("340.00"), D("748.00"), D("448.80"), D("4936.80"))


def test_half_up_rounding_and_zero_rates():
    assert q("0.005") == D("0.01") and q("0.004") == D("0.00")
    r = estimate(goods="0.01", rate=1, duty_pct=50)  # 0.005 duty rounds half up
    assert r["duty"] == D("0.01") and r["landed"] == D("0.02")
    assert estimate(goods=100)["landed"] == D("100.00")


def test_lines_always_add_up_fixed_seed():
    rnd = random.Random(2026)
    for _ in range(500):
        r = estimate(goods=round(rnd.uniform(1, 90000), 2), insurance=round(rnd.uniform(0, 500), 2), freight=round(rnd.uniform(0, 9000), 2), rate=round(rnd.uniform(0.1, 5), 6),
                     duty_pct=rnd.choice([0, 5, 10, 25.5]), excise_pct=rnd.choice([0, 5, 20]), sales_pct=rnd.choice([0, 5, 10]), fees=round(rnd.uniform(0, 300), 2), delivery=round(rnd.uniform(0, 900), 2))
        assert r["landed"] == r["cif"] + r["duty"] + r["excise"] + r["sales_tax"] + r["fees"] + r["delivery"]
        assert r["cif"] == r["goods_myr"] + r["insurance_myr"] + r["freight_myr"]
        assert all(v == v.quantize(D("0.01")) for k, v in r.items() if k != "per_unit")


def test_bad_rate_refused():
    with pytest.raises(ValueError):
        estimate(goods=1, rate=0)
