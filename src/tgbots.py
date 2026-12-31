"""Per-business Telegram bot tokens: encrypted at rest (Fernet, key from SECRET_KEY), decrypted only to call Telegram."""
import base64
import hashlib
import hmac
import os
import re

from cryptography.fernet import Fernet, InvalidToken

from .errors import ApiError


def _fernet() -> Fernet:
    key = os.environ.get("SECRET_KEY", "").strip()
    if not key:  # never a derived fallback: a token encrypted with a guessable key is not encrypted
        raise ApiError(422, "secret_key_unset", "The server has no SECRET_KEY, so a bot token cannot be stored safely. Ask whoever runs this server to set it.")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(("laris-telegram:" + key).encode()).digest()))


def encrypt(text: str) -> str:
    return _fernet().encrypt(text.encode()).decode()


def decrypt(blob: str) -> str:
    try:
        return _fernet().decrypt(blob.encode()).decode()
    except InvalidToken:
        raise RuntimeError("stored Telegram bot token cannot be decrypted (SECRET_KEY changed?)") from None


MOST = 10  # bots of one Enterprise account
_COLS = "tenant_id, bot_id, bot_key, username, name, token_enc, secret_enc, created_at"
EVERY = f"(select {_COLS}, true main from tenant_telegram_bots union all select {_COLS}, false from telegram_more_bots) b"  # every bot of every business the session may see


def most(conn, tenant_id) -> int:
    """How many bots this business may have."""
    from . import license as lic, own
    return MOST if own.own() or lic.status(conn, tenant_id)["plan"] == "enterprise" else 1


def heard(conn, tenant_id, chat: str, bot_id) -> None:
    """A chat wrote to this bot: from now on answers to it go out through the same one."""
    if not conn.execute("""insert into telegram_chat_bots(tenant_id, chat, bot_id) select tenant_id, %s, bot_id from telegram_more_bots where bot_id=%s and tenant_id=%s
                           on conflict (tenant_id, chat) do update set bot_id=excluded.bot_id""", (chat, bot_id, tenant_id)).rowcount:
        conn.execute("delete from telegram_chat_bots where tenant_id=%s and chat=%s", (tenant_id, chat))


def token_for(conn, tenant_id) -> str | None:
    """This business's own (first) bot token, or None = use the env bot (TELEGRAM_BOT_TOKEN)."""
    row = conn.execute("select token_enc from tenant_telegram_bots where tenant_id=%s", (tenant_id,)).fetchone()
    return decrypt(row["token_enc"]) if row else None


def helper() -> str:
    """The token of the LARIS helper bot, the one bot of the platform for owners and staff; "" when there is none."""
    return os.environ.get("LARIS_HELPER_BOT_TOKEN", "").strip()


def helper_secret() -> str:
    """What Telegram sends along with the helper's messages, so that nobody else can. Made from SECRET_KEY when it is not set by hand."""
    key = os.environ.get("SECRET_KEY", "").strip()
    return os.environ.get("LARIS_HELPER_WEBHOOK_SECRET", "").strip() or (hmac.new(key.encode(), b"laris-helper-webhook", hashlib.sha256).hexdigest() if key else "")


OFF = "0:taken-away"  # sent to Telegram in place of a token, so that a message fails there like with any refused token


def server_bot_off(conn, tenant_id) -> bool:
    """The owner disconnected the server's own bot from this business."""
    row = conn.execute("select server_bot_off from tenants where id=%s", (tenant_id,)).fetchone()
    return bool(row and row["server_bot_off"])


def shared_for(conn, tenant_id) -> str | None:
    """The server's own bot (TELEGRAM_BOT_TOKEN), for the one business it is set for."""
    mine = os.environ.get("TELEGRAM_TENANT_ID", "").strip().lower()
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    return tok if tok and mine == str(tenant_id).lower() and not server_bot_off(conn, tenant_id) else None


def staff_token(conn, tenant_id) -> str | None:
    """The bot this business's own people are linked to: the helper, or without one the business's own customer bot."""
    return helper() or token_for(conn, tenant_id) or shared_for(conn, tenant_id)


class Number(str):
    """A WhatsApp phone number ID that brings its own access token (src/channels/whatsapp.py). A plain string goes out with the server's WHATSAPP_TOKEN."""
    token: str | None = None


def has_number(conn, tenant_id) -> bool:
    return bool(conn.execute("select 1 from tenant_whatsapp where tenant_id=%s", (tenant_id,)).fetchone())


def number_for(conn, tenant_id) -> Number | None:
    """The number of this business's own WhatsApp Business account."""
    row = conn.execute("select phone_number_id, token_enc from tenant_whatsapp where tenant_id=%s", (tenant_id,)).fetchone()
    if not row:
        return None
    n = Number(row["phone_number_id"])
    n.token = decrypt(row["token_enc"])
    return n


def via(conn, tenant_id, channel, default=None, to=None):
    """What Services.send / send_document take as `phone_id`: for Telegram the business bot's token (None = env bot), of the bot the chat `to` last wrote to,
    for WhatsApp the business's own account, or else the number the caller already had."""
    if channel == "telegram":
        row = to and conn.execute("select m.token_enc from telegram_chat_bots c join telegram_more_bots m on m.bot_id = c.bot_id where c.tenant_id=%s and c.chat=%s",
                                  (tenant_id, re.sub(r"^\s*(tg|telegram):|\s+$", "", str(to), flags=re.I))).fetchone()
        if row:
            return decrypt(row["token_enc"])
        return token_for(conn, tenant_id) or (OFF if server_bot_off(conn, tenant_id) else None)
    return channel == "whatsapp" and number_for(conn, tenant_id) or default
