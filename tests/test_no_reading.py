"""The LARIS team has no permission to read a business's content (/terms, /privacy): no platform-admin page may return any."""
import json

from support.fixtures import env, pg_url  # noqa: F401
from test_license import fresh, on, verified_owner  # noqa: F401
from test_license_admin import admin  # noqa: F401

ACCOUNT = {"users", "license_requests", "license_revocations", "account_standing"}  # who the owner is and what they bought: what the licence desk is for


def _routes(app, prefix=""):
    for r in getattr(app, "routes", []):
        inner = getattr(r, "original_router", None)  # newer FastAPI keeps an included router as one entry
        if inner is not None:
            yield from _routes(inner, prefix + getattr(getattr(r, "include_context", None), "prefix", ""))
        elif "GET" in (getattr(r, "methods", None) or ()):
            yield prefix + r.path


def test_no_admin_page_returns_a_business_content(env, on, admin, monkeypatch):
    e = env
    for f in ("JSSEZ_OPPORTUNITIES", "JSSEZ_CROSSBORDER_SHIPPING"):
        monkeypatch.setenv(f, "1")
    t = e.sql("select tenant_id from users where id=%s", (e.O["X-User"],))[0]["tenant_id"]
    e.sql("insert into parties(tenant_id, role, name, contact, address) values (%s,'customer','Pelanggan Rahsia','tg:55501234','9 Jalan Sulit')", (t,))
    cols = e.sql("""select c.table_name t, c.column_name c from information_schema.columns c join information_schema.tables b using (table_schema, table_name)
                    where c.table_schema='public' and b.table_type='BASE TABLE' and c.data_type='text'
                    and exists (select 1 from information_schema.columns x where x.table_schema='public' and x.table_name=c.table_name and x.column_name='tenant_id')""")
    secret = set()
    for x in cols:
        if x["t"] not in ACCOUNT:
            secret |= {r["v"] for r in e.sql(f'select distinct "{x["c"]}" v from "{x["t"]}" where tenant_id=%s', (t,)) if r["v"] and len(r["v"]) >= 8 and " " in r["v"]}
    assert {"Pelanggan Rahsia", "9 Jalan Sulit"} <= secret and len(secret) > 10  # the seed shop has products, rules and quotes too
    paths = sorted({p for p in _routes(e.c.app) if "/admin" in p and "{" not in p})
    assert {"/api/license/admin/licences", "/api/admin/cohorts", "/api/admin/funnel", "/api/admin/opportunities", "/api/admin/shipping"} <= set(paths)
    for p in paths:
        r = e.c.get(p, headers=admin)
        assert r.status_code == 200, (p, r.text)
        body = json.dumps(r.json(), ensure_ascii=False)
        assert not [s for s in secret if s in body], p


def test_the_promise_is_on_the_legal_pages():
    from src.privacypage import privacy, terms
    assert "We have no permission to read your Content" in terms("h") and "no permission to read what a business keeps" in privacy("h")
    assert "Kami tiada kebenaran untuk membaca kandungan anda" in terms("h", "ms") and "tiada kebenaran untuk membaca" in privacy("h", "ms")
    assert "could technically open the database" in privacy("h")  # a rule, and we say it is not a lock


def test_the_agreements_of_the_programs_open_in_both_languages(env, monkeypatch):
    for p, name in (("enterprise", "LARIS Enterprise"), ("desktop", "LARIS Desktop")):
        en, ms = (env.c.get(f"/terms/{p}{q}").text for q in ("", "?lang=ms"))
        assert f"{name} licence agreement" in en and f"Perjanjian lesen {name}" in ms and '<html lang="ms">' in ms
        assert en.count("<h2") == ms.count("<h2") and f'href="/terms/{p}?lang=ms"' in en
    assert env.c.get("/terms/other").status_code == 404
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    assert env.c.get("/terms/enterprise", follow_redirects=False).headers["location"] == "https://larisniaga.com/terms/enterprise"
