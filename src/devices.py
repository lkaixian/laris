"""Only devices the owner approved. With the switch on, the right password (and second step) is not enough: the browser, LARIS Desktop or phone has to be one an
owner said yes to. auth.new_session asks here, and every way of signing in goes through it.

Why not the network card's MAC address: a website never sees it, it does not cross a router, and anybody can set another one. Each device gets a secret instead:
a browser keeps it in a cookie no script can read, LARIS Desktop keeps it encrypted and sends it as X-Laris-Device, the phone app has its paired key already.
We keep only the SHA-256.

The way back in when every approved device is gone: the link in the owner's email; on an own server also `laris devices`, and the server's own computer, which is
always allowed. API keys and AI tools are not sign-ins: they have their own on and off."""
import os
import re
import secrets

from . import auth, db, mailer, stores
from .errors import ApiError

COOKIE, HEADER, AGE = "laris_device", "x-laris-device", 400 * 86400  # browsers keep a cookie for 400 days at most; every sign-in starts that again
WAITING = 20  # devices waiting for an answer per business: each took a right password, and the oldest drops off
LINK_DAYS = 7
_PROXY = ("x-forwarded-for", "x-forwarded-host", "forwarded", "x-real-ip", "cf-connecting-ip", "cf-ray")


def https(request) -> bool:
    p = request.url.scheme
    if os.environ.get("TRUST_PROXY") == "1":
        p = request.headers.get("x-forwarded-proto", p).split(",")[-1].strip().lower()
    return p == "https"


def cookie_name(request) -> str:
    return "__Host-" + COOKIE if https(request) else COOKIE  # __Host-: no other address of the same domain can set it


def _key(request) -> str | None:
    k = request.headers.get(HEADER) or request.cookies.get(cookie_name(request)) or ""
    return k if re.fullmatch(r"[\w-]{43}", k) else None


def browser(request) -> str | None:
    """The hash that says which browser this is, so that several signed-in tabs count as one device. None for a program or a phone, which has one sign-in anyway."""
    if request is None or HEADER in request.headers or not request.headers.get("user-agent", "").startswith("Mozilla/"):
        return None
    key = getattr(request.state, "device_key", None) or _key(request) or secrets.token_urlsafe(32)
    request.state.device_key = key
    return auth.token_hash(key)


def _give(request, key: str) -> dict:
    """The device's secret, to keep: a cookie for a browser (set by app.py on the way out), in the answer for a program that asked with the header."""
    if HEADER in request.headers:
        return {"device_key": key}
    request.state.device_key = key
    return {}


def main_computer(request) -> bool:
    """The own server's own computer, opened there as http://127.0.0.1. A tunnel or proxy also connects from this address, but says so in its headers."""
    from .own import own  # local: it imports db
    return (own() and bool(request.client) and request.client.host in ("127.0.0.1", "::1") and request.url.hostname in ("127.0.0.1", "localhost", "::1")
            and not any(h in request.headers for h in _PROXY))


def check(c, user_id, request, phone=None):
    """The approved device this sign-in comes from, None when any device will do. Else 403, with the device noted down for the owner."""
    t = c.execute("select t.id, t.devices_only, coalesce(t.display_name, t.name) as business, u.name from users u join tenants t on t.id = u.tenant_id where u.id=%s", (user_id,)).fetchone()
    if not t["devices_only"] or request is None or main_computer(request):
        return None
    key = None if phone else _key(request)
    d = c.execute("select id, status from known_devices where tenant_id=%s and (app_device_id=%s or secret_sha256=%s)", (t["id"], phone, key and auth.token_hash(key))).fetchone()
    if d and d["status"] == "approved":
        c.execute("update known_devices set last_used_at=now(), ip=%s where id=%s", (auth.client_ip(request)[:60], d["id"]))
        if not phone:
            _give(request, key)
        return d["id"]
    tell = []
    if not d:
        key, link = key or secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        c.execute("""delete from known_devices where tenant_id=%(t)s and status='waiting' and (created_at < now() - interval '30 days'
                     or id not in (select id from known_devices where tenant_id=%(t)s and status='waiting' order by created_at desc limit %(n)s))""", {"t": t["id"], "n": WAITING - 1})
        c.execute("insert into known_devices(tenant_id, user_id, secret_sha256, app_device_id, agent, ip, mail_sha256) values (%s,%s,%s,%s,%s,%s,%s)",
                  (t["id"], user_id, None if phone else auth.token_hash(key), phone, request.headers.get("user-agent", "")[:200], auth.client_ip(request)[:60], auth.token_hash(link)))
        if mailer.enabled() and mailer.base_url():
            tell = [(o["email"], mailer.device_mail(t["name"], t["business"], f"{mailer.base_url()}/#/device/{link}", o["language"]))
                    for o in c.execute("select email, language from users where tenant_id=%s and role='owner' and active and email_verified_at is not null", (t["id"],)).fetchall()]
    c.commit()  # the error below undoes the rest of this transaction; the waiting device has to stay
    if tell:
        stores.thread(_tell, request.app, tell)
    more = {} if phone else _give(request, key)
    if d and d["status"] == "refused":
        raise ApiError(403, "device_refused", "The owner refused this device. Ask them to change that in LARIS: Settings, Approved devices.", **more)
    raise ApiError(403, "device_waiting", "The password is right, but this device is new here. The owner approves it in LARIS (Settings, Approved devices) or from the email they got. Then sign in again.", **more)


def _tell(app, mails):
    for to, mail in mails:
        app.state.svc.mail(to, *mail, category="security")


def switch(c, tenant_id, user_id, on: bool, request=None, token_sha256: str = "") -> dict:
    """On: the device in use and the owner's own phones are approved, everybody else is signed out and has to be let in. Off: any device again, the list stays."""
    c.execute("update tenants set devices_only=%s where id=%s", (on, tenant_id))
    if not on:
        return {}
    c.execute("""insert into known_devices(tenant_id, user_id, app_device_id, agent, status, decided_by, decided_at)
                 select tenant_id, user_id, id, name, 'approved', 'the owner', now() from app_devices where user_id=%s
                 on conflict (app_device_id) do update set status='approved', decided_at=now(), mail_sha256=null""", (user_id,))
    c.execute("update sessions s set known_device_id=k.id from known_devices k where k.app_device_id=s.device_id and k.tenant_id=%s and k.status='approved'", (tenant_id,))
    more = {}
    if not c.execute("select 1 from sessions where token_sha256=%s and known_device_id is not null", (token_sha256,)).fetchone():
        key = _key(request) or secrets.token_urlsafe(32)
        did = c.execute("""insert into known_devices(tenant_id, user_id, secret_sha256, agent, ip, status, decided_by, decided_at, last_used_at) values (%s,%s,%s,%s,%s,'approved','the owner',now(),now())
                           on conflict (tenant_id, secret_sha256) do update set status='approved', decided_at=now(), last_used_at=now(), mail_sha256=null returning id""",
                        (tenant_id, user_id, auth.token_hash(key), request.headers.get("user-agent", "")[:200], auth.client_ip(request)[:60])).fetchone()["id"]
        c.execute("update sessions set known_device_id=%s where token_sha256=%s", (did, token_sha256))
        more = _give(request, key)
    c.execute("""delete from sessions where user_id in (select id from users where tenant_id=%(t)s)
                 and (known_device_id is null or known_device_id not in (select id from known_devices where tenant_id=%(t)s and status='approved'))""", {"t": tenant_id})
    return more


def decide(c, did, yes: bool, by: str) -> bool:
    """by: a person's name, or "email" or "server"."""
    if not c.execute("update known_devices set status=%s, decided_by=%s, decided_at=now(), mail_sha256=null where id=%s returning id", ("approved" if yes else "refused", by[:200], did)).fetchone():
        return False
    if not yes:
        c.execute("delete from sessions where known_device_id=%s", (did,))
    return True


def listed(c, tenant_id) -> list[dict]:
    return c.execute("""select k.id, k.status, coalesce(u.name, '') as person, coalesce(a.model, a.name, k.agent, '') as device, k.app_device_id is not null as phone, k.ip, k.created_at,
                        k.last_used_at, k.decided_by from known_devices k left join users u on u.id=k.user_id left join app_devices a on a.id=k.app_device_id
                        where k.tenant_id=%s order by k.status <> 'waiting', k.status, k.created_at desc""", (tenant_id,)).fetchall()


def audit(c, tenant_id, actor: str, event: str):
    c.execute("insert into audit_log(tenant_id,actor,entity,entity_id,event) values (%s,%s,'tenants',%s,%s)", (tenant_id, actor, tenant_id, event))


def by_link(token: str, answer: bool | None) -> dict:
    """The owner's email: what asks, and with an answer, the answer. The link is spent by it."""
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        d = c.execute("""select k.id, k.tenant_id, k.agent as device, k.app_device_id is not null as phone, k.ip, k.created_at, u.name as person, coalesce(t.display_name, t.name) as business
                         from known_devices k join tenants t on t.id=k.tenant_id left join users u on u.id=k.user_id
                         where k.mail_sha256=%s and k.status='waiting' and k.created_at > now() - %s * interval '1 day' for update of k""", (auth.token_hash(token), LINK_DAYS)).fetchone()
        if not d:
            raise ApiError(404, "not_found", "This link was used already or is too old. Open LARIS, Settings, Approved devices.")
        if answer is not None:
            decide(c, d["id"], answer, "email")
            audit(c, d["tenant_id"], "email link", "device approved" if answer else "device refused")
    return {**{k: d[k] for k in ("device", "phone", "ip", "person", "business")}, "created_at": d["created_at"].isoformat(), "status": "waiting" if answer is None else "approved" if answer else "refused"}
