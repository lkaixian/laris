"""The page of the LARIS bot inside Telegram (a Mini App, web/telegram.html). Telegram signs who opened it with the bot's token; nothing else is believed.
It shows the bots of the shop (and those made for an own server), changes what each one says, gives the link that creates one, unlinks the chat, and holds the questions to the LARIS team: asking, reading the answers, writing back. Whatever takes something away (disconnect, a new token) stays in LARIS itself, behind its sign-in."""
import hashlib
import hmac
import json
import logging
import time
from typing import Literal
from urllib.parse import parse_qsl

import httpx
from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, db, license as lic, tgbots
from ..channels import telegram
from ..errors import ApiError
from . import helper_bot, telegram_bots, tickets, webhooks
from .deps import JR, Ctx, audit, svc, throttle

r = APIRouter(prefix="/api")
log = logging.getLogger("laris")
MAX_AGE = 3600  # seconds a signature counts: the page asks again while it is open


def who(init: str, token: str, now: float | None = None) -> str | None:
    """The Telegram user id in a signed initData string, or None (core.telegram.org/bots/webapps, "Validating data")."""
    try:
        f = dict(parse_qsl(init, keep_blank_values=True, strict_parsing=True))
        mac = f.pop("hash")
        key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
        good = hmac.new(key, "\n".join(f"{k}={f[k]}" for k in sorted(f)).encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good.encode(), mac.encode()) or not -60 <= (now or time.time()) - int(f["auth_date"]) <= MAX_AGE:
            return None
        return str(int(json.loads(f["user"])["id"]))
    except (ValueError, KeyError, TypeError):
        return None


class Open(BaseModel, extra="forbid"):
    init: str = Field(max_length=8000)


def _who(body: Open, request: Request) -> tuple[str, str]:
    throttle(f"tg-app:{auth.caller(request)}", 900, 600, "Too many requests. Try again in a minute.")  # one office, or a phone network, is one address
    token = tgbots.helper()
    uid = who(body.init, token) if token else None
    if not uid:
        raise ApiError(401, "open_again", "Close this page and open it again from the LARIS bot in Telegram.")
    throttle(f"tg-app-id:{uid}", 300, 600, "Too many requests. Try again in a minute.")
    return uid, token


def _state(uid: str, request: Request):
    desk = bool(tickets._team())
    with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as c:
        x = telegram_bots.mine(c, uid, svc(request).http)
        rows = tickets.of_chat(c, uid) if desk else []
    return JR({**x, "until": x["until"] and x["until"].isoformat(), "support": desk, "tickets": rows}, headers={"Cache-Control": "no-store"})


@r.post("/telegram/app")
def state(body: Open, request: Request):
    return _state(_who(body, request)[0], request)


@r.post("/telegram/app/unlink")
def unlink(body: Open, request: Request):
    """The same as /unlink in the chat."""
    uid, _ = _who(body, request)
    with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as c:
        helper_bot.unlink(c, uid)
    return _state(uid, request)


# ---- one bot of theirs
class Which(Open):
    id: int


class Set(Which):
    name: telegram_bots._txt(64, 1) | None = None
    about: telegram_bots._txt(120) | None = None
    description: telegram_bots._txt(512) | None = None
    words: telegram_bots.OneBot | None = None


def _its(c, uid: str, bot_id: int, request: Request, token: str) -> tuple[str, Ctx | None, bool]:
    """A bot this person may change -> (its token, its business when that is here, is it the first one). Nobody else learns whether it exists."""
    row = c.execute(f"""select b.tenant_id, b.token_enc, b.main, u.id owner from {tgbots.EVERY} join users u on u.tenant_id = b.tenant_id
                        where b.bot_id = %(b)s and u.active and u.role = 'owner' and {webhooks.HANDLE_Q}""", {"b": bot_id, "s": uid}).fetchone()
    if row:
        return tgbots.decrypt(row["token_enc"]), Ctx(c, "owner", row["owner"], row["tenant_id"], "", frozenset()), row["main"]
    if c.execute("select 1 from own_server_bots where bot_id = %s and chat = %s and gone_at is null", (bot_id, uid)).fetchone():
        return telegram.managed_bot_token(bot_id, client=svc(request).http, token=token), None, False
    raise ApiError(404, "not_found", "not found")


NO = ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.")


def _one(c, tok: str, ctx: Ctx | None, main: bool, bot_id: int, request: Request) -> dict:
    words = None
    if ctx and main:
        words = {k: v for k, v in telegram_bots._settings_view(webhooks.bot_settings(c, ctx.tenant_id)).items() if k in ("welcome", "help", "language")}
    elif ctx:
        words = {k: v for k, v in telegram_bots._its(ctx, bot_id).items() if k != "username"}
    return {"id": bot_id, **telegram.profile(tok, client=svc(request).http), "words": words, "main": main}


@r.post("/telegram/app/bot")
def one(body: Which, request: Request):
    uid, token = _who(body, request)
    try:
        with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as c:
            out = _one(c, *_its(c, uid, body.id, request, token), body.id, request)
    except (RuntimeError, httpx.HTTPError, OSError) as e:
        log.warning("a bot could not be read: %s", type(e).__name__)
        raise NO from None
    return JR(out, headers={"Cache-Control": "no-store"})


@r.post("/telegram/app/bot/save")
def save(body: Set, request: Request):
    """Only what was changed comes in: Telegram allows few name changes a day."""
    uid, token = _who(body, request)
    new = {k: v for k in telegram.PROFILE if (v := getattr(body, k)) is not None}
    try:
        with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as c:
            tok, ctx, main = _its(c, uid, body.id, request, token)
            if ctx and lic.status(c, ctx.tenant_id)["read_only"]:
                raise ApiError(402, "license_required", "This licence has expired or was withdrawn.")
            if ctx and body.words and (w := body.words.model_dump(exclude_unset=True)):
                telegram_bots.set_bot_settings(telegram_bots.BotSettingsIn(**w), ctx) if main else telegram_bots.set_words(ctx, body.id, w)
            if new:
                telegram.set_profile(tok, client=svc(request).http, **new)
                if ctx:
                    audit(ctx, "tenants", ctx.tenant_id, "telegram bot settings changed", None, {"bot_id": body.id, "fields": sorted(new)})
            if "name" in new:
                for t in ("tenant_telegram_bots", "telegram_more_bots", "own_server_bots"):
                    c.execute(f"update {t} set name = %s where bot_id = %s", (new["name"], body.id))
            out = _one(c, tok, ctx, main, body.id, request)
    except (RuntimeError, httpx.HTTPError, OSError) as e:
        log.warning("a bot could not be changed: %s", type(e).__name__)
        if str(e).endswith("429"):
            raise ApiError(429, "telegram_busy", "Telegram allows only a few changes a day. Try again tomorrow.") from None
        raise NO from None
    return JR(out, headers={"Cache-Control": "no-store"})


class Report(Open):
    no: int = Field(ge=1, le=10**12)


class Words(Report):
    text: str = Field(min_length=1, max_length=4000)


@r.post("/telegram/app/ticket/read")
def ticket(body: Report, request: Request):
    uid, _ = _who(body, request)
    tickets.here()
    return JR(tickets.chat_read(uid, body.no), headers={"Cache-Control": "no-store"})


@r.post("/telegram/app/ticket/say")
def ticket_say(body: Words, request: Request):
    """More words in a question of this chat; a closed one opens again."""
    uid, _ = _who(body, request)
    tickets.here()
    words = body.text.replace("\x00", "").strip()
    if not words:
        raise ApiError(422, "empty", "Write your question first.")
    return JR(tickets.chat_say(svc(request), uid, body.no, words), headers={"Cache-Control": "no-store"})


class Ask(Open):
    text: str = Field(min_length=3, max_length=4000)
    lang: Literal["en", "ms", "zh", "ta"] = "en"


@r.post("/telegram/app/ticket")
def ask(body: Ask, request: Request):
    """A new question to the LARIS team. The answer comes in the chat, so the chat also gets the receipt: it shows at once whether the bot may write there."""
    uid, token = _who(body, request)
    tickets.here()
    words = body.text.replace("\x00", "").strip()
    if len(words) < 3:
        raise ApiError(422, "empty", "Write your question first.")
    said = tickets.from_chat(svc(request), uid, words, body.lang, fresh=True)
    try:
        svc(request).send("telegram", uid, said, token)
    except Exception as e:  # noqa: BLE001  the question is on the desk all the same
        log.warning("a receipt to a Telegram chat failed: %s", type(e).__name__)
    return _state(uid, request)
