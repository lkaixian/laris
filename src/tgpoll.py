"""Telegram for an own server. Telegram can only call a public web address, and a computer in an office has none, so there LARIS asks Telegram for new messages itself:
one thread per bot, always waiting on one question. What arrives while the computer is off waits at Telegram (up to a day) and is answered later."""
import asyncio
import logging
import os
import threading
import time

import httpx

from . import db, own, tgbots
from .channels import telegram

log = logging.getLogger("laris")
WAIT, LOOK = 25, 10  # seconds one question stays open; seconds between looks for a bot that came or went
_state: dict[str, tuple] = {}  # token -> (works, what is wrong)
_threads: dict[str, threading.Thread] = {}
_wanted: dict[str, tuple] = {}
_look, _stop = threading.Event(), threading.Event()


def on() -> bool:
    return own.own()


def state(token: str) -> tuple:
    """(works, what is wrong); (None, None) before the first answer."""
    return _state.get(token, (None, None))


def bots() -> dict[str, tuple]:
    """token -> (which kind, its row): the businesses' own bots, and the two that can be set by hand."""
    env = lambda n: os.environ.get(n, "").strip()  # noqa: E731
    out = {t: (kind, None) for kind, t in (("env", env("TELEGRAM_BOT_TOKEN")), ("helper", env("LARIS_HELPER_BOT_TOKEN"))) if t}
    with db.tx("staff", "system:telegram", tenant=db.ALL_TENANTS) as c:
        rows = c.execute("select tenant_id, bot_id, token_enc from tenant_telegram_bots").fetchall()
        if c.execute("select 1 from tenants where server_bot_off limit 1").fetchone():  # only the business it is for can take it away
            out.pop(env("TELEGRAM_BOT_TOKEN"), None)
    for r in rows:
        try:
            out[tgbots.decrypt(r["token_enc"])] = ("business", r)
        except Exception:  # noqa: BLE001  the security key changed: the Channels page says to connect the bot again
            log.warning("a saved Telegram token cannot be read")
    return out


def ask(svc, token: str, offset: int | None, wait: int) -> tuple[int | None, float]:
    """One question to Telegram and the work it brings -> (where to go on, seconds to rest)."""
    from .api import webhooks
    try:
        got = telegram.get_updates(offset, wait, client=svc.http, token=token, updates=("message", "managed_bot"))
    except (RuntimeError, httpx.HTTPError, OSError, ValueError, KeyError) as e:
        code = str(e)[-3:] if isinstance(e, RuntimeError) else ""
        if code == "409":  # a web address from before is still set, or somebody else asks with the same token
            try:
                telegram.delete_webhook(token, client=svc.http, drop=False)
            except Exception:  # noqa: BLE001
                pass
        _state[token] = (False, {"409": "Another program is reading this bot's messages. Use a bot of its own for this LARIS.",
                                 "401": "Telegram refused the token. Connect the bot again.", "404": "Telegram refused the token. Connect the bot again."}.get(code, "Telegram could not be reached."))
        return offset, 5 if code == "409" else 60 if code in ("401", "404") else 10
    _state[token] = (True, None)
    for u in got:
        offset = u["update_id"] + 1  # also after a message that cannot be read: it would come again for ever
        kind, row = _wanted.get(token, (None, None))
        try:
            if kind:
                asyncio.run(webhooks.telegram_update(svc, u, kind, row, token))
        except Exception as e:  # noqa: BLE001  one message never stops the rest
            log.warning("telegram message failed: %s", type(e).__name__)
    return offset, 0


def _run(svc, token: str) -> None:
    offset, wait = None, 0  # the first question is a short one, so the page can say soon whether it works
    while token in _wanted and not _stop.is_set():
        offset, rest = ask(svc, token, offset, wait)
        wait = WAIT
        _stop.wait(rest)
    _state.pop(token, None)


def _keep(svc) -> None:
    _stop.wait(3)
    while not _stop.is_set():
        try:
            now = bots()
            _wanted.clear()
            _wanted.update(now)
            for t in now:
                if not (_threads.get(t) and _threads[t].is_alive()):
                    _threads[t] = threading.Thread(target=_run, args=(svc, t), daemon=True)
                    _threads[t].start()
            for t in [t for t in _threads if not _threads[t].is_alive()]:
                del _threads[t]
        except Exception as e:  # noqa: BLE001  the database may be away for a moment
            log.warning("the Telegram bots could not be looked up: %s", type(e).__name__)
        _look.wait(LOOK)
        _look.clear()


def look() -> None:
    """A bot was connected or taken away just now."""
    _look.set()


def start(svc) -> None:
    if on():
        _stop.clear()
        threading.Thread(target=_keep, args=(svc,), daemon=True).start()


def stop() -> None:
    _stop.set()
    _look.set()
