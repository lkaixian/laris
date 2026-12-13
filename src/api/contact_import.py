"""Import customers from a CSV, Excel or vCard file: preview (records nothing), import (one transaction), undo within 24 hours."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from .. import contact_import as ci
from ..errors import ApiError
from .deps import Ctx, audit, read_ctx, reply, require_perm, write_ctx
from .routes import read_capped

r = APIRouter(prefix="/api")
Choice = Literal["skip", "update", "add"]


def _existing(ctx: Ctx) -> list[dict]:
    return ctx.conn.execute("select id, name, contact, email from parties where tenant_id=%s and role='customer'", (ctx.tenant_id,)).fetchall()


@r.post("/import/contacts/preview")
def preview(file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    data = read_capped(file, 5_000_000, "file over 5 MB")
    try:
        rows, cut = ci.parse(data, file.filename, file.content_type)
    except ci.Unreadable as e:
        raise ApiError(422, "unreadable", str(e)) from e
    out = ci.prepare(rows, _existing(ctx))
    return reply(ctx, {"rows": out, "truncated": cut, "max_rows": ci.MAX_ROWS, "counts": {
        "total": len(out), "errors": sum(bool(x["errors"]) for x in out), "duplicates": sum(bool(x["dup"]) for x in out)}})


class RowIn(BaseModel, extra="ignore"):  # the preview rows come back whole; only these fields are read, and every row is checked again here
    name: str = Field("", max_length=400)
    phone: str = Field("", max_length=60)
    email: str = Field("", max_length=200)
    address: str = Field("", max_length=1000)
    notes: str = Field("", max_length=4000)
    choice: Choice | None = None  # this row's answer to its duplicate; the batch default is used when absent


class ImportIn(BaseModel, extra="forbid"):
    rows: list[RowIn] = Field(max_length=ci.MAX_ROWS)
    on_duplicate: Choice = "skip"


def _unique(name: str, taken: set[str]) -> str:
    n, i = name, 2
    while n in taken:
        n = f"{name[:112]} ({i})"
        i += 1
    return n


@r.post("/import/contacts")
def import_contacts(body: ImportIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if not body.rows:
        raise ApiError(422, "empty", "nothing to import")
    existing = _existing(ctx)
    taken = {x["name"] for x in existing}
    rows = ci.prepare([x.model_dump() for x in body.rows], existing)
    created, before, added, updated, skipped = [], {}, 0, 0, 0
    for row, src in zip(rows, body.rows):
        if row["errors"]:
            skipped += 1
            continue
        choice = src.choice or body.on_duplicate
        dup = row["dup"]
        if dup and (choice == "skip" or (choice == "update" and (dup["kind"] == "name" or "existing_id" not in dup))):  # a same-name row may be another person: never overwrite on the name alone
            skipped += 1
            continue
        if dup and choice == "update":
            new = {k: v for k, v in (("contact", row["phone"]), ("email", row["email"]), ("address", row["address"])) if v}
            cur = ctx.conn.execute("select contact, email, address from parties where id=%s and tenant_id=%s for update", (dup["existing_id"], ctx.tenant_id)).fetchone()
            ch = {k: [cur[k], v] for k, v in new.items() if cur[k] != v}
            if ch:
                ctx.conn.execute("update parties set " + ", ".join(f"{k}=%({k})s" for k in ch) + " where id=%(id)s and tenant_id=%(t)s",
                                 {**{k: v[1] for k, v in ch.items()}, "id": dup["existing_id"], "t": ctx.tenant_id})
                kept = before.setdefault(dup["existing_id"], {})
                for k, v in ch.items():
                    kept[k] = [kept[k][0] if k in kept else v[0], v[1]]  # the first old value wins when two rows update the same customer
                updated += 1
            else:
                skipped += 1
            continue
        name = _unique(row["name"], taken)
        pid = ctx.conn.execute(
            "insert into parties(tenant_id, role, name, contact, email, address, notes) values (%s,'customer',%s,%s,%s,%s,%s) returning id",
            (ctx.tenant_id, name, row["phone"] or None, row["email"] or None, row["address"] or None, row["notes"] or None)).fetchone()["id"]
        taken.add(name)
        created.append(pid)
        added += 1
    batch = ctx.conn.execute(
        "insert into contact_imports(tenant_id, created_by, added, updated, skipped, created_ids, updated_before) values (%s,%s,%s,%s,%s,%s,%s) returning id",
        (ctx.tenant_id, str(ctx.user_id), added, updated, skipped, created, Jsonb(before))).fetchone()["id"]
    audit(ctx, "contact_imports", batch, f"customers imported: {added} added, {updated} updated, {skipped} skipped")
    return reply(ctx, {"id": batch, "added": added, "updated": updated, "skipped": skipped}, 201)


@r.get("/import/contacts")
def recent(ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "manage_contacts")
    return reply(ctx, ctx.conn.execute(
        "select id, created_at, added, updated, skipped, undone_at, (undone_at is null and created_at > now() - interval '24 hours') as can_undo "
        "from contact_imports where tenant_id=%s order by created_at desc limit 5", (ctx.tenant_id,)).fetchall())


@r.post("/import/contacts/{batch}/undo")
def undo(batch: UUID, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    b = ctx.conn.execute("select * from contact_imports where id=%s and tenant_id=%s for update", (batch, ctx.tenant_id)).fetchone()
    if not b:
        raise ApiError(404, "not_found", "import not found")
    if b["undone_at"]:
        raise ApiError(409, "already_undone", "that import was already undone")
    if ctx.conn.execute("select now() - %s > interval '24 hours' as late", (b["created_at"],)).fetchone()["late"]:
        raise ApiError(409, "too_late", "an import can be undone for 24 hours only")
    removed = kept = restored = 0
    for pid in b["created_ids"]:
        try:
            with ctx.conn.transaction():  # a customer that already has quotes or jobs stays: its references would break
                if ctx.conn.execute("select 1 from opportunity_matches where party_id=%s and tenant_id=%s", (pid, ctx.tenant_id)).fetchone():
                    raise ValueError("linked to an opportunity")  # that link would be cut silently
                removed += ctx.conn.execute("delete from parties where id=%s and tenant_id=%s", (pid, ctx.tenant_id)).rowcount
        except Exception:
            kept += 1
    for pid, fields in b["updated_before"].items():
        for k, (old, new) in fields.items():
            if k in ("contact", "email", "address"):  # never trust the column name stored in JSON
                restored += ctx.conn.execute(f"update parties set {k}=%s where id=%s and tenant_id=%s and {k} is not distinct from %s",
                                             (old, pid, ctx.tenant_id, new)).rowcount
    ctx.conn.execute("update contact_imports set undone_at=now() where id=%s", (batch,))
    audit(ctx, "contact_imports", batch, f"customer import undone: {removed} removed, {kept} kept, {restored} fields restored")
    return reply(ctx, {"removed": removed, "kept": kept, "restored": restored})
