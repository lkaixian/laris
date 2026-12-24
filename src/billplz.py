"""Billplz, the Malaysian payment page (FPX online banking, cards, e-wallets): the only module that talks to it. Docs: https://support.billplz.com/api
Two users: a business collecting deposits into its OWN Billplz account (src/api/deposits.py) and LARIS billing its plans (src/api/billing.py).
A payment is believed only when its X Signature matches or when Billplz itself is asked for the bill; the browser's return page proves nothing."""
import hashlib
import hmac
import logging
import re

import httpx

from . import contact_import
from .errors import ApiError

log = logging.getLogger("laris")
KEY = re.compile(r"[A-Za-z0-9_-]{10,200}")
MAX_BODY = 20_000


def call(conf: dict, method: str, path: str, **kw) -> dict:
    """conf: {"secret", "sandbox"}. Raises ApiError with a plain reason; the reply's body is never logged, it can echo the customer."""
    try:
        resp = httpx.request(method, f"https://www.billplz{'-sandbox' if conf['sandbox'] else ''}.com/api{path}", auth=(conf["secret"], ""), timeout=15, **kw)
    except httpx.HTTPError as e:
        log.warning("billplz failed: %s", type(e).__name__)
        raise ApiError(502, "billplz_unreachable", "Billplz could not be reached. Try again in a minute.") from None
    if resp.status_code in (401, 403):
        raise ApiError(422, "billplz_rejected", "Billplz refused the API key. Check the key, and whether it is a sandbox or a live key.")
    if resp.status_code == 429:
        raise ApiError(429, "billplz_busy", "Billplz asks us to wait. Try again in five minutes.")
    if resp.status_code >= 400:
        log.warning("billplz %s: HTTP %s", method, resp.status_code)
        raise ApiError(502, "billplz_error", "Billplz could not do that. Try again in a minute.")
    try:
        return resp.json()
    except ValueError:
        raise ApiError(502, "billplz_error", "Billplz could not do that. Try again in a minute.") from None


def new_collection(conf: dict, title: str) -> str:
    return call(conf, "POST", "/v4/collections", data={"title": title[:50]})["id"]


def new_bill(conf: dict, *, sen: int, name: str, contact: str | None, fallback_email: str | None, about: str, callback: str, back: str, due=None, ref: str = "") -> dict:
    """A bill -> {"id", "url", ...}. Billplz wants an e-mail or a mobile number: the payer's own when we hold one, else fallback_email."""
    who = payer(contact) or ({"email": fallback_email} if fallback_email else None)
    if not who:
        raise ApiError(422, "payer_contact_needed", "Billplz needs an email or phone number for the payer. Add one to the customer, or a verified email to your own account.")
    return call(conf, "POST", "/v3/bills", data={"collection_id": conf["collection"], **who, "name": name[:255] or "Customer", "amount": sen, "description": about[:200],
                                                "callback_url": callback, "redirect_url": back, **({"due_at": str(due)} if due else {}),
                                                **({"reference_1_label": "Reference", "reference_1": ref[:120]} if ref else {})})


def get_bill(conf: dict, bill_id: str) -> dict:
    return call(conf, "GET", f"/v3/bills/{bill_id}")


def drop_bill(conf: dict, bill_id: str) -> None:
    """Take back an unpaid bill so it cannot be paid by mistake. Best effort: Billplz refuses when it was just paid, and that payment still reaches us."""
    try:
        call(conf, "DELETE", f"/v3/bills/{bill_id}")
    except ApiError as e:
        log.warning("billplz bill not taken back: %s", e.code)


def payer(contact: str | None) -> dict | None:
    c = (contact or "").strip()
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", c):
        return {"email": c}
    if not c or c.startswith("tg:"):
        return None
    digits = re.sub(r"\D", "", contact_import.phone(c) or "")
    return {"mobile": f"+{digits}"} if re.fullmatch(r"60\d{8,10}", digits) else None


def signed(pairs: dict, key: str) -> bool:
    """X Signature: every key+value except the signature itself, sorted without regard to case, joined with "|", HMAC-SHA256 with the X Signature key."""
    source = "|".join(sorted((f"{k}{v}" for k, v in pairs.items() if k != "x_signature"), key=str.lower))
    return hmac.compare_digest(hmac.new(key.encode(), source.encode(), hashlib.sha256).hexdigest().encode(), str(pairs.get("x_signature", "")).encode())


def paid_sen(bill: dict) -> int | None:
    """The amount received when the bill (from the API, or a verified callback where everything is text) is paid, else None."""
    if str(bill.get("paid")).lower() != "true":
        return None
    try:
        return int(bill.get("paid_amount") or bill.get("amount"))
    except (TypeError, ValueError):
        return None
