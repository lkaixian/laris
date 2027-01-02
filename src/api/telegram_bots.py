"""Telegram setup from the dashboard: the business's own customer bot (owner) and the link between a person and the LARIS helper bot.
Tokens are encrypted at rest (src/tgbots.py) and never leave the server: no response, audit row or log line carries one."""
import hashlib
import logging
import os
import re
import secrets
import time
import unicodedata
from datetime import date, datetime
from typing import Annotated, Literal
from urllib.parse import urlencode
from uuid import UUID

import httpx
import psycopg
from fastapi import APIRouter, Request
from psycopg.types.json import Jsonb
from pydantic import BaseModel, BeforeValidator, Field, field_validator, model_validator

from .. import db, mailer, own, own_bots, probe, tgbots, tgpoll
from ..channels import telegram
from ..errors import ApiError
from . import channel_settings, webhooks
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, svc, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")
TOKEN_RE = re.compile(r"^\d{5,}:[A-Za-z0-9_-]{30,}$")
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0 O 1 I: read aloud or typed from a screenshot
TG_HANDLE = r"^\s*(tg|telegram):"
# ponytail: in memory per process (single worker). Live Telegram look-ups: 30 s per business; the helper's username: 1 h.
_LIVE, _HELPER = {}, {}


def _http(request):
    return svc(request).http


def _me(tok, http) -> dict:
    """The bot's getMe, cached 1 h (a failure, or a helper that cannot manage bots yet, is retried after a minute); {} when Telegram cannot be asked."""
    hit = _HELPER.get(tok)  # not (0, {}): a machine up for under an hour has monotonic() < 3600, which would pass an empty entry off as fresh
    at, me = hit if hit else (0, {})
    if hit is None or time.monotonic() - at > 3600:
        try:
            me = telegram.get_me(tok, client=http)
        except Exception as e:
            log.warning("telegram getMe failed: %s", type(e).__name__)
            me = {}
        ok = me.get("username") and (me.get("can_manage_bots") or tok != os.environ.get("LARIS_HELPER_BOT_TOKEN", "").strip())
        _HELPER[tok] = (time.monotonic() if ok else time.monotonic() - 3540, me)
    return me


def _username(tok, request):
    return _me(tok, _http(request)).get("username")


def _helper(ctx: Ctx, request) -> dict:
    tok = tgbots.helper()
    name = _username(tok, request) if tok else None
    if not tok:  # one bot is enough: the business's own links its staff as well
        row = ctx.conn.execute("select username from tenant_telegram_bots where tenant_id=%s", (ctx.tenant_id,)).fetchone()
        shared = None if row else tgbots.shared_for(ctx.conn, ctx.tenant_id)
        tok = name = row["username"] if row else _username(shared, request) if shared else None
    return {"configured": bool(tok), "username": name, "link": f"https://t.me/{name}" if name else None}


def _create(ctx: Ctx, request) -> dict:
    """One-tap creation: a t.me/newbot link through the helper (the manager bot), with a suggested username and name."""
    if own.own() and own_bots.base():  # an own server: the LARIS bot makes it (src/own_bots.py)
        return {"create_link": None, "create_blocked": None, "create_here": True}
    if not (manager := _manager(_http(request))):
        return {"create_link": None, "create_blocked": "unavailable"}
    if not ctx.conn.execute("select 1 from users where id=%s and channel_handle ~* %s", (ctx.user_id, TG_HANDLE)).fetchone():
        return {"create_link": None, "create_blocked": "link_first"}  # the managed_bot update is matched to the business by the creator's linked chat
    name = ctx.conn.execute("select name from tenants where id=%s", (ctx.tenant_id,)).fetchone()["name"]
    return {"create_link": _create_url(manager, name, len(_ids(ctx))), "create_blocked": None}


def _manager(http) -> str | None:
    """The helper's username, when Telegram lets it create bots for other people."""
    me = _me(tgbots.helper(), http) if tgbots.helper() else {}
    return me.get("username") if me.get("can_manage_bots") else None


def _create_url(manager: str, name: str, have: int = 0) -> str:
    """have: how many bots there are already, so that the name suggested for the next one is free."""
    slug = re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()).lstrip("0123456789")
    suffix = f"_laris{have + 1 if have else ''}_bot"
    uname = (slug[:32 - len(suffix)] or "shop") + suffix
    return f"https://t.me/newbot/{manager}/{uname}?{urlencode({'name': name[:64]})}"


def mine(conn, chat: str, http) -> dict:
    """What the person behind this Telegram chat can do about their shop's bots: for /newbot, /mybots and the page inside Telegram (src/api/telegram_app.py).
    accounts: each business they own here, and each own server (LARIS Enterprise) they made a bot for, with its bots and how many it may have.
    Only the owner of exactly one business gets the link, the same rule as when Telegram reports the new bot (helper_bot._managed_bot)."""
    who = conn.execute(f"""select u.role, u.tenant_id, u.telegram_until, t.name, b.username bot from users u join tenants t on t.id = u.tenant_id
                           left join tenant_telegram_bots b on b.tenant_id = u.tenant_id where u.active and {webhooks.HANDLE_Q}""", {"s": chat}).fetchall()
    owns = [x for x in who if x["role"] == "owner"]
    accounts = [{"shop": x["name"], "own": False, "most": tgbots.most(conn, x["tenant_id"]), "bots": conn.execute(
        f"select bot_id id, username, name, main from {tgbots.EVERY} where tenant_id=%s order by main desc, created_at", (x["tenant_id"],)).fetchall()} for x in owns]
    theirs: dict = {}
    for x in conn.execute("select license_id, shop, bot_id id, username, name from own_server_bots where chat=%s and gone_at is null order by created_at", (chat,)).fetchall():
        a = theirs.setdefault(x.pop("license_id"), {"shop": x["shop"], "own": True, "most": tgbots.MOST, "bots": []})
        a["bots"].append({**x, "main": not a["bots"]})
    out = {"accounts": accounts + list(theirs.values()), "linked": bool(who), "shops": [x["name"] for x in who], "until": min((x["telegram_until"] for x in who if x["telegram_until"]), default=None), "business": None, "bot": None, "link": None, "why": None}
    if len(owns) != 1:
        return {**out, "why": "several" if owns else "not_owner" if who else "not_linked"}
    o = owns[0]
    bot = o["bot"] or ((tok := tgbots.shared_for(conn, o["tenant_id"])) and (_me(tok, http).get("username") or "?")) or None
    full = bool(bot) and len(accounts[0]["bots"]) >= accounts[0]["most"] or bool(bot and not o["bot"])  # the server's own bot stays the only one
    manager = None if full else _manager(http)
    return {**out, "business": o["name"], "bot": bot, "link": manager and _create_url(manager, o["name"], len(accounts[0]["bots"])), "why": "has_bot" if full else None if manager else "unavailable"}


def _live(tid, token, request) -> tuple:
    """(messages arrive, last_error) from Telegram's getWebhookInfo, cached 30 s; (None, None) when Telegram cannot be asked."""
    if tgpoll.on():
        return tgpoll.state(token)
    at, val = _LIVE.get(tid, (0, None))
    if val is None or time.monotonic() - at > 30:
        try:
            i = telegram.webhook_info(client=_http(request), token=token)
            recent = bool(i.get("last_error_date")) and time.time() - i["last_error_date"] < 3600  # Telegram never clears the last error
            val = (bool(i.get("url")) and not recent, (i.get("last_error_message") or None) if recent else None)
        except RuntimeError as e:
            log.warning("telegram getWebhookInfo failed: %s", type(e).__name__)
            val = (False, "Telegram no longer accepts this bot's token. Paste its new token below.") if str(e).endswith(("401", "404")) else (None, None)
        except Exception as e:
            log.warning("telegram getWebhookInfo failed: %s", type(e).__name__)
            val = (None, None)
        _LIVE[tid] = (time.monotonic(), val)
    return val


def _bot_view(ctx: Ctx, request) -> dict:
    row = ctx.conn.execute("select username, name, token_enc from tenant_telegram_bots where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    env = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if row:
        try:
            tok = tgbots.decrypt(row["token_enc"])
        except Exception:  # SECRET_KEY changed or unset: the bot cannot be used until it is connected again
            tok = None
        ok, err = _live(ctx.tenant_id, tok, request) if tok else (None, "The saved token cannot be read. Connect the bot again.")
        return {"connected": True, "username": row["username"], "name": row["name"], "webhook_ok": ok, "last_error": err, "source": "dashboard", "new_token": bool(tgbots.helper())}
    v = channel_settings._view(ctx)
    off = tgbots.server_bot_off(ctx.conn, ctx.tenant_id)
    if env and not off and (v["telegram_mapped"] or not v["tenants_total_hint"]):  # the one env bot belongs to the TELEGRAM_TENANT_ID business, or the only one
        ok, err = _live(ctx.tenant_id, env, request)
        return {"connected": True, "username": _username(env, request), "name": None, "webhook_ok": ok, "last_error": err, "source": "environment"}
    return {"connected": False, "username": None, "name": None, "webhook_ok": None, "last_error": None, "source": None, "server_bot": bool(env and off)}


@r.get("/settings/telegram")
def get_telegram(request: Request, ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    staff = ctx.conn.execute("""select id as user_id, name, role, coalesce(channel_handle,'') ~* %s as linked from users
                                where tenant_id=%s and active order by name, id""", (TG_HANDLE, ctx.tenant_id)).fetchall()
    return reply(ctx, {"helper": _helper(ctx, request), "bot": {**_bot_view(ctx, request), **_create(ctx, request)}, "bots": _more(ctx, request), "staff": staff})


class Connect(BaseModel, extra="forbid"):
    token: str


def _in_use(ctx: Ctx, bot_id) -> bool:
    c = ctx.conn
    c.execute("select set_config('laris.tenant', '*', true)")  # RLS hides other businesses: widen for this one yes/no
    hit = c.execute(f"select 1 from {tgbots.EVERY} where bot_id=%s and tenant_id<>%s", (bot_id, ctx.tenant_id)).fetchone()
    c.execute("select set_config('laris.tenant', %s, true)", (str(ctx.tenant_id),))
    return bool(hit)


def _room(ctx: Ctx) -> bool:
    return ctx.conn.execute(f"select count(*) n from {tgbots.EVERY} where tenant_id=%s", (ctx.tenant_id,)).fetchone()["n"] < tgbots.most(ctx.conn, ctx.tenant_id)


def connect_bot(ctx: Ctx, token: str, http, more: bool = False) -> dict:
    """Validate, register and store a business's customer bot -> its getMe. Used by the dashboard and by one-tap creation (webhooks._managed_bot).
    more: beside the bot that is there, not in its place. A bot that is connected already only gets its new token."""
    token = token.strip()
    if not TOKEN_RE.match(token):
        raise ApiError(422, "bad_token", "That does not look like a bot token. Copy the whole token from BotFather.")
    tgbots.encrypt("x")  # raises 422 secret_key_unset before any network call
    base = mailer.base_url()
    if not base and not tgpoll.on():
        raise ApiError(422, "public_url_unset", "This server does not know its public web address yet, so Telegram cannot be told where to send messages. Ask whoever runs this server to set APP_PUBLIC_URL.")
    try:
        me = telegram.get_me(token, client=http)
    except RuntimeError as e:  # "telegram getMe failed: HTTP 401": Telegram answered, and refused the token
        if str(e).endswith(("401", "404")):
            raise ApiError(422, "bad_token", "Telegram does not accept that token. Check it in BotFather and try again.") from None
        raise ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.") from None
    except (httpx.HTTPError, OSError):
        raise ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.") from None
    if _in_use(ctx, me["id"]):  # never say which business
        raise ApiError(409, "bot_in_use", "That bot is already connected to a business. Make a new bot in BotFather for this one.")
    mine = {x["bot_id"]: x["main"] for x in ctx.conn.execute(f"select bot_id, main from {tgbots.EVERY} where tenant_id=%s", (ctx.tenant_id,)).fetchall()}
    more = not mine[me["id"]] if me["id"] in mine else more and bool(mine)
    if more and me["id"] not in mine and not _room(ctx):
        n = tgbots.most(ctx.conn, ctx.tenant_id)
        raise ApiError(409, "bots_full", "You have 10 bots, the most for one account. Disconnect one first." if n > 1 else "Your plan has one bot. LARIS Enterprise has up to 10.")
    key, secret = secrets.token_urlsafe(18), secrets.token_urlsafe(32)
    try:
        if tgpoll.on():
            telegram.delete_webhook(token, client=http)  # Telegram answers no questions while an address is set
        else:
            telegram.set_webhook(f"{base}/webhooks/telegram/b/{key}", secret, client=http, token=token)
    except (RuntimeError, httpx.HTTPError, OSError) as e:
        log.warning("telegram setWebhook failed: %s", type(e).__name__)
        raise ApiError(503, "telegram_unreachable", "Telegram did not accept the webhook address. Check the server's public address and try again.") from None
    try:
        telegram.set_commands(client=http, token=token)  # the Menu button; the bot works without it
    except Exception as e:
        log.warning("telegram setMyCommands failed: %s", type(e).__name__)
    if more:
        old = None
        put = """insert into telegram_more_bots(tenant_id,bot_id,bot_key,username,name,token_enc,secret_enc,connected_by) values (%s,%s,%s,%s,%s,%s,%s,%s)
                 on conflict (bot_id) do update set bot_key=excluded.bot_key, username=excluded.username, name=excluded.name, token_enc=excluded.token_enc, secret_enc=excluded.secret_enc"""
    else:
        old = ctx.conn.execute("select bot_id, token_enc from tenant_telegram_bots where tenant_id=%s", (ctx.tenant_id,)).fetchone()
        put = """insert into tenant_telegram_bots(tenant_id,bot_id,bot_key,username,name,token_enc,secret_enc,connected_by)
                                values (%s,%s,%s,%s,%s,%s,%s,%s)
                                on conflict (tenant_id) do update set bot_id=excluded.bot_id, bot_key=excluded.bot_key, username=excluded.username,
                                  name=excluded.name, token_enc=excluded.token_enc, secret_enc=excluded.secret_enc,
                                  connected_by=excluded.connected_by, created_at=now()"""
    try:
        with ctx.conn.transaction():  # savepoint: a lost race leaves the request usable
            ctx.conn.execute(put,
                             (ctx.tenant_id, me["id"], key, me.get("username") or "", me.get("first_name"), tgbots.encrypt(token),
                              tgbots.encrypt(secret), ctx.user_id))
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "bot_in_use", "That bot is already connected to a business. Make a new bot in BotFather for this one.") from None
    if old and old["bot_id"] != me["id"]:  # replaced: the old bot stops sending us messages
        try:
            telegram.delete_webhook(tgbots.decrypt(old["token_enc"]), client=http)
        except Exception as e:
            log.warning("telegram deleteWebhook failed: %s", type(e).__name__)
    _LIVE.pop(ctx.tenant_id, None); _LIVE.pop(me["id"], None); probe.forget(ctx.tenant_id, "telegram")
    audit(ctx, "tenants", ctx.tenant_id, "telegram bot connected", None, {"bot": me.get("username"), "bot_id": me["id"]})
    tgpoll.look()
    return me


@r.post("/settings/telegram/connect")
def connect(body: Connect, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    connect_bot(ctx, body.token, _http(request))
    return reply(ctx, _bot_view(ctx, request))


def _kept(ctx: Ctx, http) -> None:
    """An own server tells our service which of the bots made there it still has. Best effort: it is said again when the next one is made."""
    if own.own() and own_bots.base():
        try:
            own_bots.ask(ctx.conn, "bots", {"have": _ids(ctx)}, http)
        except ApiError as e:
            log.warning("the list of bots was not passed on: %s", e.code)


def _ids(ctx: Ctx) -> list[int]:
    return [x["bot_id"] for x in ctx.conn.execute(f"select bot_id from {tgbots.EVERY} where tenant_id=%s", (ctx.tenant_id,)).fetchall()]


def drop_bot(ctx: Ctx, http, bot_id: int | None = None) -> None:
    """Without bot_id the first bot; the next oldest then takes its place, with the shop's words."""
    if bot_id:
        old = ctx.conn.execute("delete from telegram_more_bots where tenant_id=%s and bot_id=%s returning username, bot_id, token_enc", (ctx.tenant_id, bot_id)).fetchone()
    else:
        old = ctx.conn.execute("delete from tenant_telegram_bots where tenant_id=%s returning username, bot_id, token_enc", (ctx.tenant_id,)).fetchone()
        ctx.conn.execute("""with x as (delete from telegram_more_bots where bot_id=(select bot_id from telegram_more_bots where tenant_id=%s order by created_at, bot_id limit 1) returning *)
                            insert into tenant_telegram_bots(tenant_id,bot_id,bot_key,username,name,token_enc,secret_enc,connected_by,created_at)
                            select tenant_id,bot_id,bot_key,username,name,token_enc,secret_enc,connected_by,created_at from x""", (ctx.tenant_id,)) if old else None
    if old:
        try:
            telegram.delete_webhook(tgbots.decrypt(old["token_enc"]), client=http)
        except Exception as e:
            log.warning("telegram deleteWebhook failed: %s", type(e).__name__)
        _LIVE.pop(ctx.tenant_id, None); probe.forget(ctx.tenant_id, "telegram")
        audit(ctx, "tenants", ctx.tenant_id, "telegram bot disconnected", {"bot": old["username"], "bot_id": old["bot_id"]}, None)
        tgpoll.look()
        _kept(ctx, http)


def _server_bot(ctx: Ctx, http, off: bool) -> None:
    """Takes the bot of the server's own settings away from this business, or gives it back. Those settings stay as they are."""
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    try:
        if off:
            telegram.delete_webhook(tok, client=http)
        elif not tgpoll.on():
            base, secret = mailer.base_url(), os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip()
            if not base or not secret:
                raise ApiError(422, "public_url_unset", "This server does not know its public web address yet, so Telegram cannot be told where to send messages. Ask whoever runs this server to set APP_PUBLIC_URL.")
            telegram.set_webhook(f"{base}/webhooks/telegram", secret, client=http, token=tok)
    except (RuntimeError, httpx.HTTPError, OSError) as e:
        log.warning("telegram webhook of the server's bot failed: %s", type(e).__name__)
        if not str(e).endswith(("401", "404")):  # a token that was revoked cannot bring messages any more: nothing left to switch off
            raise ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.") from None
        if not off:
            raise ApiError(422, "bad_token", "Telegram does not accept that token. Check it in BotFather and try again.") from None
    ctx.conn.execute("update tenants set server_bot_off=%s where id=%s", (off, ctx.tenant_id))
    _LIVE.pop(ctx.tenant_id, None); probe.forget(ctx.tenant_id, "telegram")
    audit(ctx, "tenants", ctx.tenant_id, "telegram bot disconnected" if off else "telegram bot connected")
    tgpoll.look()


@r.post("/settings/telegram/disconnect")
def disconnect(request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if _bot_view(ctx, request)["source"] == "environment":
        _server_bot(ctx, _http(request), True)
    drop_bot(ctx, _http(request))
    return reply(ctx, _bot_view(ctx, request))


@r.post("/settings/telegram/server-bot")
def server_bot(request: Request, ctx: Ctx = Depends(write_ctx)):
    """Connects the server's own bot again after the owner disconnected it."""
    require_owner(ctx)
    if not _bot_view(ctx, request).get("server_bot"):
        raise ApiError(409, "no_server_bot", "There is no bot to connect again. Create one, or paste a bot token.")
    _server_bot(ctx, _http(request), False)
    return reply(ctx, _bot_view(ctx, request))


@r.post("/settings/telegram/new-token")
def new_token(request: Request, ctx: Ctx = Depends(write_ctx)):
    """Telegram revokes the bot's token and gives a new one, which LARIS uses at once. Works for a bot that was made through the LARIS bot."""
    require_owner(ctx)
    _renew(ctx, request)
    return reply(ctx, _bot_view(ctx, request))


def _renew(ctx: Ctx, request, bot_id: int | None = None) -> None:
    row = ctx.conn.execute(f"select bot_id from {tgbots.EVERY} where tenant_id=%s and case when %s::bigint is null then main else bot_id=%s end", (ctx.tenant_id, bot_id, bot_id)).fetchone()
    try:
        if not row or not tgbots.helper():
            raise RuntimeError("no managed bot")
        fresh = telegram.replace_managed_bot_token(row["bot_id"], client=_http(request), token=tgbots.helper())
    except RuntimeError as e:  # Telegram answered no: this bot was made by hand in BotFather
        log.warning("telegram replaceManagedBotToken failed: %s", type(e).__name__)
        raise ApiError(409, "not_managed", "LARIS did not create this bot, so only you can change its token: send /revoke to BotFather, then paste the new token here.") from None
    except (httpx.HTTPError, OSError):
        raise ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.") from None
    connect_bot(ctx, fresh, _http(request))


# ---- more than one bot (an Enterprise account)
def _clean(v):
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", v).strip() if isinstance(v, str) else v  # control characters out, newline and tab stay


def _txt(n, lo=0):
    return Annotated[str, BeforeValidator(_clean), Field(min_length=lo, max_length=n)]


class OneBot(BaseModel, extra="forbid"):
    welcome: _txt(600) | None = None
    help: _txt(1000) | None = None
    language: Literal["auto", "en", "ms", "zh", "ta"] | None = None


def _more(ctx: Ctx, request) -> dict:
    out = []
    for x in ctx.conn.execute("select bot_id, username, name, token_enc, welcome, help, language from telegram_more_bots where tenant_id=%s order by created_at, bot_id", (ctx.tenant_id,)).fetchall():
        try:
            ok, err = _live(x["bot_id"], tgbots.decrypt(x.pop("token_enc")), request)
        except RuntimeError:
            ok, err = False, "The saved token cannot be read. Connect the bot again."
        out.append({**x, "webhook_ok": ok, "last_error": err})
    return {"most": tgbots.most(ctx.conn, ctx.tenant_id), "more": out}


@r.post("/settings/telegram/bots")
def add_bot(body: Connect, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    connect_bot(ctx, body.token, _http(request), more=True)
    return reply(ctx, _more(ctx, request))


def _its(ctx: Ctx, bot_id: int) -> dict:
    row = ctx.conn.execute("select username, welcome, help, language from telegram_more_bots where tenant_id=%s and bot_id=%s", (ctx.tenant_id, bot_id)).fetchone()
    if not row:
        raise ApiError(404, "not_found", "not found")
    return row


@r.delete("/settings/telegram/bots/{bot_id}")
def remove_bot(bot_id: int, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _its(ctx, bot_id)
    drop_bot(ctx, _http(request), bot_id)
    return reply(ctx, _more(ctx, request))


@r.post("/settings/telegram/bots/{bot_id}/new-token")
def renew_bot(bot_id: int, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    _its(ctx, bot_id)
    _renew(ctx, request, bot_id)
    return reply(ctx, _more(ctx, request))


@r.post("/settings/telegram/bots/{bot_id}")
def set_bot(bot_id: int, body: OneBot, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Words of its own for one of several bots; empty = the same as the shop's."""
    require_owner(ctx)
    set_words(ctx, bot_id, body.model_dump(exclude_unset=True))
    return reply(ctx, _more(ctx, request))


def set_words(ctx: Ctx, bot_id: int, new: dict) -> None:
    new = {**_its(ctx, bot_id), **new}
    ctx.conn.execute("update telegram_more_bots set welcome=%s, help=%s, language=%s where tenant_id=%s and bot_id=%s", (new["welcome"] or None, new["help"] or None, new["language"], ctx.tenant_id, bot_id))
    audit(ctx, "tenants", ctx.tenant_id, "telegram bot settings changed", None, {"bot": new["username"]})


# ---- an own server lets the LARIS bot make one (src/own_bots.py)
@r.post("/settings/telegram/create")
def create_here(request: Request, ctx: Ctx = Depends(write_ctx)):
    """-> the link to open in Telegram, and the code to ask with."""
    require_owner(ctx)
    return reply(ctx, start_bot(ctx, _http(request)))


def start_bot(ctx: Ctx, http) -> dict:
    if not own.own() or not own_bots.base():
        raise ApiError(409, "not_managed", "The LARIS bot cannot make a bot for this server. Make one in BotFather and paste its token.")
    if ctx.conn.execute("select 1 from tenant_telegram_bots where tenant_id=%s", (ctx.tenant_id,)).fetchone() and not _room(ctx):
        raise ApiError(409, "bots_full", "You have 10 bots, the most for one account. Disconnect one first.")
    x = own_bots.ask(ctx.conn, "new", {"have": _ids(ctx)}, http)
    if not re.fullmatch(r"https://t\.me/\w{5,40}\?start=own_\w{6,40}", str(x.get("link"))):
        raise own_bots.AWAY
    return {"link": x["link"], "code": str(x["code"])}


class Made(BaseModel, extra="forbid"):
    code: str = Field(min_length=6, max_length=40)


@r.post("/settings/telegram/created")
def created_here(body: Made, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return reply(ctx, {"done": finish_bot(ctx, body.code, _http(request))})


def finish_bot(ctx: Ctx, code: str, http) -> bool:
    x = own_bots.ask(ctx.conn, "result", {"code": code}, http)
    if x.get("state") != "done":
        return False
    connect_bot(ctx, str(x.get("token")), http, more=True)
    return True


def _member(ctx: Ctx, uid):
    if not ctx.conn.execute("select 1 from users where id=%s and tenant_id=%s and active", (uid, ctx.tenant_id)).fetchone():
        raise ApiError(404, "not_found", "user not found")


class Span(BaseModel, extra="forbid"):
    hours: Literal[1, 24, 168] | None = None  # null: until it is unlinked


def _link(ctx: Ctx, request, uid, hours: int | None = None) -> dict:
    _member(ctx, uid)
    h = _helper(ctx, request)
    if not h["link"]:
        raise ApiError(409, "helper_not_configured", "Connect your business's Telegram bot first (Settings, Channels). You and your staff are linked through it.")
    code = "".join(secrets.choice(ALPHABET) for _ in range(8))
    ctx.conn.execute("update telegram_link_codes set used_at=now() where user_id=%s and used_at is null", (uid,))  # the newest code is the only one
    exp = ctx.conn.execute("""insert into telegram_link_codes(tenant_id,user_id,code_hash,hours,expires_at) values (%s,%s,%s,%s, now() + interval '15 minutes')
                              returning expires_at""", (ctx.tenant_id, uid, hashlib.sha256(code.encode()).hexdigest(), hours)).fetchone()["expires_at"]
    audit(ctx, "users", uid, "telegram link code created")
    return reply(ctx, {"url": f"{h['link']}?start=link_{code}", "code": code, "expires_at": exp})


def _unlink(ctx: Ctx, uid) -> dict:
    _member(ctx, uid)
    ctx.conn.execute("update telegram_link_codes set used_at=now() where user_id=%s and used_at is null", (uid,))
    if ctx.conn.execute("update users set channel_handle=null, telegram_until=null where id=%s and channel_handle ~* %s returning id", (uid, TG_HANDLE)).fetchone():
        audit(ctx, "users", uid, "telegram unlinked")
    return reply(ctx, {"ok": True})


@r.post("/users/{uid}/telegram-link")
def link_user(uid: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return _link(ctx, request, uid)


@r.delete("/users/{uid}/telegram-link")
def unlink_user(uid: UUID, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return _unlink(ctx, uid)


@r.post("/me/telegram-link")
def link_me(request: Request, body: Span | None = None, ctx: Ctx = Depends(write_ctx)):
    return _link(ctx, request, ctx.user_id, body and body.hours)


@r.get("/me/telegram-link")
def my_link(request: Request, ctx: Ctx = Depends(read_ctx)):
    u = ctx.conn.execute("""select coalesce(channel_handle,'') ~* %s and (telegram_until is null or telegram_until > now()) linked, telegram_until until
                            from users where id=%s""", (TG_HANDLE, ctx.user_id)).fetchone()
    return reply(ctx, {"linked": u["linked"], "until": u["until"] if u["linked"] else None, "bot": _helper(ctx, request)["username"]})


@r.delete("/me/telegram-link")
def unlink_me(ctx: Ctx = Depends(write_ctx)):
    return _unlink(ctx, ctx.user_id)



# ---- what the owner customised on the customer bot (webhooks.bot_settings reads it; no row = the defaults)
HHMM = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


class Holiday(BaseModel, extra="forbid"):
    start: date = Field(alias="from")
    to: date
    message: _txt(300) = ""

    @model_validator(mode="after")
    def order(self):
        if not 0 <= (self.to - self.start).days <= 366:
            raise ValueError("the last day must be on or after the first day, and within a year")
        return self


class AfterHoursIn(BaseModel, extra="forbid"):
    enabled: bool | None = None  # False = open 24 hours, every day
    message: _txt(300) | None = None
    week: Annotated[list[Annotated[list[Annotated[list[HHMM], Field(min_length=2, max_length=2)]], Field(max_length=3)]], Field(min_length=7, max_length=7)] | None = None  # from Monday; [open, close]
    holidays: Annotated[list[Holiday], Field(max_length=30)] | None = None

    @field_validator("week")
    @classmethod
    def some_day(cls, v):
        if v is not None and not any(v):
            raise ValueError("choose at least one open day; for a longer break add a holiday")
        return v


class BotSettingsIn(BaseModel, extra="forbid"):
    welcome: _txt(600) | None = None
    help: _txt(1000) | None = None
    language: Literal["auto", "en", "ms", "zh", "ta"] | None = None
    quick_replies: Annotated[list[_txt(40, 1)], Field(max_length=4)] | None = None
    after_hours: AfterHoursIn | None = None
    reactions: bool | None = None


def _settings_view(cur: dict) -> dict:
    d = webhooks.T["en"]
    return {"welcome": cur["welcome"] or d["welcome"], "help": cur["help"] or d["help"], "language": cur["language"],
            "quick_replies": cur["quick_replies"], "after_hours": {**cur["after_hours"], "message": cur["after_hours"]["message"] or d["after"]},
            "reactions": cur["reactions"], "defaults": {"welcome": d["welcome"], "help": d["help"], "after_hours_message": d["after"]}}


@r.get("/settings/telegram/bot-settings")
def get_bot_settings(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, _settings_view(webhooks.bot_settings(ctx.conn, ctx.tenant_id)))


@r.post("/settings/telegram/bot-settings")
def set_bot_settings(body: BotSettingsIn, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    d = body.model_dump(exclude_none=True, mode="json", by_alias=True)
    fields = sorted(d)
    cur = webhooks.bot_settings(ctx.conn, ctx.tenant_id)
    ah = {**cur["after_hours"], **d.pop("after_hours", {})}
    today = datetime.now(db.tz()).date().isoformat()
    ah["holidays"] = sorted((h for h in ah["holidays"] if h["to"] >= today), key=lambda h: h["from"])
    new = {**cur, **d, "after_hours": ah}
    for k, x, d0 in (("welcome", new, "welcome"), ("help", new, "help"), ("message", ah, "after")):  # the screen sends our own English text back: keep "the default", so it stays in the customer's language
        x[k] = "" if x[k] == webhooks.T["en"][d0] else x[k]
    ctx.conn.execute("""insert into tenant_bot_settings(tenant_id,welcome,help,language,quick_replies,after_hours,reactions) values (%s,%s,%s,%s,%s,%s,%s)
                        on conflict (tenant_id) do update set welcome=excluded.welcome, help=excluded.help, language=excluded.language,
                          quick_replies=excluded.quick_replies, after_hours=excluded.after_hours, reactions=excluded.reactions, updated_at=now()""",
                     (ctx.tenant_id, new["welcome"] or None, new["help"] or None, new["language"], Jsonb(new["quick_replies"]), Jsonb(ah), new["reactions"]))
    audit(ctx, "tenants", ctx.tenant_id, "telegram bot settings changed", None, {"fields": fields})
    return reply(ctx, _settings_view(new))
