"""Connecting an AI tool through the browser: the owner adds one address to the tool, signs in here and presses Allow. No key to copy.

This is the authorization part of the Model Context Protocol (OAuth 2.1: code with PKCE S256, public clients, rotating refresh tokens, RFC 8414 / 9728
metadata, RFC 7591 registration). The tool never sees a password, and LARIS never sends anything to the tool's own servers.

Several businesses: people have a separate account in each business, with its own password and two-step setting. So the page adds a business only
while the person is signed in to THAT business; an account in one can never open another. The ticket ties those visits to one connection.

Client ids are not stored: an id carries the name and return addresses, signed with the server's key, so strangers cannot fill the database."""
import base64
import hashlib
import hmac
import json
import secrets
import time
from contextlib import contextmanager
from typing import Literal
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from .. import auth, db
from ..errors import ApiError
from ..rag import SOURCES
from .ai_guide import ai_row
from .assistant import rag_on
from .deps import Depends, JR, Ctx, audit, reply, require_owner, throttle, write_ctx
from .invites import _base
from .signup import _digest

r = APIRouter()
TOOLS = ("search", "list_products", "price_items", "list_orders", "document_templates", "forms", "form_answers", "website", "website_publish")  # what the owner ticks
Tool, Source = Literal[TOOLS], Literal["quotes", "contacts", "catalog", "costs", "supplier_docs"]
assert set(Source.__args__) == set(SOURCES)
LOOPBACK = ("localhost", "127.0.0.1", "::1")
ACCESS_SECONDS, REFRESH_DAYS, RETRY_SECONDS, MAX_BUSINESSES = 3600, 90, 60, 10


@contextmanager
def everywhere(ctx: Ctx):
    """mcp_links and mcp_tokens belong to no business: the request's scope is widened for them and put back."""
    ctx.conn.execute("select set_config('laris.tenant', '*', true)")
    yield ctx.conn
    ctx.conn.execute("select set_config('laris.tenant', %s, true)", (str(ctx.tenant_id),))


# ---- what a tool finds out by itself
def resource(request: Request) -> str:
    return _base(request) + "/api/mcp"


def challenge(request: Request) -> dict:
    """The header that tells a tool where to sign in."""
    return {"WWW-Authenticate": f'Bearer resource_metadata="{_base(request)}/.well-known/oauth-protected-resource/api/mcp"'}


@r.get("/.well-known/oauth-protected-resource")
@r.get("/.well-known/oauth-protected-resource/api/mcp")
def protected_resource(request: Request):
    return {"resource": resource(request), "authorization_servers": [_base(request)], "bearer_methods_supported": ["header"], "resource_name": "LARIS"}


@r.get("/.well-known/oauth-authorization-server")
def authorization_server(request: Request):
    b = _base(request)
    return {"issuer": b, "authorization_endpoint": b + "/api/oauth/authorize", "token_endpoint": b + "/api/oauth/token",
            "registration_endpoint": b + "/api/oauth/register", "revocation_endpoint": b + "/api/oauth/revoke",
            "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"],
            "token_endpoint_auth_methods_supported": ["none"], "revocation_endpoint_auth_methods_supported": ["none"],
            "code_challenge_methods_supported": ["S256"], "authorization_response_iss_parameter_supported": True}


# ---- the tool introduces itself
def _place(uri: str):
    """(scheme, host, port, rest) of a return address we accept: https anywhere, or plain http on the person's own computer. Else None."""
    try:
        u = urlsplit(uri)
        port = u.port
    except ValueError:
        return None
    if len(uri) > 300 or not uri.isascii() or not uri.isprintable() or any(ch in uri for ch in ' "<>\\#') or "@" in u.netloc or not u.hostname:
        return None
    if not (u.scheme == "https" or (u.scheme == "http" and u.hostname in LOOPBACK)):
        return None
    return u.scheme, u.hostname, port, (u.path, u.query)


def _same(registered: str, given: str) -> bool:
    """Exactly equal, except that a program on the person's own computer picks a free port each time (RFC 8252, 7.3)."""
    a, b = _place(registered), _place(given)
    return registered == given or bool(a and b and a[0] == "http" and (a[0], a[1], a[3]) == (b[0], b[1], b[3]))


class Client(BaseModel):  # unknown fields are allowed and ignored: the standard says so
    redirect_uris: list[str] = Field(min_length=1, max_length=5)
    client_name: str = Field("AI tool", max_length=200)


@r.post("/api/oauth/register")
def register(body: Client, request: Request):
    throttle(f"mcp-register:{auth.caller(request)}", 30, 3600, "Too many tools registered from this address. Try again later.")
    if not all(_place(u) for u in body.redirect_uris):
        return JR({"error": "invalid_redirect_uri", "error_description": "use https, or http on localhost"}, status_code=400)
    name = "".join(ch for ch in body.client_name if ch.isprintable()).strip()[:60] or "AI tool"
    p = base64.urlsafe_b64encode(json.dumps([name, body.redirect_uris]).encode()).decode().rstrip("=")
    return JR({"client_id": f"{p}.{_digest(p, 'mcp-client', '')}", "client_id_issued_at": int(time.time()), "client_name": name, "redirect_uris": body.redirect_uris,
               "token_endpoint_auth_method": "none", "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}, status_code=201)


def _client(client_id: str, redirect_uri: str) -> str | None:
    """The tool's name if we issued this id and the return address is one it registered."""
    p, _, sig = client_id.partition(".")
    if len(client_id) > 4000 or not client_id.isascii() or not hmac.compare_digest(sig, _digest(p, "mcp-client", "")):
        return None
    name, uris = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    return name if _place(redirect_uri) and any(_same(u, redirect_uri) for u in uris) else None


def _back(uri: str, request: Request, state: str, **q) -> str:
    return uri + ("&" if "?" in uri else "?") + urlencode({**q, **({"state": state} if state else {}), "iss": _base(request)})


@r.get("/api/oauth/authorize")
def authorize(request: Request, client_id: str = "", redirect_uri: str = "", response_type: str = "", code_challenge: str = "", code_challenge_method: str = "",
              state: str = ""):
    page = _base(request) + "/#/ai-connect?"
    name = _client(client_id, redirect_uri)
    if not name:  # never send the browser to an address nobody registered
        return RedirectResponse(page + "error=unknown", 302)
    target = request.query_params.get("resource", "").rstrip("/")
    if response_type != "code" or code_challenge_method != "S256" or not _challenge_ok(code_challenge) or len(state) > 1000:
        return RedirectResponse(_back(redirect_uri, request, state[:1000], error="invalid_request"), 302)
    if target and target != resource(request):
        return RedirectResponse(_back(redirect_uri, request, state, error="invalid_target"), 302)
    # after the #: nothing here reaches a server log
    return RedirectResponse(page + urlencode({"name": name, "client_id": client_id, "redirect_uri": redirect_uri, "code_challenge": code_challenge, "state": state}), 302)


def _challenge_ok(c: str) -> bool:
    return len(c) == 43 and c.isascii() and c.replace("-", "a").replace("_", "a").isalnum()


# ---- the owner allows it
class Limits(BaseModel, extra="forbid"):
    tools: list[Tool] = Field(min_length=1, max_length=len(TOOLS))
    sources: list[Source] = Field(max_length=5)
    days: Literal[0, 30, 90, 365]  # 0 = until the owner stops it
    note: str = Field("", max_length=500)


class Allow(Limits):
    client_id: str = Field(max_length=4000)
    redirect_uri: str = Field(max_length=300)
    code_challenge: str
    ticket: str | None = Field(None, max_length=60)  # set when this is one more business for the same connection
    password: str | None = Field(None, max_length=200)
    code: str | None = Field(None, max_length=20)


@r.post("/api/me/ai-connect")
def allow(body: Allow, request: Request, ctx: Ctx = Depends(write_ctx)):
    from .app_auth import recently_proved
    require_owner(ctx)
    name = _client(body.client_id, body.redirect_uri)
    if not name or not _challenge_ok(body.code_challenge):
        raise ApiError(422, "bad_client", "Start again from your AI tool.")
    if not rag_on(ai_row(ctx)):
        raise ApiError(422, "ai_consent_required", "Agree to AI reading your records first.")
    recently_proved(ctx, request, body.password, body.code)
    throttle(f"mcp-allow:{ctx.user_id}", 20, 3600, "Too many connections made. Try again later.")
    me, ticket = auth.token_hash(body.client_id), body.ticket
    with everywhere(ctx) as c:
        c.execute("delete from mcp_links where code_used_at is null and expires_at < now() - interval '1 day'")  # never finished
        if ticket:
            link = c.execute("""select id from mcp_links where ticket_sha256=%s and client_sha256=%s and redirect_uri=%s and code_challenge=%s
                                and expires_at > now() and revoked_at is null for update""", (auth.token_hash(ticket), me, body.redirect_uri, body.code_challenge)).fetchone()
            if not link:
                raise ApiError(409, "start_again", "This took too long. Start again from your AI tool.")
            if c.execute("select count(*) n from api_keys where link_id=%s", (link["id"],)).fetchone()["n"] >= MAX_BUSINESSES:
                raise ApiError(409, "too_many", f"One connection covers at most {MAX_BUSINESSES} businesses.")
        else:
            ticket = secrets.token_urlsafe(32)
            link = c.execute("""insert into mcp_links(client_name, client_sha256, redirect_uri, code_challenge, ticket_sha256, expires_at)
                                values (%s,%s,%s,%s,%s, now() + interval '20 minutes') returning id""", (name, me, body.redirect_uri, body.code_challenge, auth.token_hash(ticket))).fetchone()
    # no key exists for this row: a random hash that nothing matches
    kid = ctx.conn.execute("""insert into api_keys(tenant_id, name, key_prefix, key_hash, created_by, link_id, link_ready, tools, sources, note, expires_at)
                              values (%(t)s,%(n)s,'',%(h)s,%(u)s,%(l)s,false,%(tools)s,%(src)s,nullif(%(note)s,''), case when %(d)s > 0 then now() + %(d)s * interval '1 day' end)
                              on conflict (link_id, tenant_id) where link_id is not null do update set created_by=excluded.created_by, tools=excluded.tools, sources=excluded.sources,
                                note=excluded.note, expires_at=excluded.expires_at returning id""",
                           {"t": ctx.tenant_id, "n": name, "h": auth.token_hash(secrets.token_urlsafe(32)), "u": ctx.user_id, "l": link["id"], "tools": body.tools, "src": body.sources,
                            "note": body.note.strip(), "d": body.days}).fetchone()["id"]
    audit(ctx, "api_keys", kid, "AI tool allowed", None, {"name": name, "goes_to": _place(body.redirect_uri)[1], "tools": body.tools, "sources": body.sources, "days": body.days})
    return reply(ctx, {"ticket": ticket})


class Finish(BaseModel, extra="forbid"):
    ticket: str = Field(max_length=60)
    state: str = Field("", max_length=1000)


@r.post("/api/oauth/finish")
def finish(body: Finish, request: Request):
    """The last button. No session is needed: the ticket was only ever given to the page that got a yes."""
    throttle(f"mcp-finish:{auth.caller(request)}", 30, 600, "Too many tries. Wait a few minutes.")
    code = secrets.token_urlsafe(32)
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        # five minutes: Antigravity asks the person to copy the code across by hand
        link = c.execute("""update mcp_links set ticket_sha256=null, code_sha256=%s, expires_at=now() + interval '5 minutes'
                            where ticket_sha256=%s and expires_at > now() and revoked_at is null returning redirect_uri""", (auth.token_hash(code), auth.token_hash(body.ticket))).fetchone()
    if not link:
        raise ApiError(409, "start_again", "This took too long. Start again from your AI tool.")
    return {"to": _back(link["redirect_uri"], request, body.state, code=code)}


# ---- the tool collects its tokens
def _bad(error: str, status: int = 400):
    return JR({"error": error}, status_code=status, headers={"Cache-Control": "no-store"})


def _tokens(c, link_id) -> JR:
    a, f = "lat_" + secrets.token_urlsafe(32), "lrt_" + secrets.token_urlsafe(32)
    c.execute("delete from mcp_tokens where link_id=%s and expires_at < now()", (link_id,))
    c.execute("""insert into mcp_tokens(sha256, link_id, kind, expires_at) values (%s,%s,'access', now() + %s * interval '1 second'), (%s,%s,'refresh', now() + %s * interval '1 day')""",
              (auth.token_hash(a), link_id, ACCESS_SECONDS, auth.token_hash(f), link_id, REFRESH_DAYS))
    return JR({"access_token": a, "token_type": "Bearer", "expires_in": ACCESS_SECONDS, "refresh_token": f}, headers={"Cache-Control": "no-store"})


def _revoke(c, link_id):
    c.execute("update mcp_links set revoked_at=coalesce(revoked_at, now()) where id=%s", (link_id,))
    c.execute("update api_keys set revoked_at=coalesce(revoked_at, now()) where link_id=%s", (link_id,))
    c.execute("delete from mcp_tokens where link_id=%s", (link_id,))


@r.post("/api/oauth/token")
def token(request: Request, grant_type: str = Form(""), client_id: str = Form(""), code: str = Form(""), redirect_uri: str = Form(""), code_verifier: str = Form(""),
          refresh_token: str = Form("")):
    throttle(f"mcp-token:{auth.caller(request)}", 120, 60, "Too many tries. Wait a minute.")
    me = auth.token_hash(client_id)
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:  # every answer below is returned, not raised, so a revocation is kept
        if grant_type == "authorization_code":
            link = c.execute("select * from mcp_links where code_sha256=%s and revoked_at is null for update", (auth.token_hash(code),)).fetchone()
            if not link:
                return _bad("invalid_grant")
            if link["code_used_at"]:  # the same code twice: somebody else has it too
                _revoke(c, link["id"])
                return _bad("invalid_grant")
            made = base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest()).decode().rstrip("=")
            fits = hmac.compare_digest(made, link["code_challenge"]) and link["client_sha256"] == me and link["redirect_uri"] == redirect_uri
            if not fits or not c.execute("select 1 from mcp_links where id=%s and expires_at > now()", (link["id"],)).fetchone():
                _revoke(c, link["id"])
                return _bad("invalid_grant")
            c.execute("update mcp_links set code_used_at=now() where id=%s", (link["id"],))
            c.execute("update api_keys set link_ready=true where link_id=%s", (link["id"],))
            return _tokens(c, link["id"])
        if grant_type == "refresh_token":
            row = c.execute("""select l.id, l.client_sha256, t.used_at < now() - %s * interval '1 second' as stolen from mcp_tokens t join mcp_links l on l.id = t.link_id
                               where t.sha256=%s and t.kind='refresh' and t.expires_at > now() and l.revoked_at is null for update of t""",
                            (RETRY_SECONDS, auth.token_hash(refresh_token))).fetchone()
            if not row or row["client_sha256"] != me:
                return _bad("invalid_grant")
            if row["stolen"]:  # used before, and not just now by a second window of the same tool: end the whole connection
                _revoke(c, row["id"])
                return _bad("invalid_grant")
            if not c.execute("select 1 from api_keys where link_id=%s and revoked_at is null and (expires_at is null or expires_at > now())", (row["id"],)).fetchone():
                return _bad("invalid_grant")
            c.execute("update mcp_tokens set used_at=coalesce(used_at, now()) where sha256=%s", (auth.token_hash(refresh_token),))
            return _tokens(c, row["id"])
    return _bad("unsupported_grant_type")


@r.post("/api/oauth/revoke")
def revoke(request: Request, token: str = Form("")):
    """The tool signs out: the whole connection ends. The answer is the same for an unknown token."""
    throttle(f"mcp-token:{auth.caller(request)}", 120, 60, "Too many tries. Wait a minute.")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        if row := c.execute("select link_id from mcp_tokens where sha256=%s", (auth.token_hash(token),)).fetchone():
            _revoke(c, row["link_id"])
    return JR({})
