"""The Forum: questions, ideas and news that everybody may read. Writing needs a LARIS account with a proven email, and a name the person chooses: never the name
of the account or of the business, which nobody asked to have published. It is on the server the LARIS team runs, like the help desk (tickets.here).
Text only: links are not made clickable, so there is nothing in it for spam. Three businesses that report the same post hide it until our team has looked."""
import re
import unicodedata
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, Request
from pydantic import BaseModel, Field, field_validator

from .. import auth, db, mailer
from ..errors import ApiError
from . import tickets
from .deps import JR, Ctx, Depends, hit, read_ctx, reply, throttle, write_ctx
from .license_routes import _admin, _all_tenants, is_admin

r = APIRouter(prefix="/api")
PAGE, MAX_POSTS, REPORTS = 30, 500, 3
GONE = "There is nothing at this place in the Forum. It may have been removed."
MUCH = "You wrote a lot in a short time. Try again later."
# What must never be public: keys of LARIS, Telegram, Stripe and Amazon, and private key files.
SECRET = re.compile(r"\blar_[\w-]{20,}|\b\d{8,10}:[\w-]{35}\b|\b[sr]k_(live|test)_\w{10,}|\bsk-[\w-]{20,}|\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY")
LIKE_US = re.compile(r"(?<![a-z])l[a4]r[i1l|]s(?![a-z])|l[a4]r[i1l|]s(team|niaga|support|help|official)|solventure|admin|moderator", re.I)  # Larissa may keep her name
Cat = Literal["question", "idea", "show", "news"]


def here():
    if not tickets._team() or db.STORE.get():
        raise ApiError(404, "no_forum", "The Forum is on larisniaga.com.")


def _tidy(v):
    return v.replace("\x00", "").replace("\r\n", "\n").strip() if isinstance(v, str) else v


class Text(BaseModel, extra="forbid"):
    text: str = Field(min_length=3, max_length=5000)

    @field_validator("text", mode="before")
    @classmethod
    def tidy(cls, v):
        return _tidy(v)


class Topic(Text):
    cat: Cat = "question"
    title: str = Field(min_length=3, max_length=140)

    @field_validator("title", mode="before")
    @classmethod
    def one_line(cls, v):
        return " ".join(_tidy(v).split()) if isinstance(v, str) else v


class Name(BaseModel, extra="forbid"):
    name: str = Field(min_length=2, max_length=40)

    @field_validator("name", mode="before")
    @classmethod
    def plain(cls, v):  # no invisible or look-alike wide letters, so a name cannot be copied by eye
        return " ".join("".join(k for k in unicodedata.normalize("NFKC", v) if unicodedata.category(k)[0] != "C").split()) if isinstance(v, str) else v


class Report(BaseModel, extra="forbid"):
    why: Literal["spam", "rude", "private", "other"]


def _me(ctx: Ctx, write=False) -> dict | None:
    me = ctx.conn.execute("select id, name, team, blocked_at is not null blocked from forum_people where user_id=%s", (ctx.user_id,)).fetchone()
    if write and not me:
        raise ApiError(409, "name_needed", "Choose the name others see in the Forum first.")
    if write and me["blocked"]:
        raise ApiError(403, "blocked", "Our team has stopped this account from writing in the Forum. Write to us if you think that is wrong.")
    return me


def _safe(*texts: str):
    if any(SECRET.search(x) for x in texts):
        raise ApiError(422, "secret", "This looks like a key or a password. Everybody can read the Forum, so take it out.")


def _post(c, pid: int, lock=False) -> dict:
    p = c.execute("select * from forum_posts where id=%s" + (" for update" if lock else ""), (pid,)).fetchone()
    if not p:
        raise ApiError(404, "not_found", GONE)
    return p


def _topic(c, tid: int) -> dict:
    """The topic with its posts, as everybody sees it. A hidden post keeps its place and loses its words."""
    t = c.execute("select t.id, t.cat, t.title, t.closed, t.created_at from forum_topics t join forum_posts f on f.topic_id = t.id and f.first where t.id=%s and f.hidden_at is null", (tid,)).fetchone()
    if not t:
        raise ApiError(404, "not_found", GONE)
    return {**t, "posts": c.execute("""select f.id, f.first, f.person_id by, p.name, coalesce(p.team, false) team, f.hidden_at is not null hidden,
                                              case when f.hidden_at is null then f.body end body, f.created_at
                                       from forum_posts f left join forum_people p on p.id = f.person_id where f.topic_id=%s order by f.id""", (tid,)).fetchall()}


def _tell(tasks: BackgroundTasks, request: Request, what: str, where: str):
    """Our team looks after the Forum: a mail that names the place, never the words."""
    if mailer.enabled() and hit("forum-team", 20, 86400):
        tasks.add_task(request.app.state.svc.mail, tickets._team(), *mailer.forum_team_mail(what, f"{mailer.base_url() or tickets.HOME}/#/forum{where}"), category="ticket")


@r.get("/forum")
def topics(request: Request, cat: Cat | None = None, q: str = Query("", max_length=80), page: int = Query(0, ge=0, le=500)):
    here()
    throttle(f"forum-read:{auth.caller(request)}", 1500, 3600, tickets.SLOW)
    like = "%" + re.sub(r"([%_\\])", r"\\\1", _tidy(q)) + "%"
    with tickets._tx() as c:
        rows = c.execute("""select t.id, t.cat, t.title, t.closed, t.last_at, p.name, coalesce(p.team, false) team,
                                   (select count(*) from forum_posts a where a.topic_id = t.id and not a.first and a.hidden_at is null and a.body is not null) answers,
                                   exists (select 1 from forum_posts a join forum_people b on b.id = a.person_id where a.topic_id = t.id and not a.first and a.hidden_at is null and b.team) team_answered
                            from forum_topics t join forum_posts f on f.topic_id = t.id and f.first left join forum_people p on p.id = f.person_id
                            where f.hidden_at is null and (%s::text is null or t.cat = %s)
                              and (%s = '%%%%' or t.title ilike %s or exists (select 1 from forum_posts a where a.topic_id = t.id and a.hidden_at is null and a.body ilike %s))
                            order by t.last_at desc, t.id desc limit %s offset %s""", (cat, cat, like, like, like, PAGE + 1, page * PAGE)).fetchall()
    return JR({"rows": rows[:PAGE], "more": len(rows) > PAGE}, headers={"Cache-Control": "no-store"})


@r.get("/forum/me")
def me(ctx: Ctx = Depends(read_ctx)):
    """The name this person writes under, or null. `team`: may hide posts."""
    here()
    with _all_tenants(ctx):
        return reply(ctx, {"me": _me(ctx), "team": is_admin(ctx)})


@r.put("/forum/me")
def rename(body: Name, ctx: Ctx = Depends(write_ctx)):
    here()
    team = is_admin(ctx)
    if not team and LIKE_US.search(body.name):
        raise ApiError(422, "like_us", "That name could be mistaken for our team. Choose another.")
    _safe(body.name)
    with _all_tenants(ctx):
        ctx.conn.execute("select pg_advisory_xact_lock(hashtext('forum-name'))")
        if ctx.conn.execute("select 1 from forum_people where lower(name)=lower(%s) and user_id<>%s", (body.name, ctx.user_id)).fetchone():
            raise ApiError(409, "name_taken", "That name is taken in the Forum. Choose another.")
        if not ctx.conn.execute("select 1 from users where id=%s and email_verified_at is not null", (ctx.user_id,)).fetchone():
            raise ApiError(409, "no_verified_email", "Add and verify an e-mail address first.")
        throttle(f"forum-name:{ctx.user_id}", 5, 86400, MUCH)
        ctx.conn.execute("insert into forum_people(user_id, name, team) values (%s,%s,%s) on conflict (user_id) do update set name=excluded.name, team=excluded.team", (ctx.user_id, body.name, team))
        return reply(ctx, {"me": _me(ctx), "team": team})


@r.get("/forum/{tid}")
def read(tid: int, request: Request):
    here()
    throttle(f"forum-read:{auth.caller(request)}", 1500, 3600, tickets.SLOW)
    with tickets._tx() as c:
        return JR(_topic(c, tid), headers={"Cache-Control": "no-store"})


@r.post("/forum", status_code=201)
def start(body: Topic, request: Request, tasks: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    here()
    team = is_admin(ctx)
    if body.cat == "news" and not team:
        raise ApiError(403, "team_only", "Only our team starts topics under News.")
    _safe(body.title, body.text)
    with _all_tenants(ctx):
        me = _me(ctx, write=True)
        if not team:
            throttle(f"forum-topic:{ctx.user_id}", 5, 86400, MUCH)
        tid = ctx.conn.execute("insert into forum_topics(cat, title) values (%s,%s) returning id", (body.cat, body.title)).fetchone()["id"]
        ctx.conn.execute("insert into forum_posts(topic_id, person_id, first, body) values (%s,%s,true,%s)", (tid, me["id"], body.text))
        out = _topic(ctx.conn, tid)
    if not team:
        _tell(tasks, request, "A new topic in the Forum", f"/{tid}")
    return reply(ctx, out, 201)


@r.post("/forum/{tid}/posts", status_code=201)
def answer(tid: int, body: Text, ctx: Ctx = Depends(write_ctx)):
    here()
    team = is_admin(ctx)
    _safe(body.text)
    with _all_tenants(ctx):
        me = _me(ctx, write=True)
        t = ctx.conn.execute("select closed from forum_topics where id=%s for update", (tid,)).fetchone()
        seen = _topic(ctx.conn, tid)  # 404 for a hidden one
        if not team and (t["closed"] or len(seen["posts"]) >= MAX_POSTS):
            raise ApiError(409, "closed", "This topic is closed, so nobody can answer any more.")
        if not team:
            throttle(f"forum-say:{ctx.user_id}", 30, 3600, MUCH)
        ctx.conn.execute("insert into forum_posts(topic_id, person_id, body) values (%s,%s,%s)", (tid, me["id"], body.text))
        ctx.conn.execute("update forum_topics set last_at=now() where id=%s", (tid,))
        return reply(ctx, _topic(ctx.conn, tid), 201)


@r.post("/forum/posts/{pid}/delete")
def take_back(pid: int, ctx: Ctx = Depends(write_ctx)):
    """One's own post. The first one takes the topic with it, unless others have answered: then its words go and the topic stays for them."""
    here()
    with _all_tenants(ctx):
        me, p = _me(ctx), _post(ctx.conn, pid)
        ctx.conn.execute("select 1 from forum_topics where id=%s for update", (p["topic_id"],))  # no answer may come in between
        if not me or p["person_id"] != me["id"]:
            raise ApiError(404, "not_found", GONE)
        if not p["first"]:
            ctx.conn.execute("delete from forum_posts where id=%s", (pid,))
        elif ctx.conn.execute("select 1 from forum_posts where topic_id=%s and person_id is distinct from %s", (p["topic_id"], me["id"])).fetchone():
            ctx.conn.execute("update forum_posts set body=null where id=%s", (pid,))
        else:
            ctx.conn.execute("delete from forum_topics where id=%s", (p["topic_id"],))
            return reply(ctx, {"topic": None})
        return reply(ctx, {"topic": p["topic_id"]})


@r.post("/forum/posts/{pid}/report")
def report(pid: int, body: Report, request: Request, tasks: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    here()
    throttle(f"forum-report:{ctx.user_id}", 20, 86400, MUCH)
    with _all_tenants(ctx):
        p = _post(ctx.conn, pid, lock=True)
        new = ctx.conn.execute("insert into forum_reports(post_id, user_id, why) values (%s,%s,%s) on conflict do nothing returning 1 x", (pid, ctx.user_id, body.why)).fetchone()
        ctx.conn.execute("""update forum_posts f set hidden_at=now() where id=%s and hidden_at is null
                            and not exists (select 1 from forum_people w where w.id = f.person_id and w.team)
                            and (select count(distinct u.tenant_id) from forum_reports x join users u on u.id = x.user_id where x.post_id = f.id) >= %s""", (pid, REPORTS))
    if new:
        _tell(tasks, request, "Somebody reported a post in the Forum", "/check")
    return reply(ctx, {"reported": True, "topic": p["topic_id"]})


# ---- our team
@r.get("/admin/forum")
def check(ctx: Ctx = Depends(read_ctx)):
    """What waits for us: reported or hidden posts, newest first."""
    here()
    _admin(ctx)
    with _all_tenants(ctx):
        return reply(ctx, {"rows": ctx.conn.execute("""
            select f.id, f.topic_id, t.title, f.first, f.body, f.hidden_at is not null hidden, f.created_at, p.name, p.blocked_at is not null blocked,
                   (select coalesce(jsonb_object_agg(why, n), '{}') from (select why, count(*) n from forum_reports x where x.post_id = f.id group by why) k) reports
            from forum_posts f join forum_topics t on t.id = f.topic_id left join forum_people p on p.id = f.person_id
            where f.hidden_at is not null or exists (select 1 from forum_reports x where x.post_id = f.id)
            order by (f.hidden_at is null) desc, f.id desc limit 100""").fetchall()})


@r.post("/admin/forum/posts/{pid}/{do}")
def decide(pid: int, do: Literal["hide", "show", "delete", "close", "open", "block", "unblock"], ctx: Ctx = Depends(write_ctx)):
    """show: it is fine, so its reports go too. delete: for good, and the first post takes the topic. block: the writer may not write, and all they wrote is hidden."""
    here()
    _admin(ctx)
    with _all_tenants(ctx):
        p = _post(ctx.conn, pid, lock=True)
        run = ctx.conn.execute
        if do == "show":
            run("delete from forum_reports where post_id=%s", (pid,))
        if do in ("hide", "show"):
            run("update forum_posts set hidden_at=case when %s then coalesce(hidden_at, now()) end where id=%s", (do == "hide", pid))
        elif do == "delete":
            run("delete from forum_topics where id=%s" if p["first"] else "delete from forum_posts where id=%s", (p["topic_id"] if p["first"] else pid,))
        elif do in ("close", "open"):
            run("update forum_topics set closed=%s where id=%s", (do == "close", p["topic_id"]))
        else:
            run("update forum_people set blocked_at=case when %s then now() end where id=%s and not team", (do == "block", p["person_id"]))
            if do == "block":
                run("update forum_posts f set hidden_at=now() where person_id=%s and hidden_at is null and not exists (select 1 from forum_people w where w.id = f.person_id and w.team)", (p["person_id"],))
    return reply(ctx, {"done": do})
