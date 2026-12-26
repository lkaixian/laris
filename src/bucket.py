"""The online storage behind LARIS Cloud backups (src/api/cloud.py): any S3-compatible bucket, for example Cloudflare R2. Off until all four CLOUD_BACKUP_ settings are there.
Files never pass through LARIS: an own server gets a link that is good for a few minutes and for one file of one size, and talks to the storage itself. What it stores there is encrypted
with a key only its owner has. The links are signed as AWS describes it (Signature Version 4, query parameters)."""
import hashlib
import hmac
import os
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import httpx

from .errors import ApiError

MINUTES = 15


def _env(k: str) -> str:
    return os.environ.get(f"CLOUD_BACKUP_{k}", "").strip()


def on() -> bool:
    return all(_env(k) for k in ("ENDPOINT", "BUCKET", "KEY_ID", "SECRET"))


def limit() -> int:
    """How much one customer may keep, for nothing."""
    return int(float(_env("GB") or 1) * 1024 ** 3)


def sign(method: str, url: str, key_id: str, secret: str, region: str, now: datetime, expires: int, query: dict | None = None, headers: dict | None = None) -> str:
    host, path = urlsplit(url).netloc, quote(urlsplit(url).path)
    headers = {"host": host, **(headers or {})}
    names, day = ";".join(sorted(headers)), now.strftime("%Y%m%d")
    scope = f"{day}/{region}/s3/aws4_request"
    q = {**(query or {}), "X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": f"{key_id}/{scope}", "X-Amz-Date": now.strftime("%Y%m%dT%H%M%SZ"), "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": names}
    line = "&".join(f"{quote(k, safe='')}={quote(v, safe='')}" for k, v in sorted(q.items()))
    asked = "\n".join((method, path, line, *(f"{k}:{headers[k]}" for k in sorted(headers)), "", names, "UNSIGNED-PAYLOAD"))
    text = "\n".join(("AWS4-HMAC-SHA256", q["X-Amz-Date"], scope, hashlib.sha256(asked.encode()).hexdigest()))
    k = b"AWS4" + secret.encode()
    for part in (day, region, "s3", "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return f"{url.split('?')[0]}?{line}&X-Amz-Signature={hmac.new(k, text.encode(), hashlib.sha256).hexdigest()}"


def link(method: str, name: str = "", query: dict | None = None, size: int | None = None) -> str:
    """For an upload the size is part of the signature: the storage refuses a file of any other size."""
    return sign(method, f"{_env('ENDPOINT').rstrip('/')}/{_env('BUCKET')}" + (f"/{name}" if name else ""), _env("KEY_ID"), _env("SECRET"), _env("REGION") or "auto", datetime.now(timezone.utc), MINUTES * 60,
                query, {"content-length": str(size)} if size is not None else None)


def _ask(method: str, url: str) -> bytes:
    try:
        r = httpx.request(method, url, timeout=30)
        r.raise_for_status()
        return r.content
    except httpx.HTTPError:
        raise ApiError(502, "storage_unavailable", "The storage of LARIS Cloud did not answer. Try again later.") from None  # its own words could name our account


def files(folder: str) -> dict[str, int]:
    out, more = {}, ""
    while True:
        x = ElementTree.fromstring(_ask("GET", link("GET", query={"list-type": "2", "prefix": f"{folder}/", **({"continuation-token": more} if more else {})})))
        ns = x.tag.partition("}")[0] + "}" if x.tag.startswith("{") else ""
        out |= {c.findtext(f"{ns}Key")[len(folder) + 1:]: int(c.findtext(f"{ns}Size")) for c in x.findall(f"{ns}Contents")}
        more = x.findtext(f"{ns}NextContinuationToken") or ""
        if not more:
            return out


def delete(name: str) -> None:
    _ask("DELETE", link("DELETE", name))
