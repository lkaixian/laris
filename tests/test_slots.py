"""Places on the plans (src/slots.py): how many businesses each plan takes, shown at checkout; ours are not counted."""
import pytest

from src import db
from src import license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_billing import bill, buy, go, pay, post, shop  # noqa: F401
from test_license import fresh, on, status, verified_owner  # noqa: F401
from test_signup import last_code, login, signup, verify


def shown(e):
    return {p["key"]: p["slots"] for p in e.c.get("/api/license/plans").json()["plans"] if "slots" in p}


def clear(e, slot):
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        db_ids = [r["id"] for r in c.execute("select id from tenants where name like 'Slot %%'").fetchall()]
        c.execute("delete from users where tenant_id = any(%s)", (db_ids,))
        for t in ("tenant_fields", "field_proposals", "roles", "tenants"):
            c.execute(f"delete from {t} where {'id' if t == 'tenants' else 'tenant_id'} = any(%s)", (db_ids,))
        c.execute("update tenants set slot=%s", (slot,))
    lic.invalidate()


@pytest.fixture
def places(shop, monkeypatch):
    monkeypatch.setenv("FREE_TIER", "1")
    monkeypatch.setenv("PLAN_SLOTS", "free:1, starter:1, standard:1, pro:1")
    clear(shop, "internal")
    yield shop
    clear(shop, "free")


def others(e, sql, args=()):
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        return c.execute(sql, args)


def holder(e, name, plan, days=30):
    others(e, "insert into tenants(name, trade_template, min_margin_pct, license_token, license_id, license_plan, license_expires_at) select %s, trade_template, min_margin_pct, 'x', gen_random_uuid(), %s, "
              "to_timestamp(%s) + %s * interval '1 day' from tenants limit 1", (f"Slot {name}", plan, e.net.ntp, days))


def mine(e, slot):
    others(e, "update tenants set slot=%s where id=(select tenant_id from users where id=%s)", (slot, e.owner))
    lic.invalidate()


def test_nothing_is_limited_or_shown_until_it_is_set(shop, monkeypatch):
    monkeypatch.delenv("PLAN_SLOTS", raising=False)
    assert shown(shop) == {} and bill(shop)["slots"] == {} and buy(shop).status_code == 200


def test_a_typing_mistake_limits_only_the_plans_that_read_well(monkeypatch):
    from src import slots
    monkeypatch.setenv("FREE_TIER", "1")
    monkeypatch.setenv("PLAN_SLOTS", "free:16,lite:3,pro:x,standard:4,enterprise:1")
    assert slots.caps() == {"free": 16, "standard": 4}
    monkeypatch.delenv("FREE_TIER")
    assert slots.caps() == {"standard": 4}  # there is no Free plan to fill


def test_ours_are_not_counted_and_never_refused(places):
    e = places
    assert shown(e) == {k: {"left": 1, "of": 1} for k in ("free", "starter", "standard", "pro")}  # Enterprise shows none: it has no limit
    holder(e, "A", "pro")
    assert shown(e)["pro"] == {"left": 0, "of": 1}
    assert buy(e, "pro").status_code == 200                       # internal: goes in all the same
    assert shown(e)["pro"]["left"] == 0 and shown(e)["starter"]["left"] == 1


def test_a_full_plan_is_refused_at_every_door_and_the_others_stay_open(places):
    e = places
    mine(e, "free")
    holder(e, "A", "starter")
    for r in (post(e, "quote", plan="starter", period="month"), buy(e, "starter"), post(e, "request", plan="starter", seats=3)):
        assert r.status_code == 409 and r.json()["error"]["code"] == "plan_full" and "All 1 places on the Lite plan are taken" in r.json()["error"]["message"]
    assert not e.bp.bills
    assert buy(e, "standard").status_code == 200


def test_an_open_bill_holds_a_place_for_an_hour_and_a_paid_one_keeps_it(places):
    e = places
    mine(e, "free")
    assert shown(e)["free"]["left"] == 0
    assert buy(e, "pro").status_code == 200
    assert shown(e)["pro"]["left"] == 0 and bill(e)["slots"]["pro"]["left"] == 1  # one's own place is still there for oneself
    go(e, 0.1)
    assert shown(e)["pro"]["left"] == 1                           # not paid in time: free again
    holder(e, "B", "pro")
    assert pay(e).status_code == 200                              # paid late: never refused, one over
    assert status(e)["plan"] == "pro" and shown(e)["pro"]["left"] == 0 and shown(e)["free"]["left"] == 1
    go(e, 20)
    assert buy(e, "pro", "year").status_code == 200               # its own plan stays open to it although the plan is over full


def test_a_place_opens_a_month_after_a_plan_ended(places):
    e = places
    holder(e, "A", "pro", days=-29)
    assert shown(e)["pro"]["left"] == 0
    go(e, 2)
    assert shown(e)["pro"]["left"] == 1


def test_signing_up_when_free_is_full_and_when_everything_is(places):
    e = places
    assert signup(e, business_name="Slot One", email="one@slots.test").status_code == 202
    assert shown(e)["free"]["left"] == 1                          # an email nobody confirmed takes no place
    assert verify(e, last_code(e), "one@slots.test").status_code == 200
    s = e.c.get("/api/license", headers={"Authorization": "Bearer " + login(e, "one@slots.test").json()["token"]}).json()
    assert (s["status"], s["plan"], s["seats"], s["read_only"]) == ("free", "free", 1, False)  # on the Free plan at once, nothing to ask for
    assert shown(e)["free"]["left"] == 0
    assert signup(e, business_name="Slot Two", email="two@slots.test").status_code == 202 and verify(e, last_code(e), "two@slots.test").status_code == 200
    h = {"Authorization": "Bearer " + login(e, "two@slots.test").json()["token"]}
    s = e.c.get("/api/license", headers=h).json()
    assert s["status"] == "missing" and s["read_only"]            # no Free place: a paid plan first
    r = e.c.post("/api/license/free", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "plan_full"
    others(e, "update tenants set slot='internal' where name='Slot One'")
    assert e.c.post("/api/license/free", headers=h).json()["status"] == "free" and shown(e)["free"]["left"] == 0
    assert e.c.post("/api/license/free", headers=h).status_code == 409
    for p in ("starter", "standard", "pro"):
        holder(e, p + " paid", p)
    r = signup(e, business_name="Slot Late", email="late@slots.test")
    assert r.status_code == 409 and r.json()["error"]["code"] == "server_full"
