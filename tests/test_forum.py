"""The Forum: everybody reads, a signed-in person with a proven email writes under a chosen name, reports hide a post, and only our team decides about others."""
import pytest

from src import db, logsetup, mailer
from src.api import deps, forum
from support.fixtures import env, pg_url  # noqa: F401
from test_license import activate, fresh, on, token, verified_owner  # noqa: F401
from test_license_admin import ISSUER, admin  # noqa: F401

ASK = {"title": "How do I print a quote?", "text": "I want it on paper for a customer."}


@pytest.fixture(autouse=True)
def quiet(env, on, admin):
    """Both businesses have a running licence: without one, changes are paused, here too."""
    deps.HITS.clear()
    assert activate(env, token()).status_code == activate(env, token(email=ISSUER), who=admin).status_code == 200


def people(e):
    """Everybody has a proven email."""
    e.sql("update users set email = coalesce(email, left(id::text, 8) || '@x.test'), email_verified_at = now()")
    return e.S


def named(e, who, name):
    r = e.c.put("/api/forum/me", json={"name": name}, headers=who)
    assert r.status_code == 200, r.text
    return r.json()["me"]


def test_ask_answer_and_read_without_an_account(env, on, admin):
    e = env
    staff, team = people(e), admin
    assert e.c.get("/api/forum").json() == {"rows": [], "more": False}
    assert e.c.post("/api/forum", json=ASK).status_code == 401
    assert e.c.post("/api/forum", json=ASK, headers=staff).json()["error"]["code"] == "name_needed"
    for bad, code in (("LARIS team", 422), ("LarisNiaga", 422), ("l4r1s", 422), ("x", 422)):
        assert e.c.put("/api/forum/me", json={"name": bad}, headers=staff).status_code == code, bad
    named(e, staff, "Larissa\u200b  from Muar")
    me = e.c.get("/api/forum/me", headers=staff).json()
    assert me["me"]["name"] == "Larissa from Muar" and not me["team"]
    t = e.c.post("/api/forum", json=ASK, headers=staff).json()
    assert named(e, team, "LARIS team")["team"] and e.c.put("/api/forum/me", json={"name": "laris TEAM"}, headers=staff).status_code == 422
    assert e.c.post(f"/api/forum/{t['id']}/posts", json={"text": "Open it and press PDF."}, headers=team).status_code == 201
    seen = e.c.get(f"/api/forum/{t['id']}").json()  # no account, no header
    assert [(p["name"], p["team"], p["body"]) for p in seen["posts"]] == [("Larissa from Muar", False, ASK["text"]), ("LARIS team", True, "Open it and press PDF.")]
    row = e.c.get("/api/forum?q=PRESS pdf&cat=question").json()["rows"][0]
    assert (row["answers"], row["team_answered"], row["name"]) == (1, True, "Larissa from Muar")
    assert not e.c.get("/api/forum?cat=idea").json()["rows"] and not e.c.get("/api/forum?q=100%25").json()["rows"]
    names = {x["name"] for x in e.sql("select name from users")} | {x["name"] for x in e.sql("select name from tenants")}
    assert not any(n in e.c.get(f"/api/forum/{t['id']}").text for n in names)  # the account's and the business's own names are never shown


def test_what_may_not_be_written(env, on, admin, monkeypatch):
    e = env
    staff, team = people(e), admin
    e.sql("update users set email_verified_at = null where role = 'staff'")
    assert e.c.put("/api/forum/me", json={"name": "Aminah"}, headers=staff).json()["error"]["code"] == "no_verified_email"
    people(e)
    named(e, staff, "Aminah")
    for secret in ("lar_" + "a" * 32, "1234567890:" + "A" * 35, "sk_live_" + "b" * 20, "-----BEGIN RSA PRIVATE KEY"):
        assert e.c.post("/api/forum", json={**ASK, "text": f"My key is {secret} ok"}, headers=staff).json()["error"]["code"] == "secret"
    assert e.c.post("/api/forum", json={**ASK, "cat": "news"}, headers=staff).status_code == 403
    for _ in range(5):
        assert e.c.post("/api/forum", json=ASK, headers=staff).status_code == 201
    assert e.c.post("/api/forum", json=ASK, headers=staff).status_code == 429
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL")
    assert e.c.get("/api/forum").status_code == 404 and e.c.get("/api/forum/me", headers=staff).status_code == 404  # a customer's own server has no forum


def test_taking_back_and_deleting_the_account(env, on, admin):
    e = env
    staff, team = people(e), admin
    named(e, staff, "Aminah"), named(e, team, "LARIS team")
    alone = e.c.post("/api/forum", json=ASK, headers=staff).json()
    first = alone["posts"][0]["id"]
    assert e.c.post(f"/api/forum/posts/{first}/delete", headers=team).status_code == 404  # not theirs
    assert e.c.post(f"/api/forum/posts/{first}/delete", headers=staff).json() == {"topic": None}
    assert e.c.get(f"/api/forum/{alone['id']}").status_code == 404
    t = e.c.post("/api/forum", json=ASK, headers=staff).json()
    e.c.post(f"/api/forum/{t['id']}/posts", json={"text": "Like this."}, headers=team)
    assert e.c.post(f"/api/forum/posts/{t['posts'][0]['id']}/delete", headers=staff).json() == {"topic": t["id"]}
    assert [p["body"] for p in e.c.get(f"/api/forum/{t['id']}").json()["posts"]] == [None, "Like this."]
    e.c.post(f"/api/forum/{t['id']}/posts", json={"text": "Thank you."}, headers=staff)
    e.c.post(f"/api/forum/posts/{t['posts'][0]['id']}/report", json={"why": "other"}, headers=staff)
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:  # the whole business goes, as the scheduler does it
        tid = c.execute("select tenant_id from users where id=%s", (staff["X-User"],)).fetchone()["tenant_id"]
        c.execute("update tenants set delete_after = now() - interval '1 day' where id=%s", (tid,))
        c.execute("select laris_purge_tenant(%s)", (tid,))
    assert [(p["name"], p["body"]) for p in e.c.get(f"/api/forum/{t['id']}").json()["posts"]] == [(None, None), ("LARIS team", "Like this."), (None, "Thank you.")]
    assert not e.sql("select 1 from forum_reports") and [x["name"] for x in e.sql("select name from forum_people")] == ["LARIS team"]


def test_reports_hide_a_post_and_only_our_team_decides(env, on, admin, monkeypatch):
    e = env
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    staff, team = people(e), admin
    named(e, staff, "Aminah"), named(e, team, "LARIS team")
    t = e.c.post("/api/forum", json=ASK, headers=staff).json()
    pid, n = t["posts"][0]["id"], len(e.svc.outbox)
    do = lambda what, who=team, p=pid: e.c.post(f"/api/admin/forum/posts/{p}/{what}", headers=who)
    assert do("hide", staff).status_code == 404 and e.c.get("/api/admin/forum", headers=staff).status_code == 404
    for who in (staff, staff, team):  # the same person twice and one business: never enough to hide it
        assert e.c.post(f"/api/forum/posts/{pid}/report", json={"why": "spam"}, headers=who).status_code == 200
    assert e.c.get(f"/api/forum/{t['id']}").status_code == 200 and len(e.svc.outbox) == n + 2
    assert ASK["text"] not in str(e.svc.outbox)  # the mail names the place, never the words
    row = e.c.get("/api/admin/forum", headers=team).json()["rows"][0]
    assert (row["reports"], row["hidden"], row["body"]) == ({"spam": 2}, False, ASK["text"])
    monkeypatch.setattr(forum, "REPORTS", 1)
    other = e.c.post(f"/api/forum/{t['id']}/posts", json={"text": "Buy my watches"}, headers=staff).json()["posts"][-1]["id"]
    e.c.post(f"/api/forum/posts/{other}/report", json={"why": "spam"}, headers=team)
    seen = e.c.get(f"/api/forum/{t['id']}").json()["posts"][-1]
    assert seen["hidden"] and seen["body"] is None and not e.c.get("/api/forum?q=watches").json()["rows"]
    assert do("show", p=other).status_code == 200 and e.c.get(f"/api/forum/{t['id']}").json()["posts"][-1]["body"] == "Buy my watches"
    assert do("close").status_code == 200 and e.c.post(f"/api/forum/{t['id']}/posts", json={"text": "One more"}, headers=staff).status_code == 409
    assert do("block").status_code == 200 and e.c.get(f"/api/forum/{t['id']}").status_code == 404 and e.c.get("/api/forum").json()["rows"] == []
    assert e.c.post("/api/forum", json=ASK, headers=staff).json()["error"]["code"] == "blocked"
    assert do("unblock").status_code == 200 and do("show").status_code == 200 and e.c.post("/api/forum", json=ASK, headers=staff).status_code == 201
    assert do("delete").status_code == 200 and do("show").status_code == 404
    assert logsetup.mask_path("/api/forum/12") == "/api/forum/12"
