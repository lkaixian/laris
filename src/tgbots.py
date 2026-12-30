"""Per-business Telegram bot tokens: encrypted at rest (Fernet, key from SECRET_KEY), decrypted only to call Telegram."""
import base64
import hashlib
import hmac
import os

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


def token_for(conn, tenant_id) -> str | None:
    """This business's own bot token, or None = use the env bot (TELEGRAM_BOT_TOKEN)."""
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


def via(conn, tenant_id, channel, default=None):
    """What Services.send / send_document take as `phone_id`: for Telegram the business bot's token (None = env bot),
    for WhatsApp the business's own account, or else the number the caller already had."""
    if channel == "telegram":
        return token_for(conn, tenant_id) or (OFF if server_bot_off(conn, tenant_id) else None)
    return channel == "whatsapp" and number_for(conn, tenant_id) or default
