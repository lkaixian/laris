"""One LARIS for many businesses, each with a database of its own (docs/STORES.md).

<name>.<STORE_DOMAIN> leads to one store: a complete LARIS database with its own two database logins, whose passwords come from the store's key.
The key is random and is never written down. The front door's database keeps copies sealed with what people hold: a password, a sign-in token, the
recovery code. The first of them to come by after a restart opens the store, and the key then stays in this process's memory.
Off unless STORE_DOMAIN is set. What it does not stop: whoever controls this computer while a store is open."""
import asyncio
import base64
import contextvars
import hashlib
import hmac
import logging
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg import sql

from . import auth, db
from .errors import ApiError

log = logging.getLogger("laris")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,38}[a-z0-9]")
TAKEN = {"www", "laris", "api", "app", "admin", "mail", "smtp", "imap", "status", "support", "help", "login", "account", "accounts", "billing", "pay", "payment", "payments",
         "download", "downloads", "blog", "docs", "dev", "test", "staging", "ftp", "cdn", "static", "assets", "autodiscover", "secure", "security", "bank", "verify"}
TOKEN_DAYS = 40  # a sealed copy nobody used for so long is thrown away
_open: dict[str, "Store"] = {}
_found: dict[str, tuple[float, dict | None]] = {}  # address -> (when, row)
_held: dict[str, float] = {}  # sealed copies already written, so a request does not write one each time
_locks: dict[str, threading.Lock] = {}
_guard = threading.Lock()


@dataclass(frozen=True)
class Store:
    id: str
    slug: str
    name: str
    key: bytes | None = field(repr=False, default=None)  # None: shut

    def login(self, who: str) -> str:
        return base64.urlsafe_b64encode(hmac.new(self.key, who.encode(), hashlib.sha256).digest()).decode()

    def address(self, who: str = "app") -> str:
        if self.key is None and (now := _open.get(self.id)):  # opened by this very request, or a moment ago by another
            return now.address(who)
        if self.key is None:
            raise ApiError(503, "store_locked", "LARIS was restarted and this business's records are still locked. They open by themselves as soon as someone from the business signs in.")
        return _at(os.environ["DATABASE_URL"], f"store_{self.id}" + ("_owner" if who == "owner" else ""), self.login(who), f"store_{self.id}")

    def web(self) -> str:
        return web(self.slug)


def domain() -> str:
    return os.environ.get("STORE_DOMAIN", "").strip().lower().strip(".")


def limit() -> int:
    """How many stores one LARIS takes: 32 unless STORES_MAX says otherwise, never more than 128."""
    try:
        return max(1, min(128, int(os.environ.get("STORES_MAX") or 32)))
    except ValueError:
        return 32


def web(slug: str) -> str:
    d = domain()
    return f"{'http' if d.split(':')[0] == 'localhost' else 'https'}://{slug}.{d}"


def _at(url: str, user: str, password: str, name: str) -> str:
    u = urlsplit(url)
    return urlunsplit(u._replace(netloc=f"{user}:{quote(password, safe='')}@{u.netloc.rpartition('@')[2]}", path="/" + name))


def slug_of(host: str) -> str | None:
    """The store a web address names. None: the front door itself."""
    d, host = domain(), host.strip().lower().rstrip(".")
    label = host[:-len(d) - 1] if d and host.endswith("." + d) else ""
    return label if SLUG.fullmatch(label) and label not in TAKEN else None


def _door():
    return db.tx("owner", "system:stores", tenant=db.ALL_TENANTS, main=True)


def find(slug: str) -> dict | None:
    hit = _found.get(slug)
    if hit and time.monotonic() - hit[0] < 30:
        return hit[1]
    with _door() as c:
        row = c.execute("select id, slug, name, place, rev from stores where slug = %s", (slug,)).fetchone()
    if len(_found) > 2000:
        _found.clear()
    _found[slug] = (time.monotonic(), row)
    return row


def get(slug: str) -> Store | None:
    row = find(slug)
    if not row or row["place"] != "here":
        return None
    return _open.get(row["id"]) or Store(row["id"], row["slug"], row["name"])


# ---- sealed copies of the key
def _pepper() -> bytes:
    return ("laris-stores:" + os.environ["SECRET_KEY"]).encode()


def _lookup(store_id: str, kind: str, name: str) -> str:
    return hmac.new(_pepper(), f"{store_id}:{kind}:{name}".encode(), hashlib.sha256).hexdigest()


def _lock_of(kind: str, secret: str, salt: bytes) -> bytes:
    # a password can be guessed, so trying one has to cost something; tokens and the recovery code are random
    return auth._scrypt(secret, salt, auth.N, auth.R, auth.P) if kind == "password" else hmac.new(salt, secret.encode(), hashlib.sha256).digest()


def hold(store: Store, kind: str, name: str, secret: str) -> None:
    """Seal a copy of an open store's key with `secret`. Called with things the person just proved to be theirs."""
    look, salt, nonce = _lookup(store.id, kind, name), secrets.token_bytes(16), secrets.token_bytes(12)
    sealed = nonce + AESGCM(_lock_of(kind, secret, salt)).encrypt(nonce, store.key, store.id.encode())
    with _door() as c:
        c.execute("""insert into store_keys(store_id, lookup, kind, salt, sealed) values (%s,%s,%s,%s,%s)
                     on conflict (store_id, lookup) do update set salt = excluded.salt, sealed = excluded.sealed, seen_on = current_date""", (store.id, look, kind, salt, sealed))


def hold_password(names, password: str) -> None:
    """After a password was set or proven right: it opens the store after the next restart."""
    st = here()
    if st is None or st.key is None:
        return
    for name in {n.lower() for n in names if n}:
        try:
            hold(st, "password", name, password)
        except psycopg.Error as e:
            log.warning("stores: a sealed key was not kept (%s)", type(e).__name__)


def hold_token(token: str) -> None:
    """Once a day for each sign-in, so it can open the store again after a restart. Only ever call it with a token that was just checked against the
    store's own sessions: a copy sealed with a stranger's token would let the stranger in."""
    store = here()
    if store is None or store.key is None:
        return
    name = hashlib.sha256(token.encode()).hexdigest()
    k = f"{store.id}:{name}"
    if time.monotonic() - _held.get(k, -1e9) < 86400:
        return
    if len(_held) > 20000:
        _held.clear()
    _held[k] = time.monotonic()
    try:
        hold(store, "token", name, token)
    except psycopg.Error as e:
        _held.pop(k, None)
        log.warning("stores: a sealed key was not kept (%s)", type(e).__name__)


def _unseal(store: Store, kind: str, name: str, secret: str) -> bytes | None:
    with _door() as c:
        row = c.execute("select salt, sealed from store_keys where store_id = %s and lookup = %s", (store.id, _lookup(store.id, kind, name))).fetchone()
    if not row:
        if kind == "password":
            auth.verify_password(secret, None)  # the same time as a wrong password
        return None
    sealed = bytes(row["sealed"])
    try:
        return AESGCM(_lock_of(kind, secret, bytes(row["salt"]))).decrypt(sealed[:12], sealed[12:], store.id.encode())
    except InvalidTag:
        return None


def unlock(store: Store, kind: str, name: str, secret: str) -> Store | None:
    """The open store when `secret` opens one of its sealed copies, else None."""
    if store.key is not None:
        return store
    key = _unseal(store, kind, name, secret)
    return _opened(Store(store.id, store.slug, store.name, key)) if key else None


def _opened(store: Store) -> Store:
    with _guard:
        lock = _locks.setdefault(store.id, threading.Lock())
    with lock:  # the first one in brings the database up to date; the others wait for it
        if store.id not in _open:
            row = find(store.slug)
            if row and row["rev"] != revision():
                db.apply_schema(seed=False, at=store.address("owner"), role=f"store_{store.id}")
                with _door() as c:
                    c.execute("update stores set rev = %s where id = %s", (revision(), store.id))
                _found.pop(store.slug, None)
            _open[store.id] = store
            log.info("stores: %s is open", store.id)
    return _open[store.id]


def opened() -> list[Store]:
    return list(_open.values())


def shut_all() -> None:
    _open.clear(), _found.clear(), _held.clear()


_rev = ""


def revision() -> str:
    """Changes when any database file does."""
    global _rev
    if not _rev:
        h = hashlib.sha256()
        for f in sorted(db.DB_DIR.rglob("*.sql")):
            h.update(f.name.encode() + b"\0" + f.read_bytes())
        _rev = h.hexdigest()[:16]
    return _rev


# ---- one store must not use up what all of them share
AT_ONCE = 10  # requests of one store that are worked on at the same time; the rest wait for their own neighbours, not for other stores
WAIT = 20  # seconds, then 503
CONNECTIONS = 20  # to the database: AT_ONCE, and room for reminders and other work in the background


# ---- making and removing
def _maker():
    """The login that may make databases. Only used here; no store's rows are readable with a store login other than its own."""
    url = os.environ.get("STORES_MAKER_URL") or os.environ.get("DATABASE_URL_OWNER") or os.environ["DATABASE_URL"]
    return psycopg.connect(url, autocommit=True, prepare_threshold=None, connect_timeout=15)


def free_slug(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-")
    base = base if SLUG.fullmatch(base) and base not in TAKEN else f"kedai-{secrets.token_hex(3)}"
    slug = base
    with _door() as c:
        while c.execute("select 1 from stores where slug = %s", (slug,)).fetchone():
            slug = f"{base}-{secrets.token_hex(2)}"
    return slug


def recovery_code() -> str:
    raw = base64.b32encode(secrets.token_bytes(15)).decode()  # 24 characters, 120 bits
    return "-".join(raw[i:i + 4] for i in range(0, 24, 4))


def _plain(code: str) -> str:
    return re.sub(r"[^A-Z2-7]", "", code.upper())


def make(name: str, slug: str | None = None) -> tuple[Store, str]:
    """A new, empty store, open, and its recovery code (shown once: it is the way back in when everybody forgot their password)."""
    if not domain():
        raise ApiError(409, "stores_off", "Separate databases are not switched on (STORE_DOMAIN).")
    if not os.environ.get("SECRET_KEY"):
        raise ApiError(409, "stores_off", "Set SECRET_KEY first: the stores' keys are found with it, and it must never change afterwards.")
    slug = slug or free_slug(name)
    if not SLUG.fullmatch(slug) or slug in TAKEN:
        raise ApiError(422, "bad_address", "Use 3 to 40 small letters, digits and dashes for the address.")
    st = Store(secrets.token_hex(6), slug, name[:200], secrets.token_bytes(32))
    with _door() as c:
        c.execute("select pg_advisory_xact_lock(7412340003)")
        if c.execute("select count(*) as n from stores where place = 'here'").fetchone()["n"] >= limit():
            raise ApiError(503, "stores_full", "This LARIS has no room for another business.")
        try:
            c.execute("insert into stores(id, slug, name) values (%s,%s,%s)", (st.id, slug, st.name))
        except psycopg.errors.UniqueViolation:
            raise ApiError(409, "address_taken", "That address is taken.") from None
    app, own, ident = f"store_{st.id}", f"store_{st.id}_owner", sql.Identifier
    try:
        with _maker() as m:
            for role, who in (own, "owner"), (app, "app"):
                hashed = m.pgconn.encrypt_password(st.login(who).encode(), role.encode(), b"scram-sha-256").decode()  # the server never sees, or logs, the password
                m.execute(sql.SQL("create role {} login nosuperuser nocreatedb nocreaterole nobypassrls connection limit {} password {}").format(ident(role), sql.Literal(CONNECTIONS), sql.Literal(hashed)))
                m.execute(sql.SQL("alter role {} set idle_in_transaction_session_timeout = '5min'").format(ident(role)))  # longer than an AI answer may take
                try:
                    m.execute(sql.SQL("alter role {} set temp_file_limit = '1GB'").format(ident(role)))  # one question that sorts without end cannot fill the disk
                except psycopg.errors.InsufficientPrivilege:
                    log.warning("the login that makes stores may not limit their temporary files")
            m.execute(sql.SQL("grant {} to current_user").format(ident(own)))
            m.execute(sql.SQL("create database {} owner {} encoding 'UTF8' template template0").format(ident(app), ident(own)))
            for d in app, urlsplit(os.environ["DATABASE_URL"]).path.lstrip("/"):  # a new login may enter every database until this
                m.execute(sql.SQL("revoke connect, temporary on database {} from public").format(ident(d)))
            m.execute(sql.SQL("grant connect, temporary on database {} to {}").format(ident(app), ident(app)))
            if m.execute("select 1 from pg_roles where rolname = 'laris_app'").fetchone():
                m.execute(sql.SQL("grant connect, temporary on database {} to laris_app").format(ident(urlsplit(os.environ["DATABASE_URL"]).path.lstrip("/"))))
            m.execute(sql.SQL("revoke {} from current_user").format(ident(own)))
        db.apply_schema(seed=False, at=st.address("owner"), role=app)
        code = recovery_code()
        hold(st, "recovery", "", _plain(code))
        with _door() as c:
            c.execute("update stores set rev = %s where id = %s", (revision(), st.id))
    except BaseException:
        drop(st)
        raise
    _open[st.id] = st
    _found.pop(slug, None)
    return st, code


def drop(store: Store) -> None:
    """The store, its database and both its logins. For good."""
    _open.pop(store.id, None), _found.pop(store.slug, None)
    app, own, ident = f"store_{store.id}", f"store_{store.id}_owner", sql.Identifier
    with _maker() as m:
        if m.execute("select 1 from pg_roles where rolname = %s", (own,)).fetchone():
            m.execute(sql.SQL("grant {} to current_user").format(ident(own)))
        m.execute(sql.SQL("drop database if exists {} with (force)").format(ident(app)))
        for role in app, own:
            m.execute(sql.SQL("drop role if exists {}").format(ident(role)))
    with _door() as c:
        c.execute("delete from stores where id = %s", (store.id,))


def keep_open(store: Store, on: bool) -> None:
    if on:
        return hold(store, "server", "", _pepper().decode())
    with _door() as c:
        c.execute("delete from store_keys where store_id = %s and kind = 'server'", (store.id,))


def kept_open(store: Store) -> bool:
    with _door() as c:
        return bool(c.execute("select 1 from store_keys where store_id = %s and kind = 'server'", (store.id,)).fetchone())


def open_kept() -> None:
    """At the start: the stores whose owner let the server open them."""
    if not domain():
        return
    with _door() as c:
        rows = c.execute("select s.slug from stores s join store_keys k on k.store_id = s.id and k.kind = 'server' where s.place = 'here'").fetchall()
    for r in rows:
        try:
            unlock(get(r["slug"]), "server", "", _pepper().decode())
        except Exception as x:  # one broken store must not keep the others shut
            log.error("stores: %s did not open (%s)", r["slug"], type(x).__name__)


def tidy(store: Store) -> None:
    """Throw away the sealed copies of people who left and sign-ins that ended (open stores only: a shut one cannot be asked)."""
    with _door() as c:  # listed first: a copy made from here on belongs to somebody who is signed in
        kept = {r["lookup"] for r in c.execute("select lookup from store_keys where store_id = %s and kind in ('token', 'password')", (store.id,)).fetchall()}
    with db.within(store), db.tx("owner", "system:stores", tenant=db.ALL_TENANTS) as c:
        tokens = c.execute("""select token_sha256 as h from sessions where expires_at > now()
                              union select token_sha256 from users where active and token_sha256 is not null""").fetchall()
        people = c.execute("select lower(username) as a, lower(email) as b from users where active").fetchall()
    good = {_lookup(store.id, "token", r["h"]) for r in tokens} | {_lookup(store.id, "password", n) for p in people for n in (p["a"], p["b"]) if n}
    with _door() as c:
        c.execute("delete from store_keys where store_id = %s and lookup = any(%s)", (store.id, list(kept - good)))


def sweep() -> None:
    """Sealed copies of sign-ins that ended long ago."""
    with _door() as c:
        c.execute("delete from store_keys where kind = 'token' and seen_on < current_date - %s", (TOKEN_DAYS,))


# ---- what a request needs
def here() -> Store | None:
    st = db.STORE.get()
    return st and _open.get(st.id, st)


def knock(login: str, password: str) -> None:
    """Sign-in while the store is shut: the password opens it, and the sign-in itself then goes on as always."""
    st = here()
    if st is not None and st.key is None and (now := unlock(st, "password", login.lower(), password)):
        db.STORE.set(now)


def recover(code: str) -> bool:
    """True when this is the store's recovery code; the store is open afterwards."""
    st = here()
    if st is None or not (key := _unseal(st, "recovery", "", _plain(code))):
        return False
    db.STORE.set(_opened(Store(st.id, st.slug, st.name, key)))
    return True


def _enter(host: str, token: str) -> tuple[bool, Store | None]:
    """(known address, store). Runs in a worker thread: it may ask the database."""
    slug = slug_of(host)
    if slug is None:
        return True, None
    st = get(slug)
    if st is None:
        return False, None
    if st.key is None and token:
        st = unlock(st, "token", hashlib.sha256(token.encode()).hexdigest(), token) or st
    return True, st


class Door:
    """Outermost: the web address decides which database everything behind it talks to."""

    def __init__(self, app):
        self.app = app
        self.lanes: dict[str, asyncio.Semaphore] = {}  # one for each store: at most limit()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not domain():
            return await self.app(scope, receive, send)
        from starlette.concurrency import run_in_threadpool
        head = {k: v for k, v in scope["headers"] if k in (b"host", b"authorization")}
        bearer = head.get(b"authorization", b"").decode("latin-1")
        token = bearer[7:] if bearer.startswith("Bearer ") else ""
        try:
            known, st = await run_in_threadpool(_enter, head.get(b"host", b"").decode("latin-1"), token)
        except psycopg.Error:  # the database is away: the app answers that in its own words
            known, st = True, None
            if slug_of(head.get(b"host", b"").decode("latin-1")):
                st = Store("0" * 12, "unknown", "")
        if not known:
            from starlette.responses import JSONResponse, RedirectResponse
            api = scope["path"].startswith(("/api/", "/webhooks/"))
            missing = JSONResponse({"error": {"code": "no_store", "message": "No business uses this address.", "retryable": False}}, status_code=404)
            return await (missing if api else RedirectResponse((os.environ.get("APP_PUBLIC_URL") or "").rstrip("/") + "/#/open?missing=1"))(scope, receive, send)
        lane = self.lanes.setdefault(st.id, asyncio.Semaphore(AT_ONCE)) if st else None
        if lane:
            try:
                await asyncio.wait_for(lane.acquire(), WAIT)  # waiting takes no thread and no connection
            except TimeoutError:
                from starlette.responses import JSONResponse
                return await JSONResponse({"error": {"code": "store_busy", "message": "This business is very busy right now. Try again in a moment.", "retryable": True}},
                                          status_code=503, headers={"Retry-After": "5"})(scope, receive, send)
        mark = db.STORE.set(st)
        try:
            await self.app(scope, receive, send)
        finally:
            db.STORE.reset(mark)
            if lane:
                lane.release()


def thread(target, *args) -> None:
    """A background thread that stays with the store it was started for."""
    ctx = contextvars.copy_context()
    threading.Thread(target=lambda: ctx.run(target, *args), daemon=True).start()
