"""The page of the LARIS bot inside Telegram (a Mini App, web/telegram.html). Telegram signs who opened it with the bot's token; nothing else is believed.
It shows the shop's bot and gives the link that creates one. Whatever takes something away (disconnect, a new token) stays in LARIS itself, behind its sign-in."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from .. import auth, db, tgbots
from ..errors import ApiError
from . import telegram_bots, tickets
from .deps import JR, svc, throttle

r = APIRouter(prefix="/api")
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


@r.post("/telegram/app")
def state(body: Open, request: Request):
    throttle(f"tg-app:{auth.client_ip(request)}", 120, 600, "Too many requests. Try again in a minute.")
    token = tgbots.helper()
    uid = who(body.init, token) if token else None
    if not uid:
        raise ApiError(401, "open_again", "Close this page and open it again from the LARIS bot in Telegram.")
    with db.tx("staff", "system:helper", tenant=db.ALL_TENANTS) as c:
        x = telegram_bots.mine(c, uid, svc(request).http)
    return JR({**x, "support": bool(tickets._team())}, headers={"Cache-Control": "no-store"})
