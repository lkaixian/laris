import base64
import hashlib
import json
import logging
import os
import re
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

from urllib.parse import quote, urlsplit
from uuid import uuid4

import psycopg
from fastapi import BackgroundTasks, FastAPI, Form, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from . import logsetup

logsetup.setup()  # before the modules below log anything

from . import ai_services, auth, db, devices, download_notify, homepage, mailer, own, page_words, pipeline, scheduler, version, stores, statuspage, privacypage, programterms, sitepage, downloadpage, tgpoll, two_step_reset, watch
from .api import cloud as cloud_routes, installer
from .api import plan_finder
from .api import closing
from .api import features as feature_routes
from .api import push as push_routes
from .api import contact_import as contact_import_routes
from .api import funnel as funnel_routes
from .api import telegram_app, accept, account, ai_activity, ai_commands, ai_connect, app_auth, devices as device_routes, billing, ai_guide, assistant, audit, auth_routes, catalog, chain, cohorts, deals, gov, channel_settings, contacts, delivery, google_auth, import_guide, invites, jobs, license_pay, license_routes, listings, mail_events, mail_own, mcp, onboarding, opportunities, partner, passkeys, privacy, public_api, read_api, rfq, roles, routes, shipping_dir, shipping_outcomes, shipping_quotes, signup, suppliers, system, telegram_bots, track, webhooks, whatsapp_account
from .api import customers as customers_routes
from .api import revenue as revenue_routes
from .api import reports as reports_routes
from .api import deposits as deposits_routes
from .api import receivables as receivables_routes
from .api import payment_qr as payment_qr_routes
from .api import storage as storage_routes
from .api import shop_site
from .api import ai_site as ai_site_routes
from .api import websites as website_routes
from .api import forms as form_routes
from .api import same_person
from .api import tickets as ticket_routes
from .api import forum as forum_routes
from .api import store_routes
from .api import einvoice as einvoice_routes
from .api import accounting as accounting_routes
from .api import bills as bills_routes
from .api import bukku as bukku_routes
from .api import insights as insights_routes
from .api import ops as ops_routes
from .api import inbox as inbox_routes
from .api import print3d as print3d_routes
from .api import stock as stock_routes
from .api import jssez as jssez_routes
from .api import packs as packs_routes
from .api import portal as portal_routes
from .api import customer as customer_routes
from .api import connect, payment_claims
from .api import production as production_routes
from .api import quoting as quoting_routes
from .api import finance as finance_routes
from .api import extras as extras_routes
from . import license as lic
from .api.deps import JR, Services, throttle, hit
from .error_words import say
from .errors import ApiError


log = logging.getLogger("laris")
RID = re.compile(r"[A-Za-z0-9._-]{8,64}")


@asynccontextmanager
async def lifespan(app):
    if (os.environ.get("WEB_CONCURRENCY") or "1").strip() not in ("", "1"):
        log.warning("WEB_CONCURRENCY is above 1: sign-in lockout and rate limits are kept per process, so each worker counts on its own")
    if os.environ.get("DATABASE_URL"):
        if stores.check_apart():  # the maker holds the master login and has brought the database up to date already
            with db.tx("owner", "start", tenant=db.ALL_TENANTS) as c:
                lic.refresh(c)
        else:
            db.apply_schema()  # idempotent; SEED=1 loads the synthetic made-to-order demo
        with db.tx(tenant=db.ALL_TENANTS) as c:
            db.check_rls(c)
        with db.tx("owner", "bootstrap", tenant=db.ALL_TENANTS) as c:
            if (note := db.bootstrap_owner(c)) != "off":
                log.warning("bootstrap owner: %s", note)  # never logs the password
            if auth_routes.team_needs_two_step(c):
                log.info("two-step sign-in is now asked of everybody in the business that issues licences")
        db.reuse(True)
        stores.open_kept()
        ai_services.start()
        tgpoll.start(app.state.svc)
    else:
        log.error("DATABASE_URL is not set: the API cannot serve database requests")
    if (os.environ.get("REPLIT_DEPLOYMENT") or os.environ.get("REPL_DEPLOYMENT")) and os.environ.get("TRUST_PROXY") != "1":
        log.warning("TRUST_PROXY is not 1 on a deployment: every client shares the proxy's address, so login and signup throttles lock everyone out together")
    sch = scheduler.start() if os.environ.get("SCHEDULER") == "1" else None
    if not sch:
        log.warning("SCHEDULER is not 1: follow-ups, expiry, retention and job reminders will not run")
    yield
    tgpoll.stop()
    if sch:
        sch.shutdown(wait=False)
    db.reuse(False)


_DOCS = os.environ.get("ENABLE_DOCS") == "1"  # the API map is for developers, not the public internet
app = FastAPI(title="LARIS", lifespan=lifespan, docs_url="/docs" if _DOCS else None, redoc_url="/redoc" if _DOCS else None,
              openapi_url="/openapi.json" if _DOCS else None)
app.state.svc = Services()
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth_routes.r)
app.include_router(account.r)
app.include_router(telegram_app.r)
app.include_router(store_routes.r)
app.include_router(app_auth.r)
app.include_router(passkeys.r)
app.include_router(device_routes.r)
app.include_router(google_auth.r)
app.include_router(catalog.r)
app.include_router(feature_routes.r)
app.include_router(cloud_routes.r)
app.include_router(installer.r)
app.include_router(plan_finder.r)
app.include_router(closing.r)
app.include_router(reports_routes.r)
app.include_router(deposits_routes.r)
app.include_router(receivables_routes.r)
app.include_router(payment_qr_routes.r)
app.include_router(storage_routes.r)
app.include_router(ticket_routes.r)
app.include_router(forum_routes.r)
app.include_router(einvoice_routes.r)
app.include_router(accounting_routes.r)
app.include_router(bukku_routes.r)
app.include_router(bills_routes.r)
app.include_router(insights_routes.r)
app.include_router(ops_routes.r)
app.include_router(finance_routes.r)
app.include_router(extras_routes.r)
app.include_router(inbox_routes.r)
app.include_router(push_routes.r)
app.include_router(contact_import_routes.r)
app.include_router(funnel_routes.r)
app.include_router(print3d_routes.r)
app.include_router(stock_routes.r)
app.include_router(portal_routes.r)
app.include_router(jssez_routes.r)
app.include_router(packs_routes.r)
app.include_router(customer_routes.r)
app.include_router(payment_claims.r)
app.include_router(connect.r)
app.include_router(production_routes.r)
app.include_router(quoting_routes.r)
app.include_router(signup.r)
app.include_router(invites.r)
app.include_router(cohorts.r)
app.include_router(gov.r)
app.include_router(opportunities.r)
app.include_router(partner.r)
app.include_router(license_routes.r)
app.include_router(license_pay.r)
app.include_router(billing.r)
app.include_router(routes.r)
app.include_router(audit.r)
app.include_router(ai_activity.r)
app.include_router(ai_connect.r)
app.include_router(mcp.r)
app.include_router(read_api.r)
app.include_router(ai_commands.r)
app.include_router(jobs.r)
app.include_router(chain.r)
app.include_router(track.r)
app.include_router(system.r)
app.include_router(contacts.r)
app.include_router(rfq.r)
app.include_router(suppliers.r)
app.include_router(listings.r)
app.include_router(privacy.r)
app.include_router(onboarding.r)
app.include_router(accept.r)
app.include_router(chain.r)
app.include_router(delivery.r)
app.include_router(deals.r)
app.include_router(import_guide.r)
app.include_router(shipping_dir.r)
app.include_router(shipping_quotes.r)
app.include_router(shipping_outcomes.r)
app.include_router(revenue_routes.r)
app.include_router(customers_routes.r)
app.include_router(public_api.r)
app.include_router(ai_guide.r)
app.include_router(roles.r)
app.include_router(assistant.r)
app.include_router(channel_settings.r)
app.include_router(telegram_bots.r)
app.include_router(whatsapp_account.r)
app.include_router(webhooks.r)
app.include_router(mail_events.r)
app.include_router(mail_own.r)


RETRY_AFTER = {429: 60, 502: 10, 503: 10, 504: 10}  # seconds a client (curl script, the apps) should wait before asking again


def _err(status, code, msg, headers=None, **extra):
    """The one error envelope. `retryable` says whether asking again unchanged can work; Retry-After (header and `retry_after`) says when."""
    wait = RETRY_AFTER.get(status)
    if msg == "not found":  # nobody was told what was looked for: say what a person can do
        msg = "This is not here. It may have been removed, or the link is old. Go back and open it again."
    msg = say(msg, mailer.LANG.get())
    body = {"code": code, "message": msg, "request_id": logsetup.request_id.get(), "retryable": wait is not None, **({"retry_after": wait} if wait else {}), **extra}
    if wait and not any(k.lower() == "retry-after" for k in (headers or {})):
        headers = {**(headers or {}), "Retry-After": str(wait)}
    return JR({"error": body}, status_code=status, headers=headers)


def _log_err(request, status, code, cause=None):
    """One line per ApiError / 5xx: never the query string, the body or the cause's text."""
    log.log(logging.ERROR if status >= 500 else logging.WARNING, "%s %s -> %s %s cause=%s", request.method, logsetup.mask_path(request.url.path), status, code,
            type(cause).__name__ if cause else "-")


@app.middleware("http")
async def _cap_body(request, call_next):
    """Refuse oversized or unsized bodies up front (multipart is spooled to disk before any endpoint code runs)."""
    p = request.url.path
    if request.method in ("POST", "PUT", "PATCH") and p.startswith(("/api/", "/webhooks/")):
        cl = request.headers.get("content-length")
        if "chunked" in request.headers.get("transfer-encoding", "").lower() or cl is None:
            return _err(411, "length_required", "send a Content-Length (chunked bodies are not accepted)")
        if not (cl.isascii() and cl.isdigit()) or len(cl) > 12 or int(cl) > (portal_routes.MAX_BODY if p.startswith("/api/public/supplier/") else payment_claims.MAX_BODY if p.startswith("/api/public/order/") and p.endswith("/paid") else customer_routes.MAX_BODY if p.startswith(("/api/public/order/", "/api/public/account/", "/api/public/shop/", "/api/public/book/", "/api/public/profile/")) else inbox_routes.MAX_FORM if p.startswith("/api/public/enquire/") else form_routes.MAX_BODY if p.startswith("/api/public/form/") else routes.MAX_UPLOAD + 100_000 if p.startswith("/api/") else webhooks.MAX_BODY):
            return _err(413, "too_large", "request body too large")
        if watch.full and "multipart/" in request.headers.get("content-type", "") and not p.startswith("/api/public/form/"):  # a form answer still goes through without its pictures  # the limit the owner of this server set
            return _err(413, "server_full", "This server has reached its storage limit, so new photos and files are refused. Its owner can raise the limit in LARIS Enterprise, Usage and limits.")
    return await call_next(request)


DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


def _inline_hashes() -> str:
    """CSP hashes for the inline scripts in the built index.html (the theme bootstrap), so script-src can stay 'self' only."""
    try:
        html = (DIST / "index.html").read_text(encoding="utf-8")
    except OSError:
        return ""
    return "".join(f" 'sha256-{base64.b64encode(hashlib.sha256(m.encode()).digest()).decode()}'"
                   for m in re.findall(r"<script>(.*?)</script>", html, re.S))


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'" + _inline_hashes()
       + "; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


def google_csp() -> str:
    """The Content-Security-Policy of /google.html only (Firebase's Google sign-in window loads a script from apis.google.com and talks to Google's
    identity servers). The app itself keeps CSP above; this page holds no business data and no LARIS session."""
    try:
        domain = json.loads(os.environ.get("FIREBASE_WEB_CONFIG", "") or "{}").get("authDomain", "")
    except ValueError:
        domain = ""
    domain = domain if re.fullmatch(r"[A-Za-z0-9.-]+", domain or "") else ""
    frames = " ".join(["https://accounts.google.com", "https://apis.google.com", *([f"https://{domain}"] if domain else [])])
    return ("default-src 'self'; img-src 'self' data: https://*.googleusercontent.com; style-src 'self' 'unsafe-inline'; script-src 'self' https://apis.google.com"
            f"; connect-src 'self' https://identitytoolkit.googleapis.com https://securetoken.googleapis.com https://www.googleapis.com; frame-src {frames}"
            "; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


# /whatsapp.html only: Meta's script and its sign-in window (WhatsApp connected through LARIS). Like the Google page it holds no business data and no session.
META_CSP = ("default-src 'self'; img-src 'self' data: https://*.facebook.com https://*.fbcdn.net; style-src 'self' 'unsafe-inline'; script-src 'self' https://connect.facebook.net"
            "; connect-src 'self' https://*.facebook.com https://connect.facebook.net; frame-src https://*.facebook.com; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'")


# /telegram.html only: the page of the LARIS bot inside Telegram. Telegram's script, and Telegram on the web shows it in a frame. No LARIS session is on it.
TG_CSP = CSP.replace("script-src 'self'", "script-src 'self' https://telegram.org").replace("frame-ancestors 'none'", "frame-ancestors https://web.telegram.org https://*.telegram.org")


def _https_only(request):
    """On a server whose own address is https, a request the proxy received over plain http is sent to https, or refused when it carries
    something to protect: answering it would teach the sender that the open road works. Direct requests (health checks) have no such header."""
    home = mailer.base_url() or ""
    if os.environ.get("TRUST_PROXY") != "1" or not home.startswith("https://") or request.headers.get("x-forwarded-proto", "").split(",")[-1].strip().lower() != "http":
        return None
    u = request.url
    if request.method in ("GET", "HEAD") and (not u.path.startswith("/api/") or u.path.startswith("/api/public/")) and not {"authorization", "x-api-key"} & set(request.headers):
        return RedirectResponse(_there(home, u), 308)
    return _err(403, "https_required", "Use https:// for this address.")


def _there(home: str, u) -> str:
    return home + quote(u.path, safe="/%:@!$&'()*+,;=~-._") + (f"?{u.query}" if u.query else "")


def _moved(request):
    """OLD_ADDRESSES: names this server had before APP_PUBLIC_URL. A person's browser that opens a page there is sent to the new one; the browser keeps
    what follows the #. Apps, tools and webhooks never follow a redirect, so everything else is answered at the old name as always."""
    old, home = os.environ.get("OLD_ADDRESSES", "").lower().replace(",", " ").split(), mailer.base_url() or ""
    host = request.headers.get("host", "").lower()
    if host not in old or not home or urlsplit(home).netloc.lower() == host:
        return None
    p = request.url.path
    if request.method not in ("GET", "HEAD") or "text/html" not in request.headers.get("accept", "") or (p.startswith(("/api/", "/webhooks/")) and not p.startswith("/api/public/")):
        return None
    if p == "/" and host.startswith("builder."):  # the short address of LARIS Builder: one sign-in, so it leads to the page on the main address
        return RedirectResponse(home + "/builder", 302, headers={"Cache-Control": "no-store"})
    return RedirectResponse(_there(home, request.url), 302, headers={"Cache-Control": "no-store"})  # not for good: a move must be possible to undo


@app.middleware("http")  # defined last = outermost, so it also decorates the 411 / 413 above
async def _secure_headers(request, call_next):
    db.new_request()
    try:
        resp = _https_only(request) or _moved(request) or await call_next(request)
    except Exception as e:  # ServerErrorMiddleware sits outside this one, so build the 500 here to keep the headers
        s = request.state
        log.error("unhandled error: %s %s tenant=%s user=%s", request.method, logsetup.mask_path(request.url.path),
                  getattr(s, "tenant_id", "-"), getattr(s, "user_id", "-"), exc_info=e)
        resp = _err(500, "internal", "Something went wrong on our side. Quote this reference if you contact support.")
    h = resp.headers
    h["X-Content-Type-Options"] = "nosniff"
    h["Referrer-Policy"] = "no-referrer"
    h["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=(self)"
    h["Content-Security-Policy"] = CSP
    h["X-Frame-Options"] = "DENY"
    if request.url.path == "/google.html":
        h["Content-Security-Policy"] = google_csp()
        # no Cross-Origin-Opener-Policy here, nor below: with one that differs from the app's page the browser cuts window.opener, and the result cannot reach the app
    elif request.url.path == "/whatsapp.html":
        h["Content-Security-Policy"] = META_CSP
        h["Referrer-Policy"] = "strict-origin-when-cross-origin"  # Meta checks which site its window was opened from
    elif request.url.path == "/telegram.html":
        h["Content-Security-Policy"] = TG_CSP
        del h["X-Frame-Options"]
    if request.url.path.startswith("/site/"):  # a business's own home page on its own server
        homepage.dress(request.url.path, h)
    if getattr(request.state, "shop_site", False):  # a business's own shop website
        shop_site.dress(h)
    if request.url.path.startswith(("/api/public/enquire/", "/api/public/form/", "/f/")):  # these forms are meant to be embedded on the business's own website
        h["Content-Security-Policy"] = CSP.replace("frame-ancestors 'none'", "frame-ancestors *")
        del h["X-Frame-Options"]
    if devices.https(request):
        h["Strict-Transport-Security"] = "max-age=31536000"
    if request.url.path.startswith("/api/"):
        h["Cache-Control"] = "no-store"
    if key := getattr(request.state, "device_key", None):  # which device this is, for a business that lets only approved ones in
        resp.set_cookie(devices.cookie_name(request), key, max_age=devices.AGE, path="/", secure=devices.https(request), httponly=True, samesite="strict")
    return resp


@app.middleware("http")  # defined last = outermost: every response, even Starlette's own errors, carries the id
async def _request_id(request, call_next):
    rid = request.headers.get("x-request-id", "")
    rid = rid if RID.fullmatch(rid) else uuid4().hex[:12]
    logsetup.request_id.set(rid)
    mailer.LANG.set(next((x for x in ("ms", "zh", "ta") if request.headers.get("accept-language", "").lower().startswith(x)), "en"))
    request.state.request_id = rid
    try:
        resp = await call_next(request)
    except Exception:
        statuspage.count(request.url.path, 500)
        raise
    statuspage.count(request.url.path, resp.status_code)
    resp.headers["X-Laris-Build"] = version.tag()  # an open page sees that LARIS was updated (web/src/api.ts)
    resp.headers["X-Request-Id"] = rid
    return resp


@app.exception_handler(ApiError)
async def _api_error(request, e: ApiError):
    _log_err(request, e.status, e.code, e.__cause__)
    return _err(e.status, e.code, e.message, **e.extra)


@app.exception_handler(StarletteHTTPException)
async def _http_error(request, e):
    if e.status_code >= 500:
        _log_err(request, e.status_code, "http_error", e.__cause__)
    return _err(e.status_code, "not_found" if e.status_code == 404 else "http_error", str(e.detail), headers=getattr(e, "headers", None))


_JARGON = re.compile(r"^(Value error|Assertion failed), ")


@app.exception_handler(RequestValidationError)
async def _validation(_, e):
    fields = []
    for x in e.errors():
        loc = [str(p) for p in x["loc"]]
        fields.append({"field": ".".join(loc[1:] if loc[0] in ("body", "query", "path", "header", "cookie") else loc),
                       "message": say(_JARGON.sub("", x["msg"]), mailer.LANG.get())})
    f = fields[0]
    return _err(422, "invalid_request", f"{f['field']}: {f['message']}" if f["field"] else f["message"], fields=fields)


@app.exception_handler(psycopg.errors.IntegrityError)
async def _conflict(request, e):
    log.warning("constraint violation (%s %s): %s [%s]", request.method, request.url.path, e.diag.message_primary, e.diag.constraint_name)
    return _err(409, "conflict", "That conflicts with something that already exists.")


@app.exception_handler(psycopg.DataError)
async def _unsavable(request, e):
    """The database cannot hold it: an invisible null character, or a number beyond its range. Logged, because a mistake of ours can end here too."""
    _log_err(request, 422, "bad_value", e)
    return _err(422, "bad_value", "Something you typed cannot be saved. Take out unusual characters or very large numbers and try again.")


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg.InterfaceError)
async def _db_down(request, e):
    _log_err(request, 503, "db_unavailable", e)
    return _err(503, "db_unavailable", "The database is not reachable. Try again in a moment.")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/ready")
def ready():
    """Liveness plus the database: for a deploy check or an uptime monitor."""
    why = ""
    reason = "db_url_missing" if not os.environ.get("DATABASE_URL") else None
    if not reason:
        try:
            with db.tx("staff", "", timeout=3, tenant=db.ALL_TENANTS, main=True) as c:
                c.execute("set local statement_timeout = '3s'")
                if c.execute("select to_regclass('public.tenants') t").fetchone()["t"] is None:
                    reason = "schema_missing"
        except Exception as e:
            reason, why = "db_unreachable", f" ({type(e).__name__})"
    if reason:
        log.warning("not ready: %s%s", reason, why)
        return JR({"status": "not_ready", "reason": reason}, status_code=503)
    return {"status": "ready"}


@app.get("/status", response_class=HTMLResponse)
def public_status(request: Request):
    """Public: only whether each part works and when it did not. No names, versions, counts or error text."""
    throttle(f"status:{auth.caller(request)}", 60, 60, "Too many requests. Try again in a minute.")
    return HTMLResponse(statuspage.render(), headers={"Cache-Control": "no-store"})


STATUS_BACK = ("/status", "Back to service status")


def _status_form(bad: str = "", email: str = "", code: int = 200, stop: bool = False):
    if not download_notify.on():
        raise StarletteHTTPException(404, "Not Found")
    err = f'<p class="bad" id="email-bad" role="alert">{escape(bad)}</p>' if bad else ""
    title, lead, go, meta = (("Stop the outage emails", "Enter the address that gets the emails. We delete it from the list at once.", "Stop the emails", '<a href="/status/notify">Get the emails instead</a>') if stop else
                             ("Email me when something breaks", "One email when a part of LARIS has a problem for more than five minutes, and one when it is over. Nothing else.", "Tell me",
                              'Already on the list? <a href="/status/notify/stop">Stop the emails</a>. <a href="/privacy">Privacy policy</a>'))
    return HTMLResponse(downloadpage.notice(title, f"<p>{lead}</p>"
                        f'<form method="post" action="/status/notify{"/stop" if stop else ""}"><label for="email">Your email address</label>{err}<div class="ask">'
                        f'<input id="email" name="email" type="email" required maxlength="254" autocomplete="email" value="{escape(email[:254])}"{" aria-invalid=true aria-describedby=email-bad" if bad else ""}>'
                        f'<button class="get" type="submit">{go}</button></div><p class="meta">{meta}</p></form>', STATUS_BACK),
                        status_code=code, headers={"Cache-Control": "no-store"})


@app.get("/status/notify", response_class=HTMLResponse)
def status_ask_page(request: Request, sent: str = ""):
    throttle(f"status:{auth.caller(request)}", 60, 60, "Too many requests. Try again in a minute.")
    if sent:
        return HTMLResponse(downloadpage.notice("Almost done", "<p>Open the email we just sent and press the button in it. Nothing there after a few minutes? Look in spam.</p>", STATUS_BACK))
    return _status_form()


@app.post("/status/notify", response_class=HTMLResponse)
def status_ask(request: Request, tasks: BackgroundTasks, email: str = Form("")):
    """Join the outage list. The answer is the same for a new and a known address."""
    if not download_notify.on():
        raise StarletteHTTPException(404, "Not Found")
    to = download_notify.clean(email)
    if not to:
        return _status_form("That does not look like an email address. Check it and try again.", email, 422)
    if not (hit(f"dl-notify:{auth.caller(request)}", 5, 3600) and hit("dl-notify", 200, 86400)):
        return _status_form("Too many tries. Wait an hour, then try again.", email, 429)
    if hit(f"st-notify-to:{to}", 2, 86400) and (url := download_notify.subscribe(to, "status")):
        tasks.add_task(request.app.state.svc.mail, to, *mailer.status_confirm_mail(url), category="status")
    return RedirectResponse("/status/notify?sent=1", status_code=303)


@app.get("/status/notify/stop", response_class=HTMLResponse)
def status_stop_page(request: Request, done: str = ""):
    throttle(f"status:{auth.caller(request)}", 60, 60, "Too many requests. Try again in a minute.")
    if done:
        return HTMLResponse(downloadpage.notice("Done", "<p>If that address was on the list, it is deleted now and gets no more outage emails. We sent it one last email to confirm.</p>", STATUS_BACK))
    return _status_form(stop=True)


@app.post("/status/notify/stop", response_class=HTMLResponse)
def status_stop(request: Request, tasks: BackgroundTasks, email: str = Form("")):
    """Leave the outage list without the link from an email. The answer never says whether the address was on it; that address is told, in case it was somebody else."""
    if not download_notify.on():
        raise StarletteHTTPException(404, "Not Found")
    to = download_notify.clean(email)
    if not to:
        return _status_form("That does not look like an email address. Check it and try again.", email, 422, stop=True)
    if not hit(f"st-stop:{auth.caller(request)}", 5, 3600):
        return _status_form("Too many tries. Wait an hour, then try again.", email, 429, stop=True)
    if download_notify.leave(to):
        tasks.add_task(request.app.state.svc.mail, to, *mailer.status_off_mail(), category="status")
    return RedirectResponse("/status/notify/stop?done=1", status_code=303)


def _said(request: Request, html: str, os_: str = "", code: int = 200) -> HTMLResponse:
    """A download page in the visitor's language (src/page_words.py)."""
    return HTMLResponse(page_words.say(html, page_words.pick(request), chosen=request.query_params.get("lang") in page_words.LANGS, os_=os_), status_code=code,
                        headers={"Cache-Control": "no-cache", "Vary": "User-Agent, Accept-Language"})


@app.get("/download", response_class=HTMLResponse)
def public_download(request: Request, os: str = "", sent: str = ""):
    """The one button is for the visitor's own system (from the browser's User-Agent); ?os= shows another one."""
    mine = os if os in downloadpage.NAMES else downloadpage.os_of(request.headers.get("user-agent", ""))
    note = "Almost done: open the email we just sent and press the button in it. Nothing there after a few minutes? Look in spam." if sent else ""
    return _said(request, downloadpage.render(os_=mine, note=note), os if os in downloadpage.NAMES else "")


@app.post("/download/notify", response_class=HTMLResponse)
def download_ask(request: Request, tasks: BackgroundTasks, email: str = Form("")):
    """Join the Mac waiting list. The answer is the same for a new and a known address."""
    again = lambda why, code: _said(request, downloadpage.render(os_="mac", bad=why, email=email[:254]), "mac", code)  # noqa: E731
    if not download_notify.on():
        raise StarletteHTTPException(404, "Not Found")
    to = download_notify.clean(email)
    if not to:
        return again("That does not look like an email address. Check it and try again.", 422)
    ip = auth.caller(request)
    if not (hit(f"dl-notify:{ip}", 5, 3600) and hit("dl-notify", 200, 86400)):
        return again("Too many tries. Wait an hour, then try again.", 429)
    if hit(f"dl-notify-to:{to}", 2, 86400) and (url := download_notify.subscribe(to)):
        tasks.add_task(request.app.state.svc.mail, to, *mailer.mac_confirm_mail(url), category="download")
    lang = request.query_params.get("lang", "")  # only when it was chosen by hand
    return RedirectResponse("/download?os=mac&sent=1" + (f"&lang={lang}" if lang in page_words.LANGS else ""), status_code=303)


@app.get("/download/notify/{token}", response_class=HTMLResponse)
def download_ask_link(token: str):
    """Opening the link changes nothing (mail scanners open links): the button does."""
    off = f'<form method="post" action="/download/notify/{escape(token)}/remove"><button class="get" type="submit">Remove my address</button></form>'
    s, st = download_notify.state(token), download_notify.topic(token) == "status"
    if s and st:
        yes = f'<form method="post" action="/download/notify/{escape(token)}"><button class="get" type="submit">Yes, tell me</button></form>'
        return HTMLResponse(downloadpage.notice("Emails about LARIS outages", f"<p>Press the button and we will write when something breaks, and when it is over.</p>{yes}" if s == "waiting"
                            else f"<p>You are on the list. We write when something breaks, and when it is over.</p>{off}", STATUS_BACK), headers={"Cache-Control": "no-store"})
    if s == "waiting":
        return HTMLResponse(downloadpage.notice("Tell me about the Mac version", "<p>Press the button and we will write once, when LARIS for Mac is ready.</p>"
                            f'<form method="post" action="/download/notify/{escape(token)}"><button class="get" type="submit">Yes, tell me</button></form>'), headers={"Cache-Control": "no-store"})
    if s == "confirmed":
        return HTMLResponse(downloadpage.notice("You are on the list", f"<p>We will write once, when LARIS for Mac is ready, and then delete your address. Changed your mind?</p>{off}"), headers={"Cache-Control": "no-store"})
    return HTMLResponse(downloadpage.notice("This link no longer works", '<p>It is older than 7 days, or the address was removed. You can <a href="/download?os=mac">ask again</a>.</p>'), status_code=404)


@app.post("/download/notify/{token}")
def download_ask_confirm(token: str):
    download_notify.confirm(token)
    return RedirectResponse(f"/download/notify/{quote(token, safe='')}", status_code=303)


@app.post("/download/notify/{token}/remove", response_class=HTMLResponse)
def download_ask_remove(token: str):
    download_notify.remove(token)
    return HTMLResponse(downloadpage.notice("Your address is removed", "<p>We deleted it and will not write to you.</p>"), headers={"Cache-Control": "no-store"})


@app.get("/two-step/stop/{token}", response_class=HTMLResponse)
def two_step_stop_page(token: str):  # a button, because mail programs open links by themselves
    return HTMLResponse(downloadpage.notice("Stop the two-step reset", '<p>Two-step sign-in stays on, and nobody can use the reset. Then change your password: someone may know it.</p>'
                                            '<form method="post"><button class="get">Stop it</button></form>'), headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@app.post("/two-step/stop/{token}", response_class=HTMLResponse)
def two_step_stop(token: str):
    with db.tx("owner", "two-step-stop", tenant=db.ALL_TENANTS) as c:
        n = two_step_reset.stop(c, "stop_sha256", auth.token_hash(token), "a two-step reset was stopped from the link in the email")
    return HTMLResponse(downloadpage.notice("Stopped", '<p>Two-step sign-in stays on. Now <a href="/#/forgot">change your password</a>.</p>') if n else
                        downloadpage.notice("Nothing to stop", "<p>This reset was already stopped, used or has expired.</p>"), headers={"Cache-Control": "no-store"})


@app.get("/download/android", response_class=HTMLResponse)
def android_download(request: Request):
    url = f"{mailer.base_url() or str(request.base_url).rstrip('/')}/download/android"
    return _said(request, downloadpage.android_page(downloadpage.os_of(request.headers.get("user-agent", "")), url, bool(os.environ.get("LICENSE_ISSUER_EMAIL", "").strip())))


@app.get("/download/android/{name}")
def android_file(name: str):
    m = downloadpage.android()
    if not m or m["name"] != name:
        raise StarletteHTTPException(404, "Not Found")
    return FileResponse(downloadpage.DIR / "android" / name, filename=name, media_type="application/vnd.android.package-archive", headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@app.get("/download/enterprise", response_class=HTMLResponse)
def enterprise_download():
    return HTMLResponse(downloadpage.enterprise_page(bool(os.environ.get("LICENSE_ISSUER_EMAIL", "").strip())), headers={"Cache-Control": "no-cache"})


@app.get("/download/enterprise/latest.json")
def enterprise_latest(channel: str = ""):
    """Public: the newest LARIS Enterprise, for servers that ask whether there is an update. ?channel=nightly: each new version at once."""
    return JR(downloadpage.enterprise_latest(channel == "nightly"), headers={"Cache-Control": "no-cache"})


@app.get("/download/enterprise/{name}")
def enterprise_file(name: str):
    if name not in [f["name"] for m in (downloadpage.enterprise(), downloadpage.enterprise("nightly.json")) if m for f in m["files"]]:
        raise StarletteHTTPException(404, "Not Found")
    return FileResponse(downloadpage.DIR / "enterprise" / name, filename=name, headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@app.get("/download/latest.json")
def download_latest():
    """Public: the newest desktop version, for the app's update notice."""
    return JR(downloadpage.manifest() or {"version": None, "files": []}, headers={"Cache-Control": "no-cache"})


@app.get("/download/files/{name}")
def download_file(name: str):
    p = downloadpage.file_path(name)
    if not p:
        raise StarletteHTTPException(404, "Not Found")
    return FileResponse(p, filename=name, headers={"Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"})


@app.get("/privacy", response_class=HTMLResponse)
def public_privacy(request: Request, lang: str = "en"):
    if own.own():
        return HTMLResponse(sitepage.shell("Privacy", own.privacy(lang), path="/privacy"), headers={"Cache-Control": "no-cache"})
    return HTMLResponse(privacypage.privacy(request.url.hostname or "", lang), headers={"Cache-Control": "no-cache"})


@app.get("/terms", response_class=HTMLResponse)
def public_terms(request: Request, lang: str = "en"):
    if own.own():  # our terms and our deletion steps are for our own service
        return RedirectResponse("/privacy")
    return HTMLResponse(privacypage.terms(request.url.hostname or "", lang), headers={"Cache-Control": "no-cache"})


@app.get("/terms/{program}", response_class=HTMLResponse)
def program_terms(program: str, lang: str = "en"):
    page = {"enterprise": programterms.enterprise, "desktop": programterms.desktop}.get(program)
    if not page:
        raise StarletteHTTPException(404, "Not Found")
    if own.own():  # the text belongs to us: one copy, on our own site
        return RedirectResponse(f"https://larisniaga.com/terms/{program}{'?lang=ms' if lang == 'ms' else ''}")
    return HTMLResponse(page(lang), headers={"Cache-Control": "no-cache"})


@app.get("/data-deletion", response_class=HTMLResponse)
def public_data_deletion(lang: str = "en"):
    if own.own():
        return RedirectResponse("/privacy")
    return HTMLResponse(privacypage.deletion(lang), headers={"Cache-Control": "no-cache"})


@app.get("/problems.tsv", include_in_schema=False)
def problems_list():
    """Every message LARIS can show, in four languages: what the page Problems and fixes sorts and searches (web/src/Problems.tsx). The words are ours; no record of anybody is in them."""
    return FileResponse(Path(__file__).with_name("error_words.tsv"), media_type="text/tab-separated-values", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    """A server of a customer's own is not for search engines."""
    return "User-agent: *\nDisallow: /\n" if own.own() else "User-agent: *\nDisallow: /api/\n"


@app.get("/.well-known/security.txt", response_class=PlainTextResponse)
def security_txt():
    """Where somebody who found a hole can write (RFC 9116). Only for our own service, with the address of the privacy page."""
    to = os.environ.get("PRIVACY_EMAIL", "").strip()
    if own.own() or not to:
        raise StarletteHTTPException(404, "Not Found")
    return f"Contact: mailto:{to}\nExpires: {datetime.now(timezone.utc) + timedelta(days=180):%Y-%m-%dT00:00:00Z}\nPreferred-Languages: en, ms\n" + (f"Policy: {home}/#/security\n" if (home := mailer.base_url()) else "")


app.include_router(homepage.r)
app.include_router(website_routes.r)
app.include_router(ai_site_routes.r)
app.include_router(shop_site.r)
app.include_router(form_routes.r)
app.include_router(same_person.r)


class SPA(StaticFiles):
    """Built frontend; unknown non-API paths fall back to index.html so client-side routes survive a reload."""

    async def __call__(self, scope, receive, send):
        p = scope["path"]
        if scope["type"] == "http" and p.startswith(("/api/", "/webhooks/")):  # no route took it: 405 if one matches the path, else 404
            partial = any(r.matches(scope)[0] == Match.PARTIAL for r in scope["app"].router.routes)
            raise StarletteHTTPException(405 if partial else 404, "Method Not Allowed" if partial else "Not Found")
        await super().__call__(scope, receive, send)

    async def get_response(self, path, scope):
        p = path.replace("\\", "/")
        try:
            resp = await super().get_response(path, scope)
        except StarletteHTTPException as e:
            # a missing file (an old build's chunk, or somebody trying /.env) must be a 404: index.html in its place fails as a script, and looks like a find
            if e.status_code != 404 or "." in p.rsplit("/", 1)[-1] or p.startswith((".", "api/", "webhooks/", "assets/", "docs", "redoc")):
                raise
            p, resp = "index.html", await super().get_response("index.html", scope)
        mark = ("data-own data-home" if homepage.folder() else "data-own") if own.own() else "data-store" if stores.here() else ""
        if mark and p in (".", "index.html") and resp.status_code == 200:
            page = (DIST / "index.html").read_text(encoding="utf-8")
            if own.own():
                page = re.sub(r'\s*<meta (?:property="og:|name="(?:description|twitter:))[^>]*>', "", page)  # our own words and picture for a shared link
            resp = HTMLResponse(page.replace("<html ", f"<html {mark} ", 1)
                                .replace("/brand/laris-mark.png", "/brand/laris-enterprise.png" if own.own() else "/brand/laris-mark.png"))  # web/src/own.ts; the browser tab shows whose server it is
        if p.startswith("assets/"):  # Vite puts a content hash in every name
            resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        elif p.startswith(("brand/", "shots/")):
            resp.headers["Cache-Control"] = "public, max-age=86400"  # pictures without a hash in the name: asked for again after a day
        elif p in (".", "index.html", "sw.js") or p.endswith(".html"):
            resp.headers["Cache-Control"] = "no-cache"  # always revalidate, so a deploy is seen at once
        return resp


app.add_middleware(stores.Door)  # the last one added sees a request first: it decides which database all of the above talks to

if (DIST / "index.html").is_file():  # after every router so it never shadows /api, /webhooks, /health
    app.mount("/", SPA(directory=DIST, html=True), name="web")
