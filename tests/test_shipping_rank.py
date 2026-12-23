"""Cross-border phase 4: the neutral ranking. Pure arithmetic: ties, missing transit time, missing reliability, weights, currency conversion."""
from datetime import datetime, timezone
from decimal import Decimal as D

import pytest

from src import shipping_rank as sr


def t(day):
    return datetime(2026, 12, day, tzinfo=timezone.utc)


def Q(i, price, days, rel=None, day=1):
    return {"id": i, "price_myr": D(price) if price is not None else None, "transit_days": days, "reliability": D(rel) if rel is not None else None, "received_at": t(day)}


def test_default_weights_price_speed_reliability():
    res = sr.rank([Q("a", 100, 10, 90), Q("b", 200, 20, 50)])
    assert res["weights"] == {"price": 50, "speed": 30, "reliability": 20}
    a, b = res["rows"]
    assert (a["id"], a["rank"], a["score"]) == ("a", 1, D("1.0000")) and (b["id"], b["score"]) == ("b", D("0.0000"))


def test_min_max_scaling_and_weight_change():
    qs = [Q("cheap", 100, 30), Q("fast", 150, 10), Q("mid", 125, 20)]
    res = sr.rank(qs, {"price": 100, "speed": 0, "reliability": 0})
    assert [x["id"] for x in res["rows"]] == ["cheap", "mid", "fast"] and [x["score"] for x in res["rows"]] == [D("1.0000"), D("0.5000"), D("0.0000")]
    res = sr.rank(qs, {"price": 0, "speed": 100, "reliability": 0})
    assert [x["id"] for x in res["rows"]] == ["fast", "mid", "cheap"]


def test_tie_goes_to_the_earliest_quote_received_then_id():
    res = sr.rank([Q("late", 100, 10, day=5), Q("early", 100, 10, day=2)])
    assert [x["id"] for x in res["rows"]] == ["early", "late"]
    res = sr.rank([Q("b", 100, 10), Q("a", 100, 10)])  # same instant: the id, never random
    assert [x["id"] for x in res["rows"]] == ["a", "b"]


def test_missing_transit_is_flagged_and_scores_zero_on_speed():
    res = sr.rank([Q("a", 100, 10), Q("b", 90, None), Q("c", 120, 20)])
    b = next(x for x in res["rows"] if x["id"] == "b")
    assert b["not_compared_on"] == ["speed"] and {p["part"]: p["scaled"] for p in b["parts"]}["speed"] == 0
    # omitting the transit time never beats disclosing the same price with a slow one
    res = sr.rank([Q("slow", 1000, 30), Q("fast", 1100, 10), Q("silent", 1000, None, day=9)])
    assert next(x for x in res["rows"] if x["id"] == "silent")["score"] <= next(x for x in res["rows"] if x["id"] == "slow")["score"]


def test_reliability_left_out_when_fewer_than_two_quotes_carry_it():
    assert sr.reliability_pct(4, 4) is None and sr.reliability_pct(5, 4) == D("80.0")  # under 5 recorded shipments: not enough history
    res = sr.rank([Q("a", 100, 10, 99), Q("b", 200, 20)])
    assert "reliability" in " ".join(res["notes"]) and all(p["part"] != "reliability" for x in res["rows"] for p in x["parts"])


def test_a_quote_without_a_converted_price_is_left_out_not_ranked():
    res = sr.rank([Q("a", 100, 10), Q("x", None, 5)])
    assert res["left_out"] == ["x"] and [x["id"] for x in res["rows"]] == ["a"]


def test_single_quote_and_equal_quotes_score_one():
    assert sr.rank([Q("a", 100, 10)])["rows"][0]["score"] == D("1.0000")
    assert [x["score"] for x in sr.rank([Q("a", 100, 10), Q("b", 100, 10)])["rows"]] == [D("1.0000")] * 2


def test_bad_weights_refused():
    for w in ({"price": -1}, {"price": 0, "speed": 0, "reliability": 0}, {"price": 101}):
        with pytest.raises(ValueError):
            sr.rank([Q("a", 1, 1)], w)


def test_the_two_directory_views_only_change_the_order():
    from src.shipping_rank import order_companies
    co = lambda name, verified=False, on_time=None, rating=None, n=0: {  # noqa: E731
        "name": name, "licences_verified_on": "2026-01-01" if verified else None, "referral_fee": True,
        "stats": None if on_time is None and rating is None else {"on_time_pct": on_time, "rating_avg": rating, "rating_n": n}}
    rows = [co("Zed Freight"), co("Alpha Cargo", on_time=70), co("Bravo Lines", verified=True, on_time=60, rating=4.9, n=9),
            co("Cargo Co", verified=True, on_time=95, rating=3.1, n=40), co("Delta Air", verified=True), co("Echo Sea", on_time=99, rating=5.0, n=6)]
    names = lambda v: [c["name"] for c in order_companies(rows, v)]  # noqa: E731
    assert names("recommended") == ["Cargo Co", "Bravo Lines", "Delta Air", "Echo Sea", "Alpha Cargo", "Zed Freight"]
    assert names("community") == ["Echo Sea", "Bravo Lines", "Cargo Co", "Alpha Cargo", "Delta Air", "Zed Freight"]
    assert sorted(names("recommended")) == sorted(names("community")) == sorted(c["name"] for c in rows), "nobody is hidden"
    assert order_companies(rows, "recommended") == order_companies(list(reversed(rows)), "recommended"), "the order does not depend on input order"
    with pytest.raises(ValueError):
        order_companies(rows, "paid")
