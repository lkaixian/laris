"""Outbound webhooks. A business gives the address, so every request is treated as hostile (SSRF): https only, every address the name resolves to
must be public, the connection goes to the address that was checked (no second DNS answer), and redirects are not followed."""
import hashlib
import hmac
import ipaddress
import json
import socket
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx

LAG = timedelta(seconds=60)   # rows carry their transaction's start time: leave late commits time to appear before moving past them
MAX_FAILURES = 20             # then the hook is left alone until the owner adds it again
BATCH = 50
NAT64 = ipaddress.ip_network("64:ff9b::/96")


def _public(ip: str) -> bool:
    a = ipaddress.ip_address(ip.split("%")[0])
    a = getattr(a, "ipv4_mapped", None) or a
    return a.is_global and not a.is_multicast and not (a.version == 6 and a in NAT64)


def check_url(url: str) -> tuple[str, str, str]:
    """-> (host, ip to connect to, address with the ip in place of the host). ValueError (a sentence for the owner) when the address is not allowed."""
    u = urlsplit(url)
    host, port = u.hostname, u.port
    if u.scheme != "https" or not host or u.username or u.password:
        raise ValueError("the address must start with https:// and carry no user name or password")
    if port not in (None, 443, 8443):
        raise ValueError("only ports 443 and 8443 are allowed")
    try:
        ips = [x[4][0] for x in socket.getaddrinfo(host, port or 443, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):
        raise ValueError("that host name could not be found") from None
    if not ips or not all(_public(ip) for ip in ips):
        raise ValueError("the address must be on the public internet, not a private or local network")
    ip = ips[0]
    netloc = (f"[{ip}]" if ":" in ip else ip) + (f":{port}" if port else "")
    return host, ip, u._replace(netloc=netloc, fragment="").geturl()


def post(url: str, body: bytes, headers: dict) -> None:
    """One checked delivery. Raises on anything but a 2xx answer."""
    host, _, pinned = check_url(url)
    port = urlsplit(url).port
    with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as c:
        with c.stream("POST", pinned, content=body, headers={**headers, "Host": f"{host}:{port}" if port else host},
                      extensions={"sni_hostname": host}) as r:  # status only: the receiver's body is never read into memory
            if not r.is_success:
                raise RuntimeError(f"the receiver answered {r.status_code}")


EVENTS = """
select * from (
  select 'job.created' as event, id, coalesce(title, '') as ref, created_at as at from jobs where tenant_id = %(t)s
  union all select 'enquiry.created', id, channel::text, created_at from enquiries where tenant_id = %(t)s  -- the channel only: never who asked or what they wrote
  union all select 'job.done', id, coalesce(title, ''), done_at from jobs where tenant_id = %(t)s and status = 'done'
  union all select kind || '.issued', id, doc_no, issued_at from deal_docs where tenant_id = %(t)s
  union all select 'payment.recorded', id, coalesce(reference, ''), created_at from payments where tenant_id = %(t)s
  union all select 'delivery.signed', s.deal_doc_id, d.doc_no, s.signed_at from delivery_signatures s join deal_docs d on d.id = s.deal_doc_id where d.tenant_id = %(t)s
) e cross join lateral (select (event || ':' || id) collate "C" as key) k
where (at > %(after)s or (at = %(after)s and key > %(key)s::text)) and at <= %(upto)s order by at, key limit %(n)s
"""


def signed(secret: str, event: dict) -> tuple[bytes, dict]:
    body = json.dumps(event).encode()
    return body, {"Content-Type": "application/json", "X-Laris-Signature": "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}


def deliver(conn, tenant_id, decrypt, send=post) -> int:
    """Send each hook the events it has not had, oldest first; stop at the first failure and try again next pass. -> events delivered."""
    upto, sent = datetime.now(timezone.utc) - LAG, 0
    hooks = conn.execute("select id, url, secret_enc, sent_upto, sent_key from outbound_webhooks where tenant_id=%s and failures < %s for update skip locked",
                         (tenant_id, MAX_FAILURES)).fetchall()
    for h in hooks:
        done, last, error = h["sent_upto"], h["sent_key"], None
        try:
            key = decrypt(h["secret_enc"])
            for e in conn.execute(EVENTS, {"t": tenant_id, "after": done, "key": last, "upto": upto, "n": BATCH}).fetchall():
                send(h["url"], *signed(key, {"event": e["event"], "id": str(e["id"]), "ref": e["ref"], "at": e["at"].isoformat()}))
                done, last, sent = e["at"], e["key"], sent + 1
        except Exception as ex:
            error = str(ex)[:200] if isinstance(ex, (ValueError, RuntimeError)) else type(ex).__name__  # never a library message: it can echo the address
        conn.execute("update outbound_webhooks set sent_upto=%s, sent_key=%s, failures=case when %s::text is null then 0 else failures + 1 end, last_error=%s where id=%s",
                     (done, last, error, error, h["id"]))
    return sent
