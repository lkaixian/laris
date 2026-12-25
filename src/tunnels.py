"""A business's own server behind our front door: <name>.<STORE_DOMAIN> leads through a Cloudflare Tunnel straight to that computer, never through this one.
Each own server gets a tunnel of its own, made here with our Cloudflare account and handed over against its licence key (src/api/cloud.py).
The tunnel is a "local" one: where it leads is set on the business's computer (enterprise/win.py, docker-compose.yml), not here.
Needs STORE_DOMAIN, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_ZONE_ID and CLOUDFLARE_API_TOKEN (Account: Cloudflare Tunnel Edit; Zone: DNS Edit). docs/STORES.md."""
import logging
import os
import secrets

import httpx
import psycopg

from . import db, stores
from .errors import ApiError

log = logging.getLogger("laris")
API = "https://api.cloudflare.com/client/v4"
AWAY = ApiError(502, "address_service", "The address could not be set up just now. Try again in a few minutes.")
LOCK = 7412340004


def on() -> bool:
    return bool(stores.domain()) and all(os.environ.get(k) for k in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_ZONE_ID", "CLOUDFLARE_API_TOKEN"))


def _call(method: str, path: str, **kw):
    path = path.replace("{a}", f"/accounts/{os.environ['CLOUDFLARE_ACCOUNT_ID']}/cfd_tunnel").replace("{z}", f"/zones/{os.environ['CLOUDFLARE_ZONE_ID']}/dns_records")
    try:
        res = httpx.request(method, API + path, headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN']}"}, timeout=20, **kw)
        body = res.json()
    except (httpx.HTTPError, ValueError) as e:
        log.error("tunnels: no answer from Cloudflare (%s)", type(e).__name__)
        raise AWAY from None
    if res.status_code >= 400 or not body.get("success"):
        log.error("tunnels: Cloudflare refused %s (%s %s)", method, res.status_code, [x.get("code") for x in body.get("errors") or []][:3])
        raise AWAY
    return body["result"]


def mine(lid) -> dict | None:
    with db.tx("owner", "system:tunnels", tenant=db.ALL_TENANTS, main=True) as c:
        return c.execute("select id, slug, name, tunnel_id from stores where place = 'away' and licence_id = %s", (lid,)).fetchone()


def _away(tunnel: str | None, host: str) -> None:
    for r in _call("GET", "{z}", params={"name": host, "type": "CNAME"}):
        if tunnel and r["content"] == f"{tunnel}.cfargotunnel.com":  # never a record that belongs to something else
            _call("DELETE", "{z}/" + r["id"])
    if tunnel:
        _call("DELETE", "{a}/" + tunnel + "/connections")
        _call("DELETE", "{a}/" + tunnel)


def give(lid, slug: str, name: str) -> dict:
    """The address and the tunnel's token for this licence. Asking again with the same name gives the same ones."""
    if not stores.SLUG.fullmatch(slug) or slug in stores.TAKEN:
        raise ApiError(422, "bad_address", "Use 3 to 40 small letters, digits and dashes for the address.")
    host = f"{slug}.{stores.domain()}"
    with db.tx("owner", "system:tunnels", tenant=db.ALL_TENANTS, main=True) as c:
        c.execute("select pg_advisory_xact_lock(%s)", (LOCK,))  # one at a time: the same licence asking twice must not make two tunnels
        row = c.execute("select id, slug, tunnel_id from stores where place = 'away' and licence_id = %s", (lid,)).fetchone()
        if row and row["slug"] != slug:
            raise ApiError(409, "has_address", f"This licence already has the address {row['slug']}. Give that one back first.")
        if not row:
            sid = secrets.token_hex(6)
            try:
                with c.transaction():
                    c.execute("insert into stores(id, slug, name, place, licence_id) values (%s,%s,%s,'away',%s)", (sid, slug, (name.strip() or slug)[:200], lid))
            except psycopg.errors.UniqueViolation:
                raise ApiError(409, "address_taken", "That address is taken.") from None
            tunnel = _call("POST", "{a}", json={"name": f"laris-{sid}", "config_src": "local"})["id"]
            try:
                _call("POST", "{z}", json={"type": "CNAME", "name": host, "content": f"{tunnel}.cfargotunnel.com", "proxied": True})
                c.execute("update stores set tunnel_id = %s where id = %s", (tunnel, sid))
            except Exception:
                try:
                    _away(tunnel, host)
                except ApiError:
                    log.error("tunnels: tunnel laris-%s is left over at Cloudflare", sid)
                raise
            row = {"slug": slug, "tunnel_id": tunnel}
        token = _call("GET", "{a}/" + row["tunnel_id"] + "/token")
    stores._found.pop(slug, None)
    return {"address": host, "token": token}


def take_back(lid) -> bool:
    """The address stops working and its name is free again."""
    with db.tx("owner", "system:tunnels", tenant=db.ALL_TENANTS, main=True) as c:
        c.execute("select pg_advisory_xact_lock(%s)", (LOCK,))
        row = c.execute("select id, slug, tunnel_id from stores where place = 'away' and licence_id = %s", (lid,)).fetchone()
        if not row:
            return False
        _away(row["tunnel_id"], f"{row['slug']}.{stores.domain()}")
        c.execute("delete from stores where id = %s", (row["id"],))
    stores._found.pop(row["slug"], None)
    return True
