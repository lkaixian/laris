"""The read part of the public API (/api/v1): the business's own orders, papers, customers and form answers for its own programs. Each key reads only what the owner ticked for it
(api_keys.reads); costs, margins, notes and supplier data are never in an answer. Also the map of /api/v1 for tools such as Postman."""
import base64
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request
from fastapi.openapi.utils import get_openapi

from .. import db
from ..errors import ApiError
from . import jobs, public_api
from .deps import Depends, JR, Ctx
from .invites import _base
from .public_api import key_conn

r = APIRouter(prefix="/api/v1")
PAPERS = Literal["proforma", "delivery_order", "invoice", "receipt", "credit_note"]
LINE = ("no", "description", "qty", "uom", "unit_price", "discount_pct", "amount")


def reads(kind: str):
    def allowed(k=Depends(key_conn)):
        if kind not in (k[0].execute("select reads from api_keys where id=%s", (k[2],)).fetchone()["reads"] or ()):
            raise ApiError(403, "not_allowed", f"This key may not read {kind}. The owner can allow it in LARIS: Connect to external platforms, API keys, Change.")
        k[0].execute("insert into usage_events(tenant_id, kind, key_id) values (%s,'read',%s)", (k[1], k[2]))  # a count only, never what was read
        return k
    return allowed


def mark(at: datetime, id_) -> str:
    return base64.urlsafe_b64encode(f"{at.isoformat()}|{id_}".encode()).decode()


def place(cursor: str | None) -> dict:
    """Where the page before stopped."""
    if not cursor:
        return {"at": None, "id": None}
    try:
        at, id_ = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return {"at": datetime.fromisoformat(at), "id": UUID(id_)}
    except ValueError:
        raise ApiError(422, "bad_cursor", "cursor is the `next` of the page before, unchanged") from None


def page(name: str, rows: list[dict], limit: int, at: str) -> JR:
    """rows holds one more than was asked for when there is another page."""
    more, rows = len(rows) > limit, rows[:limit]
    return JR({name: rows, "next": mark(rows[-1][at], rows[-1]["id"]) if more else None})


LIMIT, CURSOR = Query(50, ge=1, le=200), Query(None, max_length=200)
SINCE = Query(None, description="Only what was made at or after this time, for example 2026-12-01T00:00:00+08:00")


def aware(t: datetime | None) -> datetime | None:
    return t.replace(tzinfo=db.tz()) if t and not t.tzinfo else t  # no zone given = the business's own


@r.get("/key", summary="What this key may do")
def about_key(k=Depends(key_conn)):
    x = k[0].execute("select k.name, k.reads, k.expires_at, coalesce(t.display_name, t.name) business from api_keys k join tenants t on t.id = k.tenant_id where k.id=%s", (k[2],)).fetchone()
    return JR({"business": x["business"], "name": x["name"], "reads": ["prices", *(x["reads"] or ())], "expires_at": x["expires_at"]})


def orders_of(conn, tid, limit: int, where="", params=None, names=False, perms=frozenset({"record_payments"})) -> list[dict]:
    """Newest first. The same figures as the job board; without a name unless the reader may see customers."""
    ctx = Ctx(conn, "staff", None, tid, "API", perms)  # with record_payments come the stage and what is still owed
    return [{"id": j["id"], "order_no": j["label"], "title": j["title"], "status": j["status"], "stage": j.get("stage"), "priority": j["priority"], "created_at": j["created_at"],
             "due_on": j["due_on"], "overdue": j["overdue"], "done_at": j["done_at"], "total": j["total"], "balance": j.get("balance"),
             **({"customer": {"id": j["customer_id"], "name": j["customer"]} if j["customer_id"] else None} if names else {})}
            for j in jobs.fetch(ctx, where, params, limit=limit)]


@r.get("/orders", summary="Orders, newest first")
def orders(status: jobs.STATUS | None = None, since: datetime | None = SINCE, limit: int = LIMIT, cursor: str | None = CURSOR, k=Depends(reads("orders"))):
    conn, tid, kid = k
    names = "customers" in conn.execute("select reads from api_keys where id=%s", (kid,)).fetchone()["reads"]
    rows = orders_of(conn, tid, limit + 1, """and (%(s)s::text is null or j.status = %(s)s) and (%(since)s::timestamptz is null or j.created_at >= %(since)s)
        and (%(at)s::timestamptz is null or j.created_at < %(at)s or (j.created_at = %(at)s and j.id > %(id)s))""", {"s": status, "since": aware(since), **place(cursor)}, names)
    return page("orders", rows, limit, "created_at")


@r.get("/papers", summary="Papers LARIS issued, newest first")
def papers(kind: PAPERS | None = None, order_id: UUID | None = None, since: datetime | None = SINCE, limit: int = LIMIT, cursor: str | None = CURSOR, k=Depends(reads("papers"))):
    conn, tid, _ = k
    rows = conn.execute("""select id, kind, doc_no, status, job_id as order_id, issued_at, subtotal, tax_total, total, lines from deal_docs where tenant_id=%(t)s
        and (%(k)s::text is null or kind = %(k)s) and (%(o)s::uuid is null or job_id = %(o)s) and (%(since)s::timestamptz is null or issued_at >= %(since)s)
        and (%(at)s::timestamptz is null or issued_at < %(at)s or (issued_at = %(at)s and id > %(id)s)) order by issued_at desc, id limit %(n)s""",
                        {"t": tid, "k": kind, "o": order_id, "since": aware(since), "n": limit + 1, **place(cursor)}).fetchall()
    for x in rows:
        x["lines"] = [{f: line[f] for f in LINE if f in line} for line in x["lines"]]  # only what is printed on the paper
    return page("papers", rows, limit, "issued_at")


@r.get("/customers", summary="Customers, by name")
def customers(q: str = Query("", max_length=100), limit: int = LIMIT, offset: int = Query(0, ge=0, le=100_000), k=Depends(reads("customers"))):
    from .contacts import like
    conn, tid, _ = k
    rows = conn.execute("""select id, name, attention, phone, email, address, postcode, city from parties where tenant_id=%(t)s and role = 'customer'
        and (%(all)s or name ilike %(q)s or phone ilike %(q)s or email ilike %(q)s) order by name, id limit %(n)s offset %(o)s""",
                        {"t": tid, "q": like(q), "all": not q.strip(), "n": limit + 1, "o": offset}).fetchall()
    return JR({"customers": rows[:limit], "next_offset": offset + limit if len(rows) > limit else None})


@r.get("/form-answers", summary="What customers answered in LARIS Forms, newest first")
def form_answers(form_id: UUID | None = None, since: datetime | None = SINCE, limit: int = LIMIT, cursor: str | None = CURSOR, k=Depends(reads("form_answers"))):
    conn, tid, _ = k
    rows = conn.execute("""select a.id, a.at, a.form_id, f.draft->>'title' as title, a.name, a.enquiry_id, a.answers from form_answers a join forms f on f.id = a.form_id where a.tenant_id=%(t)s
        and (%(f)s::uuid is null or a.form_id = %(f)s) and (%(since)s::timestamptz is null or a.at >= %(since)s)
        and (%(at)s::timestamptz is null or a.at < %(at)s or (a.at = %(at)s and a.id > %(id)s)) order by a.at desc, a.id limit %(n)s""",
                        {"t": tid, "f": form_id, "since": aware(since), "n": limit + 1, **place(cursor)}).fetchall()
    return page("form_answers", [{"id": x["id"], "at": x["at"], "form": {"id": x["form_id"], "title": x["title"]}, "name": x["name"], "enquiry_id": x["enquiry_id"], "answers": [
        {"question_id": i["id"], "question": i["label"], "type": i["type"], "value": i["value"], "pictures": len(i["files"]),
         **({"picks": [{f: p[f] for f in ("name", "size", "qty")} for p in i["picks"]]} if i.get("picks") else {})} for i in x["answers"]]} for x in rows], limit, "at")


@r.get("/openapi.json", include_in_schema=False)
def openapi(request: Request):
    """Public: it names the calls, no business. Everything else in LARIS stays out of it."""
    d = get_openapi(title="LARIS API", version="1", description="Read-only. The owner makes a key in LARIS under Connect to external platforms and ticks what it may read. 60 calls a minute for each key.",
                    routes=[x for x in (*public_api.r.routes, *r.routes) if x.path.startswith("/api/v1/")])
    d["servers"] = [{"url": _base(request)}]
    d.setdefault("components", {})["securitySchemes"] = {"key": {"type": "apiKey", "in": "header", "name": "X-API-Key"}}
    d["security"] = [{"key": []}]
    return JR(d)
