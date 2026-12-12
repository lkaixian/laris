from src import auth, db, scheduler

from support.fixtures import env, pg_url  # noqa: F401


def test_owner_deletes_the_business_after_a_code_and_the_wait(env):
    e, url = env, "/api/me/business/deletion"
    e.enquire([{"raw_text": "10 small parts", "qty": 10}])
    hashed = auth.hash_password("correct horse battery")
    e.sql("update users set password_hash=%s, username='boss', email='o@example.test' where id=%s", (hashed, e.owner))
    e.sql("update users set password_hash=%s, username='clerk' where id=%s", (hashed, e.staff))
    other = e.sql("insert into tenants select (jsonb_populate_record(t, jsonb_build_object('id', gen_random_uuid(), 'name', 'Other Co'))).* from tenants t limit 1 returning id")[0]["id"]
    tid = e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"]
    pw = {"password": "correct horse battery"}
    sign_in = lambda name: {"Authorization": "Bearer " + e.c.post("/api/login", json={"username": name, **pw}).json()["token"]}  # noqa: E731
    e.O, e.S = sign_in("boss"), sign_in("clerk")
    assert e.c.get(url, headers=e.S).status_code == 403
    assert e.c.post(url, json={**pw, "code": "000000"}, headers=e.O).status_code == 401
    assert e.c.post(url + "/code", json=pw, headers=e.O).json() == {"method": "email"}
    code = e.svc.outbox[-1][2].split("business: ")[1][:6]
    assert e.c.post(url, json={**pw, "code": code}, headers=e.O).json()["delete_after"]
    assert scheduler.delete_due_businesses() == 0  # still inside the wait
    assert e.c.delete(url, headers=e.O).json()["delete_after"] is None
    e.sql("update tenants set delete_after = now() - interval '1 minute' where id=%s", (tid,))
    assert scheduler.delete_due_businesses() == 1
    assert [r["id"] for r in e.sql("select id from tenants")] == [other]
    for t in ("users", "audit_log", "enquiries", "documents", "parties"):
        assert e.sql(f"select count(*) n from {t} where tenant_id=%s", (tid,))[0]["n"] == 0
    assert e.sql("select tgenabled from pg_trigger where tgname='audit_no_mut'")[0]["tgenabled"] == "O"
