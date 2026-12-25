"""A business's own server shows its own name, and none of the pages that sell LARIS."""
import pytest

from support.fixtures import env, pg_url  # noqa: F401
from src import own


@pytest.fixture
def mine(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SIGNUP_OFF", "1"); monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    return env


def test_only_a_closed_server_without_our_desk_is_an_own_one(monkeypatch):
    for off, desk, want in (("1", "", True), ("1", "desk@example.test", False), ("", "", False)):
        monkeypatch.setenv("SIGNUP_OFF", off); monkeypatch.setenv("LICENSE_ISSUER_EMAIL", desk)
        assert own.own() is want


def test_the_sign_in_page_gets_the_name_of_the_one_business(mine, monkeypatch):
    many = mine.c.get("/api/auth/config").json()
    assert many["business"] is None or set(many["business"]) == {"name", "logo_url"}
    monkeypatch.setattr(own, "business", lambda: {"name": "Kedai <Ali>", "logo_url": None})
    assert mine.c.get("/api/auth/config").json()["business"]["name"] == "Kedai <Ali>"
    page = mine.c.get("/privacy").text
    assert "Kedai &lt;Ali&gt;" in page and "SPARK SURGE, a project team" not in page
    assert "Kedai &lt;Ali&gt;" in mine.c.get("/privacy?lang=ms").text


def test_no_sales_links_on_the_pages_the_server_makes(mine):
    for path in ("/privacy", "/status", "/download"):
        page = mine.c.get(path).text
        assert not [x for x in ("/#/pricing", "/#/enterprise", '"/terms"', '"/download/enterprise"') if x in page], path
    for path in ("/terms", "/data-deletion"):
        assert mine.c.get(path, follow_redirects=False).headers["location"] == "/privacy"


def test_two_businesses_are_never_named_to_a_stranger(env, monkeypatch):  # noqa: F811
    from src import db
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        n = c.execute("select count(*) as n from tenants").fetchone()["n"]
    assert (own.business() is None) == (n != 1)
