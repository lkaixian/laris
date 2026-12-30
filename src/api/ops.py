"""Day-to-day operations records (LARIS 2.0 wave 2). Licence and permit renewals: the owner lists them; the scheduler emails the owner before each expires."""
import ipaddress
import secrets
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import auth, briefing, db, ics, outbound, pipeline, tgbots
from ..errors import ApiError
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx
from .routes import read_capped

r = APIRouter(prefix="/api")
PERMIT_DAYS = (60, 30, 7, 0)  # days before expiry at which the owner is emailed


def permit_rows(conn, tenant_id) -> list[dict]:
    today = pipeline.today_my()
    rows = conn.execute("""select id, name, number, expires_on, reminded_at_days, doc_type, file_name from permits where tenant_id=%s
                           order by expires_on nulls last, name""", (tenant_id,)).fetchall()
    return [{**x, "days_left": None if x["expires_on"] is None else (x["expires_on"] - today).days} for x in rows]  # a document with no expiry has no days left


@r.get("/permits")
def permits(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, permit_rows(ctx.conn, ctx.tenant_id))


class PermitIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=120)
    number: str | None = Field(None, max_length=60)
    expires_on: date | None = None  # empty for a document that does not expire (a bank letter, a certificate)
    doc_type: Literal["ssm_certificate", "sst_registration", "bank_letter", "insurance", "iso_certificate", "safety_certificate", "other"] = "other"


@r.post("/permits")
def add_permit(body: PermitIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not body.name.strip():
        raise ApiError(422, "bad_param", "name cannot be blank")
    pid = ctx.conn.execute("insert into permits(tenant_id, name, number, expires_on, doc_type, created_by) values (%s,%s,%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, body.name.strip(), body.number, body.expires_on, body.doc_type, ctx.user_id)).fetchone()["id"]
    audit(ctx, "permits", pid, "licence or permit added")
    return reply(ctx, {"id": pid}, 201)


MAX_DOC = 2 * 1024 * 1024
MAGIC = {b"%PDF-": "application/pdf", b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}  # the real bytes decide the type, never the name or the header the browser sent


@r.post("/permits/{permit_id}/file")
def attach_file(permit_id: UUID, file: UploadFile = File(...), ctx: Ctx = Depends(write_ctx)):
    """Owner: keep the document itself (PDF, PNG or JPEG, 2 MB). Only the owner can download it; the Supplier Passport never serves it."""
    require_owner(ctx)
    data = read_capped(file, MAX_DOC, "The file is over 2 MB.")
    mime = next((m for k, m in MAGIC.items() if data.startswith(k)), None)
    if not mime:
        raise ApiError(415, "bad_file", "Only PDF, PNG or JPEG files can be kept.")
    name = (file.filename or "document").replace("\\", "/").rsplit("/", 1)[-1][:120] or "document"
    if not ctx.conn.execute("update permits set file_name=%s, file_mime=%s, file_data=%s where id=%s and tenant_id=%s returning id", (name, mime, data, permit_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "permits", permit_id, "document file attached")
    return reply(ctx, {"file_name": name, "bytes": len(data)}, 201)


@r.get("/permits/{permit_id}/file")
def get_file(permit_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    x = ctx.conn.execute("select file_name, file_mime, file_data from permits where id=%s and tenant_id=%s and file_data is not null", (permit_id, ctx.tenant_id)).fetchone()
    if not x:
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "permits", permit_id, "document file downloaded")
    return Response(bytes(x["file_data"]), media_type=x["file_mime"], headers={"Content-Disposition": "attachment; filename=\"document\"; filename*=UTF-8''" + quote(x["file_name"], safe=""), "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})


@r.delete("/permits/{permit_id}/file")
def drop_file(permit_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("update permits set file_name=null, file_mime=null, file_data=null where id=%s and tenant_id=%s returning id", (permit_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "permits", permit_id, "document file removed")
    return reply(ctx, {"removed": True})


@r.delete("/permits/{permit_id}")
def remove_permit(permit_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """Renewed or no longer needed: remove it (add the new expiry as a new entry)."""
    require_owner(ctx)
    if not ctx.conn.execute("delete from permits where id=%s and tenant_id=%s returning id", (permit_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "permits", permit_id, "licence or permit removed")
    return reply(ctx, {"removed": True})


class SwitchIn(BaseModel, extra="forbid"):
    enabled: bool


class BriefingIn(SwitchIn):
    # left out = unchanged; null or empty = none
    lines: list[Literal["due_today", "late", "overdue", "waiting", "followups", "permits"]] | None = None
    note: str | None = Field(None, max_length=500)


def briefing_chats(conn, tenant_id) -> list[str]:
    """The Telegram chats of the active owners who linked their account to the LARIS helper bot."""
    rows = conn.execute("select channel_handle from users where tenant_id=%s and active and role='owner' and channel_handle like 'tg:%%' and (telegram_until is null or telegram_until > now())", (tenant_id,)).fetchall()
    return [x["channel_handle"][3:] for x in rows]


@r.get("/settings/briefing")
def get_briefing(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    t = ctx.conn.execute("select daily_briefing, briefing_lines, briefing_note from tenants where id=%s", (ctx.tenant_id,)).fetchone()
    lines = list(briefing.KEYS) if t["briefing_lines"] is None else t["briefing_lines"]
    return reply(ctx, {"enabled": t["daily_briefing"], "linked": bool(briefing_chats(ctx.conn, ctx.tenant_id)), "lines": lines,
                       "note": t["briefing_note"] or "", "preview": briefing.text(ctx.conn, ctx.tenant_id)})


@r.put("/settings/briefing")
def put_briefing(body: BriefingIn, ctx: Ctx = Depends(write_ctx)):
    """The daily Telegram briefing to the owner: on or off (off by default), which counts it lists, and the owner's own line."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set daily_briefing=%s where id=%s", (body.enabled, ctx.tenant_id))
    if "lines" in body.model_fields_set:
        ctx.conn.execute("update tenants set briefing_lines=%s where id=%s", (body.lines or [], ctx.tenant_id))
    if "note" in body.model_fields_set:
        ctx.conn.execute("update tenants set briefing_note=%s where id=%s", ((body.note or "").strip() or None, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"daily briefing turned {'on' if body.enabled else 'off'}")
    return reply(ctx, {"enabled": body.enabled})


class AutoFollowupIn(BaseModel, extra="forbid"):
    enabled: bool
    daily_max: int = Field(5, ge=1, le=50)
    max_value: Decimal = Field(Decimal(1000), gt=0, max_digits=14, decimal_places=2)


AUTO_COLS = "auto_followups as enabled, auto_followup_daily_max as daily_max, auto_followup_max_value as max_value"


@r.get("/settings/followup-auto")
def get_auto_followups(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute(f"select {AUTO_COLS} from tenants where id=%s", (ctx.tenant_id,)).fetchone())


@r.put("/settings/followup-auto")
def put_auto_followups(body: AutoFollowupIn, ctx: Ctx = Depends(write_ctx)):
    """Let the scheduler send the fixed-wording follow-up itself, within these limits. Off by default."""
    require_owner(ctx)
    ctx.conn.execute("update tenants set auto_followups=%s, auto_followup_daily_max=%s, auto_followup_max_value=%s where id=%s",
                     (body.enabled, body.daily_max, body.max_value, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"automatic follow-ups {'on' if body.enabled else 'off'}: up to {body.daily_max} a day, quotes up to {body.max_value}")
    return get_auto_followups(ctx)


class WasteIn(BaseModel, extra="forbid"):
    item: str = Field(min_length=1, max_length=160)
    qty: Decimal = Field(gt=0, max_digits=14, decimal_places=3)
    uom: str = Field(min_length=1, max_length=20)
    reason: Literal["error", "damaged", "expired", "offcut", "rework", "other"]
    cost: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    note: str | None = Field(None, max_length=300)
    wasted_on: date | None = None


@r.post("/waste")
def add_waste(body: WasteIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    if body.cost is not None:
        require_perm(ctx, "view_costs")
    v = body.model_dump()
    wid = ctx.conn.execute(
        """insert into waste_log(tenant_id, wasted_on, item, qty, uom, reason, cost, note, created_by)
           values (%(t)s, %(on)s, %(item)s, %(qty)s, %(uom)s, %(reason)s, %(cost)s, %(note)s, %(u)s) returning id""",
        {**v, "t": ctx.tenant_id, "u": ctx.user_id, "on": body.wasted_on or pipeline.today_my()}).fetchone()["id"]
    audit(ctx, "waste_log", wid, f"waste recorded ({body.reason})")
    return reply(ctx, {"id": wid}, 201)


@r.get("/waste")
def waste_report(days: int = Query(30, ge=1, le=730), ctx: Ctx = Depends(read_ctx)):
    """What was wasted in the last `days`, totalled by reason. `cost` is removed for people who may not see costs."""
    require_perm(ctx, "manage_contacts")
    since = pipeline.today_my() - timedelta(days=days)
    by = ctx.conn.execute("""select reason, count(*) as entries, sum(cost) as cost from waste_log where tenant_id=%s and wasted_on > %s
                             group by reason order by count(*) desc, reason""", (ctx.tenant_id, since)).fetchall()
    rows = ctx.conn.execute("""select id, wasted_on, item, qty, uom, reason, cost, note from waste_log where tenant_id=%s and wasted_on > %s
                               order by wasted_on desc, created_at desc limit 100""", (ctx.tenant_id, since)).fetchall()
    return reply(ctx, {"days": days, "by_reason": by, "entries": rows})


@r.delete("/waste/{waste_id}")
def remove_waste(waste_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("delete from waste_log where id=%s and tenant_id=%s returning id", (waste_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "waste_log", waste_id, "waste entry removed")
    return reply(ctx, {"removed": True})


def _own_job(ctx: Ctx, job_id) -> None:
    if not ctx.conn.execute("select 1 from jobs where id=%s and tenant_id=%s", (job_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "no such order")


class CommentIn(BaseModel, extra="forbid"):
    body: str = Field(min_length=1, max_length=1000)


@r.get("/jobs/{job_id}/comments")
def comments(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    _own_job(ctx, job_id)
    return reply(ctx, ctx.conn.execute("""select c.id, c.body, c.created_at, u.name as by from job_comments c left join users u on u.id = c.created_by
                                          where c.tenant_id=%s and c.job_id=%s order by c.created_at, c.id""", (ctx.tenant_id, job_id)).fetchall())


@r.post("/jobs/{job_id}/comments")
def add_comment(job_id: UUID, body: CommentIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    _own_job(ctx, job_id)
    if not body.body.strip():
        raise ApiError(422, "bad_param", "the comment is empty")
    cid = ctx.conn.execute("insert into job_comments(tenant_id, job_id, body, created_by) values (%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, job_id, body.body.strip(), ctx.user_id)).fetchone()["id"]
    return reply(ctx, {"id": cid}, 201)


MAX_PHOTO = 3_000_000
PHOTO_SIGS = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


@r.post("/deal-docs/{doc_id}/proof")
def add_proof(doc_id: UUID, photo: UploadFile = File(...), lat: Decimal | None = Form(None, ge=-90, le=90), lng: Decimal | None = Form(None, ge=-180, le=180),
              ctx: Ctx = Depends(write_ctx)):
    """A photo (and optionally the place) taken on delivery, for a delivery order."""
    require_perm(ctx, "issue_delivery")
    d = ctx.conn.execute("select job_id, doc_no from deal_docs where id=%s and tenant_id=%s and kind='delivery_order' and status <> 'void'", (doc_id, ctx.tenant_id)).fetchone()
    if not d:
        raise ApiError(404, "not_found", "delivery order not found")
    data = read_capped(photo, MAX_PHOTO, "photo over 3 MB")
    mime = next((m for sig, m in PHOTO_SIGS.items() if data.startswith(sig)), None)  # from the bytes, never from what the client says
    if not mime:
        raise ApiError(415, "unsupported_media", "the photo must be a JPEG or PNG image")
    pid = ctx.conn.execute("insert into delivery_proofs(tenant_id, job_id, deal_doc_id, photo, mime, lat, lng, created_by) values (%s,%s,%s,%s,%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, d["job_id"], doc_id, data, mime, lat, lng, ctx.user_id)).fetchone()["id"]
    audit(ctx, "jobs", d["job_id"], f"delivery photo added for {d['doc_no']}")
    return reply(ctx, {"id": pid}, 201)


@r.get("/jobs/{job_id}/proofs")
def proofs(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "issue_delivery")
    _own_job(ctx, job_id)
    return reply(ctx, ctx.conn.execute("""select p.id, d.doc_no, p.lat::text as lat, p.lng::text as lng, p.created_at from delivery_proofs p join deal_docs d on d.id = p.deal_doc_id
                                          where p.tenant_id=%s and p.job_id=%s order by p.created_at""", (ctx.tenant_id, job_id)).fetchall())


@r.get("/delivery-proofs/{proof_id}/photo")
def proof_photo(proof_id: UUID, ctx: Ctx = Depends(read_ctx)):
    require_perm(ctx, "issue_delivery")
    p = ctx.conn.execute("select photo, mime from delivery_proofs where id=%s and tenant_id=%s", (proof_id, ctx.tenant_id)).fetchone()
    if not p:
        raise ApiError(404, "not_found", "photo not found")
    return Response(bytes(p["photo"]), media_type=p["mime"], headers={"Content-Disposition": "inline"})


class ReturnIn(BaseModel, extra="forbid"):
    kind: Literal["return", "rework"]
    reason: str = Field(min_length=1, max_length=500)


class CloseIn(BaseModel, extra="forbid"):
    resolution: str = Field(min_length=1, max_length=500)


@r.get("/jobs/{job_id}/returns")
def returns_of(job_id: UUID, ctx: Ctx = Depends(read_ctx)):
    _own_job(ctx, job_id)
    return reply(ctx, ctx.conn.execute("select id, kind, reason, resolution, closed_at, created_at from job_returns where tenant_id=%s and job_id=%s order by created_at, id",
                                       (ctx.tenant_id, job_id)).fetchall())


@r.post("/jobs/{job_id}/returns")
def add_return(job_id: UUID, body: ReturnIn, ctx: Ctx = Depends(write_ctx)):
    """Record a return or rework. Money is not touched: a refund is a credit note, as before."""
    require_perm(ctx, "manage_contacts")
    _own_job(ctx, job_id)
    rid = ctx.conn.execute("insert into job_returns(tenant_id, job_id, kind, reason, created_by) values (%s,%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, job_id, body.kind, body.reason, ctx.user_id)).fetchone()["id"]
    audit(ctx, "jobs", job_id, f"{body.kind} recorded")
    return reply(ctx, {"id": rid}, 201)


@r.post("/returns/{return_id}/close")
def close_return(return_id: UUID, body: CloseIn, ctx: Ctx = Depends(write_ctx)):
    require_perm(ctx, "manage_contacts")
    row = ctx.conn.execute("update job_returns set resolution=%s, closed_at=now() where id=%s and tenant_id=%s and closed_at is null returning job_id",
                           (body.resolution, return_id, ctx.tenant_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "no open return with that id")
    audit(ctx, "jobs", row["job_id"], "return or rework closed")
    return reply(ctx, {"closed": True})


@r.get("/feedback")
def feedback_summary(ctx: Ctx = Depends(read_ctx)):
    """Customers' delivery ratings: the average and the latest twenty."""
    require_perm(ctx, "manage_contacts")
    s = ctx.conn.execute("select count(*) as n, round(avg(rating), 1) as average from delivery_feedback where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    rows = ctx.conn.execute("""select f.rating, f.comment, f.created_at, d.doc_no, d.job_id from delivery_feedback f join deal_docs d on d.id = f.deal_doc_id
                               where f.tenant_id=%s order by f.created_at desc limit 20""", (ctx.tenant_id,)).fetchall()
    return reply(ctx, {**s, "latest": rows})


@r.get("/settings/calendar-feed")
def calendar_feed_state(ctx: Ctx = Depends(read_ctx)):
    """Is it on, since when, and when was it last read. Never the address: only its hash is stored."""
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute("""select ics_token_hash is not null as "on", ics_made_at as made_at, ics_read_at as read_at from tenants where id=%s""", (ctx.tenant_id,)).fetchone())


@r.post("/settings/calendar-feed")
def new_calendar_feed(ctx: Ctx = Depends(write_ctx)):
    """A new secret calendar address (owner). The old one stops working. Shown once: only its hash is stored."""
    require_owner(ctx)
    tok = secrets.token_urlsafe(24)
    ctx.conn.execute("update tenants set ics_token_hash=%s, ics_made_at=now(), ics_read_at=null where id=%s", (auth.token_hash(tok), ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, "calendar feed address created")
    return reply(ctx, {"path": f"/api/public/calendar/{tok}.ics"}, 201)


@r.delete("/settings/calendar-feed")
def stop_calendar_feed(ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    ctx.conn.execute("update tenants set ics_token_hash=null, ics_made_at=null, ics_read_at=null where id=%s", (ctx.tenant_id,))
    audit(ctx, "tenants", ctx.tenant_id, "calendar feed switched off")
    return reply(ctx, {"ok": True})


@r.get("/public/calendar/{token}.ics")
def calendar_feed(token: str, request: Request):
    """Open jobs by due date and permit expiries, for a calendar app (which cannot sign in): the secret in the address is the credential.
    Titles carry the job number and customer name only, never an amount."""
    throttle(f"ics:{auth.client_ip(request)}", 60, 3600, "Too many requests. Try again later.")
    with db.tx("staff", "calendar:feed", tenant=db.ALL_TENANTS) as c:
        t = c.execute("select id, coalesce(display_name, name) as name from tenants where ics_token_hash=%s", (auth.token_hash(token),)).fetchone() if len(token) <= 64 else None
        if not t:
            raise ApiError(404, "not_found", "no such calendar")
        db.enter(c, t["id"])
        c.execute("update tenants set ics_read_at=now() where id=%s", (t["id"],))
        jobs = c.execute("""select j.id, j.due_on, coalesce(d.doc_no, j.title) as ref, p.name as customer from jobs j left join documents d on d.id = j.quote_id
                            left join parties p on p.id = coalesce(d.party_id, j.party_id) where j.tenant_id=%s and j.status <> 'done' and j.due_on is not null""", (t["id"],)).fetchall()
        permits = c.execute("select id, name, expires_on from permits where tenant_id=%s and expires_on is not null", (t["id"],)).fetchall()
    events = [(f"job-{j['id']}", j["due_on"], " - ".join(x for x in (j["ref"], j["customer"]) if x)) for j in jobs]
    events += [(f"permit-{p['id']}", p["expires_on"], f"Expires: {p['name']}") for p in permits]
    return Response(ics.calendar(t["name"], events), media_type="text/calendar; charset=utf-8", headers={"Cache-Control": "no-store"})


class HookIn(BaseModel, extra="forbid"):
    url: str = Field(min_length=10, max_length=500)


@r.get("/webhooks-out")
def hooks(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, ctx.conn.execute("select id, url, failures, last_error, sent_upto from outbound_webhooks where tenant_id=%s order by created_at", (ctx.tenant_id,)).fetchall())


@r.post("/webhooks-out")
def add_hook(body: HookIn, ctx: Ctx = Depends(write_ctx)):
    """Register an address to be told about new jobs, documents, payments and delivery signatures. The signing secret is shown once."""
    require_owner(ctx)
    throttle(f"hookadd:{ctx.tenant_id}", 20, 3600, "Too many changes in an hour. Wait a while.")
    try:
        outbound.check_url(body.url)
    except ValueError as e:
        raise ApiError(422, "bad_url", str(e)) from None
    if ctx.conn.execute("select count(*) as n from outbound_webhooks where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] >= 5:
        raise ApiError(409, "too_many", "at most 5 webhooks")
    secret = secrets.token_urlsafe(32)
    hid = ctx.conn.execute("insert into outbound_webhooks(tenant_id, url, secret_enc, created_by) values (%s,%s,%s,%s) returning id",
                           (ctx.tenant_id, body.url, tgbots.encrypt(secret), ctx.user_id)).fetchone()["id"]
    audit(ctx, "outbound_webhooks", hid, "webhook added")
    return reply(ctx, {"id": hid, "secret": secret}, 201)


@r.post("/webhooks-out/{hook_id}/test")
def test_hook(hook_id: UUID, ctx: Ctx = Depends(write_ctx)):
    """One signed message with the event `test`, now, so that a developer sees at once whether their side answers and the signature fits."""
    require_owner(ctx)
    throttle(f"hooktest:{ctx.tenant_id}", 20, 3600, "Too many tests in an hour. Wait a while.")
    h = ctx.conn.execute("select url, secret_enc from outbound_webhooks where id=%s and tenant_id=%s", (hook_id, ctx.tenant_id)).fetchone()
    if not h:
        raise ApiError(404, "not_found", "not found")
    body, headers = outbound.signed(tgbots.decrypt(h["secret_enc"]), {"event": "test", "id": str(hook_id), "ref": "Test from LARIS", "at": datetime.now(timezone.utc).isoformat()})
    try:
        outbound.post(h["url"], body, headers)
    except (ValueError, RuntimeError) as ex:
        return reply(ctx, {"ok": False, "why": str(ex)[:200]})
    except Exception as ex:  # never a library message: it can echo the address
        return reply(ctx, {"ok": False, "why": f"no answer ({type(ex).__name__})"})
    return reply(ctx, {"ok": True})


@r.delete("/webhooks-out/{hook_id}")
def remove_hook(hook_id: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if not ctx.conn.execute("delete from outbound_webhooks where id=%s and tenant_id=%s returning id", (hook_id, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "not found")
    audit(ctx, "outbound_webhooks", hook_id, "webhook removed")
    return reply(ctx, {"removed": True})


class AllowIn(BaseModel, extra="forbid"):
    addresses: list[str] = Field(max_length=20)


@r.get("/settings/ip-allowlist")
def get_allowlist(request: Request, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    allow = ctx.conn.execute("select ip_allowlist from tenants where id=%s", (ctx.tenant_id,)).fetchone()["ip_allowlist"]
    return reply(ctx, {"addresses": allow or [], "your_address": auth.client_ip(request)})


@r.put("/settings/ip-allowlist")
def put_allowlist(body: AllowIn, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Limit signed-in use, API keys and AI tool (MCP) keys to these addresses (owner). Empty = anywhere. The address you save from must be on the list, so you cannot lock yourself out."""
    require_owner(ctx)
    try:
        allow = [str(ipaddress.ip_network(x.strip(), strict=False)) for x in body.addresses if x.strip()]
    except ValueError:
        raise ApiError(422, "bad_address", "each line must be an IP address or a range such as 203.0.113.0/24") from None
    mine = auth.client_ip(request)
    if allow and not auth.ip_allowed(mine, allow):
        raise ApiError(409, "would_lock_you_out", f"your own address ({mine}) is not on the list")
    ctx.conn.execute("update tenants set ip_allowlist=%s where id=%s", (allow or None, ctx.tenant_id))
    audit(ctx, "tenants", ctx.tenant_id, f"IP allowlist set ({len(allow)} entries)" if allow else "IP allowlist cleared")
    return reply(ctx, {"addresses": allow, "your_address": mine})
