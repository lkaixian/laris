"""Standing: how a shop's customer pays (src/api/finance.py PAYS) and of a business's LARIS account (src/license.py, src/api/license_routes.py). No network."""
from datetime import timedelta

from src.pipeline import today_my
from src import license as lic
from support.fixtures import env, pg_url  # noqa: F401
from test_license import activate, fresh, on, token, verified_owner  # noqa: F401
from test_license_admin import admin  # noqa: F401

A = "/api/license/admin/licences"


def _tid(e):
    return e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]


def _customer(e, name, orders):
    """orders: [(due in days from now, [(paid in days from now, amount), ...], kind of undoing)], each of RM100."""
    t, day = _tid(e), lambda n: today_my() + timedelta(days=n)  # the app's own day, not the test machine's: GitHub is a day behind until 08:00 here
    p = e.sql("insert into parties(tenant_id, role, name) values (%s,'customer',%s) returning id", (t, name))[0]["id"]
    for i, (due, paid, undone) in enumerate(orders):
        j = e.sql("insert into jobs(tenant_id, title, party_id, order_total) values (%s,%s,%s,100) returning id", (t, f"{name} {i}", p))[0]["id"]
        e.sql("""insert into deal_docs(tenant_id, job_id, kind, doc_no, subtotal, total, layout_snapshot, extra) values (%s,%s,'invoice',%s,100,100,'{}',jsonb_build_object('due_on', %s::text))""", (t, j, f"{name}-{i}", str(day(due))))
        for k, (on_, amount) in enumerate(paid):
            x = e.sql("""insert into payments(tenant_id, job_id, amount, method, paid_on, purpose, idempotency_key) values (%s,%s,%s,'cash',%s,'balance',%s) returning id""", (t, j, amount, day(on_), f"{name}-{i}-{k}-pay"))[0]["id"]
            if undone:
                e.sql("""insert into payments(tenant_id, job_id, amount, method, paid_on, purpose, idempotency_key, reverses_payment_id, reversal_reason, is_refund)
                         values (%s,%s,%s,'cash',%s,'balance',%s,%s,'test',%s)""", (t, j, amount, day(on_), f"{name}-{i}-{k}-undo", x, undone == "refund"))
    return str(p)


def test_how_a_customer_pays_follows_the_written_rules(env):
    e, ok = env, lambda due: (due, [(due, 100)], None)
    who = {
        "good": _customer(e, "On time", [ok(-60), ok(-50), (-40, [(-50, 50), (-37, 50)], None), (20, [], None)]),  # two parts, the last 3 days after: still in time; not due yet: not counted
        "late": _customer(e, "Often late", [(-90, [(-60, 100)], None), (-60, [(-40, 100)], None), ok(-30)]),
        "mixed": _customer(e, "Now and then", [(-90, [(-60, 100)], None), ok(-60), ok(-30)]),
        "new": _customer(e, "Two orders", [(-90, [(-60, 100)], None), (-60, [(-10, 100)], None)]),
    }
    long = _customer(e, "Long overdue", [(-31, [(-31, 40)], None)])  # one order is enough when it is a month late and not paid in full
    back = _customer(e, "Undone", [(-50, [(-50, 100)], "mistake"), ok(-40), ok(-30)])  # the payment was a mistake: it is still owed
    gave = _customer(e, "Refunded", [(-50, [(-50, 100)], "refund"), ok(-40), ok(-30)])  # paid in time; money given back later is not the customer's fault
    get = lambda p, h=None: e.c.get(f"/api/contacts/{p}/credit", headers=h or e.O).json()["pays"]
    assert {k: get(p)["level"] for k, p in who.items()} == {k: k for k in who}
    assert get(who["late"]) == {"level": "late", "counted": 3, "late": 2, "avg_days": 17, "open_days": 0}
    assert get(long) == {"level": "late", "counted": 1, "late": 1, "avg_days": 31, "open_days": 31}
    assert get(back)["level"] == "late" and get(back)["open_days"] == 50 and get(gave)["level"] == "good"
    old = _customer(e, "Better now", [(-400 + i, [(-300, 100)], None) for i in range(5)] + [ok(-100 + i) for i in range(10)])
    assert get(old)["level"] == "good" and get(old)["counted"] == 10  # only the newest ten count
    r = e.c.get("/api/customer-standing", headers=e.O).json()
    assert r == {who["good"]: "good", who["late"]: "late", who["mixed"]: "mixed", long: "late", back: "late", gave: "good", old: "good"}
    assert e.c.get("/api/customer-standing", headers=e.S).status_code == (200 if e.c.get(f"/api/contacts/{old}/credit", headers=e.S).status_code == 200 else 403)
    from test_rfq import other_tenant
    assert e.c.get("/api/customer-standing", headers=other_tenant(e)).json() == {}


def test_account_standing_steps(env, on, admin):
    e, t = env, _tid(env)
    assert activate(e, token()).status_code == 200
    put = lambda level, reason="Chain messages were sent to strangers", h=admin, **kw: e.c.put(f"{A}/{t}/standing", json={"level": level, "reason": reason, **kw}, headers=h)
    code = lambda r: (r.status_code, r.json()["error"]["code"])
    row = lambda: next(x for x in e.c.get(A, headers=admin).json() if x["id"] == str(t))
    mine = lambda h=None: e.c.get("/api/license", headers=h or e.O).json()
    sent = []
    e.c.app.state.svc.mail = lambda to, subject, text, html=None, **kw: sent.append((to, subject, text)) or True
    assert put("warning", h=e.O).status_code == put("warning", h=e.S).status_code == 404
    assert code(put("good")) == (409, "already_good") and code(put("limited")) == (409, "warn_first") and put("warning", reason="  ").status_code == 422
    own = e.sql("select tenant_id from users where id=%s", (admin["X-User"],))[0]["tenant_id"]
    assert code(e.c.put(f"{A}/{own}/standing", json={"level": "warning", "reason": "test"}, headers=admin)) == (409, "own_account")
    # a warning changes nothing but tells the owner
    assert put("warning").json() == {"ok": True, "emailed": True} and "Chain messages" in sent[0][2] and "7 days" in sent[0][2]
    s = mine()
    assert s["standing"]["level"] == "warning" and not s["read_only"] and not s["quiet"] and mine(e.S)["standing"]["reason"] is None
    assert row()["standing"]["level"] == "warning" and row()["notices"] == 1 and row()["status"] == "active"
    shop = e.c.put("/api/settings/web-form", json={"enabled": True}, headers=e.O).json()["url"].split("/")[-1]
    page = lambda: e.c.get(f"/api/public/enquire/{shop}").status_code
    assert page() == 200
    # limited: needs the 7 days; then nothing goes out, the rest works
    assert code(put("limited")) == (409, "warn_first")
    e.sql("update account_standing set set_at = now() - interval '8 days'")
    assert put("limited").status_code == 200 and mine()["status"] == "active" and mine()["quiet"] and not mine()["read_only"]
    nobody = "00000000-0000-0000-0000-00000000dead"
    for p in (f"documents/{nobody}/send", f"documents/{nobody}/whatsapp", f"deal-docs/{nobody}/send", f"inbox/{nobody}/reply", "receivables/reminders/run", "rfq"):
        assert code(e.c.post(f"/api/{p}", json={}, headers=e.O)) == (403, "account_limited"), p
    assert e.c.post("/api/contacts", json={"role": "customer", "name": "New one"}, headers=e.O).status_code in (200, 201) and page() == 404
    # suspended: read-only, but what the account needs stays open
    assert put("suspended").status_code == 200 and mine()["status"] == "suspended" and mine()["read_only"]
    assert code(e.c.post("/api/contacts", json={"role": "customer", "name": "Another"}, headers=e.O)) == (402, "license_required")
    assert e.c.get("/api/contacts", headers=e.O).status_code == 200 and page() == 404
    assert e.c.post("/api/me/sessions/revoke-others", json={}, headers=e.O).status_code != 402
    # good again, and a later step needs its own warning unless it is urgent
    assert put("good", reason="Put right").status_code == 200 and mine()["standing"] is None and not mine()["read_only"] and page() == 200
    assert code(put("suspended")) == (409, "warn_first") and put("suspended", urgent=True).status_code == 200
    assert [x["urgent"] for x in e.sql("select urgent from account_standing order by id")] == [False, False, False, False, True]
    assert len(sent) == 5 and {x["event"] for x in e.sql("select event from audit_log where entity='tenants'")} >= {"account standing set"}


def test_every_sending_route_of_the_limit_exists():
    """A route that is renamed would slip out of the limit without a sound."""
    import re

    from test_permissions import write_routes
    paths = {re.sub(r"\{[^}]+\}", "x", p) for m, p in write_routes()}
    hit = {p for p in paths if lic.SENDS.fullmatch(p)}
    assert hit == {f"/api/{p}" for p in ("documents/x/send", "documents/x/whatsapp", "deal-docs/x/send", "deal-docs/x/delivery-link", "jobs/x/deposit-link", "receivables/reminders/run",
                                         "rfq", "inbox/x/reply", "followups/x", "chain/x/shipping-requests", "website/publish", "shop/site/live", "forms/x/publish", "forum", "forum/x/posts")}
