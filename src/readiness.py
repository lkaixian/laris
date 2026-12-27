"""JS-SEZ readiness: fixed rules over the business's own records. No model is called and nothing is estimated.
Each check is ok, todo, no_data (nothing to measure yet, counted as not done) or info (does not apply yet, not counted)."""
from datetime import date, timedelta

from . import tin_checks

QUOTE_MINUTES = 24 * 60  # a quote within a day of the enquiry
ON_TIME_PCT = 90
CHAIN_PCT = 80
DAYS = 90
ESG_MONTHS = 3  # months with an electricity entry, out of the last 12, for the ESG check
LOCAL = "(%s at time zone current_setting('TimeZone'))::date"


def facts(c, tenant_id, today: date) -> dict:
    since = today - timedelta(days=DAYS)
    t = c.execute("""select sst_registered, sst_no, ssm_no, einvoice_tin, einvoice_msic, einvoice_state, einvoice_postcode, quote_payment_terms, fx_currency, fx_rate
                     from tenants where id=%s""", (tenant_id,)).fetchone()
    q = c.execute(f"""select count(*) as n, percentile_cont(0.5) within group (order by extract(epoch from (d.sent_at - e.created_at)) / 60) as median
                      from documents d join enquiries e on e.id = d.enquiry_id and e.tenant_id = d.tenant_id
                      where d.tenant_id=%s and d.direction='out' and d.sent_at >= e.created_at and {LOCAL % 'd.sent_at'} > %s""", (tenant_id, since)).fetchone()
    j = c.execute(f"""select count(*) filter (where due_on is not null) as dated, count(*) filter (where due_on is not null and {LOCAL % 'done_at'} <= due_on) as on_time,
                             count(*) as done,
                             count(*) filter (where quote_id is not null
                               and exists (select 1 from deal_docs x where x.job_id=jobs.id and x.tenant_id=jobs.tenant_id and x.kind='delivery_order' and x.status <> 'void')
                               and exists (select 1 from deal_docs x where x.job_id=jobs.id and x.tenant_id=jobs.tenant_id and x.kind='invoice' and x.status <> 'void')
                               and exists (select 1 from deal_docs x where x.job_id=jobs.id and x.tenant_id=jobs.tenant_id and x.kind='receipt' and x.status <> 'void')) as complete
                      from jobs where tenant_id=%s and status='done' and {LOCAL % 'done_at'} > %s""", (tenant_id, since)).fetchone()
    p = c.execute("select dpo_name, dpo_email, dpo_phone from tenant_privacy where tenant_id=%s", (tenant_id,)).fetchone() or {}
    w = c.execute("select count(*) as n from waste_log where tenant_id=%s and wasted_on > %s", (tenant_id, since)).fetchone()["n"]
    e = c.execute("select count(distinct month) as n from esg_entries where tenant_id=%s and kind='electricity' and month > %s", (tenant_id, today - timedelta(days=365))).fetchone()["n"]
    w12 = c.execute("select count(*) as n from waste_log where tenant_id=%s and wasted_on > %s", (tenant_id, today - timedelta(days=365))).fetchone()["n"]
    return {**t, "esg_months": e, "waste12": w12, "tin_verified_on": tin_checks.verified_on(c, tenant_id, t["einvoice_tin"], t["ssm_no"]), "quotes": q["n"], "median_minutes": None if q["median"] is None else round(float(q["median"])),
            "dated": j["dated"], "on_time": j["on_time"], "done": j["done"], "complete": j["complete"],
            "dpo": bool(p.get("dpo_name") and (p.get("dpo_email") or p.get("dpo_phone"))), "waste": w}


def checks(f: dict) -> dict:
    out = []

    def add(key, state, **data):
        out.append({"key": key, "state": state, "data": data})

    def rate(key, good, total, need):
        pct = round(100 * good / total) if total else None
        add(key, "no_data" if pct is None else "ok" if pct >= need else "todo", pct=pct, good=good, total=total, need=need)

    add("sst", ("ok" if f["sst_no"] else "todo") if f["sst_registered"] else "info", number=f["sst_no"] if f["sst_registered"] else None)
    missing = [k for k, col in (("tin", "einvoice_tin"), ("brn", "ssm_no"), ("msic", "einvoice_msic"), ("state", "einvoice_state"), ("postcode", "einvoice_postcode")) if not f[col]]
    # filled in is not enough: LHDN must have confirmed the TIN + SSM number pair (a valid production check in the last 180 days)
    add("einvoice", "todo" if missing or not f["tin_verified_on"] else "ok", missing=missing, reason=None if missing or f["tin_verified_on"] else "not_verified",
        verified_on=str(f["tin_verified_on"]) if f["tin_verified_on"] else None)
    m = f["median_minutes"]
    add("quote_speed", "no_data" if m is None else "ok" if m <= QUOTE_MINUTES else "todo", median_minutes=m, quotes=f["quotes"], need=QUOTE_MINUTES)
    rate("on_time", f["on_time"], f["dated"], ON_TIME_PCT)
    rate("chain", f["complete"], f["done"], CHAIN_PCT)
    add("terms", "ok" if (f["quote_payment_terms"] or "").strip() else "todo", terms=f["quote_payment_terms"])
    add("pdpa", "ok" if f["dpo"] else "todo")
    add("waste", "ok" if f["waste"] else "todo", entries=f["waste"])
    add("esg", "ok" if f["esg_months"] >= ESG_MONTHS and f["waste12"] else "todo", months=f["esg_months"], need=ESG_MONTHS, waste_entries=f["waste12"])
    add("sgd", "ok" if f["fx_currency"] == "SGD" and f["fx_rate"] else "todo", rate=str(f["fx_rate"]) if f["fx_currency"] == "SGD" and f["fx_rate"] else None)
    counted = [x for x in out if x["state"] != "info"]
    done = sum(x["state"] == "ok" for x in counted)
    return {"score": round(100 * done / len(counted)), "done": done, "total": len(counted), "days": DAYS, "checks": out}
