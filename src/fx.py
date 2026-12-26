"""The default quote rate, kept up to date: Bank Negara Malaysia's published middle rate, or one number read from a link the business gives.
Only the default for NEW quotes moves; a quote keeps the rate it was made with. A reading that fails, or jumps, leaves the last rate in place.
The link is treated as hostile (src/outbound.py): https, public addresses only, pinned, no redirects, a small JSON reply. Nothing about the business is sent."""
import json
import time
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import httpx

from . import outbound, tgbots
from .pipeline import MY

BNM = "https://api.bnm.gov.my/public/exchange-rate"
MAX_BYTES, SECONDS, EVERY = 256 * 1024, 10, 3300  # EVERY: seconds between automatic readings
JUMP = Decimal("0.2")  # an automatic reading further than this from the last rate is not used until the owner saves it
SIX = Decimal("0.000001")
_BNM: dict = {}  # {"at": monotonic, "rates": {code: (rate, date)}}: one call serves every business


class FxError(ValueError):
    """The message is a fixed code; the website and the settings answer have the words."""


def fetch(url: str, accept: str = "application/json", body=None, cap: int = MAX_BYTES):
    """The JSON behind a checked address (body: posted to it as JSON). FxError otherwise; never a library message, which can echo the address and a key in it."""
    try:
        host, _, pinned = outbound.check_url(url)
    except ValueError:
        raise FxError("bad_address") from None
    port, end, got = httpx.URL(url).port, time.monotonic() + SECONDS, b""
    sent = {} if body is None else {"json": body}
    try:
        with httpx.Client(timeout=SECONDS, follow_redirects=False, trust_env=False) as c, c.stream(
                "GET" if body is None else "POST", pinned, **sent, headers={"Accept": accept, "Host": f"{host}:{port}" if port else host}, extensions={"sni_hostname": host}) as r:
            if not r.is_success:
                raise FxError("refused")
            for part in r.iter_bytes():
                got += part
                if len(got) > cap:
                    raise FxError("too_big")
                if time.monotonic() > end:
                    raise FxError("unreachable")
    except httpx.HTTPError:
        raise FxError("unreachable") from None
    try:
        return json.loads(got, parse_float=Decimal)
    except (ValueError, RecursionError):
        raise FxError("not_json") from None


def _number(v) -> Decimal | None:
    if isinstance(v, bool) or not isinstance(v, (int, Decimal, str)) or len(str(v)) > 30:
        return None
    try:
        d = Decimal(v)
    except InvalidOperation:
        return None
    return d if d.is_finite() and 0 < d < 10**6 else None


def numbers(obj, at: str = "", depth: int = 0) -> dict[str, Decimal]:
    """Every usable number in the reply by its place, for example {"rates/MYR": 3.19}."""
    out = {}
    if depth < 8 and isinstance(obj, (dict, list)):
        for k, v in obj.items() if isinstance(obj, dict) else enumerate(obj):
            p = f"{at}/{k}" if at else str(k)
            if len(p) <= 200:
                n = _number(v)
                out.update({p: n} if n is not None else numbers(v, p, depth + 1))
    return out


def offer(obj, currency: str, business: str) -> dict:
    """The numbers to choose from, likely ones first, with our guess and whether it needs turning round."""
    found = numbers(obj)
    ends = lambda code: next((p for p in found if p.upper().replace("_", "/").split("/")[-1] in (code, currency + business if code == business else business + currency)), None)
    straight, back = ends(business), ends(currency)
    first = [p for p in (straight, back) if p]
    return {"numbers": [{"field": p, "value": plain(found[p])} for p in [*first, *(p for p in found if p not in first)][:60]],
            "field": straight or back, "flip": not straight and bool(back)}


def plain(v: Decimal | None) -> str | None:
    """A rate in full. The API's usual four decimals would turn the rupiah's 0.000225 into 0.0002."""
    return None if v is None else f"{v.normalize():f}"


def _six(v: Decimal) -> Decimal:
    v = v.quantize(SIX)
    if not 0 < v < 10**6:
        raise FxError("number_missing")
    return v


def from_link(url: str, field: str, flip: bool) -> tuple[Decimal, date]:
    v = numbers(fetch(url)).get(field)
    if v is None:
        raise FxError("number_missing")
    return _six(1 / v if flip else v), datetime.now(MY).date()


def from_bnm(currency: str, business: str) -> tuple[Decimal, date]:
    if business != "MYR":
        raise FxError("not_quoted")
    if not _BNM or time.monotonic() - _BNM["at"] > EVERY:
        try:
            rates = {x["currency_code"]: (Decimal(x["rate"]["middle_rate"]) / x["unit"], date.fromisoformat(x["rate"]["date"]))
                     for x in fetch(BNM, "application/vnd.BNM.API.v1+json")["data"] if x["rate"].get("middle_rate")}
        except (KeyError, TypeError, ValueError, InvalidOperation, ZeroDivisionError) as e:
            raise e if isinstance(e, FxError) else FxError("not_json") from None
        _BNM.update(at=time.monotonic(), rates=rates)
    if currency not in _BNM["rates"]:
        raise FxError("not_quoted")
    rate, on = _BNM["rates"][currency]
    return _six(rate), on


def read(t) -> tuple[Decimal, date]:
    """The rate for a tenants row, by its own choice of source."""
    if t["fx_source"] == "bnm":
        return from_bnm(t["fx_currency"], t["currency"])
    try:
        link = tgbots.decrypt(t["fx_link_enc"])
    except Exception:  # SECRET_KEY changed or missing
        raise FxError("link_unreadable") from None
    return from_link(link, t["fx_field"], t["fx_flip"])


def refresh(conn, tenant_id, force: bool = False) -> int:
    """Bring this business's default rate up to date when it is due. -> 1 when a rate was read."""
    t = conn.execute("""select currency, fx_currency, fx_rate, fx_source, fx_link_enc, fx_field, fx_flip from tenants
                        where id=%s and fx_source <> 'typed' and fx_currency is not null
                          and (%s or fx_checked_at is null or fx_checked_at < now() - make_interval(secs => %s))""", (tenant_id, force, EVERY)).fetchone()
    if not t:
        return 0
    try:
        rate, on = read(t)
        if t["fx_rate"] and abs(rate - t["fx_rate"]) > JUMP * t["fx_rate"]:
            raise FxError("jumped")
    except FxError as e:
        conn.execute("update tenants set fx_checked_at=now(), fx_error=%s where id=%s", (str(e), tenant_id))
        return 0
    conn.execute("update tenants set fx_rate=%s, fx_on=%s, fx_checked_at=now(), fx_error=null where id=%s", (rate, on, tenant_id))
    return 1
