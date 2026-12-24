"""Observability for model calls: the two model doors note each call here, and the route that made it records them in ai_calls.
Counts and timings only. The question, the answer and the masked values are never kept."""
import contextvars
import time
from collections import Counter
from contextlib import contextmanager
from uuid import UUID

from psycopg.types.json import Jsonb

_pending = contextvars.ContextVar("ai_pending", default=None)
MAX_PENDING = 50  # a long-lived thread that never records cannot grow this without bound


def note(provider: str, ok: bool, started: float, mask) -> None:
    calls = _pending.get()
    if calls is None:
        calls = []
        _pending.set(calls)
    if len(calls) < MAX_PENDING:
        calls.append((provider, ok, int((time.perf_counter() - started) * 1000), dict(Counter(t[1:].split("_")[0] for t in mask.seen))))


def _uuid(v):
    try:
        return v if isinstance(v, UUID) or v is None else UUID(str(v))
    except ValueError:
        return None  # an actor that is a name or a channel id, not a user


def record(conn, tenant_id, user_id, kind: str) -> Counter:
    """Writes the pending calls and returns how many values of each type were hidden from the model in them."""
    calls, _ = _pending.get() or [], _pending.set([])
    hidden = Counter()
    for provider, ok, ms, masked in calls:
        hidden.update(masked)
        conn.execute("insert into ai_calls (tenant_id, user_id, kind, provider, ok, ms, masked) values (%s,%s,%s,%s,%s,%s,%s)",
                     (tenant_id, _uuid(user_id), kind, provider, ok, ms, Jsonb(masked)))
    return hidden


_deferred: dict[int, list] = {}  # id(request connection) -> failed calls waiting to be written after the request has ended


def defer_failures(conn) -> list:
    """A request connection calls this when it opens, and flush_failures with the answer when the request has ended. Until then a model call that fails is kept in memory
    instead of being written on that connection, because the route may answer 502 and roll the whole request back, row included."""
    mine = _deferred[id(conn)] = []
    return mine


def flush_failures(mine: list) -> None:
    """After the request's transaction has ended (committed or rolled back): write what failed, on a connection of its own. Logging never raises.
    Takes the request's own list: its connection may already be serving somebody else (db.reuse)."""
    from . import db  # local: db is not needed to import this module
    for k, v in list(_deferred.items()):
        if v is mine:
            _deferred.pop(k, None)  # else a chat webhook that gets this connection next would leave its failures here
    for tenant_id, user_id, kind, calls in mine:
        try:
            with db.tx("staff", "system:ai_log", tenant=tenant_id) as c2:
                _pending.set(calls)
                record(c2, tenant_id, user_id, kind)
        except Exception:  # noqa: BLE001
            _pending.set([])


@contextmanager
def logged(conn, tenant_id, user_id, kind: str, into: Counter | None = None):
    """Wrap the code that calls the model. In a request the row of a FAILED call is written after the request has ended (see defer_failures), so it
    survives a 502 and the rollback that goes with it. Everywhere else (the scheduler, the chat webhooks) it is written on the given connection."""
    from . import ai_quota  # local: license imports db
    ai_quota.check(conn, tenant_id, "ai")
    failed = False
    try:
        yield
    except BaseException:
        failed = True
        raise
    finally:
        later = _deferred.get(id(conn))
        if failed and later is not None:
            calls, _ = _pending.get() or [], _pending.set([])
            hidden = Counter()
            for _p, _ok, _ms, masked in calls:
                hidden.update(masked)
            later.append((tenant_id, user_id, kind, calls))
            n = hidden
        else:
            n = record(conn, tenant_id, user_id, kind)
        if into is not None:
            into.update(n)
