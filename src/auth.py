"""Passwords (scrypt, stdlib), login sessions (random token, only its SHA-256 stored) and a login rate limit."""
import hashlib
import ipaddress
import hmac
import os
import secrets
import threading
import time
from collections import deque
from urllib.parse import urlparse

from . import db

N, R, P = 2 ** 16, 8, 1  # stored in each hash string ("scrypt$N$R$P$salt$hash"), so older, weaker hashes keep verifying
MAXMEM = 128 * 1024 * 1024  # scrypt at N=2**16, r=8 needs 64 MiB; OpenSSL's default cap is 32 MiB
MIN_PASSWORD = 10
COMMON = {"password", "password1", "password12", "password123", "password1234", "passw0rd123", "1234567890", "12345678910",
          "123456789012", "0123456789", "qwertyuiop", "qwerty1234", "qwerty12345", "qwerty123456", "1q2w3e4r5t", "1qaz2wsx3e",
          "abcdefghij", "abcd123456", "iloveyou12", "iloveyou123", "letmein123", "welcome123", "welcome1234", "admin12345",
          "administrator", "changeme123", "changeme12", "trustno1234", "monkey12345", "dragon12345", "football123", "baseball123",
          "superman123", "sunshine123", "princess123", "master12345", "login12345", "p@ssw0rd123", "p@ssword123", "p@ssw0rd1234",
          "11111111111", "00000000000", "aaaaaaaaaa", "laris12345", "laris123456"}
LIMIT, WINDOW = 5, 900  # failures before the first lock; quiet time after which a lock level and partial counts are forgotten
MAX_SESSIONS = 10  # per user
LOCK_MIN, LOCK_MAX = 60, 900 # lock seconds: 60, 120, 240, 480, 900, 900 ...
IP_LIMIT = 30  # failed logins per client address per WINDOW, across all usernames
ACCOUNT_LIMIT = 50  # failed logins per username per WINDOW, across all addresses (the lock itself is per username + address)
# ponytail: in-memory per process (run.sh forces 1 worker); move to the DB if the app ever runs more than one
_ACCT: dict[str, list] = {}  # key -> [failures since last lock, lock level, locked until, last failure]
_IPS: dict[str, deque] = {}  # failure times, per client address and per "acct:<username>"


_SCRYPT = threading.BoundedSemaphore(2)  # each run takes 64 MiB: parallel logins queue here instead of exhausting the Pi's memory


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    with _SCRYPT:
        return hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=MAXMEM)


def _now() -> float:
    return time.monotonic()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    h = _scrypt(password, salt, N, R, P)
    return f"scrypt${N}${R}${P}${salt.hex()}${h.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    """Always spends one scrypt, also for unknown users (stored=None), so timing does not reveal which usernames exist."""
    try:
        _, n, r, p, salt, h = (stored or DUMMY).split("$")
        calc = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p))
        return bool(stored) and hmac.compare_digest(calc, bytes.fromhex(h))
    except (ValueError, TypeError):
        return False


DUMMY = hash_password("not a real password")


def needs_rehash(stored: str | None) -> bool:
    """True when the stored hash was made with weaker scrypt parameters than today's."""
    try:
        _, n, r, p, _, _ = stored.split("$")
        return int(n) < N or int(r) < R or int(p) < P
    except (ValueError, AttributeError):
        return False


def weak_password(password: str, username: str | None) -> str | None:
    """Reason a password is refused (beyond the length rule), else None."""
    if password.lower() in COMMON:
        return "That password is too common. Choose another."
    if username and password.lower() == username.lower():
        return "The password cannot be the same as the username."
    return None


def client_ip(request) -> str:
    """The LAST X-Forwarded-For entry (the one our own proxy appended) only when TRUST_PROXY=1; never the first, which the caller controls."""
    if os.environ.get("TRUST_PROXY") == "1":
        last = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        if last:
            return last
    return request.client.host if request.client else ""


def caller(request) -> str:
    """client_ip for counting tries. One home or phone has a whole /64 of IPv6 addresses to pick from, so they count as one."""
    ip = client_ip(request)
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if a.version == 4:
        return ip
    return str(a.ipv4_mapped or ipaddress.ip_network((int(a) >> 64 << 64, 64)))


def revoke_credentials(conn, user_id, keep: str = ""):
    """Null the user's API token, delete their sessions (except the one whose token hash is `keep`) and end what was about to become one:
    a sign-in waiting for the phone, and a pairing code nobody has typed yet."""
    conn.execute("update app_challenges set status='denied' where user_id=%s and status in ('pending', 'approved')", (user_id,))
    conn.execute("update app_pairings set used_at=now() where user_id=%s and used_at is null", (user_id,))
    conn.execute("update users set token_sha256=null, token_expires_at=null where id=%s", (user_id,))
    conn.execute("delete from sessions where user_id=%s and token_sha256 <> %s", (user_id, keep))


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def session_hours() -> int:
    return int(os.environ.get("SESSION_HOURS", "12"))


def forget_unproven(conn, user_id):
    """With a new password: what the old password alone could have added is dropped, in case somebody else added it. That is a paired phone while
    phone approval is off, and every passkey while no two-step method is on. The rest stays: adding it took the second step, and dropping it
    would lock out the owner or weaken the account for whoever has just taken the mailbox."""
    conn.execute("delete from app_devices d using users u where u.id = d.user_id and u.id=%s and not u.app_2fa", (user_id,))
    conn.execute("""delete from passkeys p using users u where u.id = p.user_id and u.id=%s
                    and not (u.app_2fa or u.email_2fa or u.totp_secret_enc is not null)""", (user_id,))


def new_session(conn, user_id, request=None, phone=None) -> tuple[str, object]:
    """phone: the paired phone (app_devices) that signs in by itself. 403 when the business lets only approved devices in and this is none of them."""
    from .devices import browser, check  # local: it imports auth
    from .two_step_reset import stop  # local: it imports auth
    stop(conn, "user_id", user_id, "a two-step reset was stopped: the person signed in")  # the second step was passed, so nobody is locked out
    known = check(conn, user_id, request, phone)
    tok = secrets.token_urlsafe(32)
    exp = conn.execute("insert into sessions(token_sha256, user_id, expires_at, user_agent, device_id, known_device_id, browser_sha256) values (%s, %s, now() + %s * interval '1 hour', %s, %s, %s, %s) returning expires_at",
                       (token_hash(tok), user_id, session_hours(), request.headers.get("user-agent", "")[:200] if request else "", phone, known, None if phone else browser(request))).fetchone()["expires_at"]
    conn.execute("delete from sessions where expires_at < now()")
    conn.execute("""delete from sessions where user_id=%(u)s and token_sha256 not in
                    (select token_sha256 from sessions where user_id=%(u)s order by created_at desc, id desc limit %(n)s)""",
                 {"u": user_id, "n": MAX_SESSIONS})  # oldest devices drop off
    return tok, exp


def _prune(now: float):
    """Forget what has been quiet for WINDOW, so the dicts cannot grow without bound."""
    for k, (_, _, until, last) in list(_ACCT.items()):
        if until <= now and now - max(until, last) > WINDOW:
            del _ACCT[k]
    for k, q in list(_IPS.items()):
        while q and now - q[0] > WINDOW:
            q.popleft()
        if not q:
            del _IPS[k]


def _here(name: str | None) -> str | None:
    """Two businesses with databases of their own may both have an "admin": each counts for itself."""
    st = db.STORE.get()
    return name if st is None or name is None else f"{st.id}/{name}"


def throttled(key: str, ip: str | None = None, account: str | None = None) -> bool:
    """True while `key` ("<username>|<address>", or "pw:<user id>") is locked, `ip` has had IP_LIMIT failures in WINDOW, or
    `account` has had ACCOUNT_LIMIT failures in WINDOW."""
    now, key, account = _now(), _here(key), _here(account)
    _prune(now)
    return ((key in _ACCT and _ACCT[key][2] > now) or (ip is not None and len(_IPS.get(ip, ())) >= IP_LIMIT)
            or (account is not None and len(_IPS.get(f"acct:{account}", ())) >= ACCOUNT_LIMIT))


def failed(key: str, ip: str | None = None, account: str | None = None):
    """LIMIT failures lock the account for LOCK_MIN seconds, then 2x each time up to LOCK_MAX. A lapsed lock starts a fresh count of LIMIT
    (one try cannot re-lock it) but remembers the level until WINDOW of quiet or a success."""
    now, key, account = _now(), _here(key), _here(account)
    s = _ACCT.setdefault(key, [0, 0, 0.0, now])
    s[0], s[3] = s[0] + 1, now
    if s[0] >= LIMIT:
        s[0], s[2], s[1] = 0, now + min(LOCK_MIN * 2 ** s[1], LOCK_MAX), min(s[1] + 1, 10)
    for k in (ip, f"acct:{account}" if account is not None else None):
        if k is not None:
            _IPS.setdefault(k, deque()).append(now)


def cleared(key: str):
    """Forget the lock on `key`. A username (password reset) also drops its locks from every address and its account count."""
    key = _here(key)
    for k in [k for k in _ACCT if k == key or k.startswith(f"{key}|")]:
        del _ACCT[k]
    _IPS.pop(f"acct:{key}", None)


def _local() -> bool:
    """A plain local run: database on this machine, not a Replit deployment, no shared APP_TOKEN."""
    host = urlparse(os.environ.get("DATABASE_URL", "")).hostname or ""
    return host in ("localhost", "127.0.0.1", "::1", "") and not ((os.environ.get("REPLIT_DEPLOYMENT") or os.environ.get("REPL_DEPLOYMENT")) or os.environ.get("APP_TOKEN"))


def header_mode_allowed(conn) -> bool:
    """Header-only demo mode (X-Role / X-User, no sign-in): the single decision for /api/auth/config and every /api call.
    Never once any account has a password, with REQUIRE_USER_TOKEN=1, or at a front door (its accounts are in the stores, so having none proves nothing). Otherwise only when DEMO_MODE=1, or on a clearly local run
    (database on this machine, no APP_TOKEN, not a Replit deployment): a fresh remote install is not open until the first signup."""
    if os.environ.get("STORE_DOMAIN") or os.environ.get("REQUIRE_USER_TOKEN") == "1" or conn.execute("select 1 from users where password_hash is not null limit 1").fetchone():
        return False
    return os.environ.get("DEMO_MODE") == "1" or _local()


def ip_allowed(ip: str, allow: list[str] | None) -> bool:
    """True when there is no list, or `ip` is inside one of its addresses / CIDR ranges. An address that cannot be read is outside every list."""
    if not allow:
        return True
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    a = getattr(a, "ipv4_mapped", None) or a
    return any(a in ipaddress.ip_network(n, strict=False) for n in allow)
