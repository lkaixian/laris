"""Bots that the LARIS bot makes for somebody's own server (LARIS Enterprise), so that nobody there needs BotFather. Two halves:
  here     (larisniaga.com, asked by src/api/cloud.py): a one-time link that opens the LARIS bot; whoever presses Start and confirms the bot in Telegram makes it for that licence
  there    ask(): what the own server asks us, with its licence key
The bot's token is fetched from Telegram when that server asks for it, handed over and never kept. Customers' messages go from Telegram straight to that server."""
import hashlib
import os
import secrets

import httpx

from . import db, tgbots
from .channels import telegram
from .errors import ApiError

ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
AWAY = ApiError(503, "cloud_away", "The LARIS service did not answer. Is this server online? Try again in a minute.")


def _hash(code: str) -> str:
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def _tx():
    return db.tx("owner", "system:own-bots", tenant=db.ALL_TENANTS)


# ---- on larisniaga.com
def keep(lid: str, have: list[int]) -> None:
    """Which of its bots that server still uses. One made in the last hour may not be connected there yet."""
    with _tx() as c:
        c.execute("update own_server_bots set gone_at = null where license_id = %s and bot_id = any(%s)", (lid, have))
        c.execute("""update own_server_bots set gone_at = now(), chat = '', username = '', name = null, shop = ''
                     where license_id = %s and gone_at is null and created_at < now() - interval '1 hour' and not bot_id = any(%s)""", (lid, have))


def begin(lid: str, shop: str) -> str:
    """-> the code for the link, good for 30 minutes and for one bot."""
    code = "".join(secrets.choice(ALPHABET) for _ in range(10))
    with _tx() as c:
        c.execute("delete from own_server_bot_codes where expires_at < now() - interval '1 day' or license_id = %s and bot_id is null", (lid,))  # the newest link is the only one
        if c.execute("select count(*) n from own_server_bots where license_id = %s and gone_at is null", (lid,)).fetchone()["n"] >= tgbots.MOST:
            raise ApiError(409, "bots_full", "You have 10 bots, the most for one account. Disconnect one first.")
        c.execute("insert into own_server_bot_codes(code_hash, license_id, shop, expires_at) values (%s, %s, %s, now() + interval '30 minutes')", (_hash(code), lid, (shop or "Shop")[:80]))
    return code


def opened(c, code: str, chat: str) -> tuple[str, int] | None:
    """Somebody pressed Start on the link -> (the shop's name, how many bots it has); None: used up, too old, or already opened by somebody else."""
    row = c.execute("""update own_server_bot_codes set chat = %s where code_hash = %s and bot_id is null and expires_at > now() and (chat is null or chat = %s) returning shop, license_id""", (chat, _hash(code), chat)).fetchone()
    return row and (row["shop"], c.execute("select count(*) n from own_server_bots where license_id = %s and gone_at is null", (row["license_id"],)).fetchone()["n"])


def made(c, chat: str, bot: dict) -> bool | None:
    """Telegram says this person made or changed a bot. True: it is for an own server and was noted. False: one of those that we know already. None: not about an own server."""
    if c.execute("select 1 from own_server_bots where bot_id = %s", (bot["id"],)).fetchone():
        return False
    if c.execute(f"select 1 from {tgbots.EVERY} where bot_id = %s", (bot["id"],)).fetchone():
        return None
    row = c.execute("""update own_server_bot_codes set bot_id = %s where code_hash = (select code_hash from own_server_bot_codes where chat = %s and bot_id is null and expires_at > now()
                       order by expires_at desc limit 1 for update) returning license_id, shop""", (bot["id"], chat)).fetchone()
    if not row:
        return None
    c.execute("insert into own_server_bots(bot_id, license_id, shop, chat, username, name) values (%s,%s,%s,%s,%s,%s)",
              (bot["id"], row["license_id"], row["shop"], chat, bot.get("username") or "", bot.get("first_name")))
    return True


def result(lid: str, code: str, http=None) -> dict:
    """What came of the link: waiting, or done with the bot's token."""
    with _tx() as c:
        row = c.execute("select bot_id, expires_at > now() fresh from own_server_bot_codes where code_hash = %s and license_id = %s", (_hash(code), lid)).fetchone()
    if not row or not row["bot_id"] and not row["fresh"]:
        raise ApiError(410, "link_over", "That link is no longer good. Start again.")
    if not row["bot_id"]:
        return {"state": "waiting"}
    try:
        token = telegram.managed_bot_token(row["bot_id"], client=http, token=tgbots.helper())
    except (RuntimeError, httpx.HTTPError, OSError):
        raise ApiError(503, "telegram_unreachable", "Telegram could not be reached. Try again in a minute.") from None
    return {"state": "done", "token": token}


# ---- on the own server
def base() -> str:
    b = os.environ.get("LARIS_CLOUD_URL", "").strip().rstrip("/")
    return b if b.startswith("https://") else ""


def ask(conn, path: str, body: dict, http=None) -> dict:
    row = conn.execute("select license_token k from tenants where license_token is not null order by name limit 1").fetchone()
    if not base() or not row:
        raise ApiError(409, "licence_first", "Activate your licence key in LARIS first (Licence page), then do this again.")
    try:
        r = (http or httpx.Client(timeout=20)).post(f"{base()}/api/cloud/telegram/{path}", headers={"Authorization": f"Bearer {row['k']}"}, json=body)
        got = r.json()
    except (httpx.HTTPError, OSError, ValueError):
        raise AWAY from None
    if r.status_code != 200 or not isinstance(got, dict):
        e = got.get("error") if isinstance(got, dict) else None
        if not isinstance(e, dict) or r.status_code >= 500:
            raise AWAY
        raise ApiError(r.status_code if r.status_code in (402, 403, 409, 410, 429) else 409, str(e.get("code") or "refused")[:60], str(e.get("message") or "")[:300])
    return got
