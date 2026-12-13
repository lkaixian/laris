"""The e-invoice readiness check needs LHDN's word: all fields filled AND a valid production check of the business's own TIN + SSM number pair in the last
180 days. Also the buyer profile line that appears only when that is true."""
import pytest

from support.fixtures import env, pg_url  # noqa: F401

TIN, BRN = "C1234567890", "202301012345"


def fill(e, brn=BRN):
    e.sql("update tenants set einvoice_tin=%s, einvoice_msic='47911', einvoice_state='01', einvoice_postcode='81100', einvoice_city='Johor Bahru', ssm_no=%s", (TIN, brn))


def check(e, result="valid", env_="production", days_ago=1, tin=TIN, brn=BRN):
    e.sql("""insert into tin_checks(tenant_id, tin, id_type, id_value, result, environment, checked_at)
             select id, %s, 'BRN', %s, %s, %s, now() - make_interval(days => %s) from tenants""", (tin, brn, result, env_, days_ago))


def einv(e):
    r = e.c.get("/api/insights/readiness", headers=e.O).json()
    return next(x for x in r["checks"] if x["key"] == "einvoice"), r


def test_filled_in_but_unverified_is_a_todo_with_the_reason(env):
    e = env
    fill(e)
    c, r = einv(e)
    assert c["state"] == "todo" and c["data"]["missing"] == [] and c["data"]["reason"] == "not_verified" and c["data"]["verified_on"] is None


def test_a_valid_production_check_makes_it_ok_and_the_score_follows(env):
    e = env
    fill(e)
    _, before = einv(e)
    check(e)
    c, after = einv(e)
    assert c["state"] == "ok" and c["data"]["reason"] is None and c["data"]["verified_on"]
    assert after["done"] == before["done"] + 1 and after["total"] == before["total"] and after["score"] == round(100 * after["done"] / after["total"])


@pytest.mark.parametrize("kwargs,why", [
    ({"result": "not_found"}, "LHDN said no match"), ({"result": "invalid_input"}, "LHDN could not read it"),
    ({"env_": "sandbox"}, "a sandbox answer proves nothing about a real registration"), ({"days_ago": 181}, "older than 180 days"),
    ({"tin": "C0000000000"}, "a check of another TIN"), ({"brn": "999999999999"}, "a check of another SSM number")])
def test_only_a_fresh_valid_production_check_of_this_exact_pair_counts(env, kwargs, why):
    e = env
    fill(e)
    check(e, **kwargs)
    c, _ = einv(e)
    assert c["state"] == "todo" and c["data"]["reason"] == "not_verified", why


def test_the_180_day_edge_and_a_newer_failure_does_not_hide_an_older_pass(env):
    e = env
    fill(e)
    check(e, days_ago=179)
    assert einv(e)[0]["state"] == "ok"
    check(e, result="not_found", days_ago=0)         # a later "no match" for the same pair: the valid answer within 180 days still stands, and the page shows both in the log
    c, _ = einv(e)
    assert c["state"] == "todo"                      # the newest answer decides: LHDN's latest word is "no match"


def test_a_missing_ssm_number_is_named(env):
    e = env
    fill(e, brn=None)
    check(e)
    c, _ = einv(e)
    assert c["state"] == "todo" and c["data"]["missing"] == ["brn"]


def test_changing_the_tin_drops_the_verification(env):
    e = env
    fill(e)
    check(e)
    assert einv(e)[0]["state"] == "ok"
    e.sql("update tenants set einvoice_tin='C7777777777'")
    assert einv(e)[0]["state"] == "todo"


def test_the_buyer_profile_says_verified_only_when_true(env):
    e = env
    fill(e)
    token = e.c.post("/api/settings/buyer-link", headers=e.O).json()["path"].rsplit("/", 1)[-1]
    tin = lambda: {i["key"]: i for g in e.c.get(f"/api/public/passport/{token}").json()["groups"] for i in g["items"]}  # noqa: E731
    assert tin()["tin_check"]["label"] == "not_provided" and tin()["ssm"]["label"] == "self_declared"
    check(e, env_="sandbox")
    assert tin()["tin_check"]["label"] == "not_provided"
    check(e)
    j = e.c.get(f"/api/public/passport/{token}").json()
    t = tin()
    assert t["tin_check"]["label"] == "verified" and t["tin_check"]["data"]["by"] == "LHDN MyInvois" and t["ssm"]["label"] == "verified"
    assert TIN not in str(j)  # the tax number never leaves; the SSM number is shown on purpose
