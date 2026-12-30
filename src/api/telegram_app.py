"""The page of the LARIS bot inside Telegram (a Mini App, web/telegram.html). Telegram signs who opened it with the bot's token; nothing else is believed.
It shows the shop's bot and gives the link that creates one, unlinks the chat, and asks the LARIS team. Whatever takes something away (disconnect, a new token) stays in LARIS itself, behind its sign-in."""
import hashlib
import hmac
import json
import logging
import time
from typing import Literal
from urllib.parse import parse_qsl

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, db, tgbots
from ..errors import ApiError
from . import helper_bot, telegram_bots, tickets
from .deps import JR, svc, throttle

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
    throttle(f"tg-app:{auth.client_ip(request)}", 900, 600, "Too many requests. Try again in a minute.")  # one office, or a phone network, is one address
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
