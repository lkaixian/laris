"""Production (LARIS 2.0 batch B): the stages of one order with quality-check checkpoints and a photo, and the daily hours of machines and staff."""
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import pipeline
from ..errors import ApiError
from .deps import Ctx, audit, guarded, read_ctx, reply, require_owner, require_perm, write_ctx
from .ops import MAX_PHOTO, PHOTO_SIGS
from .routes import read_capped

r = APIRouter(prefix="/api")
MAX_STAGES = 20


def _job(ctx: Ctx, job_id, lock: bool = False) -> None:
    """Every change to an order's stages locks the order first, so the order of the stages is judged on settled figures."""
    if not ctx.conn.execute("select 1 from jobs where id=%s and tenant_id=%s" + (" for update" if lock else ""), (job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such order")


@r.get("/jobs/{job_id}/stages")
def stages(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    _job(ctx, job_id)
    return reply(ctx, ctx.conn.execute("""select s.id, s.seq, s.name, s.needs_qc, s.status, s.qc_result, s.qc_note, s.photo is not null as has_photo,
                                            s.done_at, u.name as by from job_stages s left join users u on u.id = s.done_by
                                          where s.tenant_id=%s and s.job_id=%s order by s.seq""", (ctx.tenant_id, job_id)).fetchall())


class Stage(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=80)
    needs_qc: bool = False


class Stages(BaseModel, extra="forbid"):
    stages: list[Stage] = Field(min_length=1, max_length=MAX_STAGES)


@r.post("/jobs/{job_id}/stages")
def add_stages(job_id: UUID, body: Stages, ctx: Ctx = Depends(write_ctx)):
    """Add stages after the ones the order already has."""
    require_perm(ctx, "manage_contacts")
    _job(ctx, job_id, lock=True)
    have = ctx.conn.execute("select count(*) as n, coalesce(max(seq), 0) as last from job_stages where job_id=%s and tenant_id=%s", (job_id, ctx.tenant_id)).fetchone()
    if have["n"] + len(body.stages) > MAX_STAGES:
        raise ApiError(409, "too_many", f"at most {MAX_STAGES} stages on one order")
    for n, s in enumerate(body.stages, have["last"] + 1):
        ctx.conn.execute("insert into job_stages(tenant_id,job_id,seq,name,needs_qc) values (%s,%s,%s,%s,%s)", (ctx.tenant_id, job_id, n, s.name.strip(), s.needs_qc))
    audit(ctx, "jobs", job_id, "production stages added")
    return reply(ctx, {"added": len(body.stages)}, 201)


def _stage(ctx: Ctx, stage_id) -> dict:
    s = ctx.conn.execute("select job_id from job_stages where id=%s and tenant_id=%s", (stage_id, ctx.tenant_id)).fetchone()
    if not s:
        raise ApiError(404, "not_found", "no such stage")
    _job(ctx, s["job_id"], lock=True)
    return ctx.conn.execute("select id, job_id, seq, name, needs_qc, status, photo is not null as has_photo from job_stages where id=%s", (stage_id,)).fetchone()


@r.post("/stages/{stage_id}")
def move_stage(stage_id: UUID, action: str = Form(..., pattern="^(start|done)$"), qc_result: str | None = Form(None, pattern="^(pass|fail)$"),
               note: str | None = Form(None, max_length=500), photo: UploadFile | None = File(None), ctx: Ctx = Depends(write_ctx)):
    """Start or finish a stage. A quality-check stage is finished by recording pass or fail: a fail keeps it open for rework, and nothing after it
    can start until it passes."""
    require_perm(ctx, "manage_contacts")
    s = _stage(ctx, stage_id)
    if s["status"] == "done":
        raise ApiError(409, "already_done", "this stage is finished")
    if held := ctx.conn.execute("select name from job_stages where job_id=%s and seq < %s and needs_qc and status <> 'done' order by seq limit 1",
                                (s["job_id"], s["seq"])).fetchone():
        raise ApiError(409, "qc_pending", f"the quality check '{held['name']}' has not passed yet")
    data = mime = None
    if photo is not None:
        data = read_capped(photo, MAX_PHOTO, "photo over 3 MB")
        mime = next((m for sig, m in PHOTO_SIGS.items() if data.startswith(sig)), None)  # from the bytes, never from what the client says
        if not mime:
            raise ApiError(415, "unsupported_media", "the photo must be a JPEG or PNG image")
    if action == "done" and s["needs_qc"] and not qc_result:
        raise ApiError(422, "qc_needed", "record pass or fail for this quality check")
    done = action == "done" and qc_result != "fail"
    ctx.conn.execute("""update job_stages set status=%s, qc_result=coalesce(%s, qc_result), qc_note=coalesce(%s, qc_note), photo=coalesce(%s, photo),
                          mime=coalesce(%s, mime), done_by=%s, done_at=case when %s then now() end where id=%s""",
                     ("done" if done else "doing", qc_result if s["needs_qc"] else None, (note or "").strip() or None, data, mime,
                      ctx.user_id if done else None, done, stage_id))
    audit(ctx, "jobs", s["job_id"], f"stage '{s['name']}' {'finished' if done else 'failed its check' if qc_result == 'fail' else 'started'}")
    return reply(ctx, {"status": "done" if done else "doing"})


@r.delete("/stages/{stage_id}")
def remove_stage(stage_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Only a stage nobody has started: what was done, and its check, stays on record."""
    require_perm(ctx, "manage_contacts")
    s = _stage(ctx, stage_id)
    if s["status"] != "todo":
        raise ApiError(409, "started", "a started stage cannot be removed")
    ctx.conn.execute("delete from job_stages where id=%s", (stage_id,))
    audit(ctx, "jobs", s["job_id"], f"stage '{s['name']}' removed")
    return reply(ctx, {"removed": True})


@r.get("/stages/{stage_id}/photo")
def stage_photo(stage_id: UUID, ctx: Ctx = Depends(read_ctx)):
    p = ctx.conn.execute("select photo, mime from job_stages where id=%s and tenant_id=%s and photo is not null", (stage_id, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "photo not found")
    return Response(bytes(p["photo"]), media_type=p["mime"], headers={"Content-Disposition": "inline"})


# ---------- machine and staff capacity: hours booked per day, never more than the day holds ----------
@r.get("/capacity")
def capacity(start: date | None = None, ctx: Ctx = Depends(read_ctx)):
    """Seven days from `start` (default today): every machine and person, what is booked on each day, and the orders that can be booked."""
    require_perm(ctx, "manage_contacts")
    first = start or pipeline.today_my()
    days = [first + timedelta(days=i) for i in range(7)]
    resources = ctx.conn.execute("select id, name, kind, hours_per_day from capacity_resources where tenant_id=%s and active order by kind, lower(name)",
                                 (ctx.tenant_id,)).fetchall()
    bookings = ctx.conn.execute("""select b.id, b.resource_id, b.job_id, b.day, b.hours, coalesce(d.doc_no, j.title) as job from capacity_bookings b
                                   join jobs j on j.id = b.job_id left join documents d on d.id = j.quote_id
                                   where b.tenant_id=%s and b.day between %s and %s order by b.day, b.created_at""", (ctx.tenant_id, days[0], days[-1])).fetchall()
    jobs = ctx.conn.execute("""select j.id, coalesce(d.doc_no, j.title) as label, j.due_on from jobs j left join documents d on d.id = j.quote_id
                               where j.tenant_id=%s and j.status <> 'done' order by j.due_on nulls last, j.created_at desc limit 200""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {"days": days, "resources": resources, "bookings": bookings, "jobs": jobs})


class ResourceIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=60)
    kind: Literal["machine", "staff"]
    hours_per_day: Decimal = Field(gt=0, le=24, max_digits=4, decimal_places=2)


@r.post("/capacity/resources")
def add_resource(body: ResourceIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    with guarded():
        rid = ctx.conn.execute("insert into capacity_resources(tenant_id,name,kind,hours_per_day) values (%s,%s,%s,%s) returning id",
                               (ctx.tenant_id, body.name.strip(), body.kind, body.hours_per_day)).fetchone()["id"]
    return reply(ctx, {"id": rid}, 201)


@r.delete("/capacity/resources/{resource_id}")
def remove_resource(resource_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Owner. Hidden from the plan; what was booked on it stays on record."""
    require_owner(ctx)
    if not ctx.conn.execute("update capacity_resources set active=false, name = left(name, 40) || ' #' || left(id::text, 8) where id=%s and tenant_id=%s and active returning id",
                            (resource_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    return reply(ctx, {"removed": True})


class BookingIn(BaseModel, extra="forbid"):
    resource_id: UUID
    job_id: UUID
    day: date
    hours: Decimal = Field(gt=0, le=24, max_digits=4, decimal_places=2)


@r.post("/capacity/bookings")
def book(body: BookingIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    res = ctx.conn.execute("select hours_per_day from capacity_resources where id=%s and tenant_id=%s and active for update",  # two bookings queue here
                           (body.resource_id, ctx.tenant_id)).fetchone()
    if not res:
        raise ApiError(404, "not_found", "no such machine or person")
    _job(ctx, body.job_id)
    used = ctx.conn.execute("select coalesce(sum(hours), 0) as h from capacity_bookings where resource_id=%s and day=%s and tenant_id=%s",
                            (body.resource_id, body.day, ctx.tenant_id)).fetchone()["h"]
    if used + body.hours > res["hours_per_day"]:
        raise ApiError(409, "over_capacity", f"only {res['hours_per_day'] - used:f} hour(s) are free that day")
    bid = ctx.conn.execute("insert into capacity_bookings(tenant_id,resource_id,job_id,day,hours,created_by) values (%s,%s,%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, body.resource_id, body.job_id, body.day, body.hours, ctx.user_id)).fetchone()["id"]
    return reply(ctx, {"id": bid}, 201)


@r.delete("/capacity/bookings/{booking_id}")
def unbook(booking_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if not ctx.conn.execute("delete from capacity_bookings where id=%s and tenant_id=%s returning id", (booking_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    return reply(ctx, {"removed": True})
