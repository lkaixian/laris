"""The default quote rate that keeps itself up to date (src/fx.py). No test reaches the network."""

from decimal import Decimal as D

import pytest
from src import fx, scheduler
from support.fixtures import env, pg_url  # noqa: F401

U = "/api/settings/quote-currency"
LINK = "https://rates.example.test/v6/sekret-key/latest/SGD"


@pytest.fixture
def web(monkeypatch):
    """What the outside answers; .seen = the addresses asked for."""
    class Web:
        seen, bnm, link = [], {"SGD": 3.1962, "JPY": 2.566}, {"base": "SGD", "time": 1735000000, "rates": {"USD": D("0.77"), "MYR": D("3.2")}}
    w = Web()
    w.seen = []

    def fetch(url, accept=""):
        w.seen.append(url)
        x = w.bnm if url == fx.BNM else w.link
        if isinstance(x, Exception):
            raise x
        return {"data": [{"currency_code": k, "unit": 100 if k == "JPY" else 1, "rate": {"date": "2026-12-24", "middle_rate": v}} for k, v in x.items()]} if url == fx.BNM else x
    monkeypatch.setattr(fx, "fetch", fetch)
    monkeypatch.setenv("SECRET_KEY", "x" * 40)
    fx._BNM.clear()
    yield w
    fx._BNM.clear()


def put(e, code=200, **body):
    r = e.c.put(U, json=body, headers=e.O)
    assert r.status_code == code, r.text
    return r.json()


def due(e):
    e.sql("update tenants set fx_checked_at = now() - interval '2 hours'")
    fx._BNM.clear()


def test_bank_negara_rate_moves_new_quotes_only(env, web):
    e = env
    e.stock_costs()
    x = put(e, currency="SGD", source="bnm")
    assert (D(x["rate"]), x["on"], x["source"], x["error"]) == (D("3.1962"), "2026-12-24", "bnm", None)
    first = e.enquire([{"item_key": "print_part_small", "qty": 10}], headers=e.O).json()["id"]
    web.bnm = {"SGD": 3.3}
    fx._BNM.clear()
    assert scheduler.run_once() and D(e.c.get(U, headers=e.O).json()["rate"]) == D("3.1962")  # read less than an hour ago
    due(e)
    scheduler.run_once()
    assert D(e.c.get(U, headers=e.O).json()["rate"]) == D("3.3")
    assert D(e.c.get(f"/api/documents/{first}", headers=e.O).json()["doc"]["fx_rate"]) == D("3.1962")  # a quote keeps its rate
    web.bnm = {"JPY": 2.566, "IDR": 0.0225}
    fx._BNM.clear()
    assert put(e, currency="JPY", source="bnm")["rate"] == "0.02566" and put(e, currency="IDR", rate="0.000225")["rate"] == "0.000225"  # quoted per 100; small rates in full
    small = e.enquire([{"item_key": "print_part_small", "qty": 10}], headers=e.O).json()["id"]
    assert e.c.get(f"/api/documents/{small}", headers=e.O).json()["doc"]["fx_rate"] == "0.000225"
    assert put(e, 422, currency="CHF", source="bnm")["error"]["code"] == "rate_not_quoted"


def test_a_link_offers_its_numbers_and_never_comes_back(env, web):
    e = env
    r = e.c.post(U + "/read", json={"currency": "SGD", "link": LINK}, headers=e.O).json()
    assert r["field"] == "rates/MYR" and not r["flip"] and r["numbers"][0]["field"] == "rates/MYR"
    assert not any(n["field"] == "time" for n in r["numbers"])
    x = e.c.put(U, json={"currency": "SGD", "source": "link", "link": LINK, "field": "rates/MYR"}, headers=e.O)
    assert D(x.json()["rate"]) == D("3.2") and x.json()["link_host"] == "rates.example.test" and "sekret" not in x.text
    assert "sekret" not in str(e.sql("select * from tenants")) and "sekret" not in str(e.sql("select before, after, event from audit_log"))
    assert D(put(e, currency="SGD", source="link", field="rates/MYR")["rate"]) == D("3.2")  # saving again keeps the link
    web.link = {"rates": {"SGD": D("0.3125")}}  # the other way round: 1 MYR = 0.3125 SGD
    r = e.c.post(U + "/read", json={"currency": "SGD"}, headers=e.O).json()
    assert (r["field"], r["flip"]) == ("rates/SGD", True)
    assert D(put(e, currency="SGD", source="link", field="rates/SGD", flip=True)["rate"]) == D("3.2")
    x = put(e, currency="SGD", rate="3.3")  # typed again: the link is forgotten
    assert x["source"] == "typed" and x["link_host"] is None
    assert put(e, 422, currency="SGD", source="link", field="rates/MYR")["error"]["code"] == "link_needed"


def test_no_link_without_a_key_to_store_it_with(env, web, monkeypatch):
    monkeypatch.delenv("SECRET_KEY")
    assert put(env, 422, currency="SGD", source="link", link=LINK, field="rates/MYR")["error"]["code"] == "secret_key_unset"
    assert put(env, currency="SGD", source="bnm")["source"] == "bnm" and web.seen == [fx.BNM]


def test_a_bad_reading_keeps_the_last_rate(env, web):
    e = env
    put(e, currency="SGD", source="link", link=LINK, field="rates/MYR")
    for answer, why in ((fx.FxError("unreachable"), "unreachable"), ({"rates": {}}, "number_missing"), ({"rates": {"MYR": D("32")}}, "jumped"), ({"rates": {"MYR": D("0")}}, "number_missing")):
        web.link = answer
        x = e.c.post(U + "/refresh", headers=e.O).json()
        assert (D(x["rate"]), x["error"]) == (D("3.2"), why)
    web.link = {"rates": {"MYR": D("4.5")}}
    x = put(e, currency="SGD", source="link", field="rates/MYR")
    assert D(x["rate"]) == D("4.5") and x["error"] is None  # the owner saved it: accepted
    web.link = fx.FxError("refused")
    assert put(e, 422, currency="SGD", source="link", link=LINK, field="rates/MYR")["error"]["code"] == "rate_refused"
    assert D(e.c.get(U, headers=e.O).json()["rate"]) == D("4.5")


def test_only_public_https_links(monkeypatch):
    for url in ("http://example.com/a", "https://127.0.0.1/a", "https://localhost/a", "https://10.0.0.5/a", "https://169.254.169.254/latest", "https://u:p@example.com/", "https://example.com:22/"):
        with pytest.raises(fx.FxError, match="bad_address"):
            fx.fetch(url)


def test_reading_numbers():
    assert fx.numbers({"a": True, "b": "3.5", "c": "x", "d": [1, {"e": -2}], "f": D("NaN")}) == {"b": D("3.5"), "d/0": D(1)}
    assert fx.offer({"USDMYR": D("4.1")}, "USD", "MYR")["field"] == "USDMYR"
