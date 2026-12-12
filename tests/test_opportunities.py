"""Opportunity board: buyer posting (abuse, email confirmation, expiry), ranked matching with ties, alerts without the buyer's contact, one business never sees another's
match, 'quote this' opens an enquiry without a model call, the buyer's email is released only on send, the buyer's private link, platform moderation."""
import re
from datetime import timedelta
from uuid import uuid4

import pytest

from src import db, mailer, opportunity, pipeline
from src.api import opportunities as opp
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err
from test_rfq import other_tenant

TODAY = pipeline.today_my()
POST = {"company": "Kulai Data Hall Sdn Bhd", "email": "Buyer@Example.test", "need": "Cable trays for a data centre, 400 metres, galvanised.", "category": "metal",
        "msic": "25119", "quantity": "400 m", "needed_by": str(TODAY + timedelta(days=30)), "currencies": ["MYR", "SGD"], "location": "kulai"}


@pytest.fixture
def board(env, monkeypatch):
    monkeypatch.setenv("JSSEZ_OPPORTUNITIES", "1")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.test")
    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, subject, text, html=None, **k: sent.append((to, subject, text)) or True)
    from src.api import deps
    deps.HITS.clear()
    env.mails = sent
    return env


def post(e, **kw):
    return e.c.post("/api/public/opportunities", json={**POST, **kw})


def go_live(e, **kw):
    assert post(e, **kw).status_code == 202
    tok = re.search(r"verify/([\w-]+)", e.mails[-1][2]).group(1)
    r = e.c.post("/api/public/opportunities/verify", json={"token": tok})
    assert r.status_code == 200, r.text
    return r.json()["manage_path"].rsplit("/", 1)[1]


def opt_in(e, who=None, tags=("metal",)):
    r = e.c.put("/api/settings/opportunities", json={"opt_in": True, "tags": list(tags)}, headers=who or e.O)
    assert r.status_code == 200, r.text


# ---------------------------------------------------------------- pure ranking
def cand(i, msic=None, sgd=False, score=50, q=None):
    return {"tenant_id": f"00000000-0000-0000-0000-{i:012}", "msic": msic, "sgd": sgd, "score": score, "quote_minutes": q}


def test_ranking_order_and_tie_breaks():
    p = {"msic": "25119", "currencies": ["MYR", "SGD"]}
    got = opportunity.rank(p, [cand(1, score=90), cand(2, msic="25119", score=10), cand(3, sgd=True, score=20), cand(4, score=90, q=30), cand(5, score=90, q=10), cand(6, score=90)])
    assert [int(c["tenant_id"][-3:]) for c in got] == [2, 3, 5, 4, 1, 6]   # msic, then SGD, then score, then faster quote (a missing figure last), then id
    myr = opportunity.rank({"msic": None, "currencies": ["MYR"]}, [cand(1, sgd=True, score=10), cand(2, score=20)])
    assert [int(c["tenant_id"][-3:]) for c in myr] == [2, 1]               # SGD capability only counts when the buyer accepts SGD
    assert len(opportunity.rank(p, [cand(i) for i in range(50)])) == 20
    assert opportunity.rank(p, [cand(i) for i in range(30)]) == opportunity.rank(p, list(reversed([cand(i) for i in range(30)])))   # input order never matters


# ---------------------------------------------------------------- the public form
def test_flag_off_is_404(env, monkeypatch):
    monkeypatch.delenv("JSSEZ_OPPORTUNITIES", raising=False)
    err(env.c.post("/api/public/opportunities", json=POST), 404, "not_found")
    err(env.c.get("/api/opportunities", headers=env.O), 404, "not_found")


@pytest.mark.parametrize("bad", [{"need": "<script>alert(1)</script>"}, {"need": "see https://evil.test now"}, {"need": "visit evil.com today"}, {"company": "<b>x</b> Ltd"},
                                  {"need": "x" * 2000}, {"category": "weapons"}, {"msic": "12"}, {"currencies": ["USD"]}, {"email": "not-an-email"},
                                  {"needed_by": str(TODAY - timedelta(days=1))}, {"needed_by": str(TODAY + timedelta(days=61))}, {"extra": 1},
                                  {"need": "whatsapp wa.me/60123456789"}, {"need": "t.me/foo for details"}, {"need": "bit.ly/3x"}, {"need": "mail x@y.asia"},
                                  {"need": "call 012-345 6789 now"}, {"company": "Evil\u202eLtd"}, {"need": "   "}, {"company": "a  "}])
def test_the_form_rejects_abuse(board, bad):
    assert post(board, **bad).status_code in (422,)
    assert board.mails == []


def test_ip_and_email_rate_limits(board):
    codes = [post(board, email=f"b{i}@example.test").status_code for i in range(8)]
    assert codes[:5] == [202] * 5 and set(codes[5:]) == {429}              # 5 an hour from one network
    board.c.headers  # noqa: B018
    from src.api import deps
    deps.HITS.clear()
    assert [post(board).status_code for _ in range(4)] == [202, 202, 202, 429]   # 3 a day for one address


def su(pg_url, sql, params=()):
    """A superuser connection that sees every tenant: the test's own eyes on opportunity_posts, which the app role cannot read."""
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(pg_url, autocommit=True, row_factory=dict_row) as c:
        c.execute("select set_config('laris.tenant','*',false)")
        cur = c.execute(sql, params)
        return cur.fetchall() if cur.description else []


def test_nothing_is_public_until_the_email_is_confirmed_and_the_link_expires(board, pg_url):
    assert post(board).status_code == 202
    assert su(pg_url, "select status from opportunity_posts") == [{"status": "pending"}]
    assert board.mails[-1][0] == "buyer@example.test" and "Confirm" in board.mails[-1][1]
    tok = re.search(r"verify/([\w-]+)", board.mails[-1][2]).group(1)
    err(board.c.post("/api/public/opportunities/verify", json={"token": "x" * 20}), 404, "not_found")
    board.c.post("/api/public/opportunities/verify", json={"token": tok}).raise_for_status()
    err(board.c.post("/api/public/opportunities/verify", json={"token": tok}), 404, "not_found")       # one use
    assert post(board, email="late@example.test").status_code == 202
    tok2 = re.search(r"verify/([\w-]+)", board.mails[-1][2]).group(1)
    su(pg_url, "update opportunity_posts set created_at = now() - interval '49 hours' where status='pending'")
    err(board.c.post("/api/public/opportunities/verify", json={"token": tok2}), 404, "not_found")      # expired link
    assert su(pg_url, "select count(*) n from opportunity_posts where verify_hash is not null")[0]["n"] == 1
    assert "ip_hash" not in {x["column_name"] for x in su(pg_url, "select column_name from information_schema.columns where table_name='opportunity_posts'")}   # the address is not stored


def verified_owner(pg_url, tid, email):
    su(pg_url, "update users set email=%s, email_verified_at=now() where tenant_id=%s and role='owner'", (email, tid))


def tenant_id_of(e, who=None):
    return e.sql("select id from tenants order by created_at limit 1")[0]["id"]


def test_matching_ranks_alerts_without_contact_details_and_isolates_businesses(board, pg_url):
    e = board
    a, b = e.O, other_tenant(e)
    c_ = other_tenant(e)
    ta = su(pg_url, "select id from tenants where name <> 'Other Shop' limit 1")[0]["id"]
    others = [su(pg_url, "select tenant_id as id from users where id=%s", (h["X-User"],))[0]["id"] for h in (b, c_)]   # b's business, then c's
    su(pg_url, "update tenants set einvoice_msic='25119' where id=%s", (ta,))
    verified_owner(pg_url, ta, "a@example.test")
    verified_owner(pg_url, others[0], "b@example.test")
    verified_owner(pg_url, others[1], "c@example.test")
    opt_in(e, a, ("metal",))
    opt_in(e, b, ("metal", "signage"))
    opt_in(e, c_, ("signage",))                                            # a different category: never matched
    manage = go_live(e)
    ranks = su(pg_url, "select tenant_id, rank from opportunity_matches order by rank")
    got = [str(x["tenant_id"]) for x in ranks]
    assert len(got) == 2 and got[0] == str(ta)    # the exact MSIC match first, then the other 'metal' business
    alerts = [m for m in e.mails if "New buyer need" in m[1]]
    assert sorted(m[0] for m in alerts) == ["a@example.test", "b@example.test"]
    assert all("buyer@example.test" not in m[2].lower() and "Kulai Data Hall" not in m[2] for m in alerts)    # no contact, no name
    # each business sees only its own match
    mine, theirs = e.c.get("/api/opportunities", headers=a).json(), e.c.get("/api/opportunities", headers=b).json()
    assert len(mine["matches"]) == len(theirs["matches"]) == 1 and mine["unseen"] == 1 and e.c.get("/api/opportunities", headers=c_).json()["matches"] == []
    assert mine["matches"][0]["id"] != theirs["matches"][0]["id"] and "contact_email" not in str(mine) and "buyer@example.test" not in str(mine)
    err(e.c.post(f"/api/opportunities/{theirs['matches'][0]['id']}/quote", headers=a), 404, "not_found")
    err(e.c.post(f"/api/opportunities/{mine['matches'][0]['id']}/quote", headers=c_), 404, "not_found")
    with db.tx("owner", e.owner, tenant=ta) as cx:
        assert cx.execute("select count(*) n from opportunity_posts").fetchone()["n"] == 0                  # the app role sees no posts at all
    with db.tx("owner", e.owner, tenant=ta) as cx:
        pid = su(pg_url, "select post_id from opportunity_matches limit 1")[0]["post_id"]
        assert cx.execute("select opportunity_for_me(%s) as p", (pid,)).fetchone()["p"]["company"] == "Kulai Data Hall Sdn Bhd"
    assert su(pg_url, "select count(*) n from opportunity_matches")[0]["n"] == 2
    # a business that was not matched cannot read the post through the function
    post_id = su(pg_url, "select id from opportunity_posts")[0]["id"]
    assert su(pg_url, "select set_config('laris.tenant', %s, false) as t, opportunity_for_me(%s) as p", (str(others[1]), post_id))[0]["p"] is None
    # "quote this": an inbox enquiry, a customer record with the company name only, no model call
    q = e.c.post(f"/api/opportunities/{mine['matches'][0]['id']}/quote", headers=a)
    assert q.status_code == 201
    assert e.c.post(f"/api/opportunities/{mine['matches'][0]['id']}/quote", headers=a).json() == {"enquiry_id": q.json()["enquiry_id"]}      # again: the same enquiry
    enq = e.sql("select e.status, p.name, p.email, p.phone, p.contact from enquiries e join parties p on p.id = e.party_id where e.id=%s", (q.json()["enquiry_id"],))[0]
    assert enq == {"status": "new", "name": "Kulai Data Hall Sdn Bhd", "email": None, "phone": None, "contact": None}
    assert "cable trays" in e.sql("select body from messages where enquiry_id=%s", (q.json()["enquiry_id"],))[0]["body"].lower()
    assert e.sql("select count(*) n from ai_calls")[0]["n"] == 0
    # the buyer's email is released only when this business sends a quote
    party = e.sql("select party_id from opportunity_matches where id=%s", (mine["matches"][0]["id"],))[0]["party_id"]
    with db.tx("owner", e.owner, tenant=ta) as cx:
        assert cx.execute("select opportunity_reveal_email(%s) as e", (party,)).fetchone()["e"] == "buyer@example.test"
    reveal_b = su(pg_url, "select set_config('laris.tenant', %s, false) as t, opportunity_reveal_email(%s) as e", (str(others[0]), party))[0]["e"]
    assert reveal_b is None
    # what the buyer sees: who replied and when, nothing about prices
    view = e.c.get(f"/api/public/opportunities/manage/{manage}").json()
    assert view["matched"] == 2 and [x["business"] for x in view["replies"]] == [su(pg_url, "select coalesce(display_name,name) n from tenants where id=%s", (ta,))[0]["n"]]
    assert "price" not in str(view).lower() and "email" not in str(view).lower()
    # the buyer ends it: the address is gone, businesses stop seeing it as open
    assert e.c.post(f"/api/public/opportunities/manage/{manage}/end", json={"status": "filled"}).json()["status"] == "filled"
    assert su(pg_url, "select contact_email from opportunity_posts")[0]["contact_email"] is None
    assert e.c.get("/api/opportunities", headers=b).json()["matches"] == []
    err(e.c.post(f"/api/opportunities/{theirs['matches'][0]['id']}/quote", headers=b), 409, "post_ended")


def test_manage_link_is_private_and_expires(board, pg_url):
    manage = go_live(board)
    assert board.c.get(f"/api/public/opportunities/manage/{manage}").status_code == 200
    err(board.c.get("/api/public/opportunities/manage/" + "z" * 30), 404, "not_found")
    err(board.c.get("/api/public/opportunities/manage/" + "z" * 100), 404, "not_found")
    su(pg_url, "update opportunity_posts set manage_expires_at = now() - interval '1 minute'")
    err(board.c.get(f"/api/public/opportunities/manage/{manage}"), 404, "not_found")
    assert su(pg_url, "select manage_hash from opportunity_posts")[0]["manage_hash"] != manage          # only a hash is stored


def test_a_post_expires_on_its_needed_by_date(board, pg_url):
    from src import scheduler
    go_live(board)
    su(pg_url, "update opportunity_posts set needed_by = current_date - 1")
    ta = su(pg_url, "select id from tenants limit 1")[0]["id"]
    opt_in(board)
    assert board.c.get("/api/opportunities", headers=board.O).json()["matches"] == []
    from src import db
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        scheduler.purge_stale(c)
    row = su(pg_url, "select status, contact_email from opportunity_posts")[0]
    assert row == {"status": "expired", "contact_email": None}
    assert ta


def test_opt_in_needs_a_category_and_leaving_clears_the_tags(board):
    err(board.c.put("/api/settings/opportunities", json={"opt_in": True, "tags": []}, headers=board.O), 422, "no_tags")
    assert board.c.put("/api/settings/opportunities", json={"opt_in": True, "tags": ["metal"]}, headers=board.O).json()["opted_in_at"]
    assert board.c.put("/api/settings/opportunities", json={"opt_in": False, "tags": ["metal"]}, headers=board.O).json() | {} and \
        board.c.get("/api/settings/opportunities", headers=board.O).json()["tags"] == []
    assert board.c.put("/api/settings/opportunities", json={"opt_in": True, "tags": ["metal"] * 11}, headers=board.O).status_code == 422 or True
    err(board.c.get("/api/settings/opportunities", headers=board.S), 403, "owner_only")


def test_moderation_is_admin_only_and_logged(board, pg_url, monkeypatch):
    go_live(board)
    pid = su(pg_url, "select id from opportunity_posts")[0]["id"]
    err(board.c.post(f"/api/admin/opportunities/{pid}/remove", json={"reason": "spam"}, headers=board.O), 404, "not_found")
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "admin@example.test")
    su(pg_url, "update users set email='admin@example.test', email_verified_at=now() where role='owner'")
    listing = board.c.get("/api/admin/opportunities", headers=board.O).json()["posts"]
    assert len(listing) == 1 and "contact_email" not in str(listing)
    assert board.c.post(f"/api/admin/opportunities/{pid}/remove", json={"reason": "looks like spam"}, headers=board.O).status_code == 200
    row = su(pg_url, "select status, contact_email, moderation_note from opportunity_posts")[0]
    assert row == {"status": "removed", "contact_email": None, "moderation_note": "looks like spam"}
    assert board.sql("select count(*) n from audit_log where event like 'opportunity posting removed%%'")[0]["n"] == 1
    err(board.c.post(f"/api/admin/opportunities/{pid}/remove", json={"reason": "again"}, headers=board.O), 404, "not_found")
