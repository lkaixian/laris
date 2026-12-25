"""Cohorts, the business side and the platform admin side. A cohort is a group of businesses a partner organisation (an agency, a chamber) follows.
A business joins only when its owner types a join code and accepts the wording below; leaving stops sharing from that day. The database holds the rules
(db/migrations/0016_cohorts.sql): memberships are written only by cohort_join / cohort_leave / cohort_show_name."""
import re
import secrets
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, BackgroundTasks, Request
from pydantic import BaseModel, Field

from .. import auth, db, pipeline, snapshots
from ..errors import ApiError
from ..invite_mail import partner_invite_mail
from .chat_check import DISTRICTS
from .deps import Depends, JR, Ctx, audit, read_ctx, reply, require_owner, svc, throttle, write_ctx
from .invites import _base
from .license_routes import _all_tenants, _owner_email
from .signup import Email

from ..flags import need  # noqa: E402
r = APIRouter(prefix="/api", dependencies=[need("COHORT")])
# What the partner is shown, in the order the owner reads it. The web puts each key into words (four languages). Change a key or what it means: change the version,
# so a business that joined under the old wording is not taken to have accepted the new one.
CONSENT_VERSION = "2026-12-v1"
SEES = ("count", "weekly", "checks", "name", "leave")
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0 O 1 I
District = Literal[DISTRICTS]  # type: ignore[valid-type]


def new_code() -> str:
    raw = "".join(secrets.choice(ALPHABET) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


def code_hash(code: str) -> str:
    return auth.token_hash(re.sub(r"[^A-Z0-9]", "", code.upper()))


# ---------------------------------------------------------------- the business (owner)
class Code(BaseModel, extra="forbid"):
    code: str = Field(min_length=6, max_length=24)


class Join(Code):
    show_name: bool
    district: District | None = None
    consent_version: str = Field(max_length=40)


class ShowName(BaseModel, extra="forbid"):
    show_name: bool


@r.get("/settings/cohort")
def mine(ctx: Ctx = Depends(read_ctx)):
    require_owner(ctx)
    return reply(ctx, {"version": CONSENT_VERSION, "sees": SEES, "districts": DISTRICTS,
                       "mine": ctx.conn.execute("select cohort_mine(%s) as j", (ctx.tenant_id,)).fetchone()["j"]})


@r.post("/settings/cohort/preview")
def preview(body: Code, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    throttle(f"cohort-code:{ctx.tenant_id}", 10, 3600, "Too many tries. Try again later.")
    row = ctx.conn.execute("select cohort_preview(%s) as j", (code_hash(body.code),)).fetchone()["j"]
    if not row:
        raise ApiError(404, "code_invalid", "This code is not valid.")  # unknown, revoked and closed look the same
    return reply(ctx, row)


@r.post("/settings/cohort/join", status_code=201)
def join(body: Join, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    if body.consent_version != CONSENT_VERSION:
        raise ApiError(409, "consent_changed", "The wording changed. Read it again and confirm.")
    throttle(f"cohort-code:{ctx.tenant_id}", 10, 3600, "Too many tries. Try again later.")
    today = pipeline.today_my()
    try:
        row = ctx.conn.execute("select cohort_join(%s,%s,%s,%s,%s,%s) as j", (ctx.tenant_id, code_hash(body.code), body.show_name, body.district, body.consent_version, today)).fetchone()["j"]
    except psycopg.errors.UniqueViolation:
        raise ApiError(409, "already_member", "This business is already in that cohort.")
    if not row:
        raise ApiError(404, "code_invalid", "This code is not valid.")
    snapshots.put(ctx.conn, ctx.tenant_id, today)  # the starting point the before / after is measured from
    audit(ctx, "cohort_members", ctx.tenant_id, f"joined cohort {row['name']} (consent {CONSENT_VERSION}, name shown: {body.show_name})")
    return reply(ctx, row, 201)


@r.post("/settings/cohort/name")
def set_name(body: ShowName, ctx: Ctx = Depends(write_ctx)):
    require_owner(ctx)
    n = ctx.conn.execute("select cohort_show_name(%s,%s) as n", (ctx.tenant_id, body.show_name)).fetchone()["n"]
    if n:
        audit(ctx, "cohort_members", ctx.tenant_id, f"cohort name display {'on' if body.show_name else 'off'}")
    return reply(ctx, {"ok": True})


@r.delete("/settings/cohort")
def leave(ctx: Ctx = Depends(write_ctx)):
    """Leave every cohort. Sharing stops today: snapshots from today on are not counted, and the business is no longer in the head count."""
    require_owner(ctx)
    n = ctx.conn.execute("select cohort_leave(%s,%s) as n", (ctx.tenant_id, pipeline.today_my())).fetchone()["n"]
    if n:
        audit(ctx, "cohort_members", ctx.tenant_id, "left the cohort")
    return reply(ctx, {"left": n})


# ---------------------------------------------------------------- the platform admin (the owner whose verified email is LICENSE_ISSUER_EMAIL)
def _admin(ctx: Ctx):
    import os
    issuer = os.environ.get("LICENSE_ISSUER_EMAIL", "").strip().lower()
    if not (not db.STORE.get() and ctx.owner and issuer and _owner_email(ctx) == issuer):
        raise ApiError(404, "not_found", "Not found.")  # the page does not advertise itself


class NewCohort(BaseModel, extra="forbid"):
    name: str = Field(min_length=2, max_length=120)
    partner: str = Field(min_length=2, max_length=120)
    synthetic: bool = False


class NewPartner(BaseModel, extra="forbid"):
    email: Email


def _fresh_code(c, cohort_id) -> str:
    code = new_code()
    c.execute("update cohort_join_codes set revoked_at = now() where cohort_id=%s and revoked_at is null", (cohort_id,))
    c.execute("insert into cohort_join_codes(cohort_id, code_hash) values (%s,%s)", (cohort_id, code_hash(code)))
    return code


@r.post("/admin/cohorts", status_code=201)
def create_cohort(body: NewCohort, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    name, partner = " ".join(body.name.split()), " ".join(body.partner.split())
    with _all_tenants(ctx):
        c = ctx.conn
        org = c.execute("select id from partner_orgs where lower(name)=lower(%s)", (partner,)).fetchone()
        org_id = org["id"] if org else c.execute("insert into partner_orgs(name) values (%s) returning id", (partner,)).fetchone()["id"]
        if c.execute("select 1 from cohorts where org_id=%s and lower(name)=lower(%s)", (org_id, name)).fetchone():
            raise ApiError(409, "cohort_exists", "That partner already has a cohort with this name.")
        cid = c.execute("insert into cohorts(org_id, name, synthetic) values (%s,%s,%s) returning id", (org_id, name, body.synthetic)).fetchone()["id"]
        code = _fresh_code(c, cid)
    audit(ctx, "cohorts", cid, f"cohort created for {partner}")
    return reply(ctx, {"id": cid, "name": name, "partner": partner, "synthetic": body.synthetic, "join_code": code}, 201)  # the code is shown once

@r.post("/admin/cohorts/demo", status_code=201)
def demo_cohort(ctx: Ctx = Depends(write_ctx)):
    """Load the synthetic Johor cohort (ten invented SMEs, twelve weeks). Once; a second call returns the same cohort."""
    _admin(ctx)
    with _all_tenants(ctx):
        cid = ctx.conn.execute("select seed_johor_cohort(%s,%s,%s,%s) as c", ("SAMPLE Programme Partner (synthetic)", "SAMPLE Johor SME cohort (synthetic)", "signage", 20)).fetchone()["c"]
    audit(ctx, "cohorts", cid, "synthetic demo cohort loaded")
    return reply(ctx, {"id": cid, "synthetic": True}, 201)


@r.get("/admin/cohorts")
def list_cohorts(ctx: Ctx = Depends(read_ctx)):
    """Names and counts only: the admin does not see a business's figures either."""
    _admin(ctx)
    with _all_tenants(ctx):
        rows = ctx.conn.execute("""select c.id, c.name, g.name as partner, c.synthetic, c.created_at,
                                          (select count(*) from cohort_members m where m.cohort_id=c.id and m.left_on is null) as members,
                                          (select count(*) from partner_users u where u.org_id=c.org_id and u.active) as partner_accounts
                                   from cohorts c join partner_orgs g on g.id=c.org_id order by c.created_at desc, c.id limit 200""").fetchall()
    return reply(ctx, rows)


@r.post("/admin/cohorts/{cid}/join-code", status_code=201)
def new_join_code(cid: UUID, ctx: Ctx = Depends(write_ctx)):
    """A new code; the old one stops working. Shown once."""
    _admin(ctx)
    with _all_tenants(ctx):
        if not ctx.conn.execute("select 1 from cohorts where id=%s", (cid,)).fetchone():
            raise ApiError(404, "not_found", "cohort not found")
        code = _fresh_code(ctx.conn, cid)
    audit(ctx, "cohorts", cid, "join code replaced")
    return reply(ctx, {"join_code": code}, 201)


@r.post("/admin/cohorts/{cid}/partner-invites", status_code=201)
def invite_partner(cid: UUID, body: NewPartner, request: Request, bg: BackgroundTasks, ctx: Ctx = Depends(write_ctx)):
    """An emailed link for a person at the partner organisation; the account it creates belongs to no business and reads cohort figures only."""
    _admin(ctx)
    throttle(f"partner-invite:{ctx.tenant_id}", 20, 3600, "Too many invitations. Try again later.")
    token = secrets.token_urlsafe(32)
    with _all_tenants(ctx):
        c = ctx.conn
        co = c.execute("select c.name, c.org_id, g.name as partner from cohorts c join partner_orgs g on g.id=c.org_id where c.id=%s", (cid,)).fetchone()
        if not co:
            raise ApiError(404, "not_found", "cohort not found")
        if c.execute("select 1 from partner_users where email=%s", (body.email,)).fetchone():
            raise ApiError(409, "already_member", "That person already has a partner account.")
        c.execute("update partner_invites set status='revoked' where org_id=%s and email=%s and status='pending'", (co["org_id"], body.email))
        iid = c.execute("insert into partner_invites(org_id, email, token_sha256) values (%s,%s,%s) returning id", (co["org_id"], body.email, auth.token_hash(token))).fetchone()["id"]
    audit(ctx, "partner_invites", iid, "partner invitation sent")
    bg.add_task(svc(request).mail, body.email, *partner_invite_mail(co["partner"], co["name"], f"{_base(request)}/#/partner-invite?token={token}"), category="invite")
    return reply(ctx, {"id": iid, "email": body.email}, 201)
