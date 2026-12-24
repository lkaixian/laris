"""Customer deposits through the business's OWN Billplz account: keys, bill, signed notice, Check now, and Stripe paused. Billplz is faked at the HTTP layer."""
import hashlib
import hmac
import json
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from src import billplz
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import pay
from test_deposits import order, pf
from test_rfq import other_tenant

KEY, XS = "api-key-for-tests-1", "x-signature-for-tests-1"


def sign(form, key=XS):
    src = "|".join(sorted((f"{k}{v}" for k, v in form.items()), key=str.lower))
    return {**form, "x_signature": hmac.new(key.encode(), src.encode(), hashlib.sha256).hexdigest()}


class Billplz:
    """What Billplz would answer: collections, making a bill, reading one, deleting one."""
    def __init__(self):
        self.bills, self.calls, self.cols = {}, [], 0

    def request(self, method, url, auth=None, timeout=None, data=None, **kw):
        host, path = url.split("/api", 1)
        self.calls.append((method, host, path, dict(data or {})))
        ok = lambda d: SimpleNamespace(status_code=200, json=lambda: d)  # noqa: E731
        if auth != (KEY, ""):
            return SimpleNamespace(status_code=401, json=lambda: {})
        if path == "/v4/collections":
            self.cols += 1
            return ok({"id": f"col{self.cols}"})
        if path.startswith("/v4/collections/"):
            return ok({"id": path.rsplit("/", 1)[1]})
        if method == "POST":
            bid = f"bill{len(self.bills) + 1}"
            self.bills[bid] = {"id": bid, "url": f"https://www.billplz.test/bills/{bid}", "paid": False, "state": "due", "amount": data["amount"], "paid_amount": 0, "collection_id": data["collection_id"]}
            return ok(self.bills[bid])
        bill = self.bills[path.rsplit("/", 1)[1]]
        if method == "DELETE":
            bill["state"] = "deleted"
            return ok({})
        return ok(bill)

    def pay(self, bid):
        self.bills[bid].update(paid=True, state="paid", paid_amount=self.bills[bid]["amount"])

    def notice(self, bid, **over):
        b = self.bills[bid]
        return {**{k: str(b[k]).lower() if k == "paid" else str(b[k]) for k in ("id", "collection_id", "paid", "state", "amount", "paid_amount", "url")},
                "due_at": "2026-12-30", "email": "", "mobile": "", "name": "CUSTOMER", "paid_at": "2026-12-24 10:00:00 +0800", **over}


@pytest.fixture
def bp(monkeypatch):
    b = Billplz()
    monkeypatch.setenv("SECRET_KEY", "k" * 40)
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    monkeypatch.delenv("STRIPE_ENABLED", raising=False)
    monkeypatch.setattr(billplz.httpx, "request", b.request)
    return b


def connect(e, **over):
    r = e.c.put("/api/settings/billplz", json={"api_key": KEY, "x_signature": XS, "sandbox": True, **over}, headers=e.O)
    assert r.status_code == 200, r.text
    return e.sql("select webhook_key from tenant_billplz where collection_id=%s", (r.json()["collection"],))[0]["webhook_key"]


def notice(e, key, form):
    return e.c.post(f"/webhooks/billplz/{key}", data=form)


def count(e, table):
    return e.sql(f"select count(*) n from {table}")[0]["n"]


def test_the_signature_rule_is_the_documented_one():
    """The worked example on support.billplz.com/api (redirect), with its published key."""
    q = {"billplzid": "zq0tm2wc", "billplzpaid": "true", "billplzpaid_at": "2018-09-27 15:15:09 +0800", "x_signature": "4aab095fe5a39b1d534500988f9a0cb085cd1b6d5bbb55dd4e02ea6fa102b47b"}
    k = "S-s7b4yWpp9h7rrkNM1i3Z_g"
    assert billplz.signed(q, k) and not billplz.signed({**q, "billplzid": "other"}, k) and not billplz.signed(q, "other-key") and not billplz.signed({"a": "1"}, k)


@pytest.mark.parametrize("contact,want", [("a@b.my", {"email": "a@b.my"}), ("012-345 6789", {"mobile": "+60123456789"}), ("tg:5551234", None), ("+44 20 7946 0000", None), ("", None), (None, None)])
def test_who_the_bill_is_for(contact, want):
    assert billplz.payer(contact) == want


def test_keys_are_checked_encrypted_and_never_echoed(env, bp, monkeypatch):
    e = env
    put = lambda who=e.O, **b: e.c.put("/api/settings/billplz", json={"api_key": KEY, "x_signature": XS, "sandbox": True, **b}, headers=who)  # noqa: E731
    assert put(api_key="has spaces in it").json()["error"]["code"] == "bad_key" and put(x_signature=KEY).json()["error"]["code"] == "bad_key"
    assert put(api_key="wrong-key-123").json()["error"]["code"] == "billplz_rejected" and count(e, "tenant_billplz") == 0   # refused by Billplz: nothing kept
    assert put(who=e.S).status_code == 403 and e.c.get("/api/settings/billplz", headers=e.S).status_code == 403
    connect(e)
    assert bp.calls[-1][1] == "https://www.billplz-sandbox.com"
    seen = e.c.get("/api/settings/billplz", headers=e.O)
    assert seen.json()["configured"] and seen.json()["sandbox"] and KEY not in seen.text and XS not in seen.text
    row = e.sql("select secret_enc, xsign_enc from tenant_billplz")[0]
    assert KEY not in row["secret_enc"] and XS not in row["xsign_enc"]
    connect(e)
    assert bp.cols == 1                                                                                  # saving again keeps the same collection
    connect(e, sandbox=False)
    assert bp.cols == 2 and bp.calls[-1][1] == "https://www.billplz.com"                                 # live is another account
    monkeypatch.setenv("APP_PUBLIC_URL", "http://localhost:8000")
    assert put().json()["error"]["code"] == "https_needed"


def test_the_bill_is_sent_and_the_signed_notice_records_it_once(env, bp):
    e = env
    key, j = connect(e), order(e)
    e.sql("update users set email='boss@shop.test', email_verified_at=now() where id=%s", (e.owner,))
    pf(e, j)
    li = e.sql("select * from deposit_links")[0]
    made = next(c[3] for c in bp.calls if c[2] == "/v3/bills")
    assert li["provider"] == "billplz" and made["amount"] == int(li["amount"] * 100) and li["url"] in e.svc.docs[0][3]
    assert made["email"] == "boss@shop.test" and made["callback_url"] == f"https://shop.test/webhooks/billplz/{key}"   # a Telegram customer has no email: the shop's own is used
    e.c.post(f"/api/jobs/{j}/deposit-link", headers=e.O)
    assert count(e, "deposit_links") == 1                                                                # the open bill is used again
    bid = li["session_id"]
    assert notice(e, key, sign(bp.notice(bid))).status_code == 200 and count(e, "payments") == 0         # signed, but not paid
    bp.pay(bid)
    form = bp.notice(bid)
    assert notice(e, key, sign(form, "wrong-signature-key")).status_code == 400 and count(e, "payments") == 0
    assert notice(e, key, {**sign(form), "paid_amount": "1"}).status_code == 400
    assert notice(e, "k" * 24, sign(form)).status_code == 400
    assert e.c.get("/api/settings/billplz", headers=e.O).json()["notice_bad_at"]                          # the owner can see that a notice was refused
    assert notice(e, key, sign({**form, "paid_amount": "100"})).status_code == 200 and count(e, "payments") == 0   # another amount
    docs = len(e.svc.docs)
    for _ in range(2):                                                                                   # Billplz sends it again: nothing doubles
        assert notice(e, key, sign(form)).status_code == 200
    p = e.sql("select amount, method, purpose, reference from payments")
    assert p == [{"amount": li["amount"], "method": "transfer", "purpose": "deposit", "reference": bid}]
    assert len(e.svc.docs) == docs + 1 and "Receipt" in e.svc.docs[-1][3]
    assert e.c.get(f"/api/jobs/{j}/chain", headers=e.O).json()["deposit_link"]["status"] == "paid"


def test_a_business_cannot_vouch_for_another_business_s_bill(env, bp):
    e = env
    connect(e)
    pf(e, order(e, tg="cust@shop.test"))
    bid = e.sql("select session_id from deposit_links")[0]["session_id"]
    bp.pay(bid)
    other = other_tenant(e)
    from src import tgbots
    e.sql("insert into tenant_billplz(tenant_id, secret_enc, xsign_enc, collection_id, sandbox, webhook_key) values (%s,%s,%s,'c',true,%s)",
          (e.sql("select tenant_id t from users where id=%s", (other["X-User"],))[0]["t"], tgbots.encrypt(KEY), tgbots.encrypt(XS), "o" * 24))
    assert notice(e, "o" * 24, sign(bp.notice(bid))).status_code == 200
    assert count(e, "payments") == 0


def test_check_now_asks_billplz(env, bp):
    e = env
    connect(e)
    j = order(e, tg="cust@shop.test")
    pf(e, j)
    assert e.c.post(f"/api/jobs/{j}/deposit/check", headers=e.O).json()["link"]["status"] == "open"
    bp.pay("bill1")
    for _ in range(2):
        assert e.c.post(f"/api/jobs/{j}/deposit/check", headers=e.O).json()["link"]["status"] == "paid"
    assert count(e, "payments") == 1


def test_a_deposit_paid_another_way_takes_the_bill_back(env, bp):
    e = env
    connect(e)
    j = order(e, tg="cust@shop.test")
    d = pf(e, j)
    assert next(c[3] for c in bp.calls if c[2] == "/v3/bills")["email"] == "cust@shop.test"
    assert pay(e, j, d["extra"]["deposit_amount"]).status_code == 201                                     # paid by QR instead
    assert bp.bills["bill1"]["state"] == "deleted" and e.sql("select status from deposit_links")[0]["status"] == "expired"


def test_voiding_or_disconnecting_takes_the_bill_back(env, bp):
    e = env
    connect(e)
    j = order(e, tg="cust@shop.test")
    d = pf(e, j)
    assert e.c.post(f"/api/deal-docs/{d['id']}/void", json={"reason": "wrong amount"}, headers=e.O).status_code == 200
    assert bp.bills["bill1"]["state"] == "deleted"
    pf(e, j)
    assert e.c.delete("/api/settings/billplz", headers=e.O).json() == {"configured": False}
    assert bp.bills["bill2"]["state"] == "deleted" and count(e, "tenant_billplz") == 0


def test_no_contact_at_all_still_issues_the_proforma(env, bp):
    e = env
    connect(e)
    e.sql("update users set email=null, email_verified_at=null where tenant_id=(select tenant_id from users where id=%s)", (e.owner,))
    j = order(e)
    pf(e, j)
    assert count(e, "deposit_links") == 0
    assert e.c.post(f"/api/jobs/{j}/deposit-link", headers=e.O).json()["error"]["code"] == "payer_contact_needed"


def test_stripe_is_paused(env, bp):
    e = env
    r = e.c.put("/api/settings/stripe", json={"secret_key": "sk_test_abc123def456"}, headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "stripe_paused"
    assert e.c.get("/api/settings/stripe", headers=e.O).json() == {"configured": False, "paused": True}
    j = order(e)
    pf(e, j)
    assert e.c.get(f"/api/jobs/{j}/chain", headers=e.O).json()["online_pay"] is False
    assert e.c.post(f"/api/jobs/{j}/deposit-link", headers=e.O).json()["error"]["code"] == "online_pay_off"


def test_the_payer_s_return_page_records_nothing(env, bp):
    e = env
    go = lambda q: e.c.get("/billplz/return" + q, follow_redirects=False).headers["location"]  # noqa: E731
    assert go("?billplz%5Bid%5D=bill1&billplz%5Bpaid%5D=true") == "/#/paid" and go("?billplz%5Bpaid%5D=false") == "/#/paid?cancelled=1" == go("")
    assert count(e, "payments") == 0
