"""A business's own WhatsApp Business account (owner only). Two ways in:
- through LARIS (we are Meta's Tech Provider): Meta's own window (web/whatsapp.html) asks the owner, and gives a code that only our app can turn into a token;
- with an app of the business's own at Meta: its number, access token and app secret typed in. The only way on an own server.
Encrypted at rest like the Telegram tokens; no response, audit row or log line carries the token or the secret."""
import hashlib
import hmac
import logging
import os
import secrets

import httpx
import psycopg
from fastapi import APIRouter, Request
from pydantic import BaseModel

from .. import db, mailer, probe, tgbots
from ..channels import whatsapp
from ..errors import ApiError
from .deps import Ctx, Depends, audit, read_ctx, reply, require_owner, svc, write_ctx

log = logging.getLogger("laris")
r = APIRouter(prefix="/api")


class Account(BaseModel, extra="forbid"):
    phone_number_id: str
    token: str
    app_secret: str


class Signup(BaseModel, extra="forbid"):
    code: str
    waba_id: str
    phone_number_id: str | None = None  # Meta leaves it out for a number that stays in the WhatsApp Business app


def ours() -> dict | None:
    """Our app at Meta, when all of it is set and Meta can reach us. Both ids are public: Meta's window needs them in the browser."""
    v = {k: os.environ.get(k, "").strip() for k in ("WHATSAPP_APP_ID", "WHATSAPP_SIGNUP_CONFIG_ID", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN")}
    app, conf = v["WHATSAPP_APP_ID"], v["WHATSAPP_SIGNUP_CONFIG_ID"]
    ok = all(v.values()) and all(x.isascii() and x.isdigit() for x in (app, conf)) and (mailer.base_url() or "").startswith("https://")
    return {"app_id": app, "config_id": conf} if ok else None


def view(ctx: Ctx) -> dict:
    return _view(ctx) | {"signup": bool(ours())}


def _view(ctx: Ctx) -> dict:
    row = ctx.conn.execute("select phone_number_id, number, name, hook_key, verify_enc, token_enc, waba_id, heard_at from tenant_whatsapp where tenant_id=%s", (ctx.tenant_id,)).fetchone()
    base = mailer.base_url() or ""  # none yet on a new server of a customer's own
    base = base if base.startswith("https://") else ""  # Meta calls nothing else
    if not row:
        return {"connected": False, "can_receive": bool(base)}
    try:
        verify = tgbots.decrypt(row["token_enc"] if row["waba_id"] else row["verify_enc"])
    except Exception:  # noqa: BLE001  SECRET_KEY changed: it cannot be used until it is connected again
        verify = None
    if row["waba_id"]:
        return {"connected": True, "ours": True, "can_receive": bool(base), "readable": verify is not None, "phone_number_id": row["phone_number_id"], "number": row["number"], "name": row["name"], "heard_at": row["heard_at"]}
    return {"connected": True, "can_receive": bool(base), "readable": verify is not None, "phone_number_id": row["phone_number_id"], "number": row["number"],
            "name": row["name"], "heard_at": row["heard_at"], "callback": f"{base}/webhooks/whatsapp/b/{row['hook_key']}" if base else None, "verify_token": verify}


def _ask(http, number: str, token: str, secret: str | None) -> httpx.Response:
    q = {"fields": "display_phone_number,verified_name"}
    if secret:  # Meta refuses a proof made with another app's secret, so a wrong one is found now and not at the first message
        q["appsecret_proof"] = hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()
    try:
        r = (http or httpx.Client(timeout=20)).get(f"{whatsapp.GRAPH}/{number}", params=q, headers={"Authorization": f"Bearer {token}"})
    except (httpx.HTTPError, OSError):
        raise ApiError(503, "whatsapp_unreachable", "WhatsApp could not be reached. Try again in a minute.") from None
    if r.status_code >= 500:
        raise ApiError(503, "whatsapp_unreachable", "WhatsApp could not be reached. Try again in a minute.")
    return r


def connect(ctx: Ctx, a: Account, http) -> dict:
    number, token, secret = a.phone_number_id.strip(), a.token.strip(), a.app_secret.strip()
    if not (number.isascii() and number.isdigit() and 5 <= len(number) <= 32):
        raise ApiError(422, "bad_number", "The phone number ID has digits only. It is on the WhatsApp page of your app at Meta, under the phone number itself.")
    if not (token.isascii() and token.isalnum() and 20 <= len(token) <= 1000):
        raise ApiError(422, "bad_token", "That does not look like an access token. Copy the whole token from Meta.")
    if not (len(secret) == 32 and secret.isascii() and secret.isalnum()):
        raise ApiError(422, "bad_secret", "The app secret has 32 letters and digits. It is in your app at Meta, under App settings, Basic.")
    verify, key = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
    kept = [tgbots.encrypt(x) for x in (token, secret, verify)]  # 422 without a SECRET_KEY, before anything is sent
    got = _ask(http, number, token, secret)
    if got.status_code >= 400:
        if _ask(http, number, token, None).status_code < 400:
            raise ApiError(422, "bad_secret", "The access token works, but the app secret belongs to another app. Copy it from App settings, Basic, of the same app.")
        raise ApiError(422, "bad_token", "WhatsApp does not accept this access token for this phone number ID. Check both on the WhatsApp page of your app at Meta.")
    _leave(ctx, http)
    _keep(ctx, number, got.json(), kept[0], key, kept[1], kept[2], None)
    return view(ctx)


def _keep(ctx: Ctx, number: str, me: dict, token: str, key, secret, verify, waba) -> None:
    try:
        with ctx.conn.transaction():
            ctx.conn.execute("update tenants set wa_phone_number_id=%s where id=%s", (number, ctx.tenant_id))
            ctx.conn.execute("""insert into tenant_whatsapp(tenant_id,phone_number_id,number,name,hook_key,token_enc,secret_enc,verify_enc,waba_id,connected_by)
                                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) on conflict (tenant_id) do update set phone_number_id=excluded.phone_number_id, number=excluded.number,
                                  name=excluded.name, token_enc=excluded.token_enc, secret_enc=excluded.secret_enc, waba_id=excluded.waba_id, connected_by=excluded.connected_by,
                                  hook_key=case when excluded.waba_id is null then coalesce(tenant_whatsapp.hook_key, excluded.hook_key) end,
                                  verify_enc=case when excluded.waba_id is null then coalesce(tenant_whatsapp.verify_enc, excluded.verify_enc) end""",  # the address typed at Meta stays
                             (ctx.tenant_id, number, str(me.get("display_phone_number") or number)[:40], str(me.get("verified_name") or "")[:200] or None, key, token, secret, verify, waba, ctx.user_id))
    except psycopg.errors.UniqueViolation:  # never say whose
        raise ApiError(409, "number_in_use", "That WhatsApp number is already connected to a business.") from None
    probe.forget(ctx.tenant_id, "whatsapp")
    audit(ctx, "tenants", ctx.tenant_id, "whatsapp account connected", None, {"phone_number_id": number, "through": "laris" if waba else "own app"})


def _meta(http, method: str, path: str, token: str | None = None, **kw) -> tuple[int, dict]:
    try:
        r = (http or httpx.Client(timeout=20)).request(method, f"{whatsapp.GRAPH}/{path}", headers={"Authorization": f"Bearer {token}"} if token else {}, **kw)
        got = r.json()
    except (httpx.HTTPError, OSError, ValueError):
        raise ApiError(503, "whatsapp_unreachable", "WhatsApp could not be reached. Try again in a minute.") from None
    got = got if isinstance(got, dict) else {}
    if r.status_code >= 400:  # Meta's code only: its text can repeat what was sent
        e = got.get("error")
        log.warning("whatsapp signup: %s %s -> %s, code %s", method, path.rpartition("/")[2], r.status_code, e.get("code") if isinstance(e, dict) else "-")
    return r.status_code, got


def _others(ctx: Ctx, waba: str) -> bool:
    """Whether another business in LARIS uses the same account at Meta (one owner, two shops). Only a yes or no leaves here."""
    ctx.conn.execute("select set_config('laris.tenant', %s, true)", (db.ALL_TENANTS,))
    try:
        return bool(ctx.conn.execute("select 1 from tenant_whatsapp where waba_id=%s and tenant_id<>%s limit 1", (waba, ctx.tenant_id)).fetchone())
    finally:
        ctx.conn.execute("select set_config('laris.tenant', %s, true)", (str(ctx.tenant_id),))


def _leave(ctx: Ctx, http, but: str | None = None) -> None:
    """Tell Meta to send us nothing more from the account connected through us until now. When that fails, its messages are dropped here all the same."""
    old = ctx.conn.execute("select waba_id, token_enc from tenant_whatsapp where tenant_id=%s and waba_id is not null", (ctx.tenant_id,)).fetchone()
    if not old or old["waba_id"] == but or _others(ctx, old["waba_id"]):
        return
    try:
        _meta(http, "DELETE", f"{old['waba_id']}/subscribed_apps", tgbots.decrypt(old["token_enc"]))
    except Exception as e:  # noqa: BLE001  never in the way of disconnecting
        log.warning("whatsapp unsubscribe failed: %s", type(e).__name__)


def signup(ctx: Ctx, a: Signup, http) -> dict:
    app = ours()
    if not app:
        raise ApiError(409, "signup_off", "Connecting WhatsApp through LARIS is not switched on for this server.")
    failed = ApiError(422, "signup_failed", "WhatsApp did not finish the connection. Press the button and go through Meta's window once more.")
    code, waba, want = a.code.strip(), a.waba_id.strip(), (a.phone_number_id or "").strip()
    if not (code.isascii() and code.isprintable() and 10 <= len(code) <= 2000) or not all(x.isascii() and x.isdigit() and 5 <= len(x) <= 32 for x in (waba, want or waba)):
        raise failed
    tgbots.encrypt("x")  # 422 without a SECRET_KEY, before the code is used up
    st, got = _meta(http, "GET", "oauth/access_token", params={"client_id": app["app_id"], "client_secret": os.environ["WHATSAPP_APP_SECRET"].strip(), "code": code})
    token = got.get("access_token")
    if st >= 400 or not isinstance(token, str) or not token:
        raise failed
    # the two ids came through the browser: only what this token itself can see at Meta counts
    st, got = _meta(http, "GET", f"{waba}/phone_numbers", token, params={"fields": "id,display_phone_number,verified_name,status,platform_type,is_on_biz_app", "limit": 100})
    if st >= 400:
        raise failed
    all_ = [n for n in got.get("data") or [] if str(n.get("id", "")).isdigit()]
    fits = [n for n in all_ if n["id"] == want] if want else [n for n in all_ if n.get("is_on_biz_app")] or all_
    if len(fits) != 1:
        raise ApiError(422, "which_number", "This WhatsApp Business account has no number yet, or several. Go through Meta's window once more and choose one number.") if not want else failed
    n = fits[0]
    _leave(ctx, http, but=waba)
    _keep(ctx, n["id"], n, tgbots.encrypt(token), None, None, None, waba)  # a number of another business stops here, before Meta is told anything; an error below takes it back
    if not n.get("is_on_biz_app") and not (n.get("status") == "CONNECTED" and n.get("platform_type") == "CLOUD_API"):
        pin = int(hmac.new(os.environ["SECRET_KEY"].encode(), f"whatsapp-pin:{n['id']}".encode(), hashlib.sha256).hexdigest(), 16) % 10**6
        st, got = _meta(http, "POST", f"{n['id']}/register", token, json={"messaging_product": "whatsapp", "pin": f"{pin:06d}"})
        if st >= 400:
            if (got.get("error") or {}).get("code") in (133005, 136025):
                raise ApiError(422, "two_step", "This number has two-step verification from before. Turn it off in WhatsApp Manager at Meta (Phone numbers, the number, Two-step verification), then connect again.")
            raise failed
    if _meta(http, "POST", f"{waba}/subscribed_apps", token)[0] >= 400:
        raise failed
    return view(ctx)


def disconnect(ctx: Ctx, http=None) -> dict:
    _leave(ctx, http)
    if old := ctx.conn.execute("delete from tenant_whatsapp where tenant_id=%s returning phone_number_id", (ctx.tenant_id,)).fetchone():
        ctx.conn.execute("update tenants set wa_phone_number_id=null where id=%s and wa_phone_number_id=%s", (ctx.tenant_id, old["phone_number_id"]))
        probe.forget(ctx.tenant_id, "whatsapp")
        audit(ctx, "tenants", ctx.tenant_id, "whatsapp account disconnected", {"phone_number_id": old["phone_number_id"]}, None)
    return view(ctx)


@r.get("/settings/whatsapp")
def get_whatsapp(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, view(ctx))


@r.post("/settings/whatsapp/connect")
def connect_whatsapp(body: Account, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return reply(ctx, connect(ctx, body, svc(request).http))


@r.get("/whatsapp-signup")
def signup_ids():
    """For web/whatsapp.html, which holds no session: the two public ids of our app at Meta."""
    return ours() or {}


@r.post("/settings/whatsapp/signup")
def signup_whatsapp(body: Signup, request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return reply(ctx, signup(ctx, body, svc(request).http))


@r.post("/settings/whatsapp/disconnect")
def disconnect_whatsapp(request: Request, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    return reply(ctx, disconnect(ctx, svc(request).http))
