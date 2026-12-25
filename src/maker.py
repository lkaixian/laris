"""The store maker: a small program of its own that alone holds PostgreSQL's master login (docs/STORES.md, docker-compose.stores.yml).
It brings the main database up to date when it starts, and then does two things for the app: make a store's database with its two logins, and remove one.
It never sees a store's key or a password (the app sends hashes), and has no way to read what is in a store. So somebody who takes over the app
gets no further than the stores that are open at that moment.   python -m src.maker"""
import hmac
import json
import logging
import os
import re
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

import psycopg
from psycopg import sql

from . import db

log = logging.getLogger("laris.maker")
ID = re.compile(r"[0-9a-f]{12}")
HASH = re.compile(r"SCRAM-SHA-256\$\d{4,6}:[A-Za-z0-9+/=]{16,64}\$[A-Za-z0-9+/=]{44}:[A-Za-z0-9+/=]{44}")
CONNECTIONS = 20  # for each of a store's two logins: the requests it may have at work (stores.AT_ONCE), and room for reminders and other work in the background
REMOVALS = 3  # stores removed in 24 hours. A taken-over app must not be able to wipe them all; what it does remove is in last night's backup
FRESH = 3600  # seconds in which a store made by mistake may be taken back without counting


class Refused(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code


class Maker:
    def __init__(self, url: str, most: int):
        self.url, self.most = url, most
        self.main = urlsplit(url).path.lstrip("/")
        self.made: dict[str, float] = {}
        self.removed: deque[float] = deque()  # ponytail: in memory, so a restart of this program starts the count again; the app cannot restart it

    def _login(self):
        return psycopg.connect(self.url, autocommit=True, prepare_threshold=None, connect_timeout=15)

    def make(self, sid: str, app_hash: str, owner_hash: str) -> None:
        if not (HASH.fullmatch(app_hash) and HASH.fullmatch(owner_hash)):
            raise Refused(422, "bad_hash", "Not a password hash.")
        app, own, ident = f"store_{sid}", f"store_{sid}_owner", sql.Identifier
        with self._login() as m:
            if m.execute("select 1 from pg_roles where rolname in (%s,%s) union all select 1 from pg_database where datname = %s", (app, own, app)).fetchone():
                raise Refused(409, "exists", "There is a store with this number.")
            if m.execute(r"select count(*) from pg_database where datname like 'store\_%'").fetchone()[0] >= self.most:
                raise Refused(503, "stores_full", "This LARIS has no room for another business.")
            try:
                for role, hashed in (own, owner_hash), (app, app_hash):
                    m.execute(sql.SQL("create role {} login nosuperuser nocreatedb nocreaterole nobypassrls connection limit {} password {}").format(ident(role), sql.Literal(CONNECTIONS), sql.Literal(hashed)))
                    m.execute(sql.SQL("alter role {} set idle_in_transaction_session_timeout = '5min'").format(ident(role)))  # longer than an AI answer may take
                    try:
                        m.execute(sql.SQL("alter role {} set temp_file_limit = '1GB'").format(ident(role)))  # one question that sorts without end cannot fill the disk
                    except psycopg.errors.InsufficientPrivilege:
                        log.warning("this login may not limit the stores' temporary files")
                m.execute(sql.SQL("grant {} to current_user").format(ident(own)))
                m.execute(sql.SQL("create database {} owner {} encoding 'UTF8' template template0").format(ident(app), ident(own)))
                for d in app, self.main:  # a new login may enter every database until this
                    m.execute(sql.SQL("revoke connect, temporary on database {} from public").format(ident(d)))
                m.execute(sql.SQL("grant connect, temporary on database {} to {}").format(ident(app), ident(app)))
                if m.execute("select 1 from pg_roles where rolname = 'laris_app'").fetchone():
                    m.execute(sql.SQL("grant connect, temporary on database {} to laris_app").format(ident(self.main)))
                m.execute(sql.SQL("revoke {} from current_user").format(ident(own)))
            except BaseException:
                self._remove(m, sid)
                raise
        self.made[sid] = time.monotonic()
        log.info("made store %s", sid)

    def drop(self, sid: str) -> None:
        now = time.monotonic()
        while self.removed and now - self.removed[0] > 86400:
            self.removed.popleft()
        with self._login() as m:
            if not m.execute("select 1 from pg_roles where rolname in (%s,%s)", (f"store_{sid}", f"store_{sid}_owner")).fetchone():
                return  # nothing there: done already
            if now - self.made.get(sid, -FRESH) >= FRESH:
                if len(self.removed) >= REMOVALS:
                    log.error("store %s was not removed: %s went in the last 24 hours already", sid, REMOVALS)
                    raise Refused(429, "too_many_removals", "Too many stores were removed today. It will be tried again tomorrow.")
                self.removed.append(now)
            self._remove(m, sid)
        self.made.pop(sid, None)
        log.info("removed store %s", sid)

    @staticmethod
    def _remove(m, sid: str) -> None:
        app, own, ident = f"store_{sid}", f"store_{sid}_owner", sql.Identifier
        if m.execute("select 1 from pg_roles where rolname = %s", (own,)).fetchone():
            m.execute(sql.SQL("grant {} to current_user").format(ident(own)))
        m.execute(sql.SQL("drop database if exists {} with (force)").format(ident(app)))
        for role in app, own:
            m.execute(sql.SQL("drop role if exists {}").format(ident(role)))


def server(maker: Maker, key: str, host: str = "0.0.0.0", port: int = 5400) -> HTTPServer:
    """One request at a time, on purpose: two stores are never made at once."""
    if len(key) < 32:
        raise SystemExit("STORES_HELPER_KEY must be at least 32 characters")

    class Handler(BaseHTTPRequestHandler):
        timeout = 15
        server_version, sys_version = "laris-maker", ""

        def _answer(self, status: int, body: dict) -> None:
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            self._answer(*((200, {"ok": True}) if self.path == "/ready" else (404, {"code": "not_found"})))

        def do_POST(self):
            if not hmac.compare_digest(self.headers.get("X-Key", "").encode("latin-1", "replace"), key.encode()):
                return self._answer(403, {"code": "forbidden"})
            try:
                size = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(size)) if 0 < size <= 2000 else None
                if not isinstance(body, dict) or not all(isinstance(v, str) for v in body.values()) or not ID.fullmatch(body.get("id", "")):
                    raise Refused(422, "bad_request", "Not understood.")
                if self.path == "/make":
                    maker.make(body["id"], body.get("app", ""), body.get("owner", ""))
                elif self.path == "/drop":
                    maker.drop(body["id"])
                else:
                    raise Refused(404, "not_found", "Not found.")
            except Refused as e:
                return self._answer(e.status, {"code": e.code, "message": str(e)})
            except ValueError:
                return self._answer(422, {"code": "bad_request"})
            except psycopg.Error as e:
                log.error("%s failed: %s", self.path, type(e).__name__)
                return self._answer(503, {"code": "db_unavailable"})
            self._answer(200, {"ok": True})

        def log_message(self, *a):
            pass  # what was done is logged above, without addresses

    return HTTPServer((host, port), Handler)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    from .stores import limit
    url = os.environ["DATABASE_URL"]
    if not os.environ.get("LARIS_APP_PASSWORD"):
        raise SystemExit("LARIS_APP_PASSWORD is not set: the app would have no login of its own")
    db.apply_schema()
    if not os.environ.get("DATABASE_URL_OWNER"):  # apply_schema sets it when the app's own login works
        raise SystemExit("the app's own login (laris_app) could not be set up")
    s = server(Maker(url, limit()), os.environ.get("STORES_HELPER_KEY", ""))
    log.info("ready")
    s.serve_forever()


if __name__ == "__main__":
    main()
