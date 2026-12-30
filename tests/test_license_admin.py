"""Issuing licences from the web page (docs/licensing.md "Issuing from the web page"): the browser signs, the server verifies. No network."""
import base64
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src import license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import KEY, MAIL, PUB, activate, fresh, on, script, status, token, verified_owner  # noqa: F401
from test_rfq import other_tenant

ISSUER = "issuer@laris.test"
A = "/api/license/admin"
OTHER = Ed25519PrivateKey.generate()
OTHER_PUB = base64.b64encode(OTHER.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


@pytest.fixture
def admin(env, monkeypatch):
    """The platform admin: an owner of ANOTHER tenant whose verified email is LICENSE_ISSUER_EMAIL. env.O is the customer (MAIL)."""
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", ISSUER)
    verified_owner(env)
    h = other_tenant(env)
    env.sql("update users set email=%s, email_verified_at=now() where id=%s", (ISSUER.upper(), h["X-User"]))  # case-insensitive
    return h


def ask(e, plan="standard", seats=10):
    r = e.c.post("/api/license/request", json={"plan": plan, "seats": seats}, headers=e.O)
    assert r.status_code == 202
    return r.json()["id"]


def test_everyone_but_the_admin_gets_404(env, on, admin):
    e = env
    paths = [("get", f"{A}/config", None), ("get", f"{A}/requests", None), ("post", f"{A}/public-key", {"public_key": PUB}),
             ("post", f"{A}/issue", {"request_id": "x", "token": "y"})]
    assert [e.c.get("/api/me", headers=h).json().get("desk") for h in (e.S, e.O, admin)] == [None, None, True]  # the website asks for these pages only then
    for who in (e.S, e.O):  # staff, and an owner whose email is not the issuer's
        for m, path, body in paths:
            r = getattr(e.c, m)(path, headers=who, **({"json": body} if body else {}))
            assert r.status_code == 404, (path, who)
    assert e.c.get(f"{A}/config", headers=admin).status_code == 200


def test_public_key_from_the_page(env, admin, monkeypatch):
    e = env
    assert e.c.get(f"{A}/config", headers=admin).json().items() >= {"public_key": None, "source": None, "enforced": False}.items()
    assert e.c.post(f"{A}/public-key", json={"public_key": "nope"}, headers=admin).status_code == 422
    assert e.c.post(f"{A}/public-key", json={"public_key": base64.b64encode(b"short").decode()}, headers=admin).json()["error"]["code"] == "bad_key"
    r = e.c.post(f"{A}/public-key", json={"public_key": PUB}, headers=admin)
    assert r.status_code == 200 and r.json() == {"public_key": PUB, "source": "dashboard", "enforced": True}
    assert lic.configured() and e.sql("select public_key from license_config") == [{"public_key": PUB}]
    audit = e.sql("select after from audit_log where entity='license_config'")
    assert len(audit) == 1 and PUB not in json.dumps(audit) and len(audit[0]["after"]["fingerprint"]) == 12
    # a stored licence signed under the old key: replacing the key needs confirm
    verified_owner(e)
    assert activate(e, token()).status_code == 200
    r = e.c.post(f"{A}/public-key", json={"public_key": OTHER_PUB}, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "would_invalidate" and r.json()["error"]["licences"] == 1
    assert lic.raw_key() == PUB
    assert e.c.post(f"{A}/public-key", json={"public_key": PUB}, headers=admin).status_code == 200  # same key: nothing to invalidate
    assert e.c.post(f"{A}/public-key", json={"public_key": OTHER_PUB, "confirm": True}, headers=admin).status_code == 200
    assert status(e)["status"] == "invalid"
    # the environment wins and cannot be changed from the page
    monkeypatch.setenv("LICENSE_PUBLIC_KEY", PUB)
    assert e.c.get(f"{A}/config", headers=admin).json()["source"] == "environment"
    r = e.c.post(f"{A}/public-key", json={"public_key": OTHER_PUB}, headers=admin)
    assert r.status_code == 409 and r.json()["error"]["code"] == "key_from_environment"


def test_issue_offer_accept(env, on, admin):
    e = env
    rid = ask(e, "standard", 10)
    rows = e.c.get(f"{A}/requests", headers=admin).json()
    assert [(q["id"], q["org"] is not None, q["email"], q["plan"], q["seats"], q["status"], q["offer_expires_at"]) for q in rows] == [(rid, True, MAIL, "standard", 10, "pending", None)]
    assert status(e)["offer"] is None
    tok = token(seats=5)  # fewer seats than asked is fine
    r = e.c.post(f"{A}/issue", json={"request_id": rid, "token": tok}, headers=admin)
    assert r.status_code == 200 and r.json() == {"ok": True, "emailed": True}
    mail = [m for m in e.svc.outbox if m[4] == "license"]
    assert len(mail) == 1 and mail[0][0] == MAIL and tok in mail[0][2]
    q = e.c.get(f"{A}/requests", headers=admin).json()[0]
    assert q["status"] == "issued" and q["offer_expires_at"]
    assert e.sql("select count(*) n from audit_log where event like 'license issued%%'")[0]["n"] == 1
    assert tok not in json.dumps(e.sql("select after from audit_log"), default=str)
    # the customer sees an offer (never the token); staff and the other tenant see nothing
    s = e.c.get("/api/license", headers=e.O)
    assert s.json()["offer"]["plan"] == "standard" and s.json()["offer"]["seats"] == 5 and tok not in s.text
    assert e.c.get("/api/license", headers=e.S).json()["offer"] is None
    assert e.c.get("/api/license", headers=admin).json()["offer"] is None
    assert e.c.post("/api/license/accept-offer", headers=admin).json()["error"]["code"] == "no_offer"
    assert e.c.post("/api/license/accept-offer", headers=e.S).status_code == 403
    r = e.c.post("/api/license/accept-offer", headers=e.O)
    assert r.status_code == 200 and r.json()["status"] == "active" and r.json()["seats"] == 5
    assert status(e)["offer"] is None
    assert e.c.post("/api/license/accept-offer", headers=e.O).json()["error"]["code"] == "no_offer"


def test_issue_refuses_a_token_that_does_not_match(env, on, admin):
    e = env
    rid = ask(e, "standard", 10)
    bad = {"email": token(email="someone@else.test"), "seats": token(seats=11), "plan": token(plan="pro"), "other key": token(key=OTHER),
           "custom plan": token(plan="gold")}
    for why, tok in bad.items():
        r = e.c.post(f"{A}/issue", json={"request_id": rid, "token": tok}, headers=admin)
        assert r.status_code == 422, why
    assert [e.c.post(f"{A}/issue", json={"request_id": rid, "token": bad[k]}, headers=admin).json()["error"]["code"] for k in ("email", "seats", "plan")] == ["token_mismatch"] * 3
    head, body, sig = token().split(".")
    flip = lic._b64(bytes([lic._unb64(sig)[0] ^ 1]) + lic._unb64(sig)[1:])
    assert e.c.post(f"{A}/issue", json={"request_id": rid, "token": f"{head}.{body}.{flip}"}, headers=admin).json()["error"]["code"] == "invalid_license"
    assert e.c.post(f"{A}/issue", json={"request_id": "not-a-uuid", "token": token()}, headers=admin).status_code == 404
    assert e.sql("select status from license_requests") == [{"status": "new"}]
    assert status(e)["offer"] is None


def test_seat_check_still_applies_to_an_offer(env, on, admin):
    e = env
    assert e.sql("select count(*) n from users where tenant_id=(select tenant_id from users where id=%s) and active", (e.owner,))[0]["n"] >= 2
    rid = ask(e, "starter", 1)
    assert e.c.post(f"{A}/issue", json={"request_id": rid, "token": token(plan="starter", seats=1)}, headers=admin).status_code == 200
    r = e.c.post("/api/license/accept-offer", headers=e.O)
    assert r.status_code == 409 and r.json()["error"]["code"] == "too_many_users"
    assert status(e)["status"] == "missing" and status(e)["offer"] is not None


def test_offer_needs_the_owners_verified_email(env, on, admin):
    e = env
    rid = ask(e)
    assert e.c.post(f"{A}/issue", json={"request_id": rid, "token": token()}, headers=admin).status_code == 200
    e.sql("update users set email_verified_at = null where id=%s", (e.owner,))
    assert status(e)["offer"] is None and e.c.post("/api/license/accept-offer", headers=e.O).status_code == 404


def test_interop_vector_with_the_issuer_script_key(env, admin, tmp_path):
    """The browser must produce exactly this: payload JSON with sorted keys and no spaces, ed25519 over those bytes, base64url without padding."""
    e = env
    pub = script.keygen(tmp_path / "k.pem")  # the helper the CLI uses
    priv = script.load_private(tmp_path / "k.pem")
    assert e.c.post(f"{A}/public-key", json={"public_key": pub}, headers=admin).json()["source"] == "dashboard"
    rid = ask(e, "pro", 25)
    payload = {"v": 1, "lid": "0b0f6f06-8d0b-4a39-9d0e-5d4e2a8a7c11", "email": MAIL, "org": "Shop", "plan": "pro", "seats": 25,
               "issued_at": 1800000000, "expires_at": 1831536000}
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
    assert body == (b'{"email":"owner@shop.test","expires_at":1831536000,"issued_at":1800000000,"lid":"0b0f6f06-8d0b-4a39-9d0e-5d4e2a8a7c11",'
                    b'"org":"Shop","plan":"pro","seats":25,"v":1}')
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()
    tok = f"LARIS1.{b64(body)}.{b64(priv.sign(body))}"
    r = e.c.post(f"{A}/issue", json={"request_id": rid, "token": tok}, headers=admin)
    assert r.status_code == 200, r.text
    assert tok == lic.sign(priv, MAIL, "pro", 25, 365, "Shop", now=1800000000, lid=payload["lid"])  # ed25519 is deterministic: byte for byte the CLI token


def test_licence_desk_lists_gives_revokes_and_restores(env, on, monkeypatch):
    e = env
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    verified_owner(e)
    base = "/api/license/admin/licences"
    assert e.c.get(base, headers=e.S).status_code == 404
    rows = e.c.get(base, headers=e.O).json()
    mine = next(x for x in rows if x["email"] == MAIL)
    assert mine["status"] == "none" and len(rows) >= 1
    assert e.c.post(f"{base}/{mine['id']}/revoke", json={"reason": "x"}, headers=e.O).status_code == 409
    q = e.c.post(f"{base}/{mine['id']}/request", json={"plan": "pro", "seats": 25}, headers=e.O).json()
    tok = token(plan="pro", seats=25)
    assert e.c.post("/api/license/admin/issue", json={"request_id": q["id"], "token": tok}, headers=e.O).status_code == 200
    assert activate(e, tok).status_code == 200 and status(e)["status"] == "active"
    assert e.c.post(f"{base}/{mine['id']}/revoke", json={"reason": "refunded"}, headers=e.O).status_code == 200
    assert status(e)["status"] == "invalid" and status(e)["offer"] is None
    assert activate(e, tok).status_code >= 400
    assert next(x for x in e.c.get(base, headers=e.O).json() if x["id"] == mine["id"])["status"] == "revoked"
    assert e.c.post(f"{base}/{mine['id']}/restore", headers=e.O).status_code == 200 and status(e)["status"] == "active"


def test_an_enterprise_key_is_sent_for_their_own_server_and_can_be_withdrawn(env, on, monkeypatch):
    e, base, mails = env, "/api/license/admin/licences", []
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    verified_owner(e)
    e.svc.mail = lambda to, subject, text, html=None, **kw: mails.append((to, text)) or True
    row = lambda: next(x for x in e.c.get(base, headers=e.O).json() if x["email"] == MAIL)  # noqa: E731
    assert row()["sent_plan"] is None
    q = e.c.post(f"{base}/{row()['id']}/request", json={"plan": "enterprise", "seats": 100}, headers=e.O).json()
    tok = token(plan="enterprise", seats=100)
    assert e.c.post(f"{A}/issue", json={"request_id": q["id"], "token": tok}, headers=e.O).json()["emailed"]
    to, text = mails[-1]
    assert to == MAIL and PUB in text and tok in text and "your own server" in text  # their setup asks for both keys
    assert status(e)["offer"] is None and row()["status"] == "none" and row()["sent_plan"] == {"name": "Enterprise", "own_server": True}  # not used on this website, and still in sight
    assert e.c.post(f"{base}/{row()['id']}/revoke", json={"reason": "refunded"}, headers=e.O).status_code == 200
    assert row()["sent_plan"] is None and activate(e, tok).status_code >= 400


CUSTOM = {"name": "Kedai Khas", "color": "teal", "ai_month": 0, "photos_month": None, "quotes_month": 1, "storage_mb": 2048, "off": ["jobs", "stock"], "own_server": False}


def test_a_custom_licence_has_its_own_name_limits_and_parts_and_no_end(env, on, monkeypatch):
    e, base = env, "/api/license/admin/licences"
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    verified_owner(e)
    mine = next(x for x in e.c.get(base, headers=e.O).json() if x["email"] == MAIL)
    q = e.c.post(f"{base}/{mine['id']}/request", json={"plan": "custom", "seats": 40}, headers=e.O).json()
    assert q["id"] not in [x["id"] for x in e.c.get(f"{A}/requests", headers=e.O).json()]  # half made: nothing to issue from the list of requests
    tok = lic.sign(KEY, MAIL, "custom", 40, 0, "Shop", expires_at=lic.MAX_TS, custom=CUSTOM)
    assert e.c.post(f"{A}/issue", json={"request_id": q["id"], "token": token(plan="pro", seats=25)}, headers=e.O).status_code == 422  # not what was opened
    assert e.c.post(f"{A}/issue", json={"request_id": q["id"], "token": tok}, headers=e.O).status_code == 200
    assert status(e)["offer"]["name"] == "Kedai Khas" and status(e)["offer"]["expires_at"] is None
    assert e.c.post("/api/license/accept-offer", headers=e.O).status_code == 200
    s = status(e)
    assert (s["status"], s["plan"], s["seats"], s["expires_at"], s["days_left"]) == ("active", "custom", 40, None, None)
    me = e.c.get("/api/me", headers=e.O).json()
    assert me["plan_badge"] == {"name": "Kedai Khas", "color": "teal"} and {"jobs", "stock"} <= set(me["hidden_screens"])
    r = e.c.post("/api/jobs", json={}, headers=e.O)
    assert r.status_code == 403 and r.json()["error"]["code"] == "feature_locked"
    f = e.c.put("/api/settings/features", json={"off": []}, headers=e.O).json()  # the owner cannot switch it back on
    assert f["locked"] == ["jobs", "stock"] and "jobs" in e.c.get("/api/me", headers=e.O).json()["hidden_screens"]
    from src import ai_quota, db
    with db.tx(tenant=db.ALL_TENANTS) as c:
        u = ai_quota.usage(c, mine["id"])
        assert u["ai"]["limit"] == 0 and u["photos"]["limit"] is None and u["plan"] == "Kedai Khas"
        with pytest.raises(Exception, match="does not include"):
            ai_quota.check(c, mine["id"], "ai")
        ai_quota.check(c, mine["id"], "photos")
        assert lic.quote_usage(c, mine["id"])["limit"] == 1


def test_a_custom_licence_is_among_the_badges(env, on, monkeypatch):
    e, base = env, f"{A}/licences"
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", MAIL)
    verified_owner(e)
    badges = lambda: e.c.get(f"{A}/config", headers=e.O).json()["badges"]  # noqa: E731
    row = lambda: next(x for x in e.c.get(base, headers=e.O).json() if x["email"] == MAIL)  # noqa: E731
    mine = lambda: e.c.get("/api/me", headers=e.O).json()["plan_badge"]  # noqa: E731
    k = "custom:Kedai Khas"

    def issue(**kw):
        q = e.c.post(f"{base}/{row()['id']}/request", json={"plan": "custom", "seats": 40}, headers=e.O).json()
        assert e.c.post(f"{A}/issue", json={"request_id": q["id"], "token": lic.sign(KEY, MAIL, "custom", 40, 30, "Shop", custom={**CUSTOM, **kw})}, headers=e.O).status_code == 200
    assert not [x for x in badges() if x.startswith("custom:")]
    issue(own_server=True)
    assert k not in badges()  # its badge is on their own server
    issue()
    assert badges()[k] == {"color": "teal", "name": "Kedai Khas"}  # sent, not accepted yet
    assert e.c.post("/api/license/accept-offer", headers=e.O).status_code == 200 and badges()[k]["color"] == "teal"
    assert e.c.put(f"{A}/badges", json={"custom:Nobody": {"color": "red"}}, headers=e.O).status_code == 422
    assert e.c.put(f"{A}/badges", json={k: {"color": "pink", "name": "Khas"}}, headers=e.O).status_code == 200
    assert mine() == {"name": "Khas", "color": "pink"} and row()["custom"]["color"] == "pink"  # no new key needed, and the next one starts from it
    issue(color="green")
    assert e.c.post("/api/license/accept-offer", headers=e.O).status_code == 200 and mine() == {"name": "Khas", "color": "green"}
    assert e.c.put(f"{A}/badges", json={k: {"color": "blue-yellow"}}, headers=e.O).status_code == 422  # no text colour reads on both
    assert e.c.put(f"{A}/badges", json={k: {"color": "amber-yellow"}}, headers=e.O).status_code == 200
    assert mine() == {"name": "Kedai Khas", "color": "amber", "to": "yellow"} and badges()[k]["color"] == "amber-yellow"
    issue(color="purple-pink")  # signed as a gradient
    assert e.c.post("/api/license/accept-offer", headers=e.O).status_code == 200 and mine()["to"] == "pink"


@pytest.mark.parametrize("bad", [{"name": ""}, {"name": "x" * 41}, {"color": "#fff"}, {"ai_month": -1}, {"off": "jobs"}, {"extra": 1}, {"own_server": 1}])
def test_a_custom_part_out_of_shape_is_refused(on, bad):
    assert lic.inspect(lic.sign(KEY, MAIL, "custom", 1, 9, custom={**CUSTOM, **bad}))[1] == "fields"
    assert lic.inspect(lic.sign(KEY, MAIL, "custom", 1, 9))[1] == "fields" and lic.inspect(lic.sign(KEY, MAIL, "pro", 1, 9, custom=CUSTOM))[1] == "fields"


def test_a_refused_key_says_what_to_do(env, on):
    e = env
    verified_owner(e)
    r = activate(e, lic.sign(KEY, MAIL, "custom", 40, 30, "Shop", custom={**CUSTOM, "made_later": 1}))  # what a custom licence was to a version before 2026.0.3
    assert r.json()["error"]["code"] == "update_needed" and "Update LARIS" in r.json()["error"]["message"]
    r = activate(e, lic.sign(OTHER, MAIL, "custom", 40, 30, "Shop", custom={**CUSTOM, "made_later": 1}))
    assert r.json()["error"]["code"] == "invalid_license"  # not signed by us: no hint


def test_the_plan_badge_and_its_look(env, on, admin):
    e = env
    badge = lambda: e.c.get("/api/me", headers=e.O).json().get("plan_badge")  # noqa: E731
    assert badge() is None
    for plan, want in (("starter", ("Lite", "gray")), ("standard", ("Standard", "yellow")), ("pro", ("Pro", "red")), ("enterprise", ("Enterprise", "purple"))):
        assert activate(e, token(plan=plan)).status_code == 200 and tuple(badge().values()) == want
    url = f"{A}/badges"
    assert e.c.put(url, json={"pro": {"color": "blue"}}, headers=e.O).status_code == 404  # only the operator
    assert e.c.put(url, json={"pro": {"color": "#f00"}}, headers=admin).status_code == 422 and e.c.put(url, json={"x": {"color": "red"}}, headers=admin).status_code == 422
    assert e.c.put(url, json={"enterprise": {"color": "blue", "name": "Big"}, "pro": {"color": "none"}}, headers=admin).status_code == 200
    assert badge() == {"name": "Big", "color": "blue"}
    lic.invalidate()  # and it is kept
    assert badge() == {"name": "Big", "color": "blue"} and e.c.get(f"{A}/config", headers=admin).json()["badges"]["pro"] == {"color": "none", "name": "Pro"}
    assert activate(e, token(plan="pro")).status_code == 200 and badge() is None


def test_the_plan_table_in_the_guide_is_the_real_one():
    from pathlib import Path
    from src import ai_quota
    text = (Path(__file__).parent.parent / "web/src/help/support.ts").read_text(encoding="utf-8")
    for p in ("free", "starter", "standard", "pro"):
        x = lic.PLANS[p]
        mb = x["storage_mb"]
        quotes, seats = (f"'{n}'" if n else "['No limit', 'Tiada had', '不限']" for n in (x["quotes_month"], x["seats"]))
        lookups = x.get("tools_month") or x["ai_month"] * ai_quota.TOOLS_TIMES
        row = f"['{x['name']}', {seats}, {quotes}, '{x['ai_month']:,}', '{x['photos_month']:,}', '{x['voice_month']:,}', '{lookups:,}', '{f'{mb // 1024} GB' if mb >= 1024 else f'{mb} MB'}']"
        assert row in text, row
