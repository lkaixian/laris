"""The programme-partner side: an account that belongs to no business and reads cohort figures only (db/migrations/0016_cohorts.sql).
A partner signs in here with its own token (partner_sessions), never a business token. Its requests run in the database with NO tenant set, so no
business table is visible to it; the only door to business figures is partner_cohort_report(), which returns aggregates (at least 3 businesses),
plus a name and district only for a business whose owner ticked "show my name"."""
import logging
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import auth, cohort_pdf, db, pipeline
from ..errors import ApiError
from .chat_check import GAPS
from .deps import throttle
from .signup import Email

log = logging.getLogger("laris")
from ..flags import need  # noqa: E402
r = APIRouter(prefix="/api/partner", dependencies=[need("COHORT")])
INVALID = (404, "invite_invalid", "This invitation is no longer valid")
HOURS = 12


class Login(BaseModel, extra="forbid"):
    email: Email
    password: str = Field(min_length=1, max_length=200)


class Preview(BaseModel, extra="forbid"):
    token: str = Field(min_length=1, max_length=200)


class Accept(Preview):
    name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=auth.MIN_PASSWORD, max_length=200)


def partner(request: Request) -> dict:
    """The signed-in partner account, from its own session token; a business token or the shared demo token is not one."""
    got = request.headers.get("authorization", "")
    if not got.startswith("Bearer "):
        raise ApiError(401, "bad_token", "missing or invalid bearer token")
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        row = c.execute("""select u.id, u.name, u.org_id, g.name as org from partner_sessions s join partner_users u on u.id = s.partner_id and u.active
                           join partner_orgs g on g.id = u.org_id where s.token_sha256=%s and s.expires_at > now()""", (auth.token_hash(got[7:]),)).fetchone()
    if not row:
        raise ApiError(401, "bad_token", "missing or invalid bearer token")
    return row


def _call(p: dict, sql: str, *args):
    """One query as the partner: no tenant is set, so every business table is empty to it; only the SECURITY DEFINER functions answer."""
    with db.tx("partner", str(p["id"]), tenant="") as c:
        return c.execute(sql, args).fetchone()["j"]


@r.post("/login")
def login(body: Login, request: Request):
    ip, key = auth.client_ip(request), f"partner:{body.email}|{auth.client_ip(request)}"
    locked = ApiError(429, "too_many_attempts", "Too many failed sign-ins. Wait a few minutes and try again.")
    if auth.throttled(key, ip, f"partner:{body.email}"):
        raise locked
    with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
        u = c.execute("select u.id, u.name, u.password_hash, g.name as org from partner_users u join partner_orgs g on g.id = u.org_id where u.email=%s and u.active", (body.email,)).fetchone()
        ok = auth.verify_password(body.password, u["password_hash"] if u else None)  # one scrypt either way: timing does not reveal which emails exist
        if not (u and ok):
            auth.failed(key, ip, f"partner:{body.email}")
            raise ApiError(401, "bad_credentials", "Wrong email or password.")
        auth.cleared(key)
        tok = secrets.token_urlsafe(32)
        exp = c.execute("insert into partner_sessions(token_sha256, partner_id, expires_at) values (%s,%s, now() + %s * interval '1 hour') returning expires_at",
                        (auth.token_hash(tok), u["id"], HOURS)).fetchone()["expires_at"]
        c.execute("delete from partner_sessions where expires_at < now()")
    return {"token": tok, "expires_at": exp.isoformat(), "partner": {"name": u["name"], "org": u["org"]}}


@r.post("/logout")
def logout(request: Request):
    got = request.headers.get("authorization", "")
    if got.startswith("Bearer "):
        with db.tx("staff", "", tenant=db.ALL_TENANTS) as c:
            c.execute("delete from partner_sessions where token_sha256=%s", (auth.token_hash(got[7:]),))
    return {"ok": True}


@r.post("/invite/preview")
def preview(body: Preview, request: Request):
    throttle(f"partner-invite-preview:ip:{auth.client_ip(request)}", 30, 900, "Too many requests. Try again later.")
    with db.tx("staff", "invite", tenant=db.ALL_TENANTS) as c:
        row = c.execute("""select g.name as partner, i.email from partner_invites i join partner_orgs g on g.id = i.org_id
                           where i.token_sha256=%s and i.status='pending' and i.expires_at > now()""", (auth.token_hash(body.token),)).fetchone()
    if not row:
        raise ApiError(*INVALID)
    return row


@r.post("/invite/accept", status_code=201)
def accept(body: Accept, request: Request):
    throttle(f"partner-invite-accept:ip:{auth.client_ip(request)}", 20, 900, "Too many requests. Try again later.")
    with db.tx("staff", "invite", tenant=db.ALL_TENANTS) as c:
        inv = c.execute("""update partner_invites set status='accepted', accepted_at=now() where token_sha256=%s and status='pending' and expires_at > now()
                           returning org_id, email""", (auth.token_hash(body.token),)).fetchone()  # the update is the lock: one accept per token
        if not inv:
            raise ApiError(*INVALID)
        if why := auth.weak_password(body.password, inv["email"]):
            raise ApiError(422, "weak_password", why)
        if c.execute("select 1 from partner_users where email=%s", (inv["email"],)).fetchone():
            raise ApiError(409, "already_member", "That email already has a partner account.")
        c.execute("insert into partner_users(org_id, name, email, password_hash) values (%s,%s,%s,%s)", (inv["org_id"], body.name, inv["email"], auth.hash_password(body.password)))
    return {"ok": True}


@r.get("/me")
def me(p: dict = Depends(partner)):
    return {"name": p["name"], "org": p["org"], "cohorts": _call(p, "select partner_cohorts(%s) as j", p["id"])}


def report(p: dict, cid) -> dict:
    """The cohort's figures for this partner: the database's aggregates plus the shares and the top three gaps worked out from them by fixed rules."""
    rep = _call(p, "select partner_cohort_report(%s,%s) as j", p["id"], cid)
    if rep is None:
        raise ApiError(404, "not_found", "cohort not found")  # not this partner's cohort looks like no cohort
    for x in rep["checks"]:
        x["pct"] = round(100 * x["passing"] / x["total"]) if x["total"] else None
    gaps = sorted((x for x in rep["checks"] if x["total"] and x["passing"] < x["total"]), key=lambda x: (x["passing"] / x["total"], GAPS.index(x["key"]) if x["key"] in GAPS else 99))
    rep["gaps"] = [{"key": x["key"], "missing": x["total"] - x["passing"], "total": x["total"]} for x in gaps[:3]]
    s = rep["series"]
    rep["now"] = {"week_of": s[-1]["week_of"], "avg": s[-1]["avg"], "median": s[-1]["median"]} if s else None
    rep["range"] = {"from": s[0]["week_of"], "to": s[-1]["week_of"]} if s else None
    rep["generated_on"] = pipeline.today_my().isoformat()
    return rep


@r.get("/cohorts/{cid}")
def cohort(cid: str, p: dict = Depends(partner)):
    return report(p, _uuid(cid))


@r.get("/cohorts/{cid}/report.pdf")
def cohort_pdf_report(cid: str, lang: str = "en", p: dict = Depends(partner)):
    rep = report(p, _uuid(cid))
    return Response(cohort_pdf.render(rep, lang if lang in ("en", "ms", "zh", "ta") else "en"), media_type="application/pdf",
                    headers={"Content-Disposition": 'attachment; filename="cohort-impact-report.pdf"'})


def _uuid(s: str):
    from uuid import UUID
    try:
        return UUID(s)
    except ValueError:
        raise ApiError(404, "not_found", "cohort not found")
