"""The JS-SEZ Supplier Passport: what a buyer may read about a business, every line marked VERIFIED, MEASURED or SELF-DECLARED by fixed rules.
No model is called and nothing is estimated. The public page, the owner's preview and the PDF all take their lines from build(), so they cannot disagree.

Labels (docs/passport/PLAN.md section 2):
  verified       a third party confirmed it and LARIS holds the check: only the LHDN MyInvois TIN + SSM number check today
  measured       counted by LARIS from the business's own records over a stated period, and at least MIN_RECORDS records
  self_declared  the owner typed or listed it; LARIS did not check it
  insufficient   a measured line with too few records: shown as "Not enough records yet", never as a number
  not_provided   nothing stated yet
The passport never carries prices, costs, customer names, TIN, email, phone, rates, payment terms or files. Add a line here only after the same test."""
from datetime import date, datetime, timedelta, timezone

from . import readiness, sector_packs

MIN_RECORDS = 5  # a rate or a median from fewer records is not shown (our judgement, not a standard: docs/passport/PLAN.md)
CATEGORY_MAX = 30
LABELS = ("verified", "measured", "self_declared", "insufficient", "not_provided")
LHDN = {"en": "LHDN MyInvois", "ms": "LHDN MyInvois"}


def _t(en: str, ms: str) -> dict:
    return {"en": en, "ms": ms}


def _span(m: int) -> dict:
    if m < 60:
        return _t(f"{m} minutes", f"{m} minit")
    if m < 2880:
        return _t(f"{round(m / 60)} hours", f"{round(m / 60)} jam")
    return _t(f"{round(m / 1440)} days", f"{round(m / 1440)} hari")


def _period(today: date, days: int) -> tuple[str, str]:
    return str(today - timedelta(days=days - 1)), str(today)


def _line(key, name, label, value=None, evidence=None, **data) -> dict:
    return {"key": key, "name": name, "label": label, "value": value, "evidence": evidence, "data": data}


def _rate(key, name, good, total, today, noun_en, noun_ms) -> dict:
    a, b = _period(today, readiness.DAYS)
    if total < MIN_RECORDS:
        return _line(key, name, "insufficient", None, _t(f"{total} {noun_en} so far, at least {MIN_RECORDS} needed", f"{total} {noun_ms} setakat ini, sekurang-kurangnya {MIN_RECORDS} diperlukan"), n=total)
    pct = round(100 * good / total)
    return _line(key, name, "measured", _t(f"{pct}% ({good} of {total})", f"{pct}% ({good} daripada {total})"),
                 _t(f"Measured from {total} {noun_en}, {a} to {b}", f"Diukur daripada {total} {noun_ms}, {a} hingga {b}"), pct=pct, good=good, n=total, period=[a, b])


def pack_group(pk: dict) -> dict:
    items = []
    for c in pk["checks"]:
        st = c["state"]
        if st == "info":
            continue
        if st == "ok":
            lab = PACK_LABEL.get(c["ref"], "self_declared") if c["kind"] == "readiness" else "self_declared"
            ev = _t(f"Answered yes by the supplier on {c['answered_at'][:10]}", f"Dijawab ya oleh pembekal pada {c['answered_at'][:10]}") if c["kind"] == "declared" else None
            items.append(_line("pack:" + c["key"], c["label"], lab, _t("Met", "Dipenuhi"), ev, kind=c["kind"]))
        elif st == "no_data":
            items.append(_line("pack:" + c["key"], c["label"], "insufficient", None, _t("Not enough records yet", "Rekod belum cukup"), kind=c["kind"]))
        else:
            items.append(_line("pack:" + c["key"], c["label"], "not_provided", _t("Not met yet", "Belum dipenuhi"), None, kind=c["kind"]))
    n = pk["done"]
    return {"key": "sector:" + pk["id"], "name": _t(f"Ready for {pk['name']['en']}: {n} of {pk['total']}", f"Sedia untuk {pk['name']['ms']}: {n} daripada {pk['total']}"), "items": items, "done": n, "total": pk["total"]}


def compose(t: dict, f: dict, categories: list[str], docs: list[dict], today: date, now: datetime, packs: list[dict] = ()) -> dict:
    """Pure: stored rows in, passport out. `t` is the tenant row, `f` is readiness.facts(), `docs` are permit rows (days_left, doc_type)."""
    verified = f["tin_verified_on"] if f.get("ssm_no") else None
    stated = _t("Stated by the supplier", "Dinyatakan oleh pembekal")
    place = [x for x in (t["einvoice_city"], "Johor" if t["einvoice_state"] == "01" else None) if x]
    sgd = f["fx_currency"] == "SGD" and bool(f["fx_rate"]) and t["currency"] != "SGD"
    a12, b12 = _period(today, 365)
    qa, qb = _period(today, readiness.DAYS)
    ident = [
        _line("business", _t("Business name", "Nama perniagaan"), "self_declared", _t(t["business"], t["business"]), stated),
        _line("ssm", _t("SSM registration number", "Nombor pendaftaran SSM"), *(("verified", _t(f["ssm_no"], f["ssm_no"]), _t(f"Confirmed with the tax number by {LHDN['en']} on {verified}", f"Disahkan bersama nombor cukai oleh {LHDN['ms']} pada {verified}")) if verified and f.get("ssm_no")
              else ("self_declared", _t(f["ssm_no"], f["ssm_no"]), stated) if f.get("ssm_no") else ("not_provided", None, None)), by=LHDN["en"] if verified else None, on=str(verified) if verified else None),
        _line("district", _t("Location", "Lokasi"), *(("self_declared", _t(", ".join(place), ", ".join(place)), stated) if place else ("not_provided", None, None))),
        _line("msic", _t("Business activity code (MSIC)", "Kod aktiviti perniagaan (MSIC)"), *(("self_declared", _t(f["einvoice_msic"], f["einvoice_msic"]), stated) if f["einvoice_msic"] else ("not_provided", None, None))),
    ]
    caps = [
        _line("about", _t("What the business does", "Perniagaan buat apa"), *(("self_declared", _t(t["buyer_about"], t["buyer_about"]), stated) if t["buyer_about"] else ("not_provided", None, None))),
        _line("categories", _t("Product and service categories", "Kategori produk dan perkhidmatan"), *(("self_declared", _t(", ".join(categories), ", ".join(categories)), _t("From the supplier's own catalog", "Daripada katalog pembekal sendiri")) if categories else ("not_provided", None, None))),
    ]
    cur = [_line("currencies", _t("Currencies quoted", "Mata wang sebut harga"), "self_declared",
                 _t(" and ".join([t["currency"]] + (["SGD"] if sgd else [])), " dan ".join([t["currency"]] + (["SGD"] if sgd else []))), stated)]
    q = f["quotes"]
    resp = (_line("quote_turnaround", _t("Typical quote turnaround", "Masa biasa siapkan sebut harga"), "measured", _span(f["median_minutes"]),
                  _t(f"Median of {q} quotes, {qa} to {qb}", f"Median bagi {q} sebut harga, {qa} hingga {qb}"), median_minutes=f["median_minutes"], n=q, period=[qa, qb])
            if q >= MIN_RECORDS and f["median_minutes"] is not None else
            _line("quote_turnaround", _t("Typical quote turnaround", "Masa biasa siapkan sebut harga"), "insufficient", None,
                  _t(f"{q} quotes so far, at least {MIN_RECORDS} needed", f"{q} sebut harga setakat ini, sekurang-kurangnya {MIN_RECORDS} diperlukan"), n=q))
    einv_ready = all(f[k] for k in ("einvoice_tin", "einvoice_msic", "einvoice_state", "einvoice_postcode")) and bool(f.get("ssm_no"))
    tax = [
        _line("sst", _t("SST registration", "Pendaftaran SST"), "self_declared",
              _t("Registered" + (f", number {f['sst_no']}" if f["sst_no"] else ""), "Berdaftar" + (f", nombor {f['sst_no']}" if f["sst_no"] else "")) if f["sst_registered"] else _t("Not registered", "Tidak berdaftar"), stated),
        _line("einvoice", _t("E-invoice (MyInvois) details", "Butiran e-invois (MyInvois)"), "self_declared", _t("Filled in", "Telah diisi") if einv_ready else _t("Not complete yet", "Belum lengkap"), stated),
        _line("tin_check", _t("Tax number and SSM number checked", "Nombor cukai dan nombor SSM disemak"), *(("verified", _t("Confirmed", "Disahkan"), _t(f"Checked by {LHDN['en']} on {verified}", f"Disemak oleh {LHDN['ms']} pada {verified}")) if verified else ("not_provided", None, None)),
              by=LHDN["en"] if verified else None, on=str(verified) if verified else None),
    ]
    esg = []
    for key, name_en, name_ms, n, noun_en, noun_ms in (("esg_months", "Months with electricity records", "Bulan dengan rekod elektrik", f["esg_months"], "of the last 12 months", "daripada 12 bulan lepas"),
                                                        ("waste", "Waste log entries", "Catatan log sisa", f["waste12"], "in the last 12 months", "dalam 12 bulan lepas")):
        esg.append(_line(key, _t(name_en, name_ms), "measured", _t(f"{n} {noun_en}", f"{n} {noun_ms}"), _t(f"Counted from the supplier's own records, {a12} to {b12}. The entries are typed by the supplier, not audited", f"Dikira daripada rekod pembekal sendiri, {a12} hingga {b12}. Catatan ditaip oleh pembekal, tidak diaudit"), n=n, period=[a12, b12])
                   if n else _line(key, _t(name_en, name_ms), "insufficient", None, _t("No records yet", "Belum ada rekod"), n=0))
    docs_l = []
    for d in docs:
        left = d["days_left"]
        state = _t("No expiry", "Tiada tarikh tamat") if left is None else _t(f"Expired {d['expires_on']}", f"Tamat {d['expires_on']}") if left < 0 else _t(f"Valid until {d['expires_on']}", f"Sah sehingga {d['expires_on']}")
        docs_l.append(_line("doc:" + d["doc_type"], DOC_NAMES.get(d["doc_type"], DOC_NAMES["other"]), "self_declared", state, _t("Listed by the supplier. LARIS has not checked the document", "Disenaraikan oleh pembekal. LARIS tidak menyemak dokumen itu"), type=d["doc_type"], valid=left is None or left >= 0))
    return {"business": t["business"], "generated_at": now.isoformat(timespec="seconds"), "period": {"days": readiness.DAYS, "from": qa, "to": qb}, "min_records": MIN_RECORDS,
            "groups": [{"key": "identity", "name": _t("Identity", "Identiti"), "items": ident},
                       {"key": "capabilities", "name": _t("Capabilities", "Keupayaan"), "items": caps},
                       {"key": "currencies", "name": _t("Currencies", "Mata wang"), "items": cur},
                       {"key": "delivery", "name": _t("Delivery record", "Rekod penghantaran"), "items": [_rate("on_time", _t("On-time delivery", "Penghantaran tepat masa"), f["on_time"], f["dated"], today, "finished jobs with a due date", "kerja siap bertarikh")]},
                       {"key": "responsiveness", "name": _t("Responsiveness", "Responsif"), "items": [resp]},
                       {"key": "paperwork", "name": _t("Paperwork", "Dokumen"), "items": [_rate("chain", _t("Complete document chain (quote to receipt)", "Rantaian dokumen lengkap (sebut harga hingga resit)"), f["complete"], f["done"], today, "finished jobs", "kerja siap")]},
                       {"key": "tax", "name": _t("Tax and e-invoice", "Cukai dan e-invois"), "items": tax},
                       {"key": "esg", "name": _t("ESG records", "Rekod ESG"), "items": esg},
                       {"key": "documents", "name": _t("Documents on file", "Dokumen disimpan"), "items": docs_l},
                       *[pack_group(pk) for pk in packs]]}


DOC_NAMES = {"ssm_certificate": _t("SSM certificate", "Sijil SSM"), "sst_registration": _t("SST registration", "Pendaftaran SST"), "bank_letter": _t("Bank confirmation letter", "Surat pengesahan bank"),
             "insurance": _t("Insurance", "Insurans"), "iso_certificate": _t("ISO certificate", "Sijil ISO"), "safety_certificate": _t("Safety certificate", "Sijil keselamatan"), "other": _t("Other document", "Dokumen lain")}
# The label of a met sector-pack check follows what the check is made of: only the e-invoice check needs an LHDN confirmation, the rest of the readiness checks are counted
# from records, and what the owner typed or ticked stays SELF-DECLARED.
PACK_LABEL = {"einvoice": "verified", "quote_speed": "measured", "on_time": "measured", "chain": "measured", "esg": "measured", "waste": "measured"}


def build(c, tenant_id, today: date) -> dict:
    """The passport of one business, read under that tenant's row-level security (the caller has set laris.tenant)."""
    t = c.execute("""select coalesce(display_name, name) as business, buyer_about, currency, einvoice_city, einvoice_state from tenants where id=%s""", (tenant_id,)).fetchone()
    cats = [x["category"][:60] for x in c.execute("""select distinct category from listing_items where tenant_id=%s and status='confirmed' and category is not null
                                                      order by 1 limit %s""", (tenant_id, CATEGORY_MAX))]
    docs = [{**x, "days_left": None if x["expires_on"] is None else (x["expires_on"] - today).days}  # type and validity only: never the name, number or file
            for x in c.execute("select doc_type, expires_on from permits where tenant_id=%s order by doc_type, expires_on nulls last", (tenant_id,))]
    f = readiness.facts(c, tenant_id, today)
    return compose(t, f, cats, docs, today, datetime.now(timezone.utc), sector_packs.evaluate_targets(c, tenant_id, today, f))
