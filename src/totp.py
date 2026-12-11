"""Time-based one-time passwords (RFC 6238: HMAC-SHA1, 30 seconds, 6 digits), stdlib only. Pure: the caller gives the clock."""
import base64
import hashlib
import hmac
import secrets
import struct
from urllib.parse import quote

STEP = 30


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, step: int) -> str:
    mac = hmac.new(base64.b32decode(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    at = mac[-1] & 0x0F
    return f"{(struct.unpack('>I', mac[at:at + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def match(secret: str, code: str, now: float, after: int | None = None) -> int | None:
    """The time step `code` belongs to (one step either side for a slow clock), or None. Steps up to `after` are spent."""
    t = int(now) // STEP
    for step in (t, t - 1, t + 1):
        if (after is None or step > after) and hmac.compare_digest(code_at(secret, step).encode(), code.strip().encode()):
            return step
    return None


def uri(secret: str, account: str) -> str:
    return f"otpauth://totp/LARIS:{quote(account)}?secret={secret}&issuer=LARIS"
