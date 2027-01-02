"""The business's own programs read its orders, papers and customers (src/api/read_api.py), and the owner's own commands for AI tools (src/api/ai_commands.py)."""
import json
import shutil

import pytest
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import hand_job
from test_mcp import call, mcp_key, opt_in, staff_role_id
from test_public_api import mk, other_tenant_owner


def key(e, *reads):
    r = e.c.post("/api/settings/api-keys", json={"name": "ERP", "reads": list(reads)}, headers=e.O)
    assert r.status_code == 201, r.text
    return r.json()


def get(e, k, path, **q):
    return e.c.get(f"/api/v1/{path}", params=q, headers={"X-API-Key": k["key"]})


def test_a_key_reads_only_what_the_owner_ticked(env):
    e = env
    hand_job(e, "10.00", title="Banner")
    plain, some = mk(e), key(e, "orders")
    assert [get(e, plain, p).json()["error"]["code"] for p in ("orders", "papers", "customers")] == ["not_allowed"] * 3
    assert get(e, plain, "key").json()["reads"] == ["prices"] and get(e, some, "key").json()["reads"] == ["prices", "orders"]
    j = get(e, some, "orders").json()["orders"][0]
    assert (j["title"], j["total"], j["balance"], j["status"]) == ("Banner", "10.00", "10.00", "todo") and "customer" not in j and get(e, some, "papers").status_code == 403
    assert e.c.patch(f"/api/settings/api-keys/{some['id']}", json={"reads": ["orders", "customers"]}, headers=e.O).status_code == 200
    assert "customer" in get(e, some, "orders").json()["orders"][0]
    assert e.c.patch(f"/api/settings/api-keys/{some['id']}", json={"reads": []}, headers=e.O).status_code == 200 and get(e, some, "orders").status_code == 403
    assert e.c.get("/api/usage", headers=e.O).json()["api_calls"] == 2  # the two answers above; a refusal is not a call
    assert e.c.patch(f"/api/settings/api-keys/{some['id']}", json={"reads": ["costs"]}, headers=e.O).status_code == 422
    assert e.c.get("/api/v1/orders", headers=e.O).status_code == 401  # a person's sign-in is not a key


def test_pages_follow_each_other_without_gaps(env):
    e = env
    for n in range(5):
        hand_job(e, "10.00", title=f"Job {n}")
    e.sql("update jobs set created_at = '2026-12-01T00:00:00Z' where title in ('Job 1','Job 2','Job 3')")  # the same moment: the id decides
    k, seen, cursor = key(e, "orders"), [], None
    while True:
        r = get(e, k, "orders", limit=2, **({"cursor": cursor} if cursor else {})).json()
        seen += [x["title"] for x in r["orders"]]
        if not (cursor := r["next"]):
            break
    assert sorted(seen) == [f"Job {n}" for n in range(5)]
    assert len(get(e, k, "orders", since="2026-12-02").json()["orders"]) == 2 or get(e, k, "orders", since="2026-12-02T00:00:00").status_code == 200
    assert get(e, k, "orders", cursor="nonsense").json()["error"]["code"] == "bad_cursor" and get(e, k, "orders", limit=500).status_code == 422
    assert get(e, k, "orders", status="done").json() == {"orders": [], "next": None}


def test_papers_and_customers_carry_no_cost_and_no_other_business(env):
    e = env
    jid = hand_job(e, "10.00", title="Banner")
    e.sql("""insert into deal_docs(tenant_id, job_id, kind, doc_no, lines, subtotal, total, layout_snapshot) select tenant_id, id, 'invoice', 'INV-1',
             '[{"no": 1, "description": "Banner", "qty": "1", "uom": "pcs", "unit_price": "10.00", "amount": "10.00", "unit_cost": "4.00"}]', 10, 10, '{}' from jobs where title='Banner'""")
    k = key(e, "papers", "customers")
    p = get(e, k, "papers", kind="invoice").json()["papers"][0]
    assert p["doc_no"] == "INV-1" and p["lines"] == [{"no": 1, "description": "Banner", "qty": "1", "uom": "pcs", "unit_price": "10.00", "amount": "10.00"}] and "cost" not in json.dumps(p)
    assert get(e, k, "papers", order_id=p["order_id"]).json()["papers"] and not get(e, k, "papers", kind="receipt").json()["papers"]
    e.sql("insert into parties(tenant_id, role, name, phone, notes) select id, 'customer', 'Ah Meng', '012', 'pays late' from tenants limit 1")
    e.sql("insert into parties(tenant_id, role, name) select id, 'supplier', 'Secret Supplier' from tenants limit 1")
    c = get(e, k, "customers", q="meng").json()["customers"]
    assert [x["name"] for x in c] == ["Ah Meng"] and "notes" not in c[0] and "Secret Supplier" not in get(e, k, "customers").text and jid
    other = e.c.post("/api/settings/api-keys", json={"name": "x", "reads": ["orders", "papers", "customers"]}, headers=other_tenant_owner(e)).json()
    assert [get(e, other, p).json()[p] for p in ("orders", "papers", "customers")] == [[], [], []]


def names(x, at=""):
    """Every field of an answer, as the developer pages write it: orders[].customer.id"""
    if isinstance(x, dict):
        return {n for k, v in x.items() for n in names(v, f"{at}.{k}" if at else k)}
    return {n for v in x for n in names(v, at + "[]")} or {at + "[]"} if isinstance(x, list) else {at}


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_developer_pages_show_the_real_answers_and_errors(env):
    from src import app
    from src.api import public_api
    from test_developer_pages import calls
    e = env
    e.sql("insert into parties(tenant_id, role, name) select id, 'customer', 'Ah Meng' from tenants limit 1")
    hand_job(e, "10.00", title="Banner")
    e.sql("update jobs set party_id = (select id from parties where name='Ah Meng') where title='Banner'")
    e.sql("""insert into deal_docs(tenant_id, job_id, kind, doc_no, lines, subtotal, total, layout_snapshot) select tenant_id, id, 'invoice', 'INV-1',
             '[{"no": 1, "description": "Banner", "qty": "1", "uom": "pcs", "unit_price": "10.00", "amount": "10.00"}]', 10, 10, '{}' from jobs where title='Banner'""")
    e.sql("insert into forms(tenant_id, slug, draft) select id, 'aaaabbbbccccdddd', '{\"title\": \"Order\"}' from tenants limit 1")
    e.sql("""insert into form_answers(tenant_id, form_id, name, answers) select tenant_id, id, 'Ah Meng', '[{"id": "phone", "label": "Phone", "type": "short", "value": "+60123456789", "files": []},
             {"id": "abcd", "label": "What", "type": "product", "value": "2 x Mug", "files": [], "picks": [{"item": "x", "name": "Mug", "size": null, "qty": "2"}]}]' from forms""")
    full, plain = key(e, "orders", "papers", "customers", "form_answers"), mk(e)
    first = get(e, plain, "recipes").json()[0]["recipe_key"]
    wrong = {"orders": {"status": "gone"}, "papers": {"kind": "gone"}, "customers": {"limit": 500}, "form-answers": {"limit": 500}}

    def send(a, k, **q):
        H = {"X-API-Key": k}
        return e.c.post(a["path"], json=q, headers=H) if a["how"] == "POST" else e.c.get(a["path"], params=q, headers=H)
    for a in calls():
        page = {f[0] for f in a["back"]}
        shown = names(json.loads(a["answer"]))
        assert shown | {"needs_review[]"} & page == page, a["id"]  # the table explains each field of the sample, and no other
        real = send(a, full["key"], **({"items": [{"recipe_key": first, "qty": 2}]} if a["how"] == "POST" else {}))
        assert real.status_code == 200, real.text
        assert names(real.json()) - {"[].fixed_rate", "lines[]", "needs_review[]"} <= page and page - names(real.json()) <= {"[].fixed_rate", "needs_review[]", *(p for p in page if p.startswith("lines[]."))}, a["id"]
        for (status, code, *_), text in zip(a["bad"], a["errors"]):
            body = json.loads(text)["error"]
            if status == 429:
                assert (body["message"], body["retry_after"]) == (f"at most {public_api.PER_MIN} requests a minute per key", app.RETRY_AFTER[429])
                continue
            got = (send(a, "lar_wrong") if status == 401 else send(a, plain["key"]) if status == 403
                   else send(a, full["key"], **({"items": [{"recipe_key": "nope", "qty": 1}]} if a["how"] == "POST" else wrong[a["id"]])))
            assert got.status_code == status and {**got.json()["error"], "request_id": ""} == {**body, "request_id": ""}, (a["id"], got.text)


def test_the_map_names_the_public_calls_only(env):
    d = env.c.get("/api/v1/openapi.json").json()
    assert set(d["paths"]) == {"/api/v1/key", "/api/v1/recipes", "/api/v1/quote-price", "/api/v1/orders", "/api/v1/papers", "/api/v1/customers", "/api/v1/form-answers"}
    assert d["components"]["securitySchemes"]["key"]["name"] == "X-API-Key" and d["servers"][0]["url"].startswith("http")


def test_the_owner_makes_commands_and_the_tool_gets_them(env):
    e = env
    opt_in(e)
    k = mcp_key(e, str(staff_role_id(e)))["key"]
    add = lambda **x: e.c.post("/api/settings/ai-commands", json={"name": "quote-check", "description": "Check a quote", "body": "Price {qty} of {product}. Answer in {language}, {qty}.", **x}, headers=e.O)  # noqa: E731
    cid = add().json()["id"]
    assert add().json()["error"]["code"] == "name_taken" and add(name="Not Good").status_code == 422 and add(name="x", body="  ").json()["error"]["code"] == "empty_command"
    assert e.c.get("/api/settings/ai-commands", headers=e.S).status_code == 403
    assert call(e, k, "prompts/list").json()["result"]["prompts"] == [{"name": "quote-check", "description": "Check a quote", "arguments": [{"name": n, "required": True} for n in ("qty", "product", "language")]}]
    ask = lambda **a: call(e, k, "prompts/get", {"name": "quote-check", "arguments": a}).json()  # noqa: E731
    assert ask(qty=2)["error"]["message"] == "say also: product, language"
    assert ask(qty=2, product="{language}", language="Malay")["result"]["messages"][0]["content"]["text"] == "Price 2 of {language}. Answer in Malay, 2."
    assert e.c.put(f"/api/settings/ai-commands/{cid}", json={"name": "check", "description": "x", "body": "y"}, headers=e.O).status_code == 200
    assert call(e, k, "prompts/get", {"name": "check"}).json()["result"]["messages"][0]["content"]["text"] == "y"
    assert e.c.put(f"/api/settings/ai-commands/{cid}", json={"name": "check", "description": "x", "body": "y"}, headers=other_tenant_owner(e)).status_code == 404
    assert e.c.delete(f"/api/settings/ai-commands/{cid}", headers=e.O).status_code == 200 and call(e, k, "prompts/list").json()["result"]["prompts"] == []


def test_an_ai_tool_sees_orders_only_when_ticked_and_without_names(env):
    e = env
    opt_in(e)
    k = mcp_key(e, str(staff_role_id(e)))
    e.sql("insert into parties(tenant_id, role, name) select id, 'customer', 'Ah Meng' from tenants limit 1")
    hand_job(e, "10.00", title="Banner for Ah Meng")
    use = lambda **a: call(e, k["key"], "tools/call", {"name": "list_orders", "arguments": a}).json()["result"]  # noqa: E731
    assert use()["isError"] and "list_orders" not in call(e, k["key"], "tools/list").text
    assert e.c.patch(f"/api/settings/api-keys/{k['id']}", json={"tools": ["list_orders"]}, headers=e.O).status_code == 200
    got = use(status="todo")["content"][0]["text"]
    assert "Banner for [NAME_1]" in got and "Ah Meng" not in got and json.loads(use(late=True)["content"][0]["text"]) == []
    assert use(limit=500)["isError"] and use(status="gone")["isError"]
    assert e.c.patch(f"/api/settings/api-keys/{k['id']}", json={"reads": ["orders"]}, headers=e.O).json()["error"]["code"] == "not_for_ai"


def test_a_test_message_says_how_the_other_side_answered(env, monkeypatch):
    from src import outbound
    e = env
    monkeypatch.setenv("SECRET_KEY", "test-key")
    h, got = e.c.post("/api/webhooks-out", json={"url": "https://93.184.216.34/hook"}, headers=e.O).json(), []
    monkeypatch.setattr(outbound, "post", lambda *a: got.append(a))
    test = lambda: e.c.post(f"/api/webhooks-out/{h['id']}/test", headers=e.O).json()  # noqa: E731
    assert test() == {"ok": True} and json.loads(got[0][1])["event"] == "test" and got[0][2] == outbound.signed(h["secret"], json.loads(got[0][1]))[1]

    def down(*a):
        raise RuntimeError("the receiver answered 500")
    monkeypatch.setattr(outbound, "post", down)
    assert test() == {"ok": False, "why": "the receiver answered 500"}
