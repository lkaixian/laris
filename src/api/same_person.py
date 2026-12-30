"""Two customers who may be one person: the question, joining them, and undoing that.

LARIS never joins on its own: a web form believes what a visitor types, so a matching phone or email is only a reason to ask.
The customer that goes away may only have web enquiries and quotes nobody approved yet. Anything more (a chat, an order, an invoice,
a payment) stays with its own customer, so what was issued to a name never changes hands."""
from uuid import UUID

import psycopg
from fastapi import APIRouter
from psycopg import sql
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from .deps import ApiError, Ctx, Depends, audit, read_ctx, reply, require_perm, write_ctx

r = APIRouter(prefix="/api")
# taken over when the kept customer has none; prices and credit terms are the owner's own decisions about a customer and are not
FILL = ("contact", "phone", "email", "attention", "address", "postcode", "city", "state_code", "ssm_no", "sst_no", "tin", "referred_by", "notes")
MAYBE = """select p.id as of, o.id, o.name, coalesce(nullif(o.phone, ''), o.contact) as phone, o.email,
                  coalesce(laris_phone(coalesce(nullif(o.phone, ''), o.contact)) = laris_phone(coalesce(nullif(p.phone, ''), p.contact)), false) as same_phone
           from parties p join parties o on o.tenant_id = p.tenant_id and o.role = 'customer' and o.id <> p.id
                and (laris_phone(coalesce(nullif(o.phone, ''), o.contact)) = laris_phone(coalesce(nullif(p.phone, ''), p.contact)) or nullif(lower(trim(o.email)), '') = lower(trim(p.email)))
           where p.tenant_id = %(t)s and p.role = 'customer' and p.id = any(%(ids)s)
             and not exists (select 1 from same_person s where not s.joined and ((s.keep_id = p.id and s.other_id = o.id) or (s.keep_id = o.id and s.other_id = p.id)))
           order by o.name"""


class SameIn(BaseModel, extra="forbid"):
    other: UUID
    same: bool


def asked(c, tid, ids: list) -> set:
    """Which of these customers have something to ask or to undo."""
    if not ids:
        return set()
    p = {"t": tid, "ids": ids}
    return {x["of"] for x in c.execute(MAYBE, p)} | {x["id"] for x in c.execute("select keep_id as id from same_person where tenant_id=%(t)s and joined and keep_id = any(%(ids)s)", p)}


def _view(ctx: Ctx, pid: UUID):
    c, t = ctx.conn, ctx.tenant_id
    p = c.execute("select name from parties where id=%s and tenant_id=%s and role='customer'", (pid, t)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "contact not found")
    done = c.execute("""select s.id, s.joined, s.at, coalesce(s.other->>'name', o.name) as name from same_person s
                        left join parties o on o.id = case when s.keep_id = %(p)s then s.other_id else s.keep_id end and o.tenant_id = s.tenant_id
                        where s.tenant_id=%(t)s and (s.keep_id=%(p)s or not s.joined and s.other_id=%(p)s) order by s.at desc""", {"p": pid, "t": t}).fetchall()
    maybe = c.execute(MAYBE + " limit 5", {"t": t, "ids": [pid]}).fetchall()
    return reply(ctx, {"id": pid, "name": p["name"], "maybe": [{k: v for k, v in x.items() if k != "of"} for x in maybe], "done": [x for x in done if x["name"]]})


def _tied(c, p: dict) -> bool:
    """True when this customer has something that may not go to another one."""
    if p["contact"] and not c.execute("select laris_phone(%s) as n", (p["contact"],)).fetchone()["n"]:
        return True  # a Telegram or other chat id
    if c.execute("""select 1 from enquiries where party_id=%(p)s and channel <> 'web'
                    union all select 1 from documents where party_id=%(p)s and (direction <> 'out' or status not in ('received', 'draft') or approved_at is not null) limit 1""", {"p": p["id"]}).fetchone():
        return True
    # every other table that points at a customer, also ones made later
    for x in c.execute("""select n.nspname, k.relname, a.attname from pg_constraint f join pg_class k on k.oid = f.conrelid join pg_namespace n on n.oid = k.relnamespace
                          join pg_attribute a on a.attrelid = f.conrelid and a.attnum = f.conkey[1]
                          where f.contype = 'f' and f.confrelid = 'parties'::regclass and k.relname not in ('enquiries', 'documents', 'same_person')""").fetchall():
        if c.execute(sql.SQL("select 1 from {} where {} = %s limit 1").format(sql.Identifier(x["nspname"], x["relname"]), sql.Identifier(x["attname"])), (p["id"],)).fetchone():
            return True
    return bool(c.execute("select 1 from same_person where keep_id=%s and joined limit 1", (p["id"],)).fetchone())  # its own joins could not be undone any more


@r.get("/contacts/{pid}/same")
def same(pid: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    return _view(ctx, pid)


@r.post("/contacts/{pid}/same")
def decide(pid: UUID, body: SameIn, ctx: Ctx = Depends(write_ctx)):
    """same: the two become one, and the answer names the one that is left. Not the same: never asked again."""
    require_perm(ctx, "manage_contacts")
    c, t = ctx.conn, ctx.tenant_id
    two = c.execute("select * from parties where tenant_id=%s and role='customer' and id = any(%s) order by id for update", (t, [pid, body.other])).fetchall()
    if len(two) != 2:
        raise ApiError(404, "not_found", "contact not found")
    a, b = sorted(two, key=lambda x: x["id"] != pid)
    if not body.same:
        c.execute("""insert into same_person(tenant_id, keep_id, other_id, joined, made_by) select %(t)s, %(a)s, %(b)s, false, %(u)s
                     where not exists (select 1 from same_person where (keep_id=%(a)s and other_id=%(b)s) or (keep_id=%(b)s and other_id=%(a)s))""", {"t": t, "a": a["id"], "b": b["id"], "u": ctx.user_id})
        audit(ctx, "parties", a["id"], "marked as a different person than another customer")
        return _view(ctx, pid)
    if not {x["id"] for x in c.execute(MAYBE, {"t": t, "ids": [a["id"]]})} & {b["id"]}:
        raise ApiError(409, "no_match", "These two customers have no phone number or email in common.")
    ties = _tied(c, a), _tied(c, b)
    if all(ties):
        raise ApiError(409, "both_in_use", "Both customers have a chat, an approved quote, an order or an earlier join of their own, so they stay apart.")
    # the one in use stays; else the one whose name was not made up by a form ("Aina (web 1a2b3c)")
    keep, gone = (b, a) if ties[1] or not ties[0] and " (web " in a["name"] and " (web " not in b["name"] else (a, b)
    moved = {k: [str(x["id"]) for x in c.execute(sql.SQL("update {} set party_id=%s where party_id=%s and tenant_id=%s returning id").format(sql.Identifier(k)), (keep["id"], gone["id"], t))]
             for k in ("enquiries", "documents")}
    filled = {k: gone[k] for k in FILL if gone[k] and not keep[k]}
    if filled:
        c.execute(sql.SQL("update parties set {} where id=%(id)s").format(sql.SQL(", ").join(sql.SQL("{}={}").format(sql.Identifier(k), sql.Placeholder(k)) for k in filled)), {**filled, "id": keep["id"]})
    row = c.execute("select to_jsonb(p) as j from parties p where id=%s", (gone["id"],)).fetchone()["j"]
    c.execute("delete from same_person where not joined and other_id=%s", (gone["id"],))
    c.execute("delete from parties where id=%s and tenant_id=%s", (gone["id"], t))
    c.execute("insert into same_person(tenant_id, keep_id, other_id, joined, other, moved, filled, made_by) values (%s,%s,%s,true,%s,%s,%s,%s)",
              (t, keep["id"], gone["id"], Jsonb(row), Jsonb(moved), Jsonb(filled), ctx.user_id))
    audit(ctx, "parties", keep["id"], "two customers joined into one")
    return _view(ctx, keep["id"])


@r.delete("/contacts/same/{sid}")
def undo(sid: UUID, ctx: Ctx = Depends(write_ctx)):
    """Two customers again, each with what it had; what came in after the join stays with the kept one. Or: ask again about these two."""
    require_perm(ctx, "manage_contacts")
    c, t = ctx.conn, ctx.tenant_id
    s = c.execute("select * from same_person where id=%s and tenant_id=%s for update", (sid, t)).fetchone()
    if not s:
        raise ApiError(404, "not_found", "contact not found")
    if s["joined"]:
        try:
            with c.transaction():
                c.execute("insert into parties select * from jsonb_populate_record(null::parties, %s)", (Jsonb({"profile_tries": 0, **s["other"]}),))
        except psycopg.errors.UniqueViolation:
            raise ApiError(409, "duplicate", f"you already have a customer called {s['other']['name']}")
        for k, ids in s["moved"].items():
            c.execute(sql.SQL("update {} set party_id=%s where party_id=%s and tenant_id=%s and id = any(%s::uuid[])").format(sql.Identifier(k)), (s["other_id"], s["keep_id"], t, ids))
        for k, v in s["filled"].items():  # unless somebody changed it since
            c.execute(sql.SQL("update parties set {0}=null where id=%s and {0}=%s").format(sql.Identifier(k)), (s["keep_id"], v))
    c.execute("delete from same_person where id=%s", (sid,))
    audit(ctx, "parties", s["keep_id"], "customers separated again" if s["joined"] else "may be asked again whether two customers are one")
    return _view(ctx, s["keep_id"])
