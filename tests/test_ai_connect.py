"""An AI tool connected in the browser: sign in, Allow, tokens; several businesses, each allowed by its own owner; limits that hold."""
import base64
import hashlib
import io
import json
import zipfile
from urllib.parse import parse_qs, urlsplit

from support.fixtures import env, pg_url  # noqa: F401
from src import auth
from src.api import ai_site

PW = "correct horse battery"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).decode().rstrip("=")
BACK = "http://localhost:51234/callback"


def sign_in(e, uid, name, agree=True):
    e.sql("update users set password_hash=%s, username=%s, email='o@example.test', email_verified_at=now() where id=%s", (auth.hash_password(PW), name, uid))
    auth._ACCT.clear(), auth._IPS.clear()
    H = {"Authorization": "Bearer " + e.c.post("/api/login", json={"username": name, "password": PW}).json()["token"]}
    if agree:
        assert e.c.post("/api/settings/ai", json={"mode": "rag", "accept_disclosure": True}, headers=H).status_code == 200
    return H


def second(e):
    """The same person's other business, with one customer of its own."""
    t = e.sql("insert into tenants(name, trade_template, min_margin_pct) select 'Second Sdn Bhd', trade_template, min_margin_pct from tenants limit 1 returning id")[0]["id"]
    role = e.sql("select id from roles where tenant_id=%s and key='owner'", (t,))[0]["id"]
    u = e.sql("insert into users(tenant_id, name, role, role_id) values (%s,'Boss','owner',%s) returning id", (t, role))[0]["id"]
    e.sql("insert into parties(tenant_id, role, name, address) values (%s,'customer','Hidden Name','Jalan Secondonly')", (t,))
    return t, u


def client(e, uris=("http://localhost/callback",), name="Claude Code"):
    r = e.c.post("/api/oauth/register", json={"redirect_uris": list(uris), "client_name": name, "grant_types": ["authorization_code"], "scope": "x"})
    assert r.status_code == 201, r.text
    return r.json()["client_id"]


def allow(e, H, cid, **kw):
    return e.c.post("/api/me/ai-connect", headers=H, json={"client_id": cid, "redirect_uri": BACK, "code_challenge": CHALLENGE, "tools": ["search", "list_products", "price_items"],
                                                             "sources": ["quotes", "contacts", "catalog"], "days": 90, **kw})


def finish(e, ticket):
    return e.c.post("/api/oauth/finish", json={"ticket": ticket, "state": "s1"})


def token(e, cid, **kw):
    return e.c.post("/api/oauth/token", data={"client_id": cid, **kw})


def code_of(e, ticket):
    to = finish(e, ticket).json()["to"]
    q = parse_qs(urlsplit(to).query)
    assert to.startswith(BACK + "?") and q["state"] == ["s1"] and q["iss"]
    return q["code"][0]


def swap(e, cid, code, **kw):
    return token(e, cid, grant_type="authorization_code", code=code, redirect_uri=BACK, code_verifier=VERIFIER, **kw)


def connected(e, *people, **kw):
    cid, ticket = client(e), None
    for H in people:
        r = allow(e, H, cid, **({"ticket": ticket} if ticket else {}), **kw)
        assert r.status_code == 200, r.text
        ticket = r.json()["ticket"]
    t = swap(e, cid, code_of(e, ticket))
    assert t.status_code == 200, t.text
    return cid, t.json()


def rpc(e, tok, method, **params):
    return e.c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers={"Authorization": f"Bearer {tok}"})


def tool(e, tok, name, **args):
    r = rpc(e, tok, "tools/call", name=name, arguments=args)
    assert r.status_code == 200, r.text
    x = r.json()["result"]
    return json.loads(x["content"][0]["text"]), x["isError"]


def test_a_tool_finds_the_sign_in_page_by_itself(env):
    r = env.c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert r.status_code == 401
    where = r.headers["www-authenticate"].split('"')[1]
    meta = env.c.get(urlsplit(where).path).json()
    assert meta["resource"].endswith("/api/mcp")
    srv = env.c.get("/.well-known/oauth-authorization-server").json()
    assert srv["issuer"] == meta["authorization_servers"][0] and srv["code_challenge_methods_supported"] == ["S256"]
    cid = client(env)
    go = lambda **kw: env.c.get("/api/oauth/authorize", follow_redirects=False, params={"client_id": cid, "redirect_uri": BACK, "response_type": "code",  # noqa: E731
                                "code_challenge": CHALLENGE, "code_challenge_method": "S256", "state": "s1", "resource": meta["resource"], **kw}).headers["location"]
    assert "/#/ai-connect?name=Claude+Code&" in go()
    assert go(code_challenge_method="plain").startswith(BACK + "?error=invalid_request")
    assert go(resource="https://other.test/mcp").startswith(BACK + "?error=invalid_target")
    for bad in ({"redirect_uri": "https://evil.test/callback"}, {"client_id": cid[:-1] + ("0" if cid[-1] != "0" else "1")}, {"client_id": "x"}, {"redirect_uri": "http://localhost/other"}):
        assert "/#/ai-connect?error=unknown" in go(**bad), "an address nobody registered is never opened"


def test_only_safe_return_addresses_are_accepted(env):
    for u in ("http://evil.test/cb", "javascript:alert(1)", "https://a@evil.test/cb", "https://x.test/cb#frag", "https://x.test/\ncb", "ftp://localhost/", "https://x.test:99999/", "//x.test"):
        assert env.c.post("/api/oauth/register", json={"redirect_uris": [u]}).json() == {"error": "invalid_redirect_uri", "error_description": "use https, or http on localhost"}, u


def test_allow_needs_the_owner_the_consent_and_a_fresh_sign_in(env):
    e, cid = env, client(env)
    assert allow(e, e.S, cid).json()["error"]["code"] == "owner_only"
    H = sign_in(e, e.owner, "boss", agree=False)
    assert allow(e, H, cid).json()["error"]["code"] == "ai_consent_required"
    e.c.post("/api/settings/ai", json={"mode": "rag", "accept_disclosure": True}, headers=H)
    assert allow(e, H, "x." + "0" * 64).json()["error"]["code"] == "bad_client"
    e.sql("update sessions set created_at = now() - interval '6 minutes'")
    assert allow(e, H, cid).json()["error"]["code"] == "password_needed"
    assert allow(e, H, cid, password=PW).status_code == 200
    assert e.c.get("/api/settings/api-keys", headers=H).json() == [], "nothing is listed before the tool has collected its tokens"


def test_the_code_works_once_and_only_for_this_tool(env):
    e, H = env, sign_in(env, env.owner, "boss")
    for wrong in ({"code_verifier": "w" * 50}, {"redirect_uri": "http://localhost:1/callback"}, {"client_id": client(e, name="Other")}):
        cid = client(e)
        code = code_of(e, allow(e, H, cid).json()["ticket"])
        args = {"grant_type": "authorization_code", "code": code, "redirect_uri": BACK, "code_verifier": VERIFIER, "client_id": cid}
        assert e.c.post("/api/oauth/token", data={**args, **wrong}).json() == {"error": "invalid_grant"}
        assert e.c.post("/api/oauth/token", data=args).json() == {"error": "invalid_grant"}, "a failed try burns the code"
    cid = client(e)
    ticket = allow(e, H, cid).json()["ticket"]
    code = code_of(e, ticket)
    assert finish(e, ticket).status_code == 409
    t = swap(e, cid, code).json()
    assert rpc(e, t["access_token"], "ping").status_code == 200
    assert swap(e, cid, code).json() == {"error": "invalid_grant"}
    assert rpc(e, t["access_token"], "ping").status_code == 401, "a code used twice ends the connection"
    late = allow(e, H, cid).json()["ticket"]
    code = code_of(e, late)
    e.sql("update mcp_links set expires_at = now() - interval '1 second'")
    assert swap(e, cid, code).json() == {"error": "invalid_grant"}


def test_refresh_rotates_and_a_stolen_token_ends_the_connection(env):
    e, H = env, sign_in(env, env.owner, "boss")
    cid, t = connected(e, H)
    again = lambda f, c=cid: token(e, c, grant_type="refresh_token", refresh_token=f)  # noqa: E731
    assert again(t["refresh_token"], client(e, name="Other")).status_code == 400
    n = again(t["refresh_token"]).json()
    assert n["refresh_token"] != t["refresh_token"] and rpc(e, n["access_token"], "ping").status_code == 200
    assert again(t["refresh_token"]).status_code == 200, "two windows of one tool may refresh at the same moment"
    assert rpc(e, n["refresh_token"], "ping").status_code == 401, "a refresh token opens nothing itself"
    e.sql("update mcp_tokens set used_at = now() - interval '2 minutes' where used_at is not null")
    assert again(t["refresh_token"]).json() == {"error": "invalid_grant"}
    assert rpc(e, n["access_token"], "ping").status_code == 401 and again(n["refresh_token"]).status_code == 400
    cid, t = connected(e, H)
    e.sql("update mcp_tokens set expires_at = now() - interval '1 second' where kind='access'")
    assert rpc(e, t["access_token"], "ping").status_code == 401
    assert e.c.post("/api/oauth/revoke", data={"token": t["refresh_token"]}).status_code == 200
    assert again(t["refresh_token"], cid).status_code == 400


def test_one_connection_two_businesses_each_kept_apart(env):
    e = env
    e.stock_costs()
    A = sign_in(e, e.owner, "boss")
    t2, u2 = second(e)
    B = sign_in(e, u2, "boss2")
    first = e.sql("select coalesce(display_name, name) n from tenants where id <> %s", (t2,))[0]["n"]
    _, t = connected(e, A, B)
    tok = t["access_token"]
    tools = {x["name"]: x for x in rpc(e, tok, "tools/list").json()["result"]["tools"]}
    off = {n for n, x in tools.items() if x["description"].startswith("NOT SWITCHED ON")}
    assert off == {"get_document_template", "save_document_template", "list_forms", "get_form", "save_form", "list_form_answers", *ai_site.TICK} and set(tools) - off == {"list_businesses", "search", "list_products", "price_items"} and "business" in tools["search"]["inputSchema"]["required"]
    assert {b["business"] for b in tool(e, tok, "list_businesses")[0]} == {first, "Second Sdn Bhd"}
    out, bad = tool(e, tok, "search", query="filament OR secondonly OR supplier OR customer")
    assert bad and "Say which business" in out["error"]
    q = "secondonly"
    assert tool(e, tok, "search", business=first, query=q)[0]["passages"] == []
    hit = tool(e, tok, "search", business="Second Sdn Bhd", query=q)[0]["passages"]
    assert len(hit) == 1 and "Hidden Name" not in str(hit)
    # B's owner sees and ends B's part only
    kb = e.c.get("/api/settings/api-keys", headers=B).json()
    assert len(kb) == 1 and kb[0]["linked"] and kb[0]["name"] == "Claude Code" and kb[0]["allowed_by"] == "Boss"
    ka = e.c.get("/api/settings/api-keys", headers=A).json()[0]["id"]
    assert e.c.delete(f"/api/settings/api-keys/{ka}", headers=B).status_code == 404 and e.c.patch(f"/api/settings/api-keys/{ka}", json={"paused": True}, headers=B).status_code == 404
    e.c.patch(f"/api/settings/api-keys/{kb[0]['id']}", json={"paused": True}, headers=B)
    out, bad = tool(e, tok, "search", business="Second Sdn Bhd", query=q)
    assert bad and out["code"] == "paused" and not tool(e, tok, "search", business=first, query="filament")[1]
    assert e.c.delete(f"/api/settings/api-keys/{kb[0]['id']}", headers=B).status_code == 200
    assert not tool(e, tok, "search", query="filament")[1], "one business left: no need to say which"
    assert e.c.delete(f"/api/settings/api-keys/{ka}", headers=A).status_code == 200
    assert rpc(e, tok, "ping").status_code == 401


def test_a_business_that_limits_addresses_tells_nothing_elsewhere(env):
    e = env
    A = sign_in(e, e.owner, "boss")
    t2, u2 = second(e)
    B = sign_in(e, u2, "boss2")
    tok = connected(e, A, B, note="keep this inside")[1]["access_token"]
    e.sql("update tenants set ip_allowlist=%s where id=%s", (["203.0.113.0/24"], t2))
    seen = rpc(e, tok, "initialize").text + rpc(e, tok, "tools/list").text + str(tool(e, tok, "list_businesses"))
    assert "Second Sdn Bhd" not in seen and "keep this inside" in seen
    out, bad = tool(e, tok, "search", query="filament")
    assert bad and "Say which business" in out["error"], "never answers from the other business without being asked"
    e.sql("update tenants set ip_allowlist=%s", (["203.0.113.0/24"],))
    r = rpc(e, tok, "initialize")
    assert (r.status_code, r.json()["error"]["code"]) == (403, "ip_blocked") and "inside" not in r.text


def test_a_ticket_belongs_to_one_tool_and_one_request(env):
    e, H = env, sign_in(env, env.owner, "boss")
    ticket = allow(e, H, client(e)).json()["ticket"]
    assert allow(e, H, client(e, name="Other"), ticket=ticket).json()["error"]["code"] == "start_again"
    assert allow(e, H, client(e), ticket="nope").json()["error"]["code"] == "start_again"
    assert finish(e, "nope").status_code == 409


def test_the_owners_limits_hold_and_can_be_changed_later(env):
    e = env
    e.stock_costs()
    H = sign_in(e, e.owner, "boss")
    _, t = connected(e, H, tools=["search"], sources=["contacts"], note="Answer in Malay.")
    tok = t["access_token"]
    assert [x["name"] for x in rpc(e, tok, "tools/list").json()["result"]["tools"] if not x["description"].startswith("NOT SWITCHED ON")] == ["search"]
    assert "Answer in Malay." in rpc(e, tok, "initialize").json()["result"]["instructions"]
    assert tool(e, tok, "price_items", items=[{"recipe_key": "print_part_small", "qty": 1}])[1] is True
    a = tool(e, tok, "search", query="filament")[0]
    assert {p["source"] for p in a["passages"]} == {"contacts"} and set(a["denied_sources"]) == {"quotes", "catalog", "costs", "supplier_docs"}
    kid = e.c.get("/api/settings/api-keys", headers=H).json()[0]["id"]
    edit = lambda **b: e.c.patch(f"/api/settings/api-keys/{kid}", json=b, headers=H).status_code  # noqa: E731
    assert edit(sources=["costs"], tools=["search", "price_items"], note="", name="My tool", days=0) == 200
    b = tool(e, tok, "search", query="filament")[0]
    assert {p["source"] for p in b["passages"]} == {"costs"} and "contacts" in b["denied_sources"]
    assert "Malay" not in rpc(e, tok, "initialize").json()["result"]["instructions"]
    k = e.c.get("/api/settings/api-keys", headers=H).json()[0]
    assert (k["name"], k["note"], k["expires_at"], k["paused"]) == ("My tool", None, None, False)
    assert edit(sources=["passwords"]) == 422 and edit(days=7) == 422 and edit(name="  ") == 422 and edit(tools=[]) == 422
    e.sql("update api_keys set expires_at = now() - interval '1 second'")
    assert tool(e, tok, "search", query="filament")[0]["code"] == "expired"
    assert edit(days=30) == 200 and not tool(e, tok, "search", query="filament")[1]
    e.sql("update users set active=false where id=%s", (e.owner,))
    assert tool(e, tok, "search", query="filament")[0]["code"] == "owner_gone"


def test_withdrawing_the_consent_stops_it(env):
    e, H = env, sign_in(env, env.owner, "boss")
    _, t = connected(e, H)
    e.c.post("/api/settings/ai", json={"mode": "off"}, headers=H)
    assert tool(e, t["access_token"], "list_products")[0]["code"] == "ai_consent_required"


def test_a_copied_key_takes_the_same_limits(env):
    e, H = env, sign_in(env, env.owner, "boss")
    role = e.sql("select id from roles where key='staff'")[0]["id"]
    ai = e.c.post("/api/settings/api-keys", json={"name": "Script", "mcp_role_id": str(role)}, headers=H).json()
    plain = e.c.post("/api/settings/api-keys", json={"name": "ERP"}, headers=H).json()
    edit = lambda k, **b: e.c.patch(f"/api/settings/api-keys/{k['id']}", json=b, headers=H)  # noqa: E731
    assert edit(ai, sources=["contacts", "costs"]).status_code == 200
    assert "costs" in tool(e, ai["key"], "search", query="filament")[0]["denied_sources"], "never more than its role"
    assert edit(plain, tools=["search"]).json()["error"]["code"] == "not_an_mcp_key"
    price = lambda: e.c.get("/api/v1/recipes", headers={"X-API-Key": plain["key"]}).status_code  # noqa: E731
    assert price() == 200 and edit(plain, paused=True).status_code == 200 and price() == 401
    assert edit(plain, paused=False).status_code == 200 and price() == 200
    e.sql("update api_keys set expires_at = now() - interval '1 second'")
    assert price() == 401 and rpc(e, ai["key"], "ping").json()["error"]["code"] == "expired"


# ---- document templates: only when the owner ticked it, and never in use before the owner says so
def test_a_tool_without_the_tick_says_how_the_owner_switches_it_on(env):
    H = sign_in(env, env.owner, "boss")
    tok = connected(env, H)[1]["access_token"]
    listed = {x["name"]: x["description"] for x in rpc(env, tok, "tools/list").json()["result"]["tools"]}
    assert listed["save_document_template"].startswith("NOT SWITCHED ON") and "list_orders" not in listed
    for name in ("get_document_template", "save_document_template"):
        got, bad = tool(env, tok, name, kind="invoice", xml="<x/>")
        assert bad and got["code"] == "not_switched_on" and "Claude Code" in got["tell_the_user"] and "Suggest a new look" in got["tell_the_user"]
    assert not env.sql("select 1 from doc_template_drafts")


def test_a_suggested_template_waits_for_the_owner(env):
    e, H = env, sign_in(env, env.owner, "boss")
    tok = connected(e, H, tools=["document_templates", "list_orders"])[1]["access_token"]  # every tick of the page is accepted
    page, bad = tool(e, tok, "get_document_template", kind="invoice")
    assert not bad and "{{doc_no}}" in page["xml"] and "bank_details" in page["words"]
    base = "/api/settings/doc-templates"
    state = lambda: next(x for x in e.c.get(base, headers=H).json()["stages"] if x["stage"] == "invoice")  # noqa: E731
    for edits, why in (([{"old": "nowhere to be found", "new": "x"}], "occurs 0 times"), ([{"old": "<w:p>", "new": "x"}], "Nothing was saved"), ([{"old": "{{bank_details}}", "new": "</w:t>"}], "damaged"),
                       ([{"old": "{{bank_details}}", "new": '</w:t></w:r><w:r><w:instrText>DDEAUTO c:\\\\x</w:instrText></w:r><w:r><w:t>'}], "opens another program"),
                       ([{"old": "<w:body>", "new": '<w:body><w:p r:id="rId999"/>'}], "not in the file")):
        got, bad = tool(e, tok, "save_document_template", kind="invoice", edits=edits)
        assert bad and why in got["error"], (edits, got)
    assert state()["draft"] is None
    got, bad = tool(e, tok, "save_document_template", kind="invoice", edits=[{"old": "{{bank_details}}", "new": "Pay to 1234567890"}])
    assert not bad and got["saved"] == "waiting for the owner"
    x = state()
    assert x["filename"] is None, "nothing is in use before the owner says so"
    assert any("1234567890" in line for line in x["draft"]["added"]) and x["draft"]["left_out"] == ["bank_details"] and x["draft"]["made_by"] == "Claude Code"
    assert e.c.get(f"{base}/invoice/draft", headers=H).content[:2] == b"PK"
    assert e.c.post(f"{base}/invoice/draft", json={"use": False}, headers=H).status_code == 200 and state()["draft"] is None and state()["filename"] is None
    assert not tool(e, tok, "save_document_template", kind="invoice", edits=[{"old": "{{bank_details}}", "new": "Thank you. {{bank_details}}"}])[1]
    assert e.c.post(f"{base}/invoice/draft", json={"use": True}, headers=H).json()["used"] and state()["filename"] == "invoice-template.docx" and state()["draft"] is None
    assert "Thank you." in tool(e, tok, "get_document_template", kind="invoice")[0]["xml"]
    assert any(a["actor"] == "AI tool: Claude Code" for a in e.sql("select actor from audit_log where event like 'template for invoice suggested%%'"))


# ---- forms: each of the two ticks for itself, and customers see nothing before the owner publishes
def test_a_tool_writes_a_form_as_a_draft_and_reads_answers_without_who_it_was(env):
    from test_forms import send
    e, H = env, sign_in(env, env.owner, "boss")
    none = connected(e, H)[1]["access_token"]
    for name in ("list_forms", "get_form", "save_form", "list_form_answers"):
        got, bad = tool(e, none, name, form={"title": "x"})
        assert bad and got["code"] == "not_switched_on"
    writes, answers = (connected(e, H, tools=[x])[1]["access_token"] for x in ("forms", "form_answers"))
    assert tool(e, writes, "list_form_answers")[0]["code"] == tool(e, answers, "save_form", form={"title": "x"})[0]["code"] == "not_switched_on"
    for form, why in (({"questions": [{"type": "shortt"}]}, "questions.0.type"), (None, "form:"), ({"extra": 1}, "extra"), ({"questions": [{"type": "short", "label": "Your password"}]}, "password")):
        got, bad = tool(e, writes, "save_form", form=form)
        assert bad and why in got["error"], got
    assert not e.sql("select 1 from forms")
    got, bad = tool(e, writes, "save_form", form={"title": "Order", "questions": [{"type": "short", "label": "What for?"}, {"type": "photo", "label": "Idea"}]})
    assert not bad and got["saved"] == "as a draft"
    fid = got["form_id"]
    f = tool(e, writes, "list_forms")[0][0]
    assert f["form_id"] == fid and f["customers_can_open_it"] is False and e.c.get(f["path"]).status_code == 404
    form = tool(e, writes, "get_form", form_id=fid)[0]["form"]
    live = e.c.post(f"/api/forms/{fid}/publish", headers=H).json()
    form["questions"][0]["label"] = "What is it for?"
    assert not tool(e, writes, "save_form", form=form, form_id=fid)[1]
    assert "What for?" in e.c.get(f"/f/{live['slug']}").text and e.c.get(f"/api/forms/{fid}", headers=H).json()["changed"] is True
    assert e.c.get(f"/api/forms/{fid}/versions", headers=H).json()["versions"], "what it was before can be taken back"
    assert send(e, live, {"name": "Aina Binti", "phone": "012-345 6789", "email": "a@b.co", "q_" + form["questions"][0]["id"]: "for Aina Binti, call 012-345 6789"}).status_code == 200
    got, bad = tool(e, answers, "list_form_answers", form_id=fid)
    said = str(got)
    assert not bad and got[0]["form"] == "Order" and "for [NAME_1]" in said and not any(x in said for x in ("Aina", "6789", "a@b.co"))
    assert tool(e, answers, "list_form_answers", form_id="nope")[1] and tool(e, answers, "list_form_answers", limit=51)[1] and tool(e, writes, "get_form", form_id=str(e.tenant_id) if hasattr(e, "tenant_id") else "00000000-0000-0000-0000-000000000000")[1]
    assert any(a["actor"] == "AI tool: Claude Code" for a in e.sql("select actor from audit_log where entity='forms'"))


def test_the_words_of_the_message_are_the_words_on_the_page():
    from pathlib import Path
    from src.api import ai_connect, mcp
    page = (Path(__file__).parents[1] / "web/src/aiLimits.tsx").read_text(encoding="utf-8")
    assert set(mcp.LABEL) == set(ai_connect.TOOLS) and all(f"['{k}', x('{v}'" in page for k, v in mcp.LABEL.items())


# ---- the website: writing it and putting it in front of customers are two ticks
def test_a_tool_writes_uploads_publishes_and_shares_the_website(env):
    e, H = env, sign_in(env, env.owner, "boss")
    none = connected(e, H)[1]["access_token"]
    for name in ai_site.TICK:
        assert tool(e, none, name)[0]["code"] == "not_switched_on", name
    writes, both = (connected(e, H, tools=x)[1]["access_token"] for x in (["website"], ["website", "website_publish"]))
    for name in ai_site.SEES:
        assert tool(e, writes, name, which="made_in_laris", what="website", on=True)[0]["code"] == "not_switched_on"

    # the one made in LARIS
    site = tool(e, writes, "get_website")[0]["website"]
    for bad, why in (({"blocks": [{"type": "html", "text": "x"}]}, "blocks.0"), ({"tagline": 3}, "tagline"), (None, "website:"), ({"scripts": "x"}, "scripts")):
        got, no = tool(e, writes, "save_website", website=bad)
        assert no and why in got["error"], got
    got = tool(e, writes, "save_website", website={**site, "tagline": "Signs that last", "blocks": [{"type": "text", "text": ""}]})[0]
    assert got["missing_before_publishing"] == [{"page": "front page", "section": 0, "what": "write the text"}]
    got, no = tool(e, both, "publish_website", which="made_in_laris")
    assert no and got["code"] == "unfinished" and got["missing"]
    tool(e, writes, "save_website", website={**site, "tagline": "Signs that last", "blocks": [{"type": "text", "text": "Hello"}]})
    got, no = tool(e, both, "publish_website", which="made_in_laris")
    assert not no and got["customers_can_open_it"] is False and "switched off" in got["tell_the_user"]
    at = urlsplit(tool(e, both, "share_website", what="website", on=True)[0]["address"]).path
    see = lambda p="": e.c.get(at + p, follow_redirects=False)  # noqa: E731
    assert "Signs that last" in see().text
    secret = urlsplit(tool(e, both, "share_website", what="draft", on=True)[0]["address"]).path
    assert e.c.get(secret).status_code == 200 and tool(e, both, "share_website", what="draft", on=False)[0] == {"shared": False, "address": None}
    assert e.c.get(secret, follow_redirects=False).status_code == 307

    # one of its own files: waits, and once customers see it only who may publish changes it
    page = lambda s: [{"path": "index.html", "text": f"<h1>{s} {{{{shop.name}}}}</h1>"}]  # noqa: E731
    for files, why in (([{"path": "index.html", "text": "<input type=password>"}], "password"), ([{"path": "a.html", "text": "x"}], "index.html"), ("x", "files")):
        got, no = tool(e, writes, "upload_website_files", files=files)
        assert no and why in got["error"], got
    got, no = tool(e, writes, "upload_website_files", files=[*page("One"), {"path": "css/a.css", "text": "h1{}"}, {"path": "../out.html", "text": "x"}])
    assert not no and "Signs that last" in see().text and "<h1>One " in e.c.get(urlsplit(got["look_at_it"]).path).text
    assert {f["path"] for f in tool(e, writes, "get_website_files")[0]["files"]} == {"index.html", "css/a.css"} and "One" in tool(e, writes, "get_website_files", path="index.html")[0]["text"]
    assert not tool(e, both, "publish_website", which="own_files")[1] and "<h1>One " in see().text
    assert tool(e, writes, "upload_website_files", files=page("Two"))[0]["code"] == tool(e, writes, "website_upload_link", what="website_zip")[0]["code"] == "not_switched_on"
    assert not tool(e, both, "upload_website_files", files=page("Two"), remove=["css/a.css"])[1] and "<h1>Two " in see().text and see("css/a.css").status_code == 404
    link = lambda what, tok=both: urlsplit(tool(e, tok, "website_upload_link", what=what)[0]["address"]).path  # noqa: E731
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("dist/index.html", "<h1>Three</h1>")
    once = link("website_zip")
    assert e.c.put(once, content=b"not a zip").status_code == 422 and e.c.put(once, content=z.getvalue()).status_code == 201, "a refused file leaves the address as it was"
    assert "Three" in see().text and e.c.put(once, content=z.getvalue()).status_code == 404
    from test_shop import photo
    pic = e.c.put(link("picture", writes), content=photo((60, 60))).json()["picture_id"]
    assert e.sql("select 1 from shop_pictures where id=%s", (pic,))
    late, ended = link("picture"), link("picture", writes)
    e.sql("update website_uploads set expires_at = now() where token_hash=%s", (auth.token_hash(late.rsplit("/", 1)[1]),))
    e.sql("update api_keys set tools='{search}' where tools='{website}'")
    assert e.c.put(late, content=photo((60, 60))).status_code == e.c.put(ended, content=photo((60, 60))).status_code == 404
    assert not tool(e, both, "publish_website", which="made_in_laris")[1] and "Signs that last" in see().text, "and back to the one made in LARIS"
    assert tool(e, both, "share_website", what="website", on=False)[0]["shared"] is False and see().status_code == 307
    said = {a["event"] for a in e.sql("select event from audit_log where actor='AI tool: Claude Code'")}
    assert {"website published", "website draft written by an AI tool", "public storefront switched on", "own shop website shown to customers"} <= said
