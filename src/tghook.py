"""Telegram for a server with a web address: Telegram keeps, for each bot, the address it calls. When the server moves to a new address nobody tells Telegram,
and the bots go quiet the day the old one is gone. This looks at each bot once after a start and puts that right. A computer without an address: src/tgpoll.py."""
import logging
import os
from urllib.parse import urlsplit

import httpx

from . import db, mailer, tgbots, tgpoll
from .channels import telegram

log = logging.getLogger("laris")
_menu: set[str] = set()  # helper tokens whose commands and menu button were set since the start
_right: dict[str, str] = {}  # token -> the address it was seen to have


def _bots() -> list[tuple]:
    """(token, path here, secret, what it may send)."""
    env = lambda n: os.environ.get(n, "").strip()  # noqa: E731
    out = [(env("TELEGRAM_BOT_TOKEN"), "/webhooks/telegram", env("TELEGRAM_WEBHOOK_SECRET"), ("message",)),
           (tgbots.helper(), "/webhooks/telegram/helper", tgbots.helper_secret(), ("message", "managed_bot"))]
    with db.tx("staff", "system:telegram", tenant=db.ALL_TENANTS) as c:
        for r in c.execute("select bot_key, token_enc, secret_enc from tenant_telegram_bots").fetchall():
            try:
                out.append((tgbots.decrypt(r["token_enc"]), f"/webhooks/telegram/b/{r['bot_key']}", tgbots.decrypt(r["secret_enc"]), ("message",)))
            except Exception:  # noqa: BLE001  the security key changed: the Channels page says to connect the bot again
                log.warning("a saved Telegram token cannot be read")
    return [x for x in out if x[0] and x[2]]


def point(http=None) -> int:
    """How many bots got the new address. Only an address that is ours but for its host is changed: a bot somebody took to another place stays there.
    The helper is the platform's own, so it also gets its first address here."""
    base = mailer.base_url() or ""
    if tgpoll.on() or not base.startswith("https://"):
        return 0
    n = 0
    for token, path, secret, updates in _bots():
        want = base + path
        if _right.get(token) == want:
            continue
        try:
            now = telegram.webhook_info(client=http, token=token).get("url") or ""
            if now != want and (urlsplit(now).path == path or not now and token == tgbots.helper()):
                telegram.set_webhook(want, secret, client=http, token=token, updates=updates, drop=False)  # what waits at Telegram still comes
                n += 1
            _right[token] = want
        except (RuntimeError, httpx.HTTPError, OSError, ValueError) as e:  # never its text: it can hold the token
            log.warning("a Telegram bot's address could not be checked: %s", type(e).__name__)
    if (h := tgbots.helper()) and h not in _menu:
        _menu.add(h)
        try:
            telegram.set_commands(telegram.HELPER_COMMANDS, client=http, token=h)
            telegram.menu_button(f"{base}/telegram.html", client=http, token=h)
        except (RuntimeError, httpx.HTTPError, OSError, ValueError) as e:  # the commands work without the menu
            log.warning("the LARIS bot's menu could not be set: %s", type(e).__name__)
    if n:
        log.warning("Telegram now sends the messages of %s bot(s) to this server's address", n)
    return n


def safe_point() -> None:
    try:
        point()
    except Exception as e:  # noqa: BLE001  the scheduler goes on
        log.warning("Telegram addresses: %s", type(e).__name__)
