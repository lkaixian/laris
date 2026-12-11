"""Customer pages behind a secret link (LARIS 2.0 batch C). Same rules as the supplier portal: only the token's SHA-256 is stored, links
expire and can be revoked, one generic 404, rate limited, small bodies, and only what is the customer's own (never costs, margins,
internal notes, who is assigned, or anyone else's records)."""
import secrets
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from .. import auth, db, pipeline
from ..errors import ApiError
from .deps import JR, Ctx, audit, read_ctx, reply, require_perm, throttle, write_ctx

r = APIRouter(prefix="/api")
LINK_DAYS = 90
MAX_BODY = 4096


# ---------- the business's side ----------
def _target(ctx: Ctx, col: str, rid: UUID) -> None:
    sql = {"job_id": "select 1 from jobs where id=%s and tenant_id=%s", "party_id": "select 1 from parties where id=%s and tenant_id=%s and role='customer'"}[col]
    if not ctx.conn.execute(sql, (rid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")


def _link_status(ctx: Ctx, col: str, rid: UUID):
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    return reply(ctx, {"link": ctx.conn.execute(f"""select created_at, expires_at, last_used_at from customer_links where {col}=%s and tenant_id=%s
                                                    and revoked_at is null and expires_at > now() order by created_at desc limit 1""", (rid, ctx.tenant_id)).fetchone()})


def _revoke(ctx: Ctx, col: str, rid: UUID) -> int:
    return ctx.conn.execute(f"update customer_links set revoked_at=now() where {col}=%s and tenant_id=%s and revoked_at is null", (rid, ctx.tenant_id)).rowcount


def _new_link(ctx: Ctx, col: str, rid: UUID, page: str, entity: str):
    """A new link; the old one stops working. The address is shown once: only its hash is stored. LARIS sends nothing."""
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    _revoke(ctx, col, rid)
    tok = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=LINK_DAYS)
    ctx.conn.execute(f"insert into customer_links(tenant_id,{col},token_hash,expires_at,created_by) values (%s,%s,%s,%s,%s)",
                     (ctx.tenant_id, rid, auth.token_hash(tok), expires, ctx.user_id))
    audit(ctx, entity, rid, "customer link created")
    return reply(ctx, {"path": f"/#/{page}/{tok}", "expires_at": expires}, 201)


def _drop_link(ctx: Ctx, col: str, rid: UUID, entity: str):
    require_perm(ctx, "manage_contacts")
    _target(ctx, col, rid)
    if _revoke(ctx, col, rid):
        audit(ctx, entity, rid, "customer link revoked")
    return reply(ctx, {"ok": True})


@r.get("/jobs/{job_id}/track-link")
def track_link(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    return _link_status(ctx, "job_id", job_id)


@r.post("/jobs/{job_id}/track-link")
def new_track_link(job_id: UUID, ctx: Ctx = Depends(write_ctx)):
    return _new_link(ctx, "job_id", job_id, "o", "jobs")


@r.delete("/jobs/{job_id}/track-link")
def drop_track_link(job_id: UUID, ctx: Ctx = Depends(write_ctx)):
    return _drop_link(ctx, "job_id", job_id, "jobs")


# ---------- the customer's side: no account; the secret in the address is the credential ----------
@contextmanager
def _public(request: Request, token: str, col: str, write: bool = False):
    ip = auth.client_ip(request)
    throttle(f"cust{'w' if write else ''}:{ip}", 20 if write else 60, 600, "Too many requests. Try again later.")
    with db.tx("staff", "customer:link", tenant=db.ALL_TENANTS) as c:
        link = c.execute(f"""select l.id, l.tenant_id, l.{col} as ref, coalesce(t.display_name, t.name) as business
                             from customer_links l join tenants t on t.id=l.tenant_id
                             where l.token_hash=%s and l.{col} is not null and l.revoked_at is null and l.expires_at > now()""",
                         (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
        if not link:
            raise ApiError(404, "not_found", "This link is not valid.")
        c.execute("select set_config('laris.tenant', %s, true)", (str(link["tenant_id"]),))
        if write:
            throttle(f"custlink:{link['id']}", 20, 3600, "Too many changes in an hour. Try again later.")
        c.execute("update customer_links set last_used_at=now() where id=%s", (link["id"],))
        yield c, link


def order_view(c, tenant_id, job_id) -> dict:
    """What a customer may know about their own order: what it is, how far along, and what was delivered."""
    j = c.execute("""select j.status, j.due_on, j.quote_id, coalesce(d.doc_no, j.title) as label from jobs j left join documents d on d.id=j.quote_id
                     where j.id=%s and j.tenant_id=%s""", (job_id, tenant_id)).fetchone()
    return {"label": j["label"], "status": j["status"], "due_on": j["due_on"],
            "lines": c.execute("""select description, qty, uom from document_lines where document_id=%s and not is_header order by line_no""",
                               (j["quote_id"],)).fetchall(),
            "stages": c.execute("select name, status from job_stages where job_id=%s and tenant_id=%s order by seq", (job_id, tenant_id)).fetchall(),
            "deliveries": c.execute("""select doc_no, status, (issued_at at time zone 'Asia/Kuala_Lumpur')::date as issued_on from deal_docs
                                       where job_id=%s and tenant_id=%s and kind='delivery_order' and status <> 'void' order by issued_at""",
                                    (job_id, tenant_id)).fetchall()}


@r.get("/public/order/{token}")
def public_order(token: str, request: Request):
    with _public(request, token, "job_id") as (c, link):
        return JR({"business": link["business"], **order_view(c, link["tenant_id"], link["ref"])})


@r.get("/contacts/{pid}/account-link")
def account_link(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    return _link_status(ctx, "party_id", pid)


@r.post("/contacts/{pid}/account-link")
def new_account_link(pid: UUID, ctx: Ctx = Depends(write_ctx)):
    return _new_link(ctx, "party_id", pid, "c", "parties")


@r.delete("/contacts/{pid}/account-link")
def drop_account_link(pid: UUID, ctx: Ctx = Depends(write_ctx)):
    return _drop_link(ctx, "party_id", pid, "parties")


@r.get("/reorder-requests")
def reorder_requests(ctx: Ctx = Depends(read_ctx)):
    """Drafts customers asked for that nobody has acted on yet."""
    require_perm(ctx, "manage_contacts")
    return reply(ctx, ctx.conn.execute("""select d.id, d.doc_no, d.created_at, p.name as customer, o.doc_no as copy_of from documents d
                                          join parties p on p.id=d.party_id join documents o on o.id=d.reorder_of
                                          where d.tenant_id=%s and d.status='draft' order by d.created_at limit 100""", (ctx.tenant_id,)).fetchall())


# an order of this customer: the quote's party, or the one typed on a hand-made job
THEIRS = """from jobs j left join documents d on d.id=j.quote_id
            where j.tenant_id=%(t)s and coalesce(d.party_id, j.party_id)=%(p)s"""


@r.get("/public/account/{token}")
def public_account(token: str, request: Request):
    with _public(request, token, "party_id") as (c, link):
        who = {"t": link["tenant_id"], "p": link["ref"]}
        name = c.execute("select name from parties where id=%s and tenant_id=%s", (link["ref"], link["tenant_id"])).fetchone()["name"]
        orders = c.execute(f"""select j.id, coalesce(d.doc_no, j.title) as label, j.status, (j.created_at at time zone 'Asia/Kuala_Lumpur')::date as ordered_on,
                                 j.quote_id is not null as can_reorder,
                                 exists (select 1 from documents n where n.reorder_of=j.quote_id and n.status='draft') as requested,
                                 (select string_agg(l.description, ', ' order by l.line_no) from document_lines l where l.document_id=j.quote_id and not l.is_header) as items
                               {THEIRS} order by j.created_at desc limit 50""", who).fetchall()
        invoices = c.execute(f"""select i.doc_no, i.total, (i.issued_at at time zone 'Asia/Kuala_Lumpur')::date as issued_on from deal_docs i
                                 where i.tenant_id=%(t)s and i.kind='invoice' and i.status <> 'void' and i.job_id in (select j.id {THEIRS})
                                 order by i.issued_at desc limit 50""", who).fetchall()
    return JR({"business": link["business"], "name": name, "orders": orders, "invoices": invoices})


@r.post("/public/account/{token}/orders/{job_id}/reorder")
def reorder(token: str, job_id: UUID, request: Request):
    """"The same again": a draft copy of that quote at the prices agreed then (cost basis copied, so the stale-cost check still works).
    Nothing is priced by a model, approved or sent; the owner decides."""
    with _public(request, token, "party_id", write=True) as (c, link):
        tid = link["tenant_id"]
        c.execute("select pg_advisory_xact_lock(hashtext(%s))", (f"reorder:{job_id}",))  # two taps make one draft
        old = c.execute(f"select j.quote_id {THEIRS} and j.id=%(j)s and j.quote_id is not null", {"t": tid, "p": link["ref"], "j": job_id}).fetchone()
        if not old:
            raise ApiError(404, "not_found", "no such order")
        old = old["quote_id"]
        if c.execute("select 1 from documents where reorder_of=%s and tenant_id=%s and status='draft'", (old, tid)).fetchone():
            return JR({"ok": True})
        t = c.execute("select quote_prefix, quote_validity_days from tenants where id=%s", (tid,)).fetchone()
        new = c.execute("""insert into documents(tenant_id,direction,kind,party_id,doc_no,status,valid_until,currency,source_channel,
                                                 payment_terms,terms_text,lead_time_days,deposit_pct,tax_inclusive,reorder_of)
                           select tenant_id,direction,kind,party_id,%s,'draft',%s,currency,'web',payment_terms,terms_text,lead_time_days,deposit_pct,tax_inclusive,id
                           from documents where id=%s returning id""",
                        (pipeline.next_quote_no(c, tid, t["quote_prefix"]), pipeline.today_my() + timedelta(days=t["quote_validity_days"]), old)).fetchone()["id"]
        for line in c.execute("select id from document_lines where document_id=%s order by line_no", (old,)).fetchall():
            lid = c.execute("""insert into document_lines(document_id,line_no,description,item_key,qty,uom,unit_price,price_source,discount_pct,tax_rate,
                                                          section,is_header,is_provisional,attrs,other_cost_per_unit)
                               select %s,line_no,description,item_key,qty,uom,unit_price,price_source,discount_pct,tax_rate,section,is_header,is_provisional,
                                      attrs,other_cost_per_unit from document_lines where id=%s returning id""", (new, line["id"])).fetchone()["id"]
            c.execute("""insert into line_cost_basis(out_line_id,cost_item_id,qty_consumed,cost_snapshot)
                         select %s,cost_item_id,qty_consumed,cost_snapshot from line_cost_basis where out_line_id=%s""", (lid, line["id"]))
        c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,'customer:link','documents',%s,'reorder asked for by the customer')", (tid, new))
    return JR({"ok": True}, status_code=201)
