"""LARIS's own plans through Billplz: choosing, paying, renewing, overdue, halted, unlocked by paying, changing and cancelling. Billplz and the clock are faked."""
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization

from src import billplz, clock, db, mailer
from src import license as lic
from src.api import billing
from support.fixtures import env, pg_url  # noqa: F401
from test_billplz import KEY, XS, Billplz, sign
from test_license import KEY as SIGNING, MAIL, fresh, on, status, token, verified_owner  # noqa: F401

DAY = 86400


@pytest.fixture
def shop(env, on, monkeypatch):
    pem = SIGNING.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    for k, v in {"BILLPLZ_API_KEY": KEY, "BILLPLZ_X_SIGNATURE": XS, "BILLPLZ_COLLECTION_ID": "col1", "LICENSE_PRIVATE_KEY": pem, "APP_PUBLIC_URL": "https://laris.test"}.items():
        monkeypatch.setenv(k, v)
    for k in ("BILLPLZ_SANDBOX", "STRIPE_ENABLED", *(x[0] for x in lic.ADDONS.values())):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(clock, "_store", lambda *a: None)  # these tests travel in time: the stored clock never goes back, and later tests share it
    env.bp, env.net, env.mail = Billplz(), on, []
    monkeypatch.setattr(billplz.httpx, "request", env.bp.request)
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, html=None, category=None, **k: env.mail.append((to, subject, text)) or True)
    verified_owner(env)
    return env


def go(e, days):
    """Move the clock forward."""
    e.net.ntp += days * DAY
    e.net.sys = e.net.ntp  # an internet time far from the machine's own is ignored
    clock.reset()
    lic.invalidate()


def post(e, path, **body):
    return e.c.post(f"/api/license/{path}", json=body, headers=e.O)


def buy(e, plan="starter", period="month", **addons):
    return post(e, "checkout", plan=plan, period=period, addons=addons)


def pay(e, n=None):
    """Pay bill n (the newest by default) and let Billplz tell us."""
    bid = f"bill{n or len(e.bp.bills)}"
    e.bp.pay(bid)
    return e.c.post("/webhooks/billplz", data=sign(e.bp.notice(bid)))


def tick(e):
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        tid = c.execute("select tenant_id t from users where id=%s", (e.owner,)).fetchone()["t"]
        return billing.run_renewals(c, tid)


def bill(e):
    return e.c.get("/api/license/billing", headers=e.O).json()


def can_write(e):
    return e.c.post("/api/jobs", json={"title": "Fix the shop sign"}, headers=e.O).status_code != 402


def amount(e, n=None):
    return e.bp.bills[f"bill{n or len(e.bp.bills)}"]["amount"]


def test_prices_match_the_pricing_page():
    src = (Path(__file__).parent.parent / "web/src/Pricing.tsx").read_text(encoding="utf-8")
    line = re.search(r"export const PRICE = .*", src)[0]
    got = {p: {k: int(v) for k, v in re.findall(r"(\w+): (\d+)", re.search(p + r": \{([^}]*)\}", line)[1])} for p in ("month", "year")}
    assert got == lic.PRICE


def test_the_first_payment_opens_the_account_by_itself(shop):
    e = shop
    assert status(e)["read_only"] and not can_write(e)
    url = buy(e, "standard").json()["url"]
    assert buy(e, "standard").json()["url"] == url and len(e.bp.bills) == 1        # pressing Pay again opens the same bill
    assert amount(e) == 18900
    assert e.c.post("/webhooks/billplz", data=sign(e.bp.notice("bill1"))).status_code == 200 and not can_write(e)   # not paid yet
    e.bp.pay("bill1")
    assert e.c.post("/webhooks/billplz", data=sign(e.bp.notice("bill1"), "another-signature-key")).status_code == 400 and not can_write(e)
    assert e.c.post("/webhooks/billplz", data=sign({**e.bp.notice("bill1"), "paid_amount": "100"})).status_code == 200 and not can_write(e)
    for _ in range(2):
        assert pay(e).status_code == 200
    s = status(e)
    assert (s["status"], s["plan"], s["seats"]) == ("active", "standard", 10) and 27 <= s["days_left"] <= 31 and can_write(e)
    assert [m[1].split(" (")[0] for m in e.mail] == ["Payment received, thank you"]
    b = bill(e)
    assert b["subscription"]["next_sen"] == 18900 and b["bills"][0]["status"] == "paid" and re.fullmatch(r"LARIS-\d{4}-\d{5}", b["bills"][0]["no"])


def test_unpaid_goes_overdue_then_halts_and_paying_opens_it_again(shop):
    e = shop
    buy(e)
    pay(e)
    end = status(e)["days_left"] + 1
    e.mail.clear()
    assert tick(e) == 0
    go(e, end - 7.5)
    assert tick(e) == 0 and status(e)["status"] == "active"
    go(e, 1)                                                                         # 6.5 days left: the bill
    assert tick(e) == 1 and tick(e) == 0 and status(e)["status"] == "expiring" and amount(e) == 5900
    go(e, 4)
    assert tick(e) == 1
    go(e, 2)
    assert tick(e) == 1
    go(e, 1)                                                                         # half a day late or so
    assert tick(e) == 1 and status(e)["status"] == "overdue" and can_write(e) and status(e)["halts_at"]
    go(e, 7)
    assert tick(e) == 1 and tick(e) == 0 and status(e)["status"] == "expired" and not can_write(e)
    assert [m[1].split(" (")[0].split(" due")[0] for m in e.mail] == ["Your LARIS bill: RM59.00", "LARIS bill", "LARIS bill", "Your LARIS bill is overdue", "Your LARIS account is paused"]
    assert e.c.get("/api/jobs", headers=e.O).status_code == 200                      # reading still works
    assert len(e.bp.bills) == 2                                                      # one bill for all the reminders
    go(e, 5)
    assert pay(e, 2).status_code == 200 and can_write(e)
    assert status(e)["status"] == "active" and status(e)["days_left"] >= 27          # a full month from today: the halted days are not charged


def test_paying_early_or_late_in_the_grace_keeps_the_same_dates(shop):
    e = shop
    buy(e)
    pay(e)
    first = datetime.fromisoformat(bill(e)["subscription"]["paid_until"])
    go(e, status(e)["days_left"] - 2)
    tick(e)
    pay(e)
    second = datetime.fromisoformat(bill(e)["subscription"]["paid_until"])
    assert 28 <= (second - first).days <= 31
    go(e, (second - datetime.fromtimestamp(e.net.ntp, timezone.utc)).days + 3)
    tick(e)
    assert status(e)["status"] == "overdue"
    pay(e)
    assert 28 <= (datetime.fromisoformat(bill(e)["subscription"]["paid_until"]) - second).days <= 31
    assert e.sql("select count(*) n from plan_bills where status='paid'")[0]["n"] == 3


def test_a_bigger_plan_costs_the_difference_for_the_days_left(shop):
    e = shop
    buy(e)
    pay(e)
    until = bill(e)["subscription"]["paid_until"]
    go(e, 15)
    q = post(e, "quote", plan="standard", period="month").json()
    assert q["kind"] == "change" and 5500 < q["amount_sen"] < 7500                    # RM130 more a month, about half of it left
    assert buy(e, "standard").status_code == 200 and status(e)["plan"] == "starter"  # not before it is paid
    pay(e)
    assert status(e)["plan"] == "standard" and bill(e)["subscription"]["paid_until"] == until
    y = post(e, "quote", plan="standard", period="year").json()
    assert y["kind"] == "change" and y["amount_sen"] == 189000 - y["credit_sen"] and 8500 < y["credit_sen"] < 10500
    assert post(e, "quote", plan="standard", period="month").json()["kind"] == "same" and buy(e, "standard").json()["error"]["code"] == "same_plan"


def test_a_smaller_plan_starts_with_the_next_bill(shop):
    e = shop
    buy(e, "standard")
    pay(e)
    assert "later" in buy(e, "starter").json() and status(e)["plan"] == "standard" and len(e.bp.bills) == 1
    assert bill(e)["subscription"]["next"]["plan"] == "starter"
    go(e, status(e)["days_left"] - 3)
    tick(e)
    assert amount(e) == 5900
    pay(e)
    assert status(e)["plan"] == "starter" and bill(e)["subscription"]["next"] is None


def test_cancelling_keeps_the_paid_time_and_sends_no_more_bills(shop):
    e = shop
    buy(e)
    pay(e)
    go(e, status(e)["days_left"] - 3)
    tick(e)
    e.mail.clear()
    assert post(e, "renewal", on=False).json() == {"renew": False} and e.bp.bills["bill2"]["state"] == "deleted"
    assert tick(e) == 0 and can_write(e)
    go(e, 5)
    assert tick(e) == 0 and e.mail == [] and status(e)["status"] == "expired" and not can_write(e)
    assert buy(e).status_code == 200                                                # changed their mind
    pay(e)
    assert can_write(e) and bill(e)["subscription"]["renew"]


def test_add_ons_are_offered_only_with_a_price_and_raise_the_limits(shop, monkeypatch):
    e = shop
    assert bill(e)["addons"] == {} and buy(e, seats=2).json()["error"]["code"] == "bad_addon"
    monkeypatch.setenv("ADDON_SEAT_RM", "10")
    monkeypatch.setenv("ADDON_STORAGE_RM", "5.50")
    monkeypatch.setenv("ADDON_AI_RM", "not a price")
    assert bill(e)["addons"] == {"seats": {"unit": 1, "month": 1000, "year": 10000}, "storage": {"unit": 1, "month": 550, "year": 5500}}
    assert buy(e, seats=-1).status_code == 422 and buy(e, seats=101).status_code == 422
    before = e.c.get("/api/storage", headers=e.O).json()["limit"]
    buy(e, seats=2, storage=3)
    assert amount(e) == 5900 + 2000 + 1650
    pay(e)
    assert status(e)["seats"] == 5 and before is None and e.c.get("/api/storage", headers=e.O).json()["limit"] == 4 * 1024 ** 3
    monkeypatch.setenv("ADDON_AI_RM", "20")
    buy(e, seats=2, storage=3, ai=1)
    assert 1900 <= amount(e) <= 2000
    pay(e)
    assert e.c.get("/api/ai/usage", headers=e.O).json()["ai"]["limit"] == 1800


def test_who_may_pay(shop, monkeypatch):
    e = shop
    assert e.c.get("/api/license/billing", headers=e.S).status_code == 403
    for p, b in (("quote", {"plan": "pro"}), ("checkout", {"plan": "pro"}), ("renewal", {"on": False}), ("billing/check", {})):
        assert e.c.post(f"/api/license/{p}", json=b, headers=e.S).status_code == 403
    assert post(e, "checkout", plan="enterprise").status_code == 422 and post(e, "checkout", plan="free").status_code == 422
    monkeypatch.setenv("BILLPLZ_SANDBOX", "1")                                      # pretend money buys nothing, except for the LARIS team trying it out
    assert buy(e).json()["error"]["code"] == "payment_off" and bill(e)["available"] is False
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    assert buy(e).status_code == 200
    monkeypatch.delenv("BILLPLZ_API_KEY")
    assert buy(e).json()["error"]["code"] == "payment_off" and e.c.post("/webhooks/billplz", data=sign(e.bp.notice("bill1"))).status_code == 400


def test_coming_back_from_the_bank_asks_billplz(shop):
    e = shop
    assert post(e, "billing/check").json() == {"result": "none"}
    buy(e)
    assert post(e, "billing/check").json() == {"result": "open"}
    e.bp.pay("bill1")                                                                # the notice never came
    assert post(e, "billing/check").json() == {"result": "paid"} and can_write(e)
    loc = e.c.get("/billplz/return/licence?billplz%5Bpaid%5D=true", follow_redirects=False).headers["location"]
    assert loc == "/#/licence?paid=1"


def test_a_key_given_by_hand_is_respected(shop):
    e = shop
    assert e.c.post("/api/license", json={"key": token(plan="starter", seats=3, days=40, now=int(e.net.ntp))}, headers=e.O).status_code == 200
    q = post(e, "quote", plan="starter", period="month").json()
    assert (datetime.fromisoformat(q["covers_from"]) - datetime.fromtimestamp(e.net.ntp, timezone.utc)) > timedelta(days=39)   # its days are used up first
    buy(e)
    pay(e)
    assert status(e)["days_left"] >= 67
    e.sql("update tenants set license_expires_at = license_expires_at + interval '1 year' where id=(select tenant_id from users where id=%s)", (e.owner,))
    go(e, 65)
    assert tick(e) == 0                                                              # a longer key was given: no bill


def test_a_withdrawn_licence_cannot_be_bought_back(shop):
    e = shop
    buy(e)
    pay(e)
    e.sql("insert into license_revocations(license_id, tenant_id, reason) select license_id, id, 'test' from tenants where license_id is not null")
    lic.invalidate()
    assert buy(e, "pro").json()["error"]["code"] == "licence_withdrawn"
    go(e, 26)
    assert tick(e) == 0


@pytest.mark.parametrize("left,lead,want", [(20, 14, None), (14, 14, "bill"), (8, 7, None), (3, 7, "soon"), (1, 7, "last"), (0, 7, "overdue"), (-6.9, 7, "overdue"), (-7, 7, "halted")])
def test_which_reminder(left, lead, want):
    assert billing.stage_of(left, lead) == want


def test_photo_reads_are_bought_once_and_leave_the_plan_alone(shop, monkeypatch):
    e = shop
    assert post(e, "photos", packs=1).json()["error"]["code"] == "photos_off" and bill(e)["photos"] is None   # no price set
    monkeypatch.setenv("PHOTO_PACK_RM", "15")
    buy(e)
    pay(e)
    until, base = bill(e)["subscription"]["paid_until"], e.c.get("/api/ai/usage", headers=e.O).json()["photos"]
    assert bill(e)["photos"] == {"unit": 500, "max": 20, "sen": 1500, "bought": 0}
    buy(e, plan="pro")                                                              # a plan bill waits, bill 2
    url = post(e, "photos", packs=2).json()["url"]
    assert amount(e, 3) == 3000 and post(e, "photos", packs=2).json()["url"] == url and len(e.bp.bills) == 3   # two taps, one bill
    assert e.bp.bills["bill2"]["state"] == "due", "the plan's bill is not taken back"
    assert pay(e, 3).status_code == 200 and pay(e, 3).status_code == 200            # told twice, given once
    now = e.c.get("/api/ai/usage", headers=e.O).json()["photos"]
    assert now["bought"] == 1000 and now["limit"] == base["limit"] + 1000 and "photo reads" in e.mail[-1][1]
    b = bill(e)
    assert b["subscription"]["paid_until"] == until and b["subscription"]["plan"] == "starter" and [x["kind"] for x in b["bills"] if x["status"] == "open"] == ["change"]
    pay(e, 2)
    assert bill(e)["subscription"]["plan"] == "pro" and bill(e)["photos"]["bought"] == 1000
    assert post(e, "photos", packs=0).status_code == 422 and post(e, "photos", packs=21).status_code == 422
    assert e.c.post("/api/license/photos", json={"packs": 1}, headers=e.S).status_code == 403


def test_an_open_photo_bill_does_not_stop_the_renewal_and_check_finds_it(shop, monkeypatch):
    e = shop
    monkeypatch.setenv("PHOTO_PACK_RM", "15")
    buy(e)
    pay(e)
    go(e, 25)
    post(e, "photos", packs=1)
    tick(e)
    assert sorted(x["kind"] for x in bill(e)["bills"] if x["status"] == "open") == ["photos", "renew"]
    e.bp.pay("bill2")                                                               # paid, and the notice never came
    assert post(e, "billing/check").json()["result"] == "paid" and bill(e)["photos"]["bought"] == 500
    go(e, 20)                                                                       # halted
    assert post(e, "photos", packs=1).json()["error"]["code"] == "photos_off"


# ---------------------------------------------------------------- refunds: the rules on /terms
def back(e, n=0, **over):
    """Ask bill n of the list back (0 = the newest) for the amount it offers."""
    b = bill(e)["bills"][n]
    return post(e, "refund", **{"bill": b["no"], "sen": (b["refund"] or {}).get("sen") or 1, "pay_to": "Maybank 5140 1234 5678, Kedai Ali", **over})


def test_the_first_plan_payment_comes_back_within_seven_days(shop, monkeypatch):
    e = shop
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "desk@laris.test")
    buy(e), pay(e)
    assert bill(e)["bills"][0]["refund"]["sen"] == 5900 and bill(e)["bills"][0]["refund"]["state"] == "can"
    assert back(e, sen=5899).json()["error"]["code"] == "refund_changed" and can_write(e)
    assert e.c.post("/api/license/refund", json={"bill": bill(e)["bills"][0]["no"], "sen": 5900, "pay_to": "Maybank 514012345678"}, headers=e.S).status_code == 403
    e.mail.clear()
    r = back(e)
    assert r.status_code == 200 and r.json()["sen"] == 5900
    assert status(e)["status"] == "missing" and not can_write(e) and not bill(e)["subscription"]          # ends at once, no more bills
    assert back(e).status_code == 409 and bill(e)["bills"][0]["refund"]["state"] == "asked"
    assert {m[0] for m in e.mail} == {MAIL, "desk@laris.test"} and "5140" not in str(e.mail)
    buy(e), pay(e)
    assert bill(e)["bills"][0]["refund"] is None                                                   # once for each business


def test_a_monthly_plan_is_not_paid_back_after_seven_days(shop):
    e = shop
    buy(e), pay(e)
    go(e, 6.9)
    assert bill(e)["bills"][0]["refund"]["sen"] == 5900
    go(e, 0.2)
    assert bill(e)["bills"][0]["refund"] is None and back(e).json()["error"]["code"] == "not_refundable" and can_write(e)


def test_a_yearly_plan_pays_back_the_months_not_begun(shop):
    e = shop
    buy(e, "starter", "year"), pay(e)
    assert bill(e)["bills"][0]["refund"]["sen"] == 59000
    go(e, 70)                                                                                       # the third month: RM590 - 3 x RM59, the example on /terms
    assert bill(e)["bills"][0]["refund"]["sen"] == 41300
    assert back(e).status_code == 200
    s = status(e)
    assert s["status"] in ("active", "expiring") and 15 <= s["days_left"] <= 25 and can_write(e)    # to the end of that month
    assert bill(e)["bills"][0]["refund"]["state"] == "asked" and back(e).status_code == 409
    go(e, 30)
    assert not can_write(e) and tick(e) == 0


def test_a_year_has_nothing_left_to_pay_back_from_the_tenth_month(shop):
    e = shop
    buy(e, "starter", "year"), pay(e)
    go(e, 280)
    assert bill(e)["bills"][0]["refund"] is None


def test_unused_photo_reads_come_back_and_used_ones_do_not(shop, monkeypatch):
    from src import ai_quota
    e = shop
    monkeypatch.setenv("PHOTO_PACK_RM", "15")
    tid = e.sql("select tenant_id::text t from users where id=%s", (e.owner,))[0]["t"]

    def left():
        with db.tx("owner", "test", tenant=tid) as c:
            return ai_quota.bought_left(c, tid)
    buy(e), pay(e)
    for _ in range(2):
        assert post(e, "photos", packs=1).status_code == 200 and pay(e).status_code == 200
    assert left() == 1000 and [b["refund"]["sen"] for b in bill(e)["bills"][:2]] == [1500, 1500]
    with db.tx("owner", "test", tenant=tid) as c:
        ai_quota.add_photos(c, tid, -1)                                                            # one read used: it comes off the older pack
    assert [bool(b["refund"]) for b in bill(e)["bills"][:2]] == [True, False]
    assert back(e).status_code == 200 and left() == 499 and can_write(e)
    assert back(e, 1).status_code == 409
    assert post(e, "photos", packs=1).status_code == 200 and pay(e).status_code == 200
    go(e, 7.1)
    assert back(e).status_code == 409 and left() == 999


def test_the_team_pays_a_refund_and_the_bank_account_goes(shop, monkeypatch):
    e = shop
    buy(e), pay(e)
    assert back(e).status_code == 200
    no = bill(e)["bills"][0]["no"]
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "someone@else.test")
    assert e.c.get("/api/license/admin/refunds", headers=e.O).status_code == 404
    assert post(e, f"admin/refunds/{no}/paid", reference="MBB 1").status_code == 404
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    x = e.c.get("/api/license/admin/refunds", headers=e.O).json()
    assert [(b["bill"], b["sen"]) for b in x] == [(no, 5900)] and "5140" in x[0]["pay_to"]
    e.mail.clear()
    assert post(e, f"admin/refunds/{no}/paid", reference="MBB 12345").status_code == 200
    assert post(e, f"admin/refunds/{no}/paid", reference="MBB 12345").status_code == 404 and e.c.get("/api/license/admin/refunds", headers=e.O).json() == []
    assert bill(e)["bills"][0]["refund"]["state"] == "paid" and len(e.mail) == 1
    assert e.sql("select refund_to from plan_bills where refund_sen is not null")[0]["refund_to"] is None
    assert "5140" not in str(e.sql("select * from audit_log"))
