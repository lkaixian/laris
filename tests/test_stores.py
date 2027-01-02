"""A database for every business: apart, locked by keys that are nowhere written down, and one LARIS in front (docs/STORES.md).
Needs a real PostgreSQL (DATABASE_URL_TEST): PGlite has one database only."""
import asyncio
import os
import secrets
import threading

import httpx
import psycopg
import pytest
from fastapi.testclient import TestClient

from src import auth, db, maker, scheduler, stores
from src import license as lic
from src.api import deps
from src.app import app
from src.errors import ApiError

URL = os.environ.get("DATABASE_URL_TEST")
pytestmark = pytest.mark.skipif(not URL, reason="needs a real PostgreSQL")
PW, PW2 = "kedai-besar-99", "kedai-kecil-77"


def client(slug="", token=None):
    return TestClient(app, base_url=f"http://{slug + '.' if slug else ''}localhost:5177", headers={"Authorization": f"Bearer {token}"} if token else {})


def clean():
    with psycopg.connect(URL, autocommit=True) as c:
        for (d,) in c.execute("select datname from pg_database where datname like 'store\\_%'").fetchall():
            c.execute(f'drop database "{d}" with (force)')
        for (r,) in c.execute("select rolname from pg_roles where rolname like 'store\\_%'").fetchall():
            c.execute(f'drop role "{r}"')


@pytest.fixture(scope="module")
def cloud():
    """The front door as on a real server: the app signs in as laris_app, and only the maker login may make databases."""
    clean()
    mp = pytest.MonkeyPatch()
    for k in ("LICENSE_ISSUER_EMAIL", "SIGNUP_OFF", "DEMO_MODE", "LICENSE_PUBLIC_KEY", "MAILTRAP_API_TOKEN", "STORES_MAX", "APP_PUBLIC_URL"):
        mp.delenv(k, raising=False)
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute("drop schema public cascade; create schema public")
    mp.setenv("DATABASE_URL", URL)
    db.apply_schema(seed=False)
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute((db.DB_DIR / "roles.sql").read_text(encoding="utf-8"))
        c.execute("alter role laris_app password 'app-pw-for-tests'")
    keeper = maker.Maker(URL, 128)
    shared = secrets.token_hex(24)
    srv = maker.server(keeper, shared, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    mp.delenv("DATABASE_URL_OWNER", raising=False), mp.delenv("POSTGRES_PASSWORD", raising=False)
    mp.setenv("STORES_HELPER", f"http://127.0.0.1:{srv.server_port}")
    mp.setenv("STORES_HELPER_KEY", shared)
    mp.setenv("DATABASE_URL", db.app_role_url(URL, "app-pw-for-tests"))
    mp.setenv("STORE_DOMAIN", "localhost:5177")
    mp.setenv("SECRET_KEY", "a-secret-for-the-store-tests-only")
    stores.shut_all()
    lic.invalidate()
    a, code_a = business("Kedai Ali", "ali@example.test", PW)
    b, code_b = business("Mei Printing", "mei@example.test", PW2)
    yield {"a": a, "b": b, "code_a": code_a, "code_b": code_b, "maker": keeper}
    stores.shut_all()
    srv.shutdown(), srv.server_close()
    clean()
    mp.undo()


@pytest.fixture(autouse=True)
def limits():
    deps.HITS.clear(), auth._ACCT.clear(), auth._IPS.clear()


def business(name, email, pw):
    st, code = stores.make(name)
    with db.within(st), db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        tid = db.create_tenant(c, name, "made_to_order")
        c.execute("insert into users(tenant_id, name, email, role, password_hash, active, email_verified_at) values (%s,'Boss',%s,'owner',%s,true,now())", (tid, email, auth.hash_password(pw)))
    return st, code


def sign_in(slug, email, pw):
    return client(slug).post("/api/login", json={"username": email, "password": pw})


def test_two_businesses_two_databases(cloud):
    a, b = cloud["a"], cloud["b"]
    ta, tb = sign_in(a.slug, "ali@example.test", PW), sign_in(b.slug, "mei@example.test", PW2)
    assert ta.status_code == tb.status_code == 200, (ta.text, tb.text)
    me = client(a.slug, ta.json()["token"]).get("/api/me").json()
    assert me["org"]["name"] == "Kedai Ali"
    assert client(b.slug, ta.json()["token"]).get("/api/me").status_code == 401  # a sign-in is worth nothing next door
    assert client("", ta.json()["token"]).get("/api/me").status_code == 401
    assert sign_in(b.slug, "ali@example.test", PW).status_code == 401
    with db.tx(tenant=db.ALL_TENANTS) as c:
        assert c.execute("select count(*) as n from tenants").fetchone()["n"] == 0  # nothing of them at the front door


def test_a_store_login_enters_its_own_database_only(cloud):
    a, b = cloud["a"], cloud["b"]
    with psycopg.connect(a.address()) as c:
        assert c.execute("select rolsuper, rolcreatedb, rolbypassrls from pg_roles where rolname = current_user").fetchone() == (False, False, False)
        c.execute("select set_config('laris.tenant', '*', true)")
        assert c.execute("select count(*) from tenants").fetchone()[0] == 1
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("delete from audit_log")
    front = os.environ["DATABASE_URL"].rpartition("/")[2].split("?")[0]
    for other in f"store_{b.id}", front:
        for who in "app", "owner":
            with pytest.raises(psycopg.OperationalError, match="permission denied for database|not permitted"):
                psycopg.connect(a.address(who).rpartition("/")[0] + "/" + other.partition("?")[0])
    with pytest.raises(psycopg.OperationalError):  # the everyday login of the front door does not open a store either
        psycopg.connect(os.environ["DATABASE_URL"].rpartition("/")[0] + f"/store_{a.id}")


def test_the_key_is_written_nowhere(cloud):
    a = cloud["a"]
    sign_in(a.slug, "ali@example.test", PW)
    with psycopg.connect(URL) as c:
        rows = c.execute("select kind, sealed, salt, lookup from store_keys where store_id = %s", (a.id,)).fetchall()
    assert {"recovery", "password"} <= {r[0] for r in rows}
    assert not [r for r in rows if a.key in bytes(r[1]) or a.key in bytes(r[2]) or a.key.hex() in r[3]]
    assert repr(a.key) not in repr(a) and a.key.hex() not in repr(a)


def test_after_a_restart_only_somebody_who_belongs_there_opens_it(cloud):
    a, b = cloud["a"], cloud["b"]
    tok = sign_in(a.slug, "ali@example.test", PW).json()["token"]
    assert client(a.slug, tok).get("/api/me").status_code == 200  # this keeps a copy of the key sealed with the token
    stores.shut_all()
    page = client(a.slug)
    assert page.get("/api/auth/config").json() == {"login_required": True, "business": {"name": "Kedai Ali", "logo_url": None}, "locked": True, "front_door": ""}
    shut = page.get("/api/me")
    assert (shut.status_code, shut.json()["error"]["code"], shut.json()["error"]["retryable"]) == (503, "store_locked", True)
    assert client(a.slug, "x" * 43).get("/api/me").status_code == 503
    assert sign_in(a.slug, "ali@example.test", "wrong-password-1").json()["error"]["code"] == "store_locked"
    assert sign_in(a.slug, "mei@example.test", PW2).status_code == 401
    assert client(b.slug, tok).get("/api/me").status_code == 503 and not stores.opened()  # the neighbour's sign-in opens nothing
    assert client(a.slug, tok).get("/api/me").status_code == 200  # a sign-in from before the restart opens it
    assert [s.id for s in stores.opened()] == [a.id]
    stores.shut_all()
    assert sign_in(a.slug, "ali@example.test", PW).status_code == 200  # and so does a password
    assert page.get("/api/auth/config").json()["locked"] is False


def copies(store_id, kind):
    with psycopg.connect(URL) as c:
        return c.execute("select count(*) from store_keys where store_id = %s and kind = %s", (store_id, kind)).fetchone()[0]


def test_a_stranger_cannot_plant_a_key_and_people_who_leave_lose_theirs(cloud):
    a = cloud["a"]
    boss = client(a.slug, sign_in(a.slug, "ali@example.test", PW).json()["token"])
    before = copies(a.id, "token")
    stranger = client(a.slug, "planted-by-a-stranger-0123456789")
    assert stranger.get("/api/auth/config").status_code == 200 and stranger.get("/health").status_code == 200  # pages that never look at the token
    assert stranger.get("/api/me").status_code == 401 and copies(a.id, "token") == before
    new = boss.post("/api/users", json={"name": "Abu", "username": "abu", "password": "abu-punya-kata-9", "role": "staff"})
    assert new.status_code == 201, new.text
    abu = sign_in(a.slug, "abu", "abu-punya-kata-9").json()["token"]
    stores.shut_all()
    assert client(a.slug, abu).get("/api/me").status_code == 200  # opens it, like everybody who works there
    assert boss.post(f"/api/users/{new.json()['id']}", json={"active": False}).status_code == 200
    scheduler.run_once()
    stores.shut_all()
    assert client(a.slug, abu).get("/api/me").status_code == 503
    assert sign_in(a.slug, "abu", "abu-punya-kata-9").json()["error"]["code"] == "store_locked"
    assert not stores.opened() and boss.get("/api/me").status_code == 200


def confirmed(st):
    """Every sign-in there has just passed "confirm it's you" (tests/test_account.py)."""
    with db.within(st), db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        c.execute("update sessions set confirmed_at=now()")


def test_a_new_password_opens_it_and_the_old_one_no_longer(cloud):
    a = cloud["a"]
    boss = client(a.slug, sign_in(a.slug, "ali@example.test", PW).json()["token"])
    confirmed(a)
    assert boss.post("/api/me/password", json={"current": PW, "new": "kedai-baru-2027"}).status_code == 200
    stores.shut_all()
    assert sign_in(a.slug, "ali@example.test", PW).status_code == 401 and not stores.opened()
    r = sign_in(a.slug, "ali@example.test", "kedai-baru-2027")
    assert r.status_code == 200
    confirmed(a)
    assert client(a.slug, r.json()["token"]).post("/api/me/password", json={"current": "kedai-baru-2027", "new": PW}).status_code == 200


def test_links_carry_the_store_s_own_address(cloud, monkeypatch):
    from src import mailer
    monkeypatch.setenv("APP_PUBLIC_URL", "https://front.example.test")
    assert mailer.base_url() == "https://front.example.test"
    with db.within(cloud["a"]):
        assert mailer.base_url() == "http://kedai-ali.localhost:5177"


def test_the_recovery_code_is_the_way_back_in(cloud):
    b, code = cloud["b"], cloud["code_b"]
    stores.shut_all()
    go = lambda **k: client(b.slug).post("/api/store/recover", json={"code": code, "login": "mei@example.test", "new_password": "brand-new-pass-1", **k})  # noqa: E731
    assert go(code="AAAA-BBBB-CCCC-DDDD-EEEE-FFFF").status_code == 401 and not stores.opened()
    assert client(cloud["a"].slug).post("/api/store/recover", json={"code": code, "login": "mei@example.test", "new_password": "brand-new-pass-1"}).status_code == 401
    assert go(code=code.lower().replace("-", " ")).status_code == 200
    r = sign_in(b.slug, "mei@example.test", "brand-new-pass-1")
    assert r.status_code == 200 and sign_in(b.slug, "mei@example.test", PW2).status_code == 401
    me = client(b.slug, r.json()["token"])
    assert me.post("/api/store/recovery-code", json={"password": "not-this-one-1"}).status_code == 403
    new = me.post("/api/store/recovery-code", json={"password": "brand-new-pass-1"}).json()["code"]
    stores.shut_all()
    deps.HITS.clear()
    assert go().status_code == 401 and go(code=new).status_code == 200


def test_the_owner_may_let_the_server_open_it(cloud):
    a = cloud["a"]
    c = client(a.slug, sign_in(a.slug, "ali@example.test", PW).json()["token"])
    stores.shut_all(), stores.open_kept()
    assert not stores.opened()  # not unless they say so
    assert c.put("/api/store/keep-open", json={"on": True}).status_code == 200
    stores.shut_all(), stores.open_kept()
    assert [s.id for s in stores.opened()] == [a.id]
    assert c.put("/api/store/keep-open", json={"on": False}).status_code == 200
    stores.shut_all(), stores.open_kept()
    assert not stores.opened()


def test_the_front_door_knows_the_way(cloud):
    front = client()
    assert front.get("/api/auth/config").json() == {"login_required": True, "stores": True}  # no accounts of its own, and still not an open demo
    assert client().get("/api/me", headers={"X-Role": "owner"}).status_code == 401
    assert front.get(f"/api/door/{cloud['a'].slug.upper()}").json() == {"name": "Kedai Ali", "url": f"http://{cloud['a'].slug}.localhost:5177"}
    assert front.get("/api/door/nobody-here").status_code == 404
    assert client("nobody-here").get("/api/me").json()["error"]["code"] == "no_store"
    assert client("nobody-here").get("/", follow_redirects=False).headers["location"].endswith("/#/open?missing=1")
    for host in ("www.localhost:5177", "a.b.localhost:5177", "localhost:5177", "kedai-ali.example.test", "store_x.localhost:5177"):
        assert stores.slug_of(host) is None, host


def test_sign_up_makes_a_store(cloud):
    front = client()
    code = front.post("/api/signup", json={"business_name": "Siti Bakery", "owner_name": "Siti", "email": "siti@example.test", "password": "roti-canai-12", "trade_template": "made_to_order"})
    assert code.status_code == 202, code.text
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        uid = c.execute("select id from users where email = 'siti@example.test'").fetchone()["id"]
    from src.api import signup
    with db.tx("owner", "test", tenant=db.ALL_TENANTS) as c:
        c.execute("update users set active = true, email_verified_at = now() where id = %s", (uid,))
    got = signup._own_store(uid)
    assert got["address"] == "http://siti-bakery.localhost:5177" and len(got["recovery_code"]) == 29
    assert sign_in("siti-bakery", "siti@example.test", "roti-canai-12").status_code == 200
    with db.tx(tenant=db.ALL_TENANTS) as c:
        assert not c.execute("select 1 from users where email = 'siti@example.test'").fetchone()


def test_there_is_room_for_so_many(cloud, monkeypatch):
    from src.errors import ApiError
    monkeypatch.setenv("STORES_MAX", "1")
    with pytest.raises(ApiError) as e:
        stores.make("One too many")
    assert e.value.code == "stores_full"
    for v, n in (("", 32), ("500", 128), ("x", 32), ("64", 64)):
        monkeypatch.setenv("STORES_MAX", v)
        assert stores.limit() == n


def test_the_jobs_visit_every_open_store_and_delete_a_closed_business_whole(cloud):
    c, _ = business("Going Away", "bye@example.test", PW)
    with db.within(c), db.tx("owner", "test", tenant=db.ALL_TENANTS) as x:
        x.execute("update tenants set delete_after = now() - interval '1 minute'")
    scheduler.run_once()
    assert scheduler.last_run["errors"] == 0, scheduler.last_run
    with psycopg.connect(URL) as x:
        assert not x.execute("select 1 from pg_database where datname = %s", (f"store_{c.id}",)).fetchone()
        assert not x.execute("select 1 from pg_roles where rolname like %s", (f"store_{c.id}%",)).fetchone()
        assert not x.execute("select 1 from stores where id = %s", (c.id,)).fetchone()


def test_platform_pages_stay_at_the_front_door(cloud, monkeypatch):
    a = cloud["a"]
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "ali@example.test")  # even an owner with our address
    c = client(a.slug, sign_in(a.slug, "ali@example.test", PW).json()["token"])
    for path in ("/api/admin/licenses", "/api/admin/cohorts", "/api/admin/tickets", "/api/admin/funnel"):
        assert c.get(path).status_code == 404, path


def test_a_busy_store_waits_for_itself_and_nobody_else(monkeypatch):
    monkeypatch.setenv("STORE_DOMAIN", "example.test")
    monkeypatch.setattr(stores, "WAIT", 0.2)
    shops = {n: stores.Store(n * 12, n, n) for n in "ab"}
    monkeypatch.setattr(stores, "_enter", lambda host, token: (True, shops.get(host[0])))

    async def go():
        done, now, most = asyncio.Event(), 0, 0

        async def slow(scope, receive, send):
            nonlocal now, most
            if db.STORE.get() is shops["a"]:
                now += 1
                most = max(most, now)
                await done.wait()
                now -= 1
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        door = stores.Door(slow)

        async def ask(host):
            got = []

            async def send(m):
                got.append(m.get("status"))
            await door({"type": "http", "path": "/api/me", "headers": [(b"host", host)]}, None, send)
            return got[0]

        crowd = [asyncio.create_task(ask(b"a.example.test")) for _ in range(stores.AT_ONCE + 3)]
        await asyncio.sleep(0.05)
        assert await ask(b"b.example.test") == 200 and await ask(b"www.example.test") == 200  # the neighbour and the front page notice nothing
        await asyncio.sleep(0.4)
        done.set()
        assert sorted(await asyncio.gather(*crowd)) == [200] * stores.AT_ONCE + [503] * 3 and most == stores.AT_ONCE
        assert await ask(b"a.example.test") == 200  # and its line is free again
    asyncio.run(go())


def test_the_database_limits_every_store_too(cloud):
    a = cloud["a"]
    held = []
    try:
        with pytest.raises(psycopg.OperationalError, match="too many connections"):
            for _ in range(maker.CONNECTIONS + 1):
                held.append(psycopg.connect(a.address("app"), autocommit=True))
        psycopg.connect(cloud["b"].address("app")).close()
        assert held[0].execute("show temp_file_limit").fetchone()[0] == "1GB" and held[0].execute("show idle_in_transaction_session_timeout").fetchone()[0] == "5min"
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            held[0].execute("set temp_file_limit = '-1'")
    finally:
        for c in held:
            c.close()


def test_the_app_never_holds_the_master_login(cloud, monkeypatch):
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:  # all the app has
        assert c.execute("select rolsuper or rolcreatedb or rolcreaterole or rolbypassrls from pg_roles where rolname = current_user").fetchone()[0] is False
        for forbidden in (f"create database store_{'0' * 12}", "create role x login superuser", f"grant store_{cloud['a'].id}_owner to current_user", f"alter role store_{cloud['a'].id} password 'x'"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                c.execute(forbidden)
    with pytest.raises(psycopg.OperationalError):  # and it cannot walk into a store with it
        psycopg.connect(db.app_role_url(URL, "app-pw-for-tests").rsplit("/", 1)[0] + f"/store_{cloud['a'].id}?sslmode=disable")
    monkeypatch.setenv("POSTGRES_PASSWORD", "x")
    with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
        stores.check_apart()
    monkeypatch.delenv("POSTGRES_PASSWORD")
    monkeypatch.delenv("STORES_HELPER")
    with pytest.raises(ApiError, match="not running"):
        stores.make("Without a maker")


def test_people_sign_in_while_the_maker_is_away(cloud, monkeypatch):
    st, _ = business("Kedai Sabar", "sabar@example.test", PW)
    sign_in(st.slug, "sabar@example.test", PW)
    stores.shut_all()
    monkeypatch.setenv("STORES_HELPER", "http://127.0.0.1:1")
    assert sign_in(st.slug, "sabar@example.test", PW).status_code == 200
    with pytest.raises(ApiError) as e:
        stores.make("Kedai Tunggu")
    assert e.value.code == "maker_away"
    assert stores.find("kedai-tunggu") is None  # the address is free again


def test_the_maker_does_what_it_is_for_and_no_more(cloud):
    url, key = os.environ["STORES_HELPER"], {"X-Key": os.environ["STORES_HELPER_KEY"]}
    ask = lambda path, body, h=key: httpx.post(url + path, json=body, headers=h).status_code
    good = "SCRAM-SHA-256$4096:" + "A" * 22 + "==$" + "A" * 43 + "=:" + "A" * 43 + "="
    a = cloud["a"].id
    assert ask("/drop", {"id": a}, {}) == ask("/drop", {"id": a}, {"X-Key": "wrong"}) == 403
    for body in ({}, {"id": "x"}, {"id": "../postgres1"}, {"id": 5}, {"id": "0" * 13}, {"id": "0" * 12, "app": "plain", "owner": good}, {"id": "0" * 12, "app": good + "' superuser", "owner": good}):
        assert ask("/make", body) == 422, body
    assert ask("/make", {"id": a, "app": good, "owner": good}) == 409  # an existing store's passwords cannot be replaced
    psycopg.connect(cloud["a"].address("app")).close()  # the old ones still work
    assert ask("/read", {"id": a}) == 404 and httpx.get(url + "/ready").status_code == 200


def test_nobody_wipes_all_the_stores_through_the_app(cloud):
    keeper = cloud["maker"]
    made = [stores.make(f"Kedai {n}")[0] for n in range(maker.REMOVALS + 2)]
    stores.drop(made.pop())  # made a moment ago: may go without counting
    for st in made:
        keeper.made.pop(st.id)
    for st in made[:maker.REMOVALS]:
        stores.drop(st)
    last = made[maker.REMOVALS]
    with pytest.raises(ApiError) as e:
        stores.drop(last)
    assert e.value.code == "too_many_removals" and stores.find(last.slug)  # still there, and tried again another day
    keeper.removed.clear()
    stores.drop(last)
    assert stores.find(last.slug) is None
