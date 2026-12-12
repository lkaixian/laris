"""What the AI did, for the AI tab. The owner sees every call in the business; anyone else sees only their own. Counts and timings only:
the question, the answer and the hidden values are never stored (src/ai_log.py)."""
from fastapi import APIRouter, Depends, Query

from .. import ai_quota, rag
from .deps import Ctx, read_ctx, reply

r = APIRouter(prefix="/api")


@r.get("/ai/activity")
def activity(days: int = Query(30, ge=1, le=90), kind: str | None = Query(None, max_length=40), failed: bool = False,
             limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0, le=100000), ctx: Ctx = Depends(read_ctx)):
    """The totals and `by_kind` always cover the whole period; `kind`, `failed`, `limit` and `offset` only choose which rows of `recent` come back (newest first). `more` says whether rows remain after this page."""
    own = None if ctx.owner else ctx.user_id
    w = "tenant_id=%(t)s and at > now() - %(d)s * interval '1 day' and (%(u)s::uuid is null or user_id = %(u)s)"
    p = {"t": ctx.tenant_id, "d": days, "u": own, "k": kind, "f": failed, "lim": limit + 1, "off": offset}
    c = ctx.conn
    tot = c.execute(f"select count(*) n, count(*) filter (where not ok) failed, coalesce(percentile_cont(0.5) within group (order by ms), 0)::int median_ms from ai_calls where {w}", p).fetchone()
    by_kind = {x["kind"]: x["n"] for x in c.execute(f"select kind, count(*) n from ai_calls where {w} group by kind", p).fetchall()}
    masked = {x["k"]: int(x["n"]) for x in c.execute(f"select e.key k, sum(e.value::int) n from ai_calls, jsonb_each_text(masked) e where {w} group by e.key", p).fetchall()}
    recent = c.execute("""select a.at, a.kind, a.provider, a.ok, a.ms, a.masked, u.name as person from ai_calls a left join users u on u.id = a.user_id
                          where a.tenant_id=%(t)s and a.at > now() - %(d)s * interval '1 day' and (%(u)s::uuid is null or a.user_id = %(u)s)
                            and (%(k)s::text is null or a.kind = %(k)s) and (not %(f)s or not a.ok)
                          order by a.at desc limit %(lim)s offset %(off)s""", p).fetchall()
    more = len(recent) > limit
    return reply(ctx, {"scope": "own" if own else "all", "days": days,
                       "totals": {"calls": tot["n"], "failed": tot["failed"], "median_ms": tot["median_ms"], "masked": masked},
                       "by_kind": by_kind, "recent": [dict(x) for x in recent[:limit]], "more": more})


@r.get("/ai/usage")
def ai_usage(ctx: Ctx = Depends(read_ctx)):
    """This month's AI messages and photo reads against the plan's allowance (the same for everyone in the business)."""
    return reply(ctx, ai_quota.usage(ctx.conn, ctx.tenant_id))


@r.get("/ai/passages")
def passages(q: str = Query(min_length=1, max_length=200), ctx: Ctx = Depends(read_ctx)):
    """What the AI may read for this question, for THIS caller: their business only, and only the sources their role may see."""
    return reply(ctx, rag.retrieve(ctx, q))
