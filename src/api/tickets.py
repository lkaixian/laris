"""The LARIS help desk: one place for problems, questions and ideas about the website, the desktop app, the Android app and LARIS Enterprise.
A person needs no account, because "I cannot sign in" is a common problem. The ticket's id is a random secret in their link (#/ticket/<id>); the team works with the number.
Tickets hold what people choose to send to us, never a business's own records. The desk exists only on the server the LARIS team runs (LICENSE_ISSUER_EMAIL is set);
a customer's own Enterprise server says where the desk is and sends nothing by itself."""
import io
import logging
import os
import re
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Query, Request, Response, UploadFile
from pydantic import BaseModel, BeforeValidator, Field, field_validator

from .. import auth, db, download_notify, mailer, ocr, pipeline, tgbots, ticket_mail, two_step_reset, worktime
from ..channels import telegram
from ..errors import ApiError
from .app_auth import Proof, prove
from .deps import Depends, JR, Ctx, hit, read_ctx, reply, throttle, write_ctx
from .license_routes import _admin, _all_tenants
from .routes import read_capped

r = APIRouter(prefix="/api")
log = logging.getLogger("laris")
HOME = "https://larisniaga.com"
MAX_FILES, MAX_PICTURE, MAX_FILE, SIDE = 6, 8_000_000, 2_000_000, 1800
MAX_MESSAGES = 200
SLOW = "Too many messages from this connection. Try again in an hour, or write to us by email."
# Priority support (Pro and the plans above it): the address on the report is a proven one of a business whose plan is running.
PRIORITY = """exists(select 1 from users u join tenants b on b.id = u.tenant_id where lower(u.email) = lower(t.email) and u.active and u.email_verified_at is not null
              and b.license_plan in ('pro','enterprise','custom') and b.license_expires_at > now())"""
# since when the sender waits for us: their first message after our last answer
SINCE = """(select min(m.created_at) from ticket_messages m where m.ticket_id = t.id and m.author = 'sender'
              and m.id > coalesce((select max(x.id) from ticket_messages x where x.ticket_id = t.id and x.author = 'team'), 0))"""
App, Kind, Lang = Literal["web", "desktop", "android", "enterprise", "other"], Literal["problem", "question", "idea"], Literal["en", "ms", "zh", "ta"]


def _team() -> str:
    return os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()


def here():
    if not _team():
        raise ApiError(404, "no_desk", f"This LARIS server has no help desk. Report it at {HOME}/#/report")


def _tx():
    return db.tx("owner", "tickets", tenant=db.ALL_TENANTS, main=True)


def _link(tid) -> str:
    return f"{mailer.base_url() or HOME}/#/ticket/{tid}"


def first(c, tid) -> bool:
    return c.execute(f"select {PRIORITY} p from tickets t where t.id=%s", (tid,)).fetchone()["p"]


def _tell_team(tasks: BackgroundTasks, request: Request, no: int, app: str, what: str, priority: bool = False):
    tasks.add_task(_team_mail, request.app.state.svc, no, app, what, priority)


def _team_mail(svc, no: int, app: str, what: str, priority: bool = False):
    """Number and app only: the words stay on the desk."""
    what = f"Priority support. {what}" if priority else what
    if mailer.enabled() and hit("ticket-team", 40, 86400):
        svc.mail(_team(), *mailer.ticket_team_mail(no, app, what, f"{mailer.base_url() or HOME}/#/tickets/{no}"), category="ticket")


# ---- questions sent to the LARIS bot on Telegram (src/api/helper_bot.py)
CHAT_HEAD = "LARIS support"  # every message of ours that may be answered starts with this


def chatting(conn, chat: str) -> bool:
    return bool(conn.execute("select 1 from tickets where tg_chat=%s and status <> 'closed'", (chat,)).fetchone())


def number_in(ours: str | None) -> int | None:
    """The report that a message of ours is about."""
    x = re.match(CHAT_HEAD + r" \((\d{4,12})\)", ours or "")
    return int(x.group(1)) if x else None


def of_chat(conn, chat: str) -> list[dict]:
    """The last reports made from this Telegram chat, for /tickets and for the page inside Telegram."""
    rows = conn.execute("select id, no, title, status from tickets where tg_chat=%s order by updated_at desc limit 10", (chat,)).fetchall()
    return [{"no": x["no"], "title": x["title"], "status": x["status"], "link": _link(x["id"])} for x in rows]


def _theirs(c, chat: str, no: int, lock=False) -> dict:
    """A report of this Telegram chat. Nobody else learns whether the number exists."""
    t = c.execute("select * from tickets where no=%s and tg_chat=%s" + (" for update" if lock else ""), (no, chat)).fetchone()
    if not t:
        raise ApiError(404, "not_found", "There is no report at this link. It may have been deleted.")
    return t


def chat_view(c, t: dict) -> dict:
    """One report for the page inside Telegram: what the report's own page shows, and the way to that page (pictures, deleting)."""
    v = _view(c, t)
    return {**v, "link": _link(t["id"]), "files": [{**f, "url": f"/api/tickets/{t['id']}/files/{f['id']}"} for f in v["files"]]}


def chat_read(chat: str, no: int) -> dict:
    with _tx() as c:
        return chat_view(c, _theirs(c, chat, no))


def chat_say(svc, chat: str, no: int, text: str) -> dict:
    throttle(f"ticket-tg:{chat}", 20, 3600, SLOW)
    with _tx() as c:
        t = _theirs(c, chat, no, lock=True)
        _say(c, t, "sender", text, "open")
        out, priority = chat_view(c, _theirs(c, chat, no)), first(c, t["id"])
    _team_mail(svc, t["no"], t["app"], "The sender wrote again", priority)
    return out


def follow(c, chat: str, key: str) -> dict | None:
    """The secret of a report's own page opened in this chat: from now on it is listed and answered here too. None: no such report, or another chat has it."""
    return c.execute("update tickets set tg_chat=%s where id=%s and (tg_chat is null or tg_chat=%s) returning no, title", (chat, UUID(key), chat)).fetchone()


def from_chat(svc, chat: str, text: str, lang: str, no: int | None = None, fresh: bool = False) -> str | None:
    """Words from a Telegram chat go on in the report they answer (no), start a new one (fresh), or else go on in the last one that is not finished.
    What to say back, or None (the bot's thumbs-up is enough)."""
    ms = lang == "ms"
    if not hit(f"ticket-tg:{chat}", 20, 3600):
        return "Terlalu banyak mesej. Cuba lagi dalam satu jam." if ms else "Too many messages. Try again in an hour."
    with _tx() as c:
        t = None if fresh else c.execute("""select id, no from tickets where tg_chat=%s and (no = %s or %s::bigint is null and (status <> 'closed' or updated_at > now() - interval '14 days'))
                                            order by no desc limit 1 for update""", (chat, no, no)).fetchone()
        new = not t
        if new:
            if not hit("ticket", 300, 86400):
                return f"The help desk is very busy. Write to us at {HOME}/#/report instead."
            t = c.execute("insert into tickets(app, kind, title, lang, tg_chat) values ('other','question',%s,%s,%s) returning id, no",
                          (" ".join(text.split())[:140], "ms" if ms else "en", chat)).fetchone()
        _say(c, t, "sender", text[:5000], "open")
    _team_mail(svc, t["no"], "Telegram", "A new report" if new else "The sender wrote again")
    if not new:
        return None
    h = {"days": worktime.REPLY_DAYS, "open": worktime.SUPPORT["open"], "close": worktime.SUPPORT["close"], "link": _link(t["id"])}
    return (telegram.bold(f"{CHAT_HEAD} ({t['no']})") + "\n\n" + ("✅ Terima kasih. Mesej anda telah sampai kepada kami. Kami menjawab di sini dalam {days} hari bekerja (Isnin hingga Jumaat, {open} hingga {close}, waktu Malaysia).\n\n"
            "↩️ Untuk menulis lagi, balas mesej ini.\n📎 Untuk menambah gambar atau memadam laporan: {link}\n\n🔒 Pautan ini peribadi. Kami tidak pernah meminta kata laluan atau kod." if ms else
            "✅ Thank you. Your message has reached us. We answer here within {days} working day (Monday to Friday, {open} to {close}, Malaysia time).\n\n"
            "↩️ To write more, reply to this message.\n📎 To add a picture or delete the report: {link}\n\n🔒 The link is private. We never ask for a password or a code.").format(**h))


def _to_chat(svc, t: dict, text: str, closed: bool) -> None:
    ms = t["lang"] == "ms"
    end = ("✅ Laporan ini ditutup. Jika belum selesai, balas mesej ini dan ia akan dibuka semula." if ms else "✅ This report is closed. If it is not solved, reply to this message and it opens again.") if closed else (
        "↩️ Mahu menjawab? Tekan lama mesej ini, pilih Balas, dan tulis. Ia terus sampai kepada kami." if ms else "↩️ Want to answer? Hold this message, choose Reply, and write. It comes straight to us.")
    try:
        for i in range(0, len(text), 3500):  # Telegram takes 4096 characters in one message; each part says which report it is, so each can be answered
            svc.send("telegram", t["tg_chat"], telegram.bold(f"{CHAT_HEAD} ({t['no']})") + f"\n\n{text[i:i + 3500]}" + (f"\n\n{end}" if i + 3500 >= len(text) else ""), tgbots.helper())
    except Exception as e:  # noqa: BLE001  the answer is on the desk and on the report's page; never the text: it can hold a token
        log.warning("an answer to a Telegram chat failed: %s", type(e).__name__)


class New(BaseModel, extra="forbid"):
    app: App
    kind: Kind = "problem"
    title: str = Field(min_length=3, max_length=140)
    text: str = Field(min_length=3, max_length=5000)
    version: str | None = Field(None, max_length=60)
    reference: str | None = Field(None, max_length=80)
    email: str | None = Field(None, max_length=254)
    lang: Lang = "en"
    website: str = Field("", max_length=200)  # people never see this field; programs fill it in

    @field_validator("title", "text", "version", "reference", "email", mode="before")
    @classmethod
    def tidy(cls, v):
        return v.replace("\x00", "").strip() if isinstance(v, str) else v


class Words(BaseModel, extra="forbid"):
    text: str = Field(min_length=1, max_length=5000)

    @field_validator("text", mode="before")
    @classmethod
    def tidy(cls, v):
        return v.replace("\x00", "").strip() if isinstance(v, str) else v


class Answer(Words):
    note: bool = False
    close: bool = False


def _tag(v):
    return " ".join(v.replace("\x00", "").lower().split()) if isinstance(v, str) else v


Tag = Annotated[str, BeforeValidator(_tag), Field(min_length=1, max_length=30, pattern=r"^[^,\x00-\x1f\x7f]+$")]


class Tags(BaseModel, extra="forbid"):
    tags: list[Tag] = Field(max_length=10)


class Status(BaseModel, extra="forbid"):
    status: Literal["open", "waiting", "closed"]


def _view(c, t: dict, team: bool = False) -> dict:
    m = c.execute("select id, author, body, by_mail, created_at from ticket_messages where ticket_id=%s and (%s or author <> 'note') order by id", (t["id"], team)).fetchall()
    f = c.execute("select id, name, picture, length(data) size, created_at from ticket_files where ticket_id=%s order by created_at, id", (t["id"],)).fetchall()
    keys = ("no", "app", "version", "kind", "title", "reference", "status", "created_at", "updated_at") + (("id", "email", "lang", "tags") if team else ())
    return {**{k: t[k] for k in keys}, "helped": t["helped"], "answers_by_email": bool(t["email"]), "answers_by_telegram": bool(t["tg_chat"]), "messages": m, "files": f, **({"known_tags": [x["tag"] for x in _tags(c)]} if team else {})}


def _tags(c, status: str | None = None) -> list[dict]:
    """Every tag in use, and how many reports (with this status) carry it."""
    return c.execute("select tag, count(*) filter (where status=%s or %s::text is null) n from tickets, unnest(tags) tag group by tag order by lower(tag) limit 200", (status, status)).fetchall()


def _get(c, tid, lock=False) -> dict:
    t = c.execute("select * from tickets where id=%s" + (" for update" if lock else ""), (tid,)).fetchone()
    if not t:
        raise ApiError(404, "not_found", "There is no report at this link. It may have been deleted.")
    return t


def _say(c, t: dict, author: str, text: str, status: str | None, by_mail: bool = False):
    if c.execute("select count(*) n from ticket_messages where ticket_id=%s", (t["id"],)).fetchone()["n"] >= MAX_MESSAGES:
        raise ApiError(409, "too_many", "This report is full. Send a new one.")
    c.execute("insert into ticket_messages(ticket_id, author, body, by_mail) values (%s,%s,%s,%s)", (t["id"], author, text, by_mail))
    c.execute("update tickets set status=coalesce(%s, status), updated_at=now() where id=%s", (status, t["id"]))


def _bot_name(request: Request) -> str | None:
    from .telegram_bots import _username  # here, not at the top: it brings the chat pipeline with it
    return _username(tgbots.helper(), request) if tgbots.helper() else None


@r.get("/ticket-desk")
def desk(request: Request):
    """Is the desk on this server? A customer's own Enterprise server sends its people to ours."""
    wa = re.sub(r"\D", "", os.environ.get("SUPPORT_WHATSAPP", ""))
    return {"here": bool(_team()), "url": f"{HOME}/#/report", "email": mailer.enabled(), "whatsapp": wa if 8 <= len(wa) <= 15 else None, "telegram": _bot_name(request) if _team() else None,
            "hours": worktime.SUPPORT, "reply_days": worktime.REPLY_DAYS, "priority_hours": worktime.PRIORITY_HOURS}


@r.post("/tickets", status_code=201)
def create(body: New, request: Request, tasks: BackgroundTasks):
    here()
    ip = auth.caller(request)
    throttle(f"ticket:{ip}", 6, 3600, SLOW)
    throttle("ticket", 300, 86400, "The help desk is very busy. Write to us by email instead.")
    if body.website:
        raise ApiError(422, "refused", "Leave the website field empty.")
    email = download_notify.clean(body.email) if body.email else None
    if body.email and not email:
        raise ApiError(422, "bad_email", "That does not look like an email address. Check it, or leave it empty.")
    with _tx() as c:
        t = c.execute("insert into tickets(app, version, kind, title, email, reference, lang) values (%s,%s,%s,%s,%s,%s,%s) returning id, no, lang, mail_key",
                      (body.app, body.version or None, body.kind, body.title, email, body.reference or None, body.lang)).fetchone()
        c.execute("insert into ticket_messages(ticket_id, author, body) values (%s,'sender',%s)", (t["id"], body.text))
        t["priority"] = first(c, t["id"])  # only for the email to that address: the page must not tell a stranger who is on which plan
    if email and mailer.enabled() and hit(f"ticket-to:{email}", 4, 86400):  # nothing typed is echoed: the address is not proven
        tasks.add_task(request.app.state.svc.mail, email, *ticket_mail.mail(t, _link(t["id"])), category="ticket", reply_to=ticket_mail.address())
    _tell_team(tasks, request, t["no"], body.app, "A new report", t["priority"])
    return JR({"id": t["id"], "no": t["no"]}, status_code=201)


READS = 1500  # an hour: the page looks for new answers every ten seconds while it is open


@r.get("/tickets/{tid}")
def read(tid: UUID, request: Request):
    throttle(f"ticket-read:{auth.caller(request)}", READS, 3600, SLOW)
    with _tx() as c:
        return JR(_view(c, _get(c, tid)), headers={"Cache-Control": "no-store"})


@r.post("/tickets/{tid}/messages", status_code=201)
def add(tid: UUID, body: Words, request: Request, tasks: BackgroundTasks):
    throttle(f"ticket-say:{auth.caller(request)}", 30, 3600, SLOW)
    with _tx() as c:
        t = _get(c, tid, lock=True)
        _say(c, t, "sender", body.text, "open")  # also opens a closed one again
        out, priority = _view(c, _get(c, tid)), first(c, tid)
    _tell_team(tasks, request, t["no"], t["app"], "The sender wrote again", priority)
    return JR(out, status_code=201)


class Helped(BaseModel, extra="forbid"):
    helped: bool


@r.post("/tickets/{tid}/helped")
def helped(tid: UUID, body: Helped, request: Request, tasks: BackgroundTasks):
    """Did our answer help? A no opens the report again and tells the team."""
    throttle(f"ticket-say:{auth.caller(request)}", 30, 3600, SLOW)
    with _tx() as c:
        t = _get(c, tid, lock=True)
        if not c.execute("select 1 from ticket_messages where ticket_id=%s and author='team'", (tid,)).fetchone():
            raise ApiError(409, "not_answered", "We have not answered this report yet.")
        again = not body.helped and t["helped"] is not False
        if again:
            _say(c, t, "sender", "The answer did not help.", "open")
        c.execute("update tickets set helped=%s, updated_at=now() where id=%s", (body.helped, tid))
        out, priority = _view(c, _get(c, tid)), first(c, tid)
    if again:
        _tell_team(tasks, request, t["no"], t["app"], "The answer did not help", priority)
    return JR(out)


@r.post("/tickets/{tid}/files", status_code=201)
def attach(tid: UUID, request: Request, file: UploadFile = File(...)):
    """A picture is made smaller and written again, which drops the place and phone details inside it. The support files of LARIS Enterprise (.zip, .txt, .log) are kept as they are."""
    throttle(f"ticket-file:{auth.caller(request)}", 30, 3600, SLOW)
    name = re.sub(r"[^\w. -]", "", os.path.basename((file.filename or "").replace("\\", "/")))[-80:].strip(". ") or "file"
    plain = name.lower().endswith((".zip", ".txt", ".log"))
    with _tx() as c:
        _get(c, tid)
    data = read_capped(file, MAX_FILE if plain else MAX_PICTURE, "This file is too large: 8 MB for a picture, 2 MB for a support file.")
    if not data:
        raise ApiError(422, "empty_file", "This file is empty.")
    if not plain:
        from PIL import Image, ImageOps
        try:
            im = ocr.open_picture(data)
            im = ImageOps.exif_transpose(im)
            im.thumbnail((SIDE, SIDE))
            out = io.BytesIO()
            im.convert("RGB").save(out, "WEBP", quality=82)
            data, name = out.getvalue(), name.rsplit(".", 1)[0][:70] + ".webp"
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            raise ApiError(415, "unsupported_media", "Send a PNG, JPEG or WebP picture, or a .zip, .txt or .log support file.") from None
    with _tx() as c:
        _get(c, tid, lock=True)
        if c.execute("select count(*) n from ticket_files where ticket_id=%s", (tid,)).fetchone()["n"] >= MAX_FILES:
            raise ApiError(409, "too_many", f"A report holds {MAX_FILES} files at most.")
        c.execute("insert into ticket_files(ticket_id, name, picture, data) values (%s,%s,%s,%s)", (tid, name, not plain, data))
        c.execute("update tickets set updated_at=now() where id=%s", (tid,))
        return JR(_view(c, _get(c, tid)), status_code=201)


@r.get("/tickets/{tid}/files/{fid}")
def file_(tid: UUID, fid: UUID, request: Request):
    """Also what the team's page shows: a picture tag cannot send a session."""
    throttle(f"ticket-read:{auth.caller(request)}", READS, 3600, SLOW)
    with _tx() as c:
        f = c.execute("select name, picture, data from ticket_files where id=%s and ticket_id=%s", (fid, tid)).fetchone()
    if not f:
        raise ApiError(404, "not_found", "no such file")
    how = {"Content-Disposition": "inline" if f["picture"] else f'attachment; filename="{f["name"].encode("ascii", "ignore").decode() or "file"}"', "Cache-Control": "private, no-store"}
    return Response(bytes(f["data"]), media_type="image/webp" if f["picture"] else "application/octet-stream", headers=how)


@r.post("/tickets/{tid}/close")
def close(tid: UUID):
    with _tx() as c:
        _get(c, tid, lock=True)
        c.execute("update tickets set status='closed', updated_at=now() where id=%s", (tid,))
        return JR(_view(c, _get(c, tid)))


@r.post("/tickets/{tid}/delete")
def delete(tid: UUID):
    """The sender takes everything back: the words, the files and the email address."""
    with _tx() as c:
        _get(c, tid)
        c.execute("delete from tickets where id=%s", (tid,))
    return JR({"deleted": True})


# ---- the team's side: the same platform admin as the licence desk, 404 for everybody else

def _by_no(c, no: int, lock=False) -> dict:
    t = c.execute("select * from tickets where no=%s" + (" for update" if lock else ""), (no,)).fetchone()
    if not t:
        raise ApiError(404, "not_found", "No ticket with this number.")
    return t


@r.get("/admin/tickets")
def admin_list(status: Literal["open", "waiting", "closed"] = "open", app: App | None = None, before: int | None = Query(None, ge=1),
               q: str | None = Query(None, max_length=140), tag: Annotated[list[Tag], Query(max_length=10)] = [], ctx: Ctx = Depends(read_ctx)):
    """q looks in the number, the title and the email address, in every status. tag, once or more: only reports that carry all of them."""
    _admin(ctx)
    q = (q or "").replace("\x00", "").strip()
    like = "%" + re.sub(r"([%_\\])", r"\\\1", q) + "%"
    with _all_tenants(ctx):
        n = {x["status"]: x["n"] for x in ctx.conn.execute("select status, count(*) n from tickets where (%s::text is null or app=%s) and tags @> %s::text[] group by status", (app, app, tag)).fetchall()}
        rows = ctx.conn.execute(f"""select no, app, version, kind, title, lang, status, tags, email is not null answers_by_email, created_at, updated_at, helped, {PRIORITY} priority, {SINCE} since from tickets t
                                   where (status=%s or %s <> '') and (%s::text is null or app=%s) and (%s::bigint is null or no < %s)
                                     and (%s = '' or no::text = %s or title ilike %s or email ilike %s) and tags @> %s::text[] order by no desc limit 50""",
                                (status, q, app, app, before, before, q, q, like, like, tag)).fetchall()
        tags = _tags(ctx.conn, None if q else status)
        h = ctx.conn.execute("select count(*) filter (where helped) yes, count(*) filter (where not helped) no from tickets where updated_at > now() - interval '90 days'").fetchone()
    for x in rows:
        since = x.pop("since")
        x["waited"] = worktime.minutes(since, datetime.now(pipeline.MY), worktime.SUPPORT) if since and x["status"] == "open" else None
        x["late"] = x["waited"] is not None and x["waited"] > worktime.promised(x["priority"])
    if status == "open" and not q:  # ponytail: first within a page of 50, not across pages
        rows.sort(key=lambda x: (not x["priority"], not x["late"]))
    return reply(ctx, {"counts": {k: n.get(k, 0) for k in ("open", "waiting", "closed")}, "rows": rows, "more": len(rows) == 50, "helped": h, "tags": tags})


@r.get("/admin/tickets/{no}")
def admin_read(no: int, ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        return reply(ctx, _view(ctx.conn, _by_no(ctx.conn, no), team=True))


@r.post("/admin/tickets/{no}/reply", status_code=201)
def admin_reply(no: int, body: Answer, request: Request, tasks: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        t = _by_no(ctx.conn, no, lock=True)
        _say(ctx.conn, t, "note" if body.note else "team", body.text, None if body.note else "closed" if body.close else "waiting")
        if not body.note:
            ctx.conn.execute("update tickets set helped=null where id=%s", (t["id"],))  # a new answer asks again
        out = _view(ctx.conn, _by_no(ctx.conn, no), team=True)
    if not body.note and t["tg_chat"] and tgbots.helper():
        tasks.add_task(_to_chat, request.app.state.svc, t, body.text, body.close)
    if not body.note and t["email"] and mailer.enabled():
        tasks.add_task(request.app.state.svc.mail, t["email"], *ticket_mail.mail(t, _link(t["id"]), body.text, body.close), category="ticket", reply_to=ticket_mail.address())
    return reply(ctx, out, 201)


@r.post("/admin/tickets/{no}/status")
def admin_status(no: int, body: Status, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        _by_no(ctx.conn, no, lock=True)
        ctx.conn.execute("update tickets set status=%s, updated_at=now() where no=%s", (body.status, no))
        return reply(ctx, _view(ctx.conn, _by_no(ctx.conn, no), team=True))


@r.put("/admin/tickets/{no}/tags")
def admin_tags(no: int, body: Tags, ctx: Ctx = Depends(write_ctx)):
    """The whole list: what is not in it is taken off. Tags are for the team; the sender never sees them."""
    _admin(ctx)
    with _all_tenants(ctx):
        _by_no(ctx.conn, no, lock=True)
        ctx.conn.execute("update tickets set tags=%s where no=%s", (list(dict.fromkeys(body.tags)), no))
        return reply(ctx, _view(ctx.conn, _by_no(ctx.conn, no), team=True))


@r.post("/admin/tickets/{no}/delete")
def admin_delete(no: int, ctx: Ctx = Depends(write_ctx)):
    """For a report that holds something it should not, such as a password or a customer's details."""
    _admin(ctx)
    with _all_tenants(ctx):
        _by_no(ctx.conn, no)
        ctx.conn.execute("delete from tickets where no=%s", (no,))
    return reply(ctx, {"deleted": True})


# ---- answers the team uses often
class Ready(BaseModel, extra="forbid"):
    name: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("name", "body", mode="before")
    @classmethod
    def tidy(cls, v):
        return v.replace("\x00", "").strip() if isinstance(v, str) else v


@r.get("/admin/ticket-answers")
def answers(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        return reply(ctx, {"rows": ctx.conn.execute("select id, name, body from ticket_answers order by lower(name)").fetchall()})


@r.put("/admin/ticket-answers")
def answer_save(body: Ready, ctx: Ctx = Depends(write_ctx)):
    """Saving under a name that exists replaces it."""
    _admin(ctx)
    with _all_tenants(ctx):
        if ctx.conn.execute("select count(*) n from ticket_answers where name <> %s", (body.name,)).fetchone()["n"] >= 100:
            raise ApiError(409, "too_many", "100 ready answers at most. Delete one first.")
        ctx.conn.execute("""insert into ticket_answers(name, body) values (%s,%s)
                            on conflict (name) do update set body=excluded.body, updated_at=now()""", (body.name, body.body))
    return answers(ctx)


@r.delete("/admin/ticket-answers/{aid}")
def answer_delete(aid: int, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        ctx.conn.execute("delete from ticket_answers where id=%s", (aid,))
    return answers(ctx)


# ---- an owner who lost the phone and the recovery codes (src/two_step_reset.py)
class Lost(Proof):
    email: str = Field(min_length=3, max_length=254)


@r.get("/admin/two-step-resets")
def resets(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute(f"""select min(x.id::text) id, lower(u.email) email, min(x.ready_at) ready_at, min(x.expires_at) expires_at, bool_and(x.ready_at <= now()) ready
                                    from two_step_resets x join users u on u.id = x.user_id where {two_step_reset.OPEN} and x.expires_at > now()
                                    group by lower(u.email), x.stop_sha256 order by 3""").fetchall()
    return reply(ctx, {"rows": rows, "hours": two_step_reset.WAIT_HOURS})


@r.post("/admin/two-step-resets", status_code=201)
def reset_start(body: Lost, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Nothing starts unless the person has been told: the email goes out first, and a failure undoes the rest."""
    _admin(ctx)
    prove(ctx, body, request)
    throttle(f"two-step-reset:{ctx.user_id}", 10, 86400, "Too many resets today.")
    email = body.email.strip().lower()
    with _all_tenants(ctx):
        got = two_step_reset.start(ctx.conn, email)
    if not got:
        raise ApiError(404, "no_account", "No owner with this verified address has two-step sign-in on. Staff ask their own owner.")
    ready = f"{got[1].astimezone(pipeline.MY):%d %b %Y, %H:%M} (Malaysia time)"
    if not request.app.state.svc.mail(email, *mailer.two_step_reset_mail(f"{mailer.base_url() or HOME}/two-step/stop/{got[0]}", ready, two_step_reset.WAIT_HOURS, two_step_reset.VALID_DAYS, got[2]), category="security"):
        raise ApiError(409, "mail_failed", "The email to this person could not be sent, so nothing was started.")
    return reply(ctx, {"ready_at": got[1]}, 201)


@r.post("/admin/two-step-resets/{rid}/stop")
def reset_stop(rid: UUID, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        x = ctx.conn.execute("select stop_sha256 from two_step_resets where id=%s", (rid,)).fetchone()
        if not x or not two_step_reset.stop(ctx.conn, "stop_sha256", x["stop_sha256"], "a two-step reset was stopped by the LARIS team"):
            raise ApiError(404, "not_found", "This reset is not waiting any more.")
    return reply(ctx, {"stopped": True})
