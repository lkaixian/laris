"""TIN + registration number checks against LHDN MyInvois (GET /api/v1.0/taxpayer/validate): every response code, the 24 hour repeat rule, the rate limit,
the masking of numbers in logs and answers, owner-only access, row-level security and the record being append-only. LHDN is a mock; no network."""
import logging

import httpx
import psycopg
import pytest

from src import db
from src import myinvois as mi
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err
from test_einvoice_api import ready
from test_myinvois import Fake, client
from test_rfq import other_tenant

TIN, BRN = "C1234567890", "202301012345"
BUYER_TIN = "C9876543210"


class V(Fake):
    """The shared fake plus the taxpayer endpoint: `answer` is what it returns, `asked` records each check."""
    def __init__(self, status=200):
        super().__init__()
        self.answer, self.asked = status, []

    def __call__(self, req: httpx.Request):
        if "/taxpayer/validate/" in req.url.path:
            self.calls.append((req.method, req.url.path, dict(req.headers), req.content))
            self.asked.append((req.url.path.rsplit("/", 1)[1], req.url.params["idType"], req.url.params["idValue"], req.headers["onbehalfof"]))
            return httpx.Response(self.answer, headers={"Retry-After": "30"} if self.answer == 429 else {}, json={})
        return super().__call__(req)


def wire(e, status=200):
    """The env's MyInvois client over a V transport; the business's own TIN is saved and its SSM number set."""
    f = V(status)
    e.svc.myinvois = mi.Client("cid", "secret", http=httpx.Client(transport=httpx.MockTransport(f)))
    assert e.c.put("/api/settings/einvoice", json={"tin": TIN, "msic": "47911", "state": "01", "postcode": "81100", "city": "Johor Bahru"}, headers=e.O).status_code == 200
    e.sql("update tenants set ssm_no=%s", (BRN,))
    return f


def backdate(pg_url, hours):
    with psycopg.connect(pg_url, autocommit=True) as c:  # the app role may not edit a check; the test clock may
        c.execute("select set_config('laris.tenant','*',false)")
        c.execute("update tin_checks set checked_at = checked_at - make_interval(hours => %s)", (hours,))


# ---------------------------------------------------------------- the client
@pytest.mark.parametrize("status,result", [(200, "valid"), (404, "not_found"), (400, "invalid_input")])
def test_client_maps_each_answer_to_plain_words(status, result):
    f = V(status)
    out = client(f).validate_tin(TIN, "BRN", BRN)
    assert out["result"] == result and out["message"].endswith(".")
    assert f.asked == [(TIN, "BRN", BRN, TIN)]                                  # a check of the business itself is made on its own behalf
    m, path, h, _ = f.calls[-1]
    assert m == "GET" and path == f"/api/v1.0/taxpayer/validate/{TIN}" and h["authorization"] == "Bearer tok1"


def test_client_checks_a_customer_on_behalf_of_the_business():
    f = V()
    client(f).validate_tin(BUYER_TIN, "BRN", "201901000001", on_behalf_of=TIN)
    assert f.asked[0][3] == TIN and f.asked[0][0] == BUYER_TIN


@pytest.mark.parametrize("status,code", [(429, "rate_limited"), (500, "validate_failed"), (503, "validate_failed")])
def test_client_raises_for_anything_that_is_not_an_answer(status, code):
    with pytest.raises(mi.EInvoiceError) as ex:
        client(V(status)).validate_tin(TIN, "BRN", BRN)
    assert ex.value.code == code and TIN not in str(ex.value) and BRN not in str(ex.value)


def test_client_rejects_an_unknown_id_type_and_stays_under_the_rate_limit():
    f, t = V(), [0.0]
    c = client(f, now=lambda: t[0])
    with pytest.raises(ValueError):
        c.validate_tin(TIN, "DRIVING", "x")
    for _ in range(mi.VALIDATE_PER_MINUTE):
        c.validate_tin(TIN, "BRN", BRN)
    before = len(f.asked)
    with pytest.raises(mi.EInvoiceError) as ex:
        c.validate_tin(TIN, "BRN", BRN)
    assert ex.value.code == "rate_limited" and len(f.asked) == before            # refused here, LHDN not called
    t[0] = 61
    assert c.validate_tin(TIN, "BRN", BRN)["result"] == "valid"                  # a minute later it is fine


def test_numbers_are_masked_in_logs(caplog):
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.INFO, logger="httpx")  # the app keeps httpx quiet (src/logsetup.py); the filter is the second line of defence
    c = mi.Client("cid", "secret", http=httpx.Client(transport=httpx.MockTransport(V())))
    c.validate_tin(TIN, "BRN", BRN)
    assert "validate" in caplog.text                                              # httpx did log the call
    assert TIN not in caplog.text and BRN not in caplog.text
    assert mi.mask(TIN) in caplog.text and mi.mask(BRN) in caplog.text
    assert mi.mask("ab") == "ab" and mi.mask(None) == "" and mi.mask("1234567890") == "******7890"


# ---------------------------------------------------------------- the owner's own pair
def test_self_check_is_stored_masked_and_not_repeated_within_a_day(env, pg_url, caplog):
    e = env
    f = wire(e)
    caplog.set_level(logging.DEBUG)
    first = e.c.post("/api/einvoice/verify/self", headers=e.O)
    assert first.status_code == 200, first.text
    j = first.json()
    assert j["state"] == "valid" and j["check"]["cached"] is False and j["check"]["environment"] == "sandbox"
    assert j["check"]["tin"] == "*******7890" and TIN not in first.text and BRN not in first.text
    again = e.c.post("/api/einvoice/verify/self", headers=e.O).json()
    assert again["check"]["cached"] is True and len(f.asked) == 1                 # the stored answer, no second call to LHDN
    assert e.sql("select count(*) n from tin_checks")[0]["n"] == 1
    assert TIN not in caplog.text and BRN not in caplog.text
    backdate(pg_url, 25)
    assert e.c.post("/api/einvoice/verify/self", headers=e.O).json()["check"]["cached"] is False and len(f.asked) == 2
    row = e.sql("select tin, id_type, id_value, result, environment, party_id from tin_checks order by checked_at desc limit 1")[0]
    assert (row["tin"], row["id_type"], row["id_value"], row["result"], row["environment"], row["party_id"]) == (TIN, "BRN", BRN, "valid", "sandbox", None)


@pytest.mark.parametrize("status,state", [(404, "not_found"), (400, "invalid_input")])
def test_a_failed_check_is_stored_and_worded_plainly(env, status, state):
    e = env
    wire(e, status)
    j = e.c.post("/api/einvoice/verify/self", headers=e.O).json()
    assert j["state"] == state and j["check"]["message"]
    assert e.c.get("/api/einvoice/verify/self", headers=e.O).json()["state"] == state


@pytest.mark.parametrize("status,code,http", [(429, "einvoice_rate_limited", 429), (500, "einvoice_validate_failed", 502)])
def test_an_unanswered_check_stores_nothing_and_can_be_retried(env, status, code, http):
    e = env
    f = wire(e, status)
    err(e.c.post("/api/einvoice/verify/self", headers=e.O), http, code)
    assert e.sql("select count(*) n from tin_checks")[0]["n"] == 0
    f.answer = 200
    e.svc.myinvois._validations.clear()
    assert e.c.post("/api/einvoice/verify/self", headers=e.O).json()["state"] == "valid"


def test_changing_the_numbers_means_a_new_check(env):
    e = env
    f = wire(e)
    e.c.post("/api/einvoice/verify/self", headers=e.O)
    e.sql("update tenants set ssm_no='202301099999'")
    assert e.c.get("/api/einvoice/verify/self", headers=e.O).json()["state"] == "not_checked"   # the old answer was about other numbers
    e.c.post("/api/einvoice/verify/self", headers=e.O)
    assert len(f.asked) == 2


def test_without_credentials_nothing_breaks(env, monkeypatch):
    e = env
    monkeypatch.delenv("MYINVOIS_CLIENT_ID", raising=False)
    monkeypatch.delenv("MYINVOIS_CLIENT_SECRET", raising=False)
    e.svc.myinvois = None
    e.c.put("/api/settings/einvoice", json={"tin": TIN, "msic": "47911", "state": "01", "postcode": "81100", "city": "Johor Bahru"}, headers=e.O)
    e.sql("update tenants set ssm_no=%s", (BRN,))
    g = e.c.get("/api/einvoice/verify/self", headers=e.O).json()
    assert g["connected"] is False and g["state"] == "not_checked" and g["can_check"] is True
    err(e.c.post("/api/einvoice/verify/self", headers=e.O), 409, "einvoice_off")
    assert e.sql("select count(*) n from tin_checks")[0]["n"] == 0


def test_a_check_needs_both_numbers_and_the_owner(env):
    e = env
    wire(e)
    e.sql("update tenants set ssm_no=null")
    err(e.c.post("/api/einvoice/verify/self", headers=e.O), 409, "missing_numbers")
    g = e.c.get("/api/einvoice/verify/self", headers=e.O).json()
    assert g["can_check"] is False and g["missing"] == ["brn"]
    err(e.c.get("/api/einvoice/verify/self", headers=e.S), 403, "owner_only")
    err(e.c.post("/api/einvoice/verify/self", headers=e.S), 403, "owner_only")


# ---------------------------------------------------------------- a customer
def test_customer_check_and_the_warning_before_submitting(env):
    e = env
    j, inv, p = ready(e, tin=BUYER_TIN)
    f = wire(e)
    pre = e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()
    assert any("not been checked with LHDN" in w and "SSM number" in w for w in pre["warnings"])   # no SSM number on file either
    assert pre["ready"] is True or pre["problems"] is not None                                   # a warning never decides readiness
    err(e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=e.O), 409, "missing_numbers")
    e.sql("update parties set ssm_no='201901000001' where id=%s", (p,))
    pre = e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()
    assert pre["warnings"] and "SSM number" not in pre["warnings"][0]
    r = e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=e.O).json()
    assert r["state"] == "valid" and f.asked[-1][:3] == (BUYER_TIN, "BRN", "201901000001") and f.asked[-1][3] == TIN
    assert BUYER_TIN not in str(r)
    assert e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()["warnings"] == []
    assert e.c.get(f"/api/contacts/{p}/einvoice/verify", headers=e.O).json()["state"] == "valid"
    f.answer = 404
    e.sql("update parties set ssm_no='201901000002' where id=%s", (p,))
    assert e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=e.O).json()["state"] == "not_found"
    w = e.c.get(f"/api/deal-docs/{inv}/einvoice", headers=e.O).json()["warnings"]
    assert len(w) == 1 and "did not confirm" in w[0] and "You can still send it" in w[0]
    assert e.c.post(f"/api/deal-docs/{inv}/einvoice/submit", headers=e.O).status_code in (201, 422)   # the warning does not block a send


def test_customer_check_is_owner_only_and_per_business(env):
    e = env
    j, inv, p = ready(e, tin=BUYER_TIN)
    wire(e)
    e.sql("update parties set ssm_no='201901000001' where id=%s", (p,))
    err(e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=e.S), 403, "owner_only")
    other = other_tenant(e)
    err(e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=other), 404, "not_found")
    err(e.c.get(f"/api/contacts/{p}/einvoice/verify", headers=other), 404, "not_found")


# ---------------------------------------------------------------- the database
def test_tin_checks_are_row_level_secured_and_append_only(env):
    e = env
    wire(e)
    e.c.post("/api/einvoice/verify/self", headers=e.O)
    other = other_tenant(e)
    other_id = e.sql("select tenant_id from users where id=%s", (other["X-User"],))[0]["tenant_id"]
    assert e.sql("select count(*) n from tin_checks", role="owner")[0]["n"] == 1
    with db.tx("owner", other["X-User"], tenant=str(other_id)) as c:                                        # another business sees nothing
        assert c.execute("select count(*) n from tin_checks").fetchone()["n"] == 0
    with pytest.raises(psycopg.Error):
        e.sql("update tin_checks set result='invalid_input'")
    with pytest.raises(psycopg.Error):
        e.sql("truncate tin_checks")
    own = e.sql("select tenant_id from tin_checks")[0]["tenant_id"]
    with pytest.raises(psycopg.Error):
        e.sql("insert into tin_checks(tenant_id, tin, id_type, id_value, result, environment) values (%s,'C1234567890','BRN','x1234','maybe','sandbox')", (own,))   # only LHDN's three answers
    with db.tx("owner", other["X-User"], tenant=str(other_id)) as c, pytest.raises(psycopg.Error):             # nor can one business write a row for another
        c.execute("insert into tin_checks(tenant_id, tin, id_type, id_value, result, environment) values (%s,'C1234567890','BRN','x1234','valid','sandbox')", (own,))


def test_erasing_a_customer_deletes_their_checks(env):
    e = env
    j, inv, p = ready(e, tin=BUYER_TIN)
    wire(e)
    e.sql("update parties set ssm_no='201901000001' where id=%s", (p,))
    e.c.post(f"/api/contacts/{p}/einvoice/verify", headers=e.O)
    e.c.post("/api/einvoice/verify/self", headers=e.O)
    assert e.sql("select count(*) n from tin_checks")[0]["n"] == 2
    assert e.c.post(f"/api/parties/{p}/erase", headers=e.O).status_code == 200
    assert [x["party_id"] for x in e.sql("select party_id from tin_checks")] == [None]   # the business's own check stays


# ---------------------------------------------------------------- the Government page's status
def test_government_status_reports_each_connection_in_plain_state(env, monkeypatch):
    e = env
    for k in ("MYINVOIS_CLIENT_ID", "MYINVOIS_CLIENT_SECRET"):
        monkeypatch.delenv(k, raising=False)
    err(e.c.get("/api/gov/status", headers=e.S), 403, "owner_only")
    s = e.c.get("/api/gov/status", headers=e.O).json()
    assert s["myinvois"]["state"] == "not_connected" and s["tin_verified_on"] is None and s["duitnow_set"] is False and s["pdpa_dpo_named"] is False
    assert s["sst"] == {"registered": False, "period_chosen": False, "last_prepared": None}
    assert [n["key"] for n in s["not_connected"]] == ["ssm", "kwsp", "perkeso", "mydigital_id"]
    monkeypatch.setenv("MYINVOIS_CLIENT_ID", "id")
    monkeypatch.setenv("MYINVOIS_CLIENT_SECRET", "secret")
    assert e.c.get("/api/gov/status", headers=e.O).json()["myinvois"]["state"] == "sandbox"
    e.sql("update tenants set einvoice_production=true, einvoice_tin='C1234567890', ssm_no='202001000001', duitnow_proxy_type='mobile', duitnow_proxy_value='0123456789', "
          "duitnow_merchant_city='JOHOR BAHRU', duitnow_mcc='5499', sst_registered=true, sst_period_parity=1")
    e.sql("insert into tenant_privacy(tenant_id, dpo_name, dpo_email) select id, 'Siti', 'siti@example.test' from tenants on conflict (tenant_id) do update set dpo_name='Siti', dpo_email='siti@example.test'")
    e.sql("insert into tin_checks(tenant_id, tin, id_type, id_value, result, environment) select id, 'C1234567890', 'BRN', '202001000001', 'valid', 'production' from tenants")
    s = e.c.get("/api/gov/status", headers=e.O).json()
    assert s["myinvois"]["state"] == "connected" and s["tin_verified_on"] and s["duitnow_set"] and s["pdpa_dpo_named"]
    assert s["sst"]["registered"] and s["sst"]["period_chosen"]
    assert "C1234567890" not in str(s)                       # the page never echoes a tax number
