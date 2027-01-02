"""psycopg access. One transaction per request; laris.role / laris.actor feed the DB guard and audit."""
import logging
import os
import secrets
import time
from collections import deque
from urllib.parse import quote, urlsplit, urlunsplit
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, available_timezones

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

DB_DIR = Path(__file__).resolve().parent.parent / "db"
MIGRATIONS_DIR = DB_DIR / "migrations"  # NNNN_name.sql, each applied once and recorded in schema_migrations; for changes the idempotent files cannot make


STORE: ContextVar = ContextVar("laris_store", default=None)  # the business whose own database this request uses (src/stores.py); None: DATABASE_URL


def url() -> str:
    s = STORE.get()
    return s.address() if s else os.environ["DATABASE_URL"]


@contextmanager
def within(store):
    """Work on this store's database (None: the front door's) until the end of the block."""
    mark = STORE.set(store)
    try:
        yield
    finally:
        STORE.reset(mark)


ALL_TENANTS = "*"
HOME = timezone(timedelta(hours=8))  # LARIS itself: licences, plan limits, the help desk and the status page keep Malaysian time (no daylight saving there)
HOME_NAME = "Asia/Kuala_Lumpur"
_ZONE: ContextVar = ContextVar("laris_zone", default=None)  # a one-item list, the zone of the business being served: one request runs in several threads, which share the list but not what they set


def new_request() -> None:
    _ZONE.set([None])


def tz() -> tzinfo:
    """The clock of the business being served; LARIS's own when there is none."""
    name = (_ZONE.get() or [None])[0]
    return ZoneInfo(name) if name and name != HOME_NAME else HOME


def abroad() -> dict:
    """For the apps: the zone of the business being served, only said when it is not Malaysia's."""
    now = tz()
    return {} if now is HOME else {"time_zone": now.key, "utc_offset": int(datetime.now(now).utcoffset().total_seconds() // 60)}


def zone(conn, tenant) -> None:
    """Until this transaction ends, dates are the ones of this business: in the database (current_date, ::date) and in tz()."""
    row = conn.execute("select time_zone from tenants where id::text=%s", (str(tenant),)).fetchone()  # text: a wrong id in a setting finds nothing, it does not fail
    if row and (box := _ZONE.get()):
        conn.execute("select set_config('timezone', %s, true)", (row["time_zone"],))
        box[0] = row["time_zone"]


def known_zone(conn, name: str | None) -> bool:
    """A place on the map (Area/City) that both Python and this database know."""
    if not name or "/" not in name or name.startswith("Etc/") or name not in available_timezones():
        return False
    return conn.execute("select 1 from pg_timezone_names where name=%s", (name,)).fetchone() is not None


def enter(conn, tenant) -> None:
    """From here the database only shows this business, on its own clock."""
    conn.execute("select set_config('laris.tenant', %s, true)", (str(tenant),))
    zone(conn, tenant)
LOCK_TIMEOUT, STATEMENT_TIMEOUT = "10s", "60s"  # per transaction; schema setup and backups use their own connections


REUSE = False  # keep connections between requests: on while the app runs (app.py), off in tests and scripts
IDLE_MAX, IDLE_SECONDS, LIFE_SECONDS = 8, 60, 1800
_idle: deque = deque()  # (address, connection, opened at, idle since), newest last


def reuse(on: bool) -> None:
    global REUSE
    REUSE = on
    while not on and _idle:
        _idle.pop()[1].close()


def _take(timeout: int) -> tuple[psycopg.Connection, float]:
    """A kept connection, else a new one (a new one costs the server a process start and a password check, most of a small request's time).
    DISCARD ALL wipes everything the last request could have left (role, tenant, settings, plans, temporary tables) and proves the connection still
    works; one that fails is dropped."""
    now, here = time.monotonic(), url()
    for kept in reversed(list(_idle)):
        addr, conn, born, since = kept
        fresh = now - since < IDLE_SECONDS and now - born < LIFE_SECONDS
        if fresh and addr != here:
            continue  # another store's
        try:
            _idle.remove(kept)
        except ValueError:
            continue  # another thread was quicker
        if fresh:
            try:
                conn.autocommit = True  # DISCARD ALL refuses to run inside a transaction
                conn.execute("discard all")
                conn.autocommit = False
                return conn, born
            except psycopg.Error:
                pass
        conn.close()
    # tcp_user_timeout (ms, Linux): a database that vanished without a goodbye is noticed in seconds, not minutes
    return psycopg.connect(here, row_factory=dict_row, prepare_threshold=None, connect_timeout=timeout, tcp_user_timeout=15000), now


def _give(conn: psycopg.Connection, born: float, addr: str) -> None:
    if REUSE and not conn.closed and conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE:
        if len(_idle) >= IDLE_MAX:  # the one longest unused makes room, whichever store it was
            try:
                _idle.popleft()[1].close()
            except IndexError:
                pass
        _idle.append((addr, conn, born, time.monotonic()))
    else:
        conn.close()


@contextmanager
def tx(role="staff", actor="", tenant="", timeout=15, main=False):
    """Commit on clean exit, roll back on exception. prepare_threshold=None keeps PGlite/pgbouncer happy.
    A call that names no tenant sees no tenant rows (db/rls.sql); work that crosses tenants on purpose passes ALL_TENANTS,
    and request code narrows it once the user is known. main: the front door's own database, whichever store the request is for."""
    if main and STORE.get():
        with within(None), tx(role, actor, tenant, timeout) as c:
            yield c
        return
    if _ZONE.get() is None:
        new_request()
    box = _ZONE.get()
    before, box[0] = box[0], None
    conn, born = None, 0
    addr = url()
    try:
        conn, born = _take(timeout)
        # the two timeouts: a statement stuck on a lock or running away gives up (503) instead of holding its connection for good
        # jit off: the row rules make small queries look expensive, and compiling one took 6 s on a Raspberry Pi for 3 ms of work
        conn.execute("select set_config('laris.role', %s, true), set_config('laris.actor', %s, true), set_config('laris.tenant', %s, true), set_config('jit', 'off', true),"
                     " set_config('lock_timeout', %s, true), set_config('statement_timeout', %s, true), set_config('timezone', %s, true)",
                     (role, str(actor or ""), str(tenant), LOCK_TIMEOUT, STATEMENT_TIMEOUT, HOME_NAME))
        if tenant and tenant != ALL_TENANTS:
            zone(conn, tenant)
        yield conn
        if not conn.closed:
            conn.commit()
    except BaseException:
        try:
            if conn:
                conn.rollback()
        except psycopg.Error:
            pass  # the connection is gone, and the change with it
        raise
    finally:
        box[0] = before
        if conn:
            _give(conn, born, addr)


def app_role_url(owner_url: str, password: str) -> str:
    """The same server and database as owner_url, signed in as laris_app."""
    u = urlsplit(owner_url)
    if u.scheme not in ("postgres", "postgresql"):
        raise ValueError("DATABASE_URL is not a postgres:// URL")
    host = u.hostname or ""
    host = f"[{host}]" if ":" in host else host
    return urlunsplit(u._replace(netloc=f"laris_app:{quote(password, safe='')}@{host}" + (f":{u.port}" if u.port else "")))


SCHEMA_LOCK = 7412340001  # pg_advisory_lock key: two instances starting together apply the schema one after the other


def apply_schema(seed: bool | None = None, at: str | None = None, role: str = "laris_app") -> None:
    """Idempotent: schema/transitions/functions only on an empty DB (one transaction: all or nothing), tiers/views/rls/rfq/rbac always (CREATE OR REPLACE).
    at, role: the same for a store's own database, reached as its owner, with `role` as the login the app uses there."""
    # DATABASE_URL_OWNER (the schema owner) is only for this; the running app uses the least-privilege DATABASE_URL
    owner = os.environ.get("DATABASE_URL_OWNER")
    # One URL and LARIS_APP_PASSWORD set (the Replit case): that URL is the owner for this start, laris_app is created from it
    # and the app switches to it below. Any failure keeps the owner URL, as before (the health page then shows rls_bypass).
    app_pw = os.environ.get("LARIS_APP_PASSWORD")
    auto = bool(app_pw) and not owner and not at
    if at:
        owner = at
    if auto:
        owner = url()
    with psycopg.connect(owner or url(), autocommit=True, prepare_threshold=None, connect_timeout=15) as c:
        c.execute("select pg_advisory_lock(%s)", (SCHEMA_LOCK,))  # held until this connection closes; the check below runs after the wait
        c.execute("select set_config('laris.tenant', '*', false)")  # FORCE RLS applies to the owner: seeding crosses tenants on purpose

        def run(*files):
            for f in files:
                try:
                    c.execute((DB_DIR / f).read_text(encoding="utf-8").replace("laris_app", role))
                except psycopg.Error as e:
                    raise RuntimeError(f"applying {f} failed: {e.diag.message_primary or e}") from e

        if not c.execute("select to_regclass('public.tenants')").fetchone()[0]:
            with c.transaction():  # a failure in the second or third file must not leave the first one installed
                run("schema.sql", "transitions.sql", "functions.sql")
        run("tiers.sql", "views.sql", "auth.sql", "rls.sql", "rfq.sql", "listings.sql", "catalog_tiers.sql", "rbac.sql", "license.sql", "signup.sql", "multi.sql",
            "invites.sql", "channels.sql", "quotes.sql", "jobs.sql", "jobs_manual.sql", "track.sql", "privacy.sql", "onboarding.sql", "accept.sql", "chain.sql", "delivery.sql", "deals.sql", "revenue.sql", "receivables.sql", "payments_my.sql", "einvoice.sql", "wave2.sql", "wave3.sql", "doc_templates.sql", "apiaccess.sql", "aiguide.sql", "aicalls.sql", "consent.sql", "suppliers.sql", "suppliers_seed.sql", "batch_b.sql", "batch_c.sql", "batch_d.sql", "batch_e.sql", "status.sql", "jssez.sql", "johor_demo.sql")
        c.execute("create table if not exists schema_migrations (file text primary key, applied_at timestamptz not null default now())")
        done = {r[0] for r in c.execute("select file from schema_migrations").fetchall()}
        for f in sorted(MIGRATIONS_DIR.glob("*.sql")) if MIGRATIONS_DIR.is_dir() else []:
            if f.name in done:
                continue
            try:
                with c.transaction():  # a failed migration leaves nothing half applied and stops the start
                    c.execute(f.read_text(encoding="utf-8"))
                    c.execute("insert into schema_migrations(file) values (%s)", (f.name,))
            except psycopg.Error as e:
                raise RuntimeError(f"migration {f.name} failed: {e.diag.message_primary or e}") from e
        if (os.environ.get("SEED") == "1" if seed is None else seed) and                 not c.execute("select 1 from tenants limit 1").fetchone():
            run("seed_made_to_order.sql")
        switched = False
        if auto:
            try:
                run("roles.sql")
                c.execute(sql.SQL("alter role laris_app password {}").format(sql.Literal(app_pw)))
                psycopg.connect(app_role_url(owner, app_pw), connect_timeout=15).close()  # prove the login works before relying on it
                switched = True
            except (RuntimeError, ValueError, psycopg.Error) as e:
                logging.getLogger("laris").error("LARIS_APP_PASSWORD is set but the laris_app role could not be set up (%s); staying on the owner login", type(e).__name__)
        elif owner:  # new tables and views need their grants for laris_app
            run("roles.sql")
        # trade-template fields become the tenant's starting registry (owner can still add via proposals)
        for t in c.execute("select id, trade_template from tenants").fetchall():
            seed_tenant_fields(c, t[0], t[1])
        if at:
            return
        from . import license as lic  # local: license imports clock, which imports db
        lic.refresh(c)  # a key set from the admin page enforces from the first webhook after a restart, not only after the first signed-in request
    if switched:
        os.environ["DATABASE_URL_OWNER"], os.environ["DATABASE_URL"] = owner, app_role_url(owner, app_pw)


def seed_tenant_fields(c, tenant_id, trade_template: str) -> None:
    from .templates import load_template  # local: keeps db.py importable without yaml
    for f in load_template(trade_template)["fields"]:
        c.execute("""insert into tenant_fields(tenant_id,key,label,type,unit,options,applies_to,sort_order)
                     values (%s,%s,%s,%s,%s,%s,%s::doc_direction[],%s) on conflict (tenant_id,key) do nothing""",
                  (tenant_id, f["key"], f["label"], f["type"], f.get("unit"),
                   psycopg.types.json.Jsonb(f["options"]) if f.get("options") else None,
                   f["applies_to"], f.get("sort_order", 100)))


def create_tenant(c, name: str, trade_template: str, currency: str = "MYR", time_zone: str | None = None):
    """New tenant (needs laris.tenant='*') with its trade-template fields; the owner/staff roles come from a trigger.
    `name` is the stable key and made unique with a short suffix; the display name stays as typed. Raises TemplateError for a bad template.
    `c` must be a dict_row connection (tx())."""
    from .templates import load_template  # local: keeps db.py importable without yaml
    t = load_template(trade_template)
    key = name
    while c.execute("select 1 from tenants where lower(name)=lower(%s)", (key,)).fetchone():
        key = f"{name}-{secrets.token_hex(2)}"
    tid = c.execute("insert into tenants(name, display_name, trade_template, currency, min_margin_pct, ask_defaults, time_zone) values (%s,%s,%s,%s,%s,true,%s) returning id",
                    (key, name, trade_template, currency, t["min_margin_pct"], time_zone if known_zone(c, time_zone) else HOME_NAME)).fetchone()["id"]
    seed_tenant_fields(c, tid, trade_template)
    return tid


def rls_status(conn) -> tuple[bool, bool]:
    """(role bypasses row level security, role owns audit_log). Superuser/BYPASSRLS skip RLS even with FORCE; the owner can disable triggers."""
    row = conn.execute(
        "select (select rolsuper or rolbypassrls from pg_roles where rolname = current_user) bypass,"
        " (select pg_get_userbyid(relowner) = current_user from pg_class where oid = 'public.audit_log'::regclass) owns").fetchone()
    bypass, owns = row.values() if isinstance(row, dict) else row  # tx() rows are dicts
    return bool(bypass), bool(owns)


def check_rls(conn) -> None:
    """Startup check: warn when tenant isolation is off; refuse to start if REQUIRE_RLS=1, or on a Replit deployment / with more than one
    tenant unless ALLOW_RLS_BYPASS=1 (explicit opt-out)."""
    log, (bypass, owns) = logging.getLogger("laris"), rls_status(conn)
    if bypass:
        msg = "tenant isolation OFF: connected as a role that bypasses row level security; use db/roles.sql laris_app"
        if os.environ.get("REQUIRE_RLS") == "1":
            raise RuntimeError(msg + " (REQUIRE_RLS=1)")
        n = conn.execute("select count(*) n from (select 1 from tenants limit 2) t").fetchone()
        if (os.environ.get("REPLIT_DEPLOYMENT") or os.environ.get("REPL_DEPLOYMENT")) or (n["n"] if isinstance(n, dict) else n[0]) > 1:
            if os.environ.get("ALLOW_RLS_BYPASS") != "1":
                raise RuntimeError(msg + ". Refusing to start a deployment or a multi-tenant database like this: connect as laris_app, "
                                   "or set ALLOW_RLS_BYPASS=1 to accept the risk")
            log.error("ALLOW_RLS_BYPASS=1: running WITHOUT tenant isolation on a deployment or multi-tenant database; one bug leaks across businesses")
        else:
            log.warning(msg)
    if owns:
        log.warning("connected role owns audit_log, so it can disable the audit and guard triggers; use db/roles.sql laris_app")


def bootstrap_owner(conn) -> str:
    """First sign-in without a shell: BOOTSTRAP_OWNER_USERNAME + BOOTSTRAP_OWNER_PASSWORD (Replit Secrets) give the first
    owner a password, once, and only while nobody has one yet. Remove both secrets afterwards. Returns what happened."""
    from . import auth  # local: auth imports db
    user, pw = os.environ.get("BOOTSTRAP_OWNER_USERNAME", "").strip(), os.environ.get("BOOTSTRAP_OWNER_PASSWORD", "")
    if not user or not pw:
        return "off"
    if conn.execute("select 1 from users where password_hash is not null limit 1").fetchone():
        return "skipped: an account already has a password (remove the BOOTSTRAP_OWNER_* secrets)"
    if len(pw) < auth.MIN_PASSWORD or (why := auth.weak_password(pw, user)):
        return "refused: the bootstrap password is too short or too common"
    o = conn.execute("select id from users where role='owner' and active order by created_at, id limit 1").fetchone()
    if not o:
        return "refused: no active owner exists"
    conn.execute("update users set username=%s, password_hash=%s where id=%s", (user, auth.hash_password(pw), o["id"]))
    auth.revoke_credentials(conn, o["id"])
    return f"owner can now sign in as {user} (remove the BOOTSTRAP_OWNER_* secrets)"
