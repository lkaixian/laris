"""Buying from overseas, phase 2: the import guide ("What to declare and pay") for one overseas supplier PO (switch CROSSBORDER_GUIDE).
LARIS is a guidance and connection platform. It does not ship goods, is not a freight forwarder or customs agent, submits no customs declaration, classifies no goods
and gives no legal or tax advice. Every legal or tax statement comes from a rule card (config/crossborder_rules.yaml); every rate and the HS code are typed in by the
person; no model decides anything here. The only thing this module can send anywhere is the self-billed e-invoice, and only when the owner presses send."""
import calendar
import csv
import io
import re
from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import crossborder_rules as rules
from .. import incoterms, landed_cost, mailer, pipeline
from .. import myinvois as mi
from ..error_words import say
from ..errors import ApiError
from ..flags import need
from . import einvoice as ei
from .deals import load
from .deps import Depends, Ctx, audit, read_ctx, reply, require_owner, require_perm, throttle, write_ctx

r = APIRouter(prefix="/api", dependencies=[need("CROSSBORDER_GUIDE")])
A3 = {"CN": "CHN", "SG": "SGP", "TH": "THA", "VN": "VNM", "ID": "IDN", "IN": "IND", "JP": "JPN", "KR": "KOR", "TW": "TWN", "HK": "HKG", "US": "USA", "DE": "DEU", "GB": "GBR",
      "AU": "AUS", "NZ": "NZL", "PH": "PHL", "MM": "MMR", "KH": "KHM", "LA": "LAO", "BN": "BRN", "BD": "BGD", "PK": "PAK", "LK": "LKA", "TR": "TUR", "AE": "ARE", "FR": "FRA",
      "IT": "ITA", "NL": "NLD", "ES": "ESP", "CA": "CAN"}
FIELDS = ("hs_code", "hs_code_export", "prohibited_checked", "asked_docs", "form_e_received_on", "goods_amount", "insurance_amount", "freight_amount", "fx_rate", "fx_on",
          "fx_source", "duty_pct", "excise_pct", "sales_pct", "rate_source", "fees_myr", "delivery_myr", "est_ship_on", "est_arrival_on", "k1_ref", "cleared_on", "actual_duty", "actual_tax")
T = lambda en, ms: {"en": en, "ms": ms}  # noqa: E731


class FileIn(BaseModel, extra="forbid"):
    hs_code: str | None = Field(None, pattern=r"^\d{10}$")  # the Malaysian import code, typed by the person
    hs_code_export: str | None = Field(None, pattern=r"^\d{8}$")  # the Singapore export code
    prohibited_checked: bool | None = None
    asked_docs: bool | None = None
    form_e_received_on: date | None = None
    goods_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    insurance_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    freight_amount: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    fx_rate: Decimal | None = Field(None, gt=0, max_digits=14, decimal_places=6)
    fx_on: date | None = None
    fx_source: str | None = Field(None, max_length=120)
    duty_pct: Decimal | None = Field(None, ge=0, le=1000, max_digits=6, decimal_places=2)
    excise_pct: Decimal | None = Field(None, ge=0, le=1000, max_digits=6, decimal_places=2)
    sales_pct: Decimal | None = Field(None, ge=0, le=1000, max_digits=6, decimal_places=2)
    rate_source: str | None = Field(None, max_length=200)
    fees_myr: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    delivery_myr: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    est_ship_on: date | None = None
    est_arrival_on: date | None = None
    k1_ref: str | None = Field(None, max_length=60)
    cleared_on: date | None = None
    actual_duty: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)
    actual_tax: Decimal | None = Field(None, ge=0, max_digits=14, decimal_places=2)


def _po(ctx: Ctx, doc_id: UUID) -> tuple[dict, dict, dict]:
    """(purchase order, supplier profile, the business's currency): an overseas supplier PO of this business, or 404. Prices are costs, so both permissions are needed."""
    require_perm(ctx, "manage_contacts")
    require_perm(ctx, "view_costs")
    d = load(ctx, doc_id)
    sp = ctx.conn.execute("""select p.name, p.address, sp.country, sp.currency, sp.foreign_tax_id, sp.languages from parties p left join supplier_profiles sp on sp.supplier_id=p.id
                             where p.id=%s and p.tenant_id=%s""", (d["party_id"], ctx.tenant_id)).fetchone() or {}
    if d["kind"] != "spo" or not sp or (sp.get("country") or "MY") == "MY":
        raise ApiError(404, "not_found", "this is not an overseas purchase order")
    return d, sp, ctx.conn.execute("select currency from tenants where id=%s", (ctx.tenant_id,)).fetchone()


def _file(ctx: Ctx, doc_id: UUID) -> dict | None:
    return ctx.conn.execute("select * from import_files where po_id=%s and tenant_id=%s", (doc_id, ctx.tenant_id)).fetchone()


def due_on(cleared: date) -> date:
    """End of the month after the customs clearance month (rule card my_self_billed_due)."""
    y, m = (cleared.year + (cleared.month == 12), cleared.month % 12 + 1)
    return date(y, m, calendar.monthrange(y, m)[1])


def _estimate(d: dict, f: dict | None, cur: str, mine: str, freight_myr=None) -> tuple[dict | None, list[str]]:
    """freight_myr: a quoted freight price already in ringgit; it replaces the typed freight amount."""
    f = f or {}
    need_ = [k for k in ("duty_pct", "excise_pct", "sales_pct", "insurance_amount", *([] if freight_myr is not None else ["freight_amount"])) if f.get(k) is None]
    if cur != mine and (f.get("fx_rate") is None or not f.get("fx_on") or not f.get("fx_source")):
        need_ += [k for k in ("fx_rate", "fx_on", "fx_source") if not f.get(k)]
    if need_:
        return None, need_
    qty = sum(Decimal(str(x["qty"])) for x in d["lines"])
    est = landed_cost.estimate(goods=f["goods_amount"] if f.get("goods_amount") is not None else d["subtotal"] - d["discount"], insurance=f["insurance_amount"], freight=0 if freight_myr is not None else f["freight_amount"], freight_myr=freight_myr or 0,
                               rate=f["fx_rate"] if cur != mine else 1, duty_pct=f["duty_pct"], excise_pct=f["excise_pct"], sales_pct=f["sales_pct"],
                               fees=f.get("fees_myr") or 0, delivery=f.get("delivery_myr") or 0, qty=qty)
    est["currency"], est["rate"], est["rate_on"], est["rate_source"] = mine, str(f["fx_rate"]) if cur != mine else "1", f.get("fx_on"), f.get("fx_source")
    return est, []


@r.put("/chain/{doc_id}/import-file")
def put_file(doc_id: UUID, body: FileIn, ctx: Ctx = Depends(write_ctx)):
    """Record what the person typed or learned for this overseas order. Nothing here is looked up or decided by LARIS."""
    d, sp, _ = _po(ctx, doc_id)
    sets = body.model_dump(exclude_unset=True)
    if sets.get("hs_code_export") and sp["country"] != "SG":
        raise ApiError(422, "bad_hs", "the 8 digit export code is for Singapore suppliers")
    ctx.conn.execute("insert into import_files(tenant_id, po_id) values (%s,%s) on conflict do nothing", (ctx.tenant_id, doc_id))
    if sets:
        ctx.conn.execute("update import_files set " + ",".join(f"{k}=%({k})s" for k in sets) + ", updated_at=now() where po_id=%(po)s and tenant_id=%(t)s", {**sets, "po": doc_id, "t": ctx.tenant_id})
    f = _file(ctx, doc_id)
    if f["fx_rate"] is not None and not (f["fx_on"] and f["fx_source"]):
        raise ApiError(422, "fx_incomplete", "an exchange rate needs its date and where it came from")
    audit(ctx, "import_files", f["id"], "import file changed: " + ",".join(sorted(sets)))
    return reply(ctx, {"ok": True})


def _cards(*ids: str) -> list[dict]:
    return [rules.card(i) for i in ids]


@r.get("/chain/{doc_id}/import-guide")
def guide(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """What to declare and pay: six steps, each with the rule cards behind it and what is still missing."""
    d, sp, tn = _po(ctx, doc_id)
    f = _file(ctx, doc_id)
    cur, mine, sg = d["currency"] or tn["currency"], tn["currency"], sp["country"] == "SG"
    est, missing = _estimate(d, f, cur, mine)
    fx = f or {}
    cleared = fx.get("cleared_on")
    cmp_ = None
    if est and fx.get("actual_duty") is not None and fx.get("actual_tax") is not None:
        e, a = est["duty"] + est["excise"] + est["sales_tax"], fx["actual_duty"] + fx["actual_tax"]
        cmp_ = {"estimated_duty_and_tax": e, "actual_duty_and_tax": a, "difference": a - e}
    term = incoterms.explain(d["incoterm"], d["incoterm_place"]) if d["incoterm"] else None
    who = term["who"] if term else {}
    sb = ctx.conn.execute("select status from einvoice_submissions where import_file_id=%s and status in ('submitted','valid') limit 1", (f["id"],)).fetchone() if f else None
    steps = [
        {"key": "before", "title": T("1. Before ordering", "1. Sebelum memesan"), "done": bool(f and f["hs_code"] and f["prohibited_checked"] and f["asked_docs"]),
         "cards": _cards("my_hs_lookup", "my_prohibited", "my_docs_before", "my_form_d" if sg else "my_form_e"),
         "lookup_links": [{"label": "Royal Malaysian Customs", "url": "https://www.customs.gov.my"}, *([{"label": "Singapore Customs", "url": "https://www.customs.gov.sg"}] if sg else [])],
         "hs_digits": {"import": rules.params()["hs_digits"]["MY"], **({"export": rules.params()["hs_digits"]["SG"]} if sg else {})}},
        {"key": "cost", "title": T("2. Landed cost estimate", "2. Anggaran kos mendarat"), "done": est is not None, "cards": _cards("my_landed_cost"), "estimate": est, "missing": missing,
         "warnings": ([T("This Incoterm already includes freight or insurance in the goods price: enter 0 for what is included, or the estimate counts it twice.", "Incoterm ini sudah memasukkan tambang atau insurans dalam harga barang: masukkan 0 bagi yang termasuk, atau anggaran mengiranya dua kali.")]
                                                          if d["incoterm"] in ("CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP") else []),
         "currency_note": T(f"Goods, insurance and freight are in {cur}, the order's currency. Convert anything quoted in another currency first.", f"Barang, insurans dan tambang dalam {cur}, mata wang pesanan. Tukar dahulu apa-apa dalam mata wang lain."),
         "label": T("Estimate; customs assesses the final amount.", "Anggaran; kastam menentukan jumlah akhir.")},
        {"key": "declare", "title": T("3. Customs declaration", "3. Pengisytiharan kastam"), "done": bool(f and f["k1_ref"]),
         "cards": _cards("my_k1", *(["sg_export_permit", "sg_checkpoint"] if sg else [])), "pack_csv": f"/api/chain/{doc_id}/declaration-pack"},
        {"key": "after", "title": T("4. After clearance", "4. Selepas pelepasan"), "done": bool(f and f["k1_ref"] and f["cleared_on"] and f["actual_duty"] is not None), "cards": [], "comparison": cmp_},
        {"key": "einvoice", "title": T("5. Self-billed e-invoice", "5. E-invois layan-bil sendiri"), "done": bool(sb), "cards": _cards("my_self_billed", "my_self_billed_due"),
         "due_on": due_on(cleared) if cleared else None, "preview": f"/api/chain/{doc_id}/self-billed"},
        {"key": "records", "title": T("6. Keep your records", "6. Simpan rekod anda"), "done": False, "cards": _cards("my_records")},
    ]
    return reply(ctx, {"po": {"doc_no": d["doc_no"], "currency": cur, "incoterm": d["incoterm"], "place": d["incoterm_place"], "total": d["total"]},
                       "supplier": {"name": sp["name"], "country": sp["country"]}, "variant": "SG" if sg else "CN" if sp["country"] == "CN" else "OTHER",
                       "who_arranges": {"export_clearance": who.get("export_clearance"), "import_clearance": who.get("import_clearance"), "duties_and_taxes": who.get("duties_and_taxes")},
                       "incoterm_warning": term["warning"] if term else None, "file": f, "steps": steps, "footer": rules.FOOTER})


def _cell(v) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s  # a spreadsheet must not run text from a supplier as a formula


@r.get("/chain/{doc_id}/declaration-pack")
def declaration_pack(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """A CSV worksheet for the person or their customs agent. LARIS submits nothing."""
    d, sp, tn = _po(ctx, doc_id)
    f = _file(ctx, doc_id) or {}
    cur = d["currency"] or tn["currency"]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["WORKSHEET FOR YOUR CUSTOMS AGENT - LARIS does not submit customs declarations and does not classify goods. Check every figure."])
    w.writerow(["Purchase order", d["doc_no"]])
    w.writerow(["Supplier", _cell(sp["name"]), "Country of origin / export (check)", sp["country"]])
    w.writerow(["Incoterm", d["incoterm"], "Named place", _cell(d["incoterm_place"])])
    w.writerow(["HS code (entered by you)", f.get("hs_code") or "", "Currency", cur])
    w.writerow([])
    w.writerow(["No", "Description", "Qty", "Unit", "Unit price", "Amount", "Currency"])
    for i, x in enumerate(d["lines"], 1):
        w.writerow([i, _cell(x["description"]), x["qty"], _cell(x.get("uom")), x["unit_price"], landed_cost.q(Decimal(str(x["qty"])) * Decimal(str(x["unit_price"]))), cur])
    w.writerow([])
    est, _ = _estimate(d, f or None, cur, tn["currency"])
    w.writerow(["Estimate (not an assessment)"])
    for k in ("cif", "duty", "excise", "sales_tax", "fees", "delivery", "landed"):
        w.writerow([k, est[k] if est else ""])
    audit(ctx, "import_files", doc_id, "declaration worksheet downloaded")
    return Response(out.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="declaration-{re.sub(r"[^A-Za-z0-9_-]", "_", d["doc_no"])}.csv"'})


# ---------------------------------------------------------------- self-billed e-invoice
def _assemble(ctx: Ctx, doc_id: UUID, now: datetime) -> tuple[dict | None, list[str], dict]:
    d, sp, tn = _po(ctx, doc_id)
    f = _file(ctx, doc_id)
    cur, cfg, prm = d["currency"] or tn["currency"], ei._settings(ctx.conn, ctx.tenant_id), rules.params()
    mine = ei._supplier(ctx.conn, ctx.tenant_id)
    issues = [x for x in mi.problems(mine, {}) if x.startswith("Your business")]
    if not cfg["configured"]:
        issues.insert(0, "Set up your e-invoice details first (TIN, MSIC code, state, postcode, city).")
    if not f or not f["cleared_on"]:
        issues.append("Record the customs clearance date first: the e-invoice is due the month after it.")
    if cur != tn["currency"] and (not f or f["fx_rate"] is None):
        issues.append("Record the exchange rate (with its date and source) first.")
    if sp["country"] not in A3:
        issues.append(f"The supplier's country ({sp['country']}) is not set up for self-billed e-invoices yet.")
    if not (sp["name"] or "").strip() or not (sp["address"] or "").strip():
        issues.append("The supplier's name and address are needed (Address book).")
    tin = (sp["foreign_tax_id"] or "").strip().upper()
    if tin and not re.fullmatch(r"[A-Z0-9]{6,20}", tin):
        issues.append("The supplier's tax ID has characters LHDN's TIN field does not accept (letters and digits only, 6 to 20). Fix it in the supplier's overseas details, or clear it to use the generic foreign-supplier TIN.")
    foreign = {"name": sp["name"], "address": sp["address"], "tin": tin or prm["foreign_supplier_tin"], "brn": "NA",
               "msic": prm["foreign_supplier_msic"], "msic_desc": "Not applicable", "state": "17", "country3": A3.get(sp["country"], "MYS")}
    disc = Decimal(str(d["discount_pct"]))
    lines = [{**x, "amount": landed_cost.q(Decimal(str(x["qty"])) * Decimal(str(x["unit_price"])) * (100 - disc) / 100)} for x in d["lines"]]
    if issues:
        return None, issues, {"po": d}
    try:
        doc = mi.build(kind="self_billed", doc_no="SB-" + d["doc_no"], supplier=foreign, buyer={**mine, "tin": mine["tin"], "brn": mine["brn"]}, lines=lines, tax_total=0, currency=cur, now=now,
                       classification=prm["self_billed_classification"], fx_rate=f["fx_rate"] if cur != tn["currency"] else None)
    except mi.EInvoiceError as e:
        return None, [str(e)], {"po": d}
    if abs(mi.totals(doc)["net"] - landed_cost.q(d["subtotal"] - d["discount"])) > Decimal("0.01") * len(lines):  # a PO-level discount rounds per line
        issues.append("The e-invoice does not add up to the purchase order (rounding of lines). Do not send it; ask for help.")
    return doc, issues, {"po": d, "file": f, "due_on": due_on(f["cleared_on"])}


@r.get("/chain/{doc_id}/self-billed")
def self_billed_preview(doc_id: UUID, ctx: Ctx = Depends(read_ctx)):
    """What would be sent to LHDN and what is missing. Sends nothing. Owner only: it is an e-invoice in the business's name."""
    require_owner(ctx)
    doc, issues, x = _assemble(ctx, doc_id, datetime.now(timezone.utc))
    return reply(ctx, {"ready": doc is not None and not issues, "problems": [say(x, mailer.LANG.get()) for x in issues], "document": doc, "totals": mi.totals(doc) if doc else None, "due_on": x.get("due_on"),
                       "cards": _cards("my_self_billed", "my_self_billed_due")})


@r.post("/chain/{doc_id}/self-billed/submit")
def self_billed_submit(doc_id: UUID, request: Request, ctx: Ctx = Depends(write_ctx)):
    """Send the self-billed e-invoice to MyInvois. Only the owner, only on this press, never twice; 409 while MyInvois is not connected."""
    require_owner(ctx)
    throttle(f"einvoice:{ctx.tenant_id}", 60, 3600, "Too many e-invoice submissions in an hour. Wait a while.")
    doc, issues, x = _assemble(ctx, doc_id, datetime.now(timezone.utc))
    if doc is None or issues:
        raise ApiError(422, "einvoice_not_ready", "; ".join(issues))
    row = ei._send(ctx, request, kind="self_billed", doc_no="SB-" + x["po"]["doc_no"], doc=doc, import_file_id=x["file"]["id"])
    return reply(ctx, ei._out(row), 201 if row["status"] != "rejected" else 422)


@r.get("/crossborder/rules")
def rule_cards(ctx: Ctx = Depends(read_ctx)):
    return reply(ctx, {"cards": rules.all_cards(), "footer": rules.FOOTER, "today": pipeline.today_my()})
