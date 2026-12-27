"""How much of the database this business uses, what its plan allows, and whether the database and its backups are well. Only a shop website is refused when it is full (shop_site.py)."""
import time

from fastapi import APIRouter
from psycopg import sql

from .. import backup_state, license as lic, own
from .. import db
from .deps import Depends, Ctx, read_ctx, reply, require_owner

r = APIRouter(prefix="/api")
KEEP = 300  # seconds an answer is reused: measuring reads every row of the business
_SEEN: dict = {}
HISTORY, CHATS = {"audit_log", "ai_calls", "ai_actions"}, {"messages", "enquiries"}


def measure(conn, tid) -> dict:
    """{rows, parts: {files, chats, history, records}} in bytes: the stored (compressed) size of every value in this business's rows, plus 28 bytes a row.
    Indexes and free space are ours to carry, so they are not counted. pg_column_size does not unpack large values, so photos are not read.
    ponytail: reads every row of the business; keep daily totals in a table when one business passes a few million rows."""
    cols: dict = {}
    for c in conn.execute("""select c.relname t, a.attname a, a.atttypid = 'bytea'::regtype b from pg_class c join pg_attribute a on a.attrelid = c.oid
                             where c.relnamespace = 'public'::regnamespace and c.relkind = 'r' and c.relrowsecurity and a.attnum > 0 and not a.attisdropped
                               and has_table_privilege(c.oid, 'select') order by 1, a.attnum""").fetchall():
        cols.setdefault(c["t"], []).append((c["a"], c["b"]))
    all_seen, _ = db.rls_status(conn)
    size = lambda names: sql.SQL(" + ").join([sql.SQL("coalesce(pg_column_size({}), 0)").format(sql.Identifier(n)) for n in names] or [sql.SQL("0")])  # noqa: E731
    parts, args = [], []
    for t, cs in cols.items():
        key = "tenant_id" if any(n == "tenant_id" for n, _ in cs) else "id" if t == "tenants" else None
        if key is None and all_seen:
            continue  # rows of a parent (lines, messages) are told apart only by row level security: with it off they would be everybody's
        parts.append(sql.SQL("select {}::text t, count(*) n, coalesce(sum({} + 28), 0)::bigint b, coalesce(sum({}), 0)::bigint f from {}{}").format(
            sql.Literal(t), size(n for n, b in cs if not b), size(n for n, b in cs if b), sql.Identifier(t),
            sql.SQL(" where {} = %s").format(sql.Identifier(key)) if key else sql.SQL("")))
        args += [tid] if key else []
    out, rows = {"files": 0, "chats": 0, "history": 0, "records": 0}, 0
    for x in conn.execute(sql.SQL(" union all ").join(parts), args).fetchall():
        rows += x["n"]
        out["files"] += x["f"]
        out["history" if x["t"] in HISTORY else "chats" if x["t"] in CHATS else "records"] += x["b"]
    return {"rows": rows, "parts": out}


def limit(s: dict) -> int | None:
    """Bytes the plan includes with what was added to it; None = no limit. `s` is license.status."""
    mb = (lic.limits(s) or {}).get("storage_mb")
    return (mb + s.get("addons", {}).get("storage", 0) * 1024) * 1024 * 1024 if mb else None


def forget(tid) -> None:
    _SEEN.pop(tid, None)


@r.get("/storage")
def storage(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    at, m = _SEEN.get(ctx.tenant_id, (0, None))
    if m is None or time.time() - at > KEEP:
        at, m = time.time(), measure(ctx.conn, ctx.tenant_id)
        _SEEN[ctx.tenant_id] = (at, m)
    t = time.perf_counter()
    ctx.conn.execute("select 1")
    ms = round((time.perf_counter() - t) * 1000, 1)
    s = lic.status(ctx.conn, ctx.tenant_id) if lic.configured() else {}
    plan = s.get("plan")
    b = backup_state.assess()
    return reply(ctx, {**m, "used": sum(m["parts"].values()), "limit": limit(s), "plan": plan, "measured_at": int(at),
                       "answer_ms": ms, "backup": b and {"level": b["level"], "message": b["message"], **({"places": backup_state.places()} if own.own() else {})}})
