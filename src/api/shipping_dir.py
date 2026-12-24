"""The shipping company directory (switch CROSSBORDER_SHIPPING): platform-wide, curated by the platform admin only. Businesses read active companies (GET /api/shipping/directory);
the public "Apply to be listed" form lands in an admin queue and never publishes by itself. "Verified by LARIS on <date>" is set only by the admin. LARIS does not ship, book or
price anything; no company can pay for placement (D-33). Nothing here calls a model, and nothing invents a company: the directory starts empty (docs/crossborder/SEEDING.md)."""
import csv
import io
import re
from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field, field_validator

from .. import auth, opportunity, pipeline, shipping_rank
from ..countries import CODES
from ..errors import ApiError
from ..flags import need
from .cohorts import _admin
from .deps import Depends, Ctx, audit, read_ctx, reply, require_perm, throttle, write_ctx
from .inbox import EMAIL
from .license_routes import _all_tenants

r = APIRouter(prefix="/api", dependencies=[need("CROSSBORDER_SHIPPING")])
SERVICES = ("sea_fcl", "sea_lcl", "air", "courier", "road_sg_jb", "rail")
SITE = re.compile(r"^https://[A-Za-z0-9.-]+(/[^\s<>\"]*)?$")
COLS = ("name", "legal_entity", "country", "reg_no", "website", "contact_name", "contact_email", "contact_phone", "services", "lanes", "handles", "licences", "languages", "min_shipment")


class CompanyIn(BaseModel, extra="forbid"):
    name: str = Field(min_length=2, max_length=120)
    legal_entity: str | None = Field(None, max_length=160)
    country: str
    reg_no: str | None = Field(None, max_length=40)
    website: str | None = Field(None, max_length=200)
    contact_name: str | None = Field(None, max_length=80)
    contact_email: str | None = Field(None, max_length=254)
    contact_phone: str | None = Field(None, pattern=r"^[0-9+() -]{6,30}$")
    services: list[Literal["sea_fcl", "sea_lcl", "air", "courier", "road_sg_jb", "rail"]] = Field(default_factory=list, max_length=6)
    lanes: list[str] = Field(default_factory=list, max_length=20)
    handles: str | None = Field(None, max_length=300)
    licences: list[str] = Field(default_factory=list, max_length=10)
    languages: list[str] = Field(default_factory=list, max_length=6)
    min_shipment: str | None = Field(None, max_length=80)

    @field_validator("country")
    @classmethod
    def _country(cls, v):
        v = v.strip().upper()
        if v not in CODES:
            raise ValueError("country must be an ISO 3166-1 code such as CN or SG")
        return v

    @field_validator("website")
    @classmethod
    def _site(cls, v):
        v = (v or "").strip() or None
        if v and not SITE.fullmatch(v):
            raise ValueError("website must start with https://")
        return v

    @field_validator("contact_email")
    @classmethod
    def _mail(cls, v):
        v = (v or "").strip().lower() or None
        if v and not EMAIL.fullmatch(v):
            raise ValueError("check the email address")
        return v

    @field_validator("languages")
    @classmethod
    def _langs(cls, v):
        if not all(re.fullmatch(r"[a-z]{2}", x) for x in v):
            raise ValueError("languages are two-letter codes such as en, zh, ms")
        return v


class ApplyIn(CompanyIn):
    contact_email: str = Field(max_length=254)
    contact_phone: None = None  # public applicants give an email only; the admin adds a phone after checking

    @field_validator("name", "legal_entity", "reg_no", "contact_name", "handles", "min_shipment")
    @classmethod
    def _plain(cls, v):
        return opportunity.clean(v) if v else v

    @field_validator("lanes", "licences")
    @classmethod
    def _plain_list(cls, v):
        return [opportunity.clean(x) for x in v if x.strip()]


def _log(ctx: Ctx, cid, event: str):
    ctx.conn.execute("insert into shipping_company_log(company_id, actor, event) values (%s,%s,%s)", (cid, str(ctx.user_id), event))
    audit(ctx, "shipping_companies", cid, event)


# ------------------------------------------------------------------ a business: read the directory
@r.get("/shipping/directory")
def directory(view: str = "recommended", ctx: Ctx = Depends(read_ctx)):
    """view=recommended (checked licences, then on-time record) or community (ratings from real shipments): a different order, the same companies."""
    require_perm(ctx, "manage_contacts")
    if view not in shipping_rank.VIEWS:
        raise ApiError(422, "bad_view", "view is recommended or community")
    rows = ctx.conn.execute("select shipping_directory() as d").fetchone()["d"]
    stats = ctx.conn.execute("select shipping_stats() as s").fetchone()["s"]
    for c in rows:
        c["stats"] = stats.get(c["id"])  # None below 5 finished shipments recorded on LARIS: "Not enough history"
    return reply(ctx, {"companies": shipping_rank.order_companies(rows, view), "view": view, "basis": shipping_rank.BASIS[view], "note": "LARIS lists companies; it does not ship goods, book, or guarantee any company. A company marked 'LARIS may receive a fee' pays LARIS a referral fee; this never changes any ranking."})


# ------------------------------------------------------------------ the public application
@r.post("/public/shipping/apply", status_code=202)
def apply(body: ApplyIn, request: Request):
    ip = auth.client_ip(request)
    throttle(f"ship-ip:{ip}", 3, 86400, "Too many applications from this network. Try again tomorrow.")
    throttle("ship-all", 100, 86400, "Applications are busy. Try again later.")
    throttle(f"ship-mail:{auth.token_hash(body.contact_email)}", 2, 86400, "Too many applications for this email address today.")
    from .. import db
    with db.tx("staff", "applicant:shipping", tenant=db.ALL_TENANTS) as c:
        c.execute("""insert into shipping_applications(name, legal_entity, country, reg_no, website, contact_name, contact_email, services, lanes, handles, licences, languages, min_shipment)
                     values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                  (body.name, body.legal_entity, body.country, body.reg_no, body.website, body.contact_name, body.contact_email, body.services, body.lanes, body.handles,
                   body.licences, body.languages, body.min_shipment))
    return {"ok": True}  # the same answer whatever the email; the queue is read by the admin only


# ------------------------------------------------------------------ the platform admin
@r.get("/admin/shipping")
def admin_list(ctx: Ctx = Depends(read_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        c = ctx.conn.execute("select * from shipping_companies order by status, name").fetchall()
        a = ctx.conn.execute("select * from shipping_applications where status='pending' order by created_at limit 200").fetchall()
        lg = ctx.conn.execute("select l.at, l.actor, l.event, s.name from shipping_company_log l left join shipping_companies s on s.id=l.company_id order by l.at desc limit 50").fetchall()
    return reply(ctx, {"companies": c, "applications": a, "log": lg})


@r.post("/admin/shipping/companies", status_code=201)
def admin_add(body: CompanyIn, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        row = ctx.conn.execute("""insert into shipping_companies(name, legal_entity, country, reg_no, website, contact_name, contact_email, contact_phone, services, lanes, handles,
                                  licences, languages, min_shipment) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                                (body.name, body.legal_entity, body.country, body.reg_no, body.website, body.contact_name, body.contact_email, body.contact_phone, body.services,
                                 body.lanes, body.handles, body.licences, body.languages, body.min_shipment)).fetchone()
        _log(ctx, row["id"], "company added (paused, not verified)")
    return reply(ctx, {"id": row["id"]}, 201)


@r.put("/admin/shipping/companies/{cid}")
def admin_edit(cid: UUID, body: CompanyIn, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        old = ctx.conn.execute("select licences from shipping_companies where id=%s and status <> 'removed' for update", (cid,)).fetchone()
        if not old:
            raise ApiError(404, "not_found", "not found")
        # changing what the company claims withdraws any earlier verification: the check was of the old claims
        ctx.conn.execute("""update shipping_companies set name=%s, legal_entity=%s, country=%s, reg_no=%s, website=%s, contact_name=%s, contact_email=%s, contact_phone=%s,
                            services=%s, lanes=%s, handles=%s, licences=%s, languages=%s, min_shipment=%s, updated_at=now(),
                            licences_verified_on = case when licences = %s then licences_verified_on end where id=%s""",
                         (body.name, body.legal_entity, body.country, body.reg_no, body.website, body.contact_name, body.contact_email, body.contact_phone, body.services,
                          body.lanes, body.handles, body.licences, body.languages, body.min_shipment, body.licences, cid))
        _log(ctx, cid, "company details edited")
    return reply(ctx, {"ok": True})


class VerifyIn(BaseModel, extra="forbid"):
    confirm: Literal[True]  # the admin has actually checked the licences at the issuing body


@r.post("/admin/shipping/companies/{cid}/verify")
def admin_verify(cid: UUID, body: VerifyIn, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        n = ctx.conn.execute("update shipping_companies set licences_verified_on=%s, updated_at=now() where id=%s and status <> 'removed'", (pipeline.today_my(), cid)).rowcount
        if not n:
            raise ApiError(404, "not_found", "not found")
        _log(ctx, cid, "licences verified by the platform admin")
    return reply(ctx, {"ok": True})


class StatusIn(BaseModel, extra="forbid"):
    status: Literal["active", "paused", "removed"]
    note: str | None = Field(None, max_length=200)


@r.post("/admin/shipping/companies/{cid}/status")
def admin_status(cid: UUID, body: StatusIn, ctx: Ctx = Depends(write_ctx)):
    _admin(ctx)
    with _all_tenants(ctx):
        n = ctx.conn.execute("update shipping_companies set status=%s, updated_at=now() where id=%s and status <> 'removed'", (body.status, cid)).rowcount
        if not n:
            raise ApiError(404, "not_found", "not found")
        _log(ctx, cid, f"status set to {body.status}" + (f": {opportunity.clean(body.note)}" if body.note else ""))
    return reply(ctx, {"ok": True})


class ReferralIn(BaseModel, extra="forbid"):
    referral_fee: bool


@r.post("/admin/shipping/companies/{cid}/referral")
def admin_referral(cid: UUID, body: ReferralIn, ctx: Ctx = Depends(write_ctx)):
    """Mark whether LARIS may receive a referral fee for this company. It only adds the label on the card; nothing in the ranking reads it."""
    _admin(ctx)
    with _all_tenants(ctx):
        if not ctx.conn.execute("update shipping_companies set referral_fee=%s where id=%s and status <> 'removed'", (body.referral_fee, cid)).rowcount:
            raise ApiError(404, "not_found", "not found")
        _log(ctx, cid, f"referral fee label set to {body.referral_fee}")
    return reply(ctx, {"ok": True})


class DecideIn(BaseModel, extra="forbid"):
    approve: bool
    note: str | None = Field(None, max_length=300)


@r.post("/admin/shipping/applications/{aid}/decide")
def admin_decide(aid: UUID, body: DecideIn, ctx: Ctx = Depends(write_ctx)):
    """Approve: a paused, unverified company is created from the application (the admin then checks it and sets it active). Reject: the application is closed."""
    _admin(ctx)
    with _all_tenants(ctx):
        a = ctx.conn.execute("select * from shipping_applications where id=%s and status='pending' for update", (aid,)).fetchone()
        if not a:
            raise ApiError(404, "not_found", "not found")
        cid = None
        if body.approve:
            cid = ctx.conn.execute("""insert into shipping_companies(name, legal_entity, country, reg_no, website, contact_name, contact_email, services, lanes, handles, licences, languages, min_shipment)
                                      values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                                   (a["name"], a["legal_entity"], a["country"], a["reg_no"], a["website"] if a["website"] and SITE.fullmatch(a["website"]) else None, a["contact_name"],
                                    a["contact_email"], a["services"], a["lanes"], a["handles"], a["licences"], a["languages"], a["min_shipment"])).fetchone()["id"]
            _log(ctx, cid, "company created from an application (paused, not verified)")
        ctx.conn.execute("update shipping_applications set status=%s, decision_note=%s, company_id=%s, decided_at=now() where id=%s",
                         ("approved" if body.approve else "rejected", opportunity.clean(body.note) if body.note else None, cid, aid))
    return reply(ctx, {"ok": True, "company_id": cid})


class ImportIn(BaseModel, extra="forbid"):
    csv: str = Field(max_length=200_000)


@r.post("/admin/shipping/import")
def admin_import(body: ImportIn, ctx: Ctx = Depends(write_ctx)):
    """Add companies from CSV text (header: name,legal_entity,country,reg_no,website,contact_name,contact_email,contact_phone,services,lanes,handles,licences,languages,min_shipment;
    list cells are separated by ';'). Every row is checked like a single add. Rows are created paused and unverified; a bad row is reported and skipped; at most 200 rows."""
    _admin(ctx)
    rd = csv.DictReader(io.StringIO(body.csv))
    if not rd.fieldnames or "name" not in rd.fieldnames or "country" not in rd.fieldnames:
        raise ApiError(422, "bad_csv", "the first line must be the column names, including name and country")
    made, errors = 0, []
    for i, row in enumerate(rd, 2):
        if i > 201:
            errors.append({"line": i, "error": "more than 200 rows: import the rest in another file"})
            break
        try:
            v = {k: (row.get(k) or "").strip() for k in COLS}
            for k in ("services", "lanes", "licences", "languages"):
                v[k] = [x.strip() for x in v[k].split(";") if x.strip()]
            c = CompanyIn(**{k: (x if x != "" and x != [] else None) if k not in ("services", "lanes", "licences", "languages") else x for k, x in v.items()})
        except Exception as e:  # a row problem names the line, never the row values
            errors.append({"line": i, "error": str(e).splitlines()[0][:150]})
            continue
        with _all_tenants(ctx):
            cid = ctx.conn.execute("""insert into shipping_companies(name, legal_entity, country, reg_no, website, contact_name, contact_email, contact_phone, services, lanes, handles,
                                      licences, languages, min_shipment) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
                                   (c.name, c.legal_entity, c.country, c.reg_no, c.website, c.contact_name, c.contact_email, c.contact_phone, c.services, c.lanes, c.handles, c.licences,
                                    c.languages, c.min_shipment)).fetchone()["id"]
            _log(ctx, cid, "company imported from CSV (paused, not verified)")
        made += 1
    return reply(ctx, {"created": made, "errors": errors})


SAMPLES = [("A", "CN", ["sea_fcl", "sea_lcl"], ["Shenzhen to Pasir Gudang"]), ("B", "CN", ["air", "courier"], ["Shenzhen to Johor Bahru"]),
           ("C", "SG", ["road_sg_jb"], ["Singapore to Johor Bahru"]), ("D", "MY", ["sea_lcl", "rail"], ["Port Klang to Johor Bahru"])]


@r.post("/admin/shipping/demo")
def admin_demo(ctx: Ctx = Depends(write_ctx)):
    """Four clearly synthetic companies for a demo installation. Active, never verified, no real names or contacts. Safe to press twice."""
    _admin(ctx)
    made = 0
    with _all_tenants(ctx):
        for k, country, services, lanes in SAMPLES:
            name = f"SAMPLE Freight {k} (synthetic)"
            if ctx.conn.execute("select 1 from shipping_companies where name=%s", (name,)).fetchone():
                continue
            cid = ctx.conn.execute("""insert into shipping_companies(name, country, services, lanes, handles, languages, min_shipment, synthetic, status)
                                      values (%s,%s,%s,%s,'Synthetic demo company: not real.',%s,'1 pallet','t','active') returning id""",
                                   (name, country, services, lanes, ["en", "zh"] if country == "CN" else ["en"])).fetchone()["id"]
            _log(ctx, cid, "synthetic demo company added")
            made += 1
    return reply(ctx, {"created": made})
