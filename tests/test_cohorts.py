"""Cohorts and the partner dashboard: the owner's consent to join, leaving, named vs anonymous rows, what a partner can reach in the database,
and the one-page PDF. Businesses other than the seeded one are made with SQL; the join / leave consent rules are driven through the owner's API."""
import io
import re
from datetime import date, timedelta

import psycopg
import pytest
from pypdf import PdfReader

from src import auth, db, pipeline
from src.api import cohorts
from support.fixtures import env, pg_url  # noqa: F401

ADMIN = "admin@laris.test"
PW = "correct-horse-battery"
TODAY = pipeline.today_my()
SHARED = {"doc_transitions", "schema_migrations"}  # shared rule data with no business in it: the only tables any session reads without a tenant


@pytest.fixture
def co(env, monkeypatch):
    """The seeded owner is the platform admin; one cohort for 'SME Corp Johor'; its join code is e.code."""
    e = env
    auth._ACCT.clear(), auth._IPS.clear()  # the sign-in locks live in this process
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", ADMIN)
    e.sql("update users set email=%s, email_verified_at=now() where id=%s", (ADMIN, e.owner))
    r = e.c.post("/api/admin/cohorts", json={"name": "Johor Pilot", "partner": "SME Corp Johor", "synthetic": True}, headers=e.O)
    assert r.status_code == 201, r.text
    e.cohort, e.code = r.json()["id"], r.json()["join_code"]
    e.tid = str(e.sql("select id from tenants order by name limit 1")[0]["id"])
    return e


def partner(e, email="p@corp.test", cohort=None):
    """Invite, accept and sign in a partner account of the cohort's organisation. -> its Authorization header."""
    assert e.c.post(f"/api/admin/cohorts/{cohort or e.cohort}/partner-invites", json={"email": email}, headers=e.O).status_code == 201
    token = re.search(r"token=([\w-]+)", e.svc.outbox[-1][2]).group(1)
    assert e.c.post("/api/partner/invite/accept", json={"token": token, "name": "Aina", "password": PW}).status_code == 201
    tok = e.c.post("/api/partner/login", json={"email": email, "password": PW}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def business(e, name, scores, show_name=False, district="kulai", weeks=range(5, -1, -1)):
    """A business with a snapshot a week for len(scores) weeks, in the cohort since the first of them."""
    t = str(e.sql("insert into tenants(name, trade_template, min_margin_pct) values (%s,'made_to_order',20) returning id", (name,))[0]["id"])
    first = TODAY - timedelta(weeks=len(scores) - 1)
    e.sql("select cohort_join(%s, %s, %s, %s, %s, %s)", (t, cohorts.code_hash(e.code), show_name, district, cohorts.CONSENT_VERSION, first))
    for i, s in enumerate(scores):
        d = first + timedelta(weeks=i)
        e.sql("select readiness_snapshot_put(%s,%s,%s,%s,9,%s::jsonb,null,null,null,true)", (t, d, s, s // 10, '{"sst":"%s","waste":"%s","terms":"info"}' % ("ok" if s >= 50 else "todo", "ok" if s >= 80 else "todo")))
    return t


def join_body(e, **kw):
    return {"code": e.code, "show_name": False, "district": "johor_bahru", "consent_version": cohorts.CONSENT_VERSION, **kw}


# ---------------------------------------------------------------- the owner's consent
def test_owner_joins_only_with_a_valid_code_and_the_current_wording(co):
    e = co
    assert e.c.get("/api/settings/cohort", headers=e.S).status_code == 403
    info = e.c.get("/api/settings/cohort", headers=e.O).json()
    assert info["version"] == cohorts.CONSENT_VERSION and info["sees"] == list(cohorts.SEES) and info["mine"] == []
    assert e.c.post("/api/settings/cohort/preview", json={"code": "nope-nope"}, headers=e.O).status_code == 404
    pv = e.c.post("/api/settings/cohort/preview", json={"code": e.code.lower().replace("-", " ")}, headers=e.O).json()  # case and spacing do not matter
    assert pv == {"name": "Johor Pilot", "partner": "SME Corp Johor", "synthetic": True}
    assert e.c.post("/api/settings/cohort/join", json=join_body(e, code="WRONG-CODE1"), headers=e.O).status_code == 404
    assert e.c.post("/api/settings/cohort/join", json=join_body(e, consent_version="old"), headers=e.O).json()["error"]["code"] == "consent_changed"
    assert e.c.post("/api/settings/cohort/join", json=join_body(e, district="Penang"), headers=e.O).status_code == 422
    assert e.c.post("/api/settings/cohort/join", json={k: v for k, v in join_body(e).items() if k != "consent_version"}, headers=e.O).status_code == 422
    assert not e.sql("select 1 from cohort_members")  # nothing was joined by any refused try
    assert e.c.post("/api/settings/cohort/join", json=join_body(e), headers=e.O).status_code == 201
    assert e.c.post("/api/settings/cohort/join", json=join_body(e), headers=e.O).status_code == 409  # already in
    m, = e.sql("select consent_version, show_name, district, joined_on, left_on from cohort_members")
    assert (m["consent_version"], m["show_name"], m["district"], m["joined_on"], m["left_on"]) == (cohorts.CONSENT_VERSION, False, "johor_bahru", TODAY, None)
    assert e.sql("select count(*) n from readiness_snapshots")[0]["n"] == 1  # the starting point of the before / after
    assert e.c.get("/api/settings/cohort", headers=e.O).json()["mine"][0]["name"] == "Johor Pilot"


def test_leaving_stops_sharing_from_that_day_and_the_app_cannot_edit_memberships(co):
    e = co
    e.c.post("/api/settings/cohort/join", json=join_body(e, show_name=True), headers=e.O)
    assert e.c.post("/api/settings/cohort/name", json={"show_name": False}, headers=e.O).status_code == 200
    assert e.sql("select show_name from cohort_members")[0]["show_name"] is False
    assert e.c.delete("/api/settings/cohort", headers=e.S).status_code == 403
    assert e.c.delete("/api/settings/cohort", headers=e.O).json() == {"left": 1}
    assert e.sql("select left_on from cohort_members")[0]["left_on"] == TODAY
    assert e.c.get("/api/settings/cohort", headers=e.O).json()["mine"] == []
    for q in ("update cohort_members set left_on = null", "delete from cohort_members", "update cohort_members set joined_on = '2000-01-01'"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            e.sql(q)
    assert e.c.post("/api/settings/cohort/join", json=join_body(e), headers=e.O).status_code == 201  # rejoining is a new membership


def test_a_replaced_code_stops_working(co):
    e = co
    new = e.c.post(f"/api/admin/cohorts/{e.cohort}/join-code", headers=e.O).json()["join_code"]
    assert new != e.code
    assert e.c.post("/api/settings/cohort/preview", json={"code": e.code}, headers=e.O).status_code == 404
    assert e.c.post("/api/settings/cohort/preview", json={"code": new}, headers=e.O).status_code == 200


def test_only_the_platform_admin_creates_cohorts(co, monkeypatch):
    e = co
    body = {"name": "Other", "partner": "IRDA"}
    assert e.c.post("/api/admin/cohorts", json=body, headers=e.S).status_code == 404
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "someone@else.test")
    assert e.c.post("/api/admin/cohorts", json=body, headers=e.O).status_code == 404  # an owner who is not the admin
    assert e.c.get("/api/admin/cohorts", headers=e.O).status_code == 404
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", ADMIN)
    assert e.c.post("/api/admin/cohorts", json={"name": "Johor Pilot", "partner": "sme corp johor"}, headers=e.O).status_code == 409
    assert e.c.post("/api/admin/cohorts", json=body, headers=e.O).status_code == 201
    names = [(x["name"], x["members"]) for x in e.c.get("/api/admin/cohorts", headers=e.O).json()]
    assert sorted(names) == [("Johor Pilot", 0), ("Other", 0)]


# ---------------------------------------------------------------- what the partner sees
def test_group_figures_need_three_businesses_and_rows_are_anonymous_unless_ticked(co):
    e = co
    p = partner(e)
    business(e, "Kedai Satu", [20, 40])
    business(e, "Kedai Dua", [30, 50], show_name=True, district="muar")
    few = e.c.get(f"/api/partner/cohorts/{e.cohort}", headers=p).json()
    assert few["members"] == 2 and not few["enough"] and few["series"] == [] and few["checks"] == [] and few["before_after"] is None and few["gaps"] == []
    assert few["smes"] == [{"ref": 2, "name": "Kedai Dua", "district": "muar", "score": 50, "done": 5, "total": 9}]  # only the one who ticked; no anonymous scores
    business(e, "Kedai Tiga", [40, 60])
    rep = e.c.get(f"/api/partner/cohorts/{e.cohort}", headers=p).json()
    assert rep["enough"] and rep["members"] == 3 and rep["min_group"] == 3
    assert [(s["n"], s["avg"], s["median"]) for s in rep["series"]] == [(3, 30.0, 30.0), (3, 50.0, 50.0)]
    assert rep["before_after"] == {"n": 3, "before": 30.0, "after": 50.0} and rep["now"]["avg"] == 50.0
    assert {c["key"]: (c["passing"], c["total"]) for c in rep["checks"]} == {"sst": (2, 3), "waste": (0, 3), "terms": (0, 0)}
    assert [(g["key"], g["missing"]) for g in rep["gaps"]] == [("waste", 3), ("sst", 1)]  # the least-passed first; info counts as neither pass nor gap
    assert rep["smes"] == [{"ref": 1, "name": None, "district": None, "score": 40, "done": 4, "total": 9},
                           {"ref": 2, "name": "Kedai Dua", "district": "muar", "score": 50, "done": 5, "total": 9},
                           {"ref": 3, "name": None, "district": None, "score": 60, "done": 6, "total": 9}]
    assert "Kedai Satu" not in str(rep) and "Kedai Tiga" not in str(rep) and "kulai" not in str(rep)


def test_leaving_removes_a_business_from_the_figures_from_that_day(co):
    e = co
    p = partner(e)
    for i, s in enumerate(([10, 20, 30], [20, 30, 40], [30, 40, 50], [40, 50, 60])):
        t = business(e, f"B{i}", s)
    e.sql("select cohort_leave(%s,%s)", (t, TODAY - timedelta(weeks=1)))  # the last one left a week ago: its newest snapshot (today) is not shared
    rep = e.c.get(f"/api/partner/cohorts/{e.cohort}", headers=p).json()
    assert rep["members"] == 3 and [s["n"] for s in rep["series"]] == [4, 3, 3]  # only the week before its leave day counts for it
    assert rep["series"][-1]["avg"] == 40.0  # (30 + 40 + 50) / 3


def test_the_partner_reads_only_its_own_organisations_cohort(co):
    e = co
    p = partner(e)
    other = e.c.post("/api/admin/cohorts", json={"name": "Chamber", "partner": "Chamber of Commerce"}, headers=e.O).json()["id"]
    assert e.c.get(f"/api/partner/cohorts/{other}", headers=p).status_code == 404
    assert e.c.get(f"/api/partner/cohorts/{other}/report.pdf", headers=p).status_code == 404
    assert e.c.get("/api/partner/cohorts/not-a-uuid", headers=p).status_code == 404
    me = e.c.get("/api/partner/me", headers=p).json()
    assert me["org"] == "SME Corp Johor" and [c["name"] for c in me["cohorts"]] == ["Johor Pilot"]


# ---------------------------------------------------------------- permission boundaries
def test_a_partner_token_opens_no_business_door_and_a_business_token_opens_no_partner_door(co):
    e = co
    p = partner(e)
    for path in ("/api/me", "/api/insights/readiness", "/api/insights/readiness/history", "/api/settings/cohort", "/api/documents", "/api/admin/cohorts", "/api/users"):
        assert e.c.get(path, headers=p).status_code in (401, 403, 404), path
    assert e.c.post("/api/insights/readiness/snapshot", headers=p).status_code == 401
    for path in ("/api/partner/me", f"/api/partner/cohorts/{e.cohort}", f"/api/partner/cohorts/{e.cohort}/report.pdf"):
        assert e.c.get(path, headers=e.O).status_code == 401  # the demo owner headers, the shared token or nothing at all
        assert e.c.get(path).status_code == 401
        assert e.c.get(path, headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert e.c.post("/api/partner/logout", headers=p).status_code == 200
    assert e.c.get("/api/partner/me", headers=p).status_code == 401


def test_partner_login_is_generic_and_slows_down(co):
    e = co
    partner(e)
    bad = e.c.post("/api/partner/login", json={"email": "p@corp.test", "password": "wrong-password-1"})
    nobody = e.c.post("/api/partner/login", json={"email": "nobody@corp.test", "password": "wrong-password-1"})
    assert bad.status_code == nobody.status_code == 401 and bad.json()["error"]["message"] == nobody.json()["error"]["message"]
    assert [e.c.post("/api/partner/login", json={"email": "p@corp.test", "password": "wrong-password-1"}).status_code for _ in range(6)][-1] == 429


def test_partner_invite_is_single_use_and_the_password_is_checked(co):
    e = co
    assert e.c.post(f"/api/admin/cohorts/{e.cohort}/partner-invites", json={"email": "Q@Corp.test"}, headers=e.S).status_code == 404
    e.c.post(f"/api/admin/cohorts/{e.cohort}/partner-invites", json={"email": "Q@Corp.test"}, headers=e.O)
    token = re.search(r"token=([\w-]+)", e.svc.outbox[-1][2]).group(1)
    assert e.c.post("/api/partner/invite/preview", json={"token": token}).json() == {"partner": "SME Corp Johor", "email": "q@corp.test"}
    assert e.c.post("/api/partner/invite/accept", json={"token": token, "name": "Q", "password": "short"}).status_code == 422
    assert e.c.post("/api/partner/invite/accept", json={"token": token, "name": "Q", "password": "password1234"}).status_code == 422  # on the common list
    assert e.c.post("/api/partner/invite/accept", json={"token": token, "name": "Q", "password": PW}).status_code == 201
    assert e.c.post("/api/partner/invite/accept", json={"token": token, "name": "Q", "password": PW}).status_code == 404
    assert e.c.post("/api/partner/invite/preview", json={"token": "x"}).status_code == 404
    assert e.sql("select token_sha256 from partner_invites")[0]["token_sha256"] != token  # only the hash is stored


def test_in_the_database_a_partner_session_reads_no_business_table(co):
    e = co
    p = partner(e)
    business(e, "Kedai Satu", [20, 40]); business(e, "Kedai Dua", [30, 50]); business(e, "Kedai Tiga", [40, 60])
    pid = str(e.sql("select id from partner_users")[0]["id"])
    tables = [r["table_name"] for r in e.sql("select table_name from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1")]
    assert {"tenants", "users", "documents", "parties", "readiness_snapshots", "cohort_members", "partner_users", "partner_sessions", "partner_invites", "cohorts"} <= set(tables)
    full = {t: e.sql(f"select count(*) n from {t}")[0]["n"] for t in tables}
    assert full["tenants"] >= 4 and full["readiness_snapshots"] >= 6 and full["partner_users"] == 1
    for who, tenant in (("partner", ""), ("partner", "not-a-tenant"), ("staff", "")):  # a partner request sets no tenant; any other value matches nothing
        with db.tx(who, pid, tenant=tenant) as c:
            c.execute("set local role laris_app")
            seen = {t: c.execute(f"select count(*) n from {t}").fetchone()["n"] for t in tables}
        assert {t for t, n in seen.items() if n} <= SHARED, f"partner session reached rows: { {t: n for t, n in seen.items() if n} }"
    with db.tx("partner", pid, tenant="") as c:  # and it cannot write either
        c.execute("set local role laris_app")
        for q in ("insert into cohort_members(cohort_id, tenant_id, consent_version, joined_on) values (gen_random_uuid(), gen_random_uuid(), 'x', current_date)",
                  "insert into partner_users(org_id, name, email, password_hash) values (gen_random_uuid(), 'x', 'x@x', 'x')",
                  "insert into readiness_snapshots(tenant_id, week_of, taken_on, score, done, total, checks) values (gen_random_uuid(), '2020-01-06', '2020-01-06', 1, 1, 2, '{}')"):
            with pytest.raises(psycopg.Error):
                with c.transaction():
                    c.execute(q)
    with db.tx("partner", pid, tenant="") as c:  # the one door: the function, for its own organisation only
        c.execute("set local role laris_app")
        assert c.execute("select partner_cohort_report(%s,%s) j", (pid, e.cohort)).fetchone()["j"]["members"] == 3
        assert c.execute("select partner_cohort_report(%s,%s) j", ("00000000-0000-0000-0000-000000000001", e.cohort)).fetchone()["j"] is None  # not a partner account
        assert c.execute("select count(*) n from cohorts").fetchone()["n"] == 0  # still nothing readable after calling it: the function's widening ended with it


def test_nothing_but_aggregates_and_ticked_names_leave_the_database(co):
    e = co
    p = partner(e)
    ids = [business(e, f"Secret Biz {i}", [20 + i, 40 + i]) for i in range(3)]
    e.sql("insert into parties(tenant_id, name, role) values (%s, 'Customer Rahsia', 'customer')", (ids[0],))
    txt = e.c.get(f"/api/partner/cohorts/{e.cohort}", headers=p).text + e.c.get("/api/partner/me", headers=p).text
    for t in ids + ["Secret Biz", "Customer Rahsia", "price", "cost", "quote", "customer"]:
        assert t not in txt, t


# ---------------------------------------------------------------- the PDF
def pdf_text(b):
    return " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(b)).pages)


def test_the_cohort_report_is_one_page_with_the_numbers_range_and_the_not_audited_line(co):
    e = co
    p = partner(e)
    for i in range(3):
        business(e, f"B{i}", [20 + i, 40 + i, 60 + i], show_name=i == 0)
    r = e.c.get(f"/api/partner/cohorts/{e.cohort}/report.pdf", headers=p)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf" and r.content[:4] == b"%PDF"
    pages = PdfReader(io.BytesIO(r.content)).pages
    assert len(pages) == 1
    t = pdf_text(r.content)
    first = TODAY - timedelta(weeks=2)
    assert "Cohort impact report" in t and "Johor Pilot" in t and "SME Corp Johor" in t and "SYNTHETIC DEMO DATA" in t
    assert str(first - timedelta(days=first.weekday())) in t and str(TODAY - timedelta(days=TODAY.weekday())) in t  # the date range
    assert "21% → 61%" in t.replace("\n", " ")  # the cohort average from the join week to now
    assert "Figures come from each business's own LARIS records. Not audited." in t.replace("\n", " ")
    assert "B0" in t and "B1" not in t and "SME 2" in t  # named only when ticked
    ms = e.c.get(f"/api/partner/cohorts/{e.cohort}/report.pdf?lang=ms", headers=p)
    assert "Laporan impak kohort" in pdf_text(ms.content)
    assert e.c.get(f"/api/partner/cohorts/{e.cohort}/report.pdf?lang=xx", headers=p).status_code == 200  # an unknown language falls back to English


def test_synthetic_johor_cohort_loads_once_and_reads_as_a_rising_story(co):
    e = co
    assert e.c.post("/api/admin/cohorts/demo", headers=e.S).status_code == 404
    a, b = (e.c.post("/api/admin/cohorts/demo", headers=e.O) for _ in range(2))
    assert a.status_code == b.status_code == 201 and a.json()["id"] == b.json()["id"]  # loads once
    cid = a.json()["id"]
    assert e.sql("select count(*) n from tenants where name like 'SAMPLE Johor SME %% (synthetic)'")[0]["n"] == 10
    assert e.sql("select count(*) n from readiness_snapshots s join tenants t on t.id = s.tenant_id where t.name like 'SAMPLE Johor SME %%'")[0]["n"] == 120
    h = partner(e, cohort=cid)
    rep = e.c.get(f"/api/partner/cohorts/{cid}", headers=h).json()
    assert rep["cohort"]["synthetic"] is True and rep["members"] == 10 and rep["cohort"]["name"].endswith("(synthetic)")
    avg = [w["avg"] for w in rep["series"]]
    assert len(avg) == 12 and avg == sorted(avg) and avg[-1] - avg[0] >= 40
    assert sum(1 for s in rep["smes"] if s["name"]) == 4 and all(s["name"].endswith("(synthetic)") for s in rep["smes"] if s["name"])
