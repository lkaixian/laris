"""A shop with years of records: work that still waits is never pushed off the end of a list by newer, finished work, and the money pages stay quick."""
from support.fixtures import env, pg_url  # noqa: F401


def test_old_open_work_stays_on_the_lists(env):
    e = env
    e.sql("insert into parties(tenant_id, role, name) select tenant_id, 'customer', 'SAMPLE Long list' from users where username='owner' or role='owner' limit 1")
    who = "(select tenant_id t, id p from parties where name='SAMPLE Long list') x"
    e.sql(f"insert into jobs(tenant_id, party_id, title, status, created_at) select t, p, 'new '||g, 'done', now() - g * interval '1 minute' from {who}, generate_series(1, 210) g")
    e.sql(f"insert into jobs(tenant_id, party_id, title, status, created_at) select t, p, 'the old open one', 'doing', now() - interval '900 days' from {who}")
    e.sql(f"insert into enquiries(tenant_id, party_id, channel, status, created_at) select t, p, 'web', 'quoted', now() - g * interval '1 minute' from {who}, generate_series(1, 210) g")
    e.sql(f"insert into enquiries(tenant_id, party_id, channel, status, created_at) select t, p, 'web', 'new', now() - interval '20 days' from {who}")
    quotes = "insert into documents(tenant_id, direction, kind, party_id, status, doc_no, created_at) select t, 'out', 'quotation', p, '%s', 'LONG-'||g, now() - g * interval '1 hour' from " + who + ", generate_series(%s) g"
    e.sql(quotes % ("rejected", "601, 602"))  # written first: the last change counts for the order of this list
    e.sql(quotes % ("draft", "600, 600"))
    e.sql(quotes % ("rejected", "1, 520"))
    jobs = e.c.get("/api/jobs", headers=e.O).json()
    assert len(jobs) == 200 and jobs[0]["title"] == "the old open one"
    e.sql("update jobs set status='doing' where left(title, 4)='new ' and title not in ('new 209', 'new 210')")
    jobs = e.c.get("/api/jobs", headers=e.O).json()
    assert len(jobs) == 202 and [j["title"] for j in jobs if j["status"] == "done"] == ["new 209", "new 210"]  # open work fills the list: the finished column is not empty
    box = e.c.get("/api/inbox", headers=e.O).json()["enquiries"]
    assert len(box) == 200 and box[-1]["status"] == "new" and [x["created_at"] for x in box] == sorted((x["created_at"] for x in box), reverse=True)
    sent = [d["doc_no"] for d in e.c.get("/api/tracker", headers=e.O).json()["sent"]]
    assert sent[-1] == "LONG-600" and "LONG-601" not in sent and len(sent) == len(set(sent)) == 501


def test_the_owner_hears_of_quotes_a_colleague_prepared(env):
    e = env
    waiting = lambda who: e.c.get("/api/dashboard", headers=who).json()["drafts_waiting"]
    before = waiting(e.O)
    e.sql("insert into parties(tenant_id, role, name) select tenant_id, 'customer', 'SAMPLE Draft' from users where role='owner' limit 1")
    for role, no in (("staff", "D-1"), ("owner", "D-2")):
        e.sql("""insert into documents(tenant_id, direction, kind, party_id, status, doc_no, created_by) select p.tenant_id, 'out', 'quotation', p.id, 'draft', %s,
                 (select id from users u where u.tenant_id=p.tenant_id and u.role=%s order by name limit 1) from parties p where p.name='SAMPLE Draft'""", (no, role))
    assert waiting(e.O) == before + 1  # not the one the owner wrote
    assert waiting(e.S) == 0           # who may not approve is not asked to


def test_costs_are_added_up_once_for_all_orders():
    from src.api.finance import PROFIT
    from src.api.revenue import ORDERS
    for q in (ORDERS, PROFIT):  # inside a lateral join the whole cost view is worked out again for every order: 40 s instead of 0.03 s with 2,000 orders
        assert "lateral" not in q[:q.index("v_quote_margin")]
