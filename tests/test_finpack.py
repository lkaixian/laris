"""Financing evidence pack: totals equal the source invoices and payments to the cent (fixed-seed random data), flag off is a 404, owner only,
the PDF renders in all four languages, nothing is claimed about eligibility, every download is logged."""
import base64
import io
import random
from datetime import date, timedelta
from decimal import Decimal as D

import pytest
from pypdf import PdfReader

from src import finpack, pipeline
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job

TODAY = pipeline.today_my()


def _png() -> str:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 30, 30)).save(b, "PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def seed(e, n=60, rnd=None):
    """n random invoices, credit notes and payments inside the last 12 months. -> expected {month: [invoiced, credited, paid]} as Decimals."""
    rnd = rnd or random.Random(7)
    exp = {}
    first = finpack._month_starts(TODAY)[0]
    span = (TODAY - first).days
    for i in range(n):
        day = first + timedelta(days=rnd.randrange(span + 1))
        net = D(rnd.randrange(100, 900000)) / 100
        tax = (net * D("0.08")).quantize(D("0.01"))
        kind = "credit_note" if i % 7 == 6 else "invoice"
        j = hand_job(e, "9999999.00", title=f"J{i}")
        e.sql("""insert into deal_docs(tenant_id, job_id, kind, doc_no, lines, subtotal, tax_total, total, layout_snapshot, issued_at)
                 select tenant_id, id, %s, %s, '[]'::jsonb, %s, %s, %s, '{}'::jsonb, %s::date + time '10:00' from jobs where id=%s""", (kind, f"{kind[:2].upper()}-{i}", net, tax, net + tax, day, j))
        m = exp.setdefault(f"{day:%Y-%m}", [D(0), D(0), D(0)])
        m[1 if kind == "credit_note" else 0] += net + tax
        if kind == "invoice" and i % 3 == 0:
            pay = (D(rnd.randrange(100, 50000)) / 100).quantize(D("0.01"))
            pday = min(day + timedelta(days=rnd.randrange(20)), TODAY)
            e.sql("update jobs set order_total=9999999 where id=%s", (j,))
            e.sql("""insert into payments(tenant_id, job_id, amount, method, paid_on, purpose, idempotency_key)
                     select tenant_id, id, %s, 'transfer', %s, 'balance', %s from jobs where id=%s""", (pay, pday, f"key-{i}-xxxxxxxx", j))
            exp.setdefault(f"{pday:%Y-%m}", [D(0), D(0), D(0)])[2] += pay
    return exp


def test_pack_totals_equal_the_source_documents_to_the_cent(env, monkeypatch):
    e = env
    monkeypatch.setenv("JSSEZ_FINPACK", "1")
    exp = seed(e)
    d = e.c.get("/api/jssez/financing-pack?format=json", headers=e.O).json()
    got = {m["month"]: m for m in d["months"]}
    assert len(got) == 12
    for month, (inv, cn, paid) in exp.items():
        assert D(got[month]["invoiced"]) == inv and D(got[month]["credited"]) == cn and D(got[month]["paid"]) == paid
        assert D(got[month]["net_sales"]) == inv - cn
    assert D(d["totals"]["net_sales"]) == sum(v[0] - v[1] for v in exp.values()) and D(d["totals"]["paid"]) == sum(v[2] for v in exp.values())
    assert d["note"] == "Generated from the business's own LARIS records. Not audited."
    assert "eligib" not in str(d["schemes"]).lower() and "check eligibility" in d["scheme_note"].lower()


@pytest.mark.parametrize("seed_", range(5))
def test_gather_arithmetic_with_random_rows(seed_, monkeypatch):
    rnd = random.Random(seed_)
    rows = [{"kind": rnd.choice(["invoice", "invoice", "credit_note"]), "issued_on": TODAY - timedelta(days=rnd.randrange(300)), "total": D(rnd.randrange(1, 10**7)) / 100} for _ in range(1000)]

    class C:
        def execute(self, *a, **k):
            return self
        def fetchall(self):
            return []
        def fetchone(self):
            return {"name": "x", "address": None, "ssm_no": None, "einvoice_tin": None, "sst_registered": False, "sst_no": None, "electricity_months": 0, "entries": 0}
    import src.finpack as fp
    monkeypatch.setattr(fp.readiness, "facts", lambda c, t, d: {"on_time": 0, "dated": 0, "complete": 0, "done": 0, "einvoice_tin": 0, "einvoice_msic": 0, "einvoice_state": 0, "einvoice_postcode": 0,
                                          "tin_verified_on": None, "waste12": 0})
    monkeypatch.setattr(fp.readiness, "checks", lambda f: {"score": 0, "done": 0, "total": 10})
    d = fp.gather(C(), "t", TODAY, rows, [])
    want = sum((r["total"] if r["kind"] == "invoice" else -r["total"] for r in rows if r["issued_on"] >= finpack._month_starts(TODAY)[0]), D(0)).quantize(D("0.01"))
    assert d["totals"]["net_sales"] == want


def test_flag_off_owner_only_and_logged(env, monkeypatch):
    e = env
    monkeypatch.delenv("JSSEZ_FINPACK", raising=False)
    err(e.c.get("/api/jssez/financing-pack", headers=e.O), 404, "not_found")
    monkeypatch.setenv("JSSEZ_FINPACK", "1")
    err(e.c.get("/api/jssez/financing-pack", headers=e.S), 403, "owner_only")
    assert e.c.get("/api/jssez/financing-pack", headers=e.O).status_code == 200
    assert e.sql("select count(*) n from audit_log where event like 'financing pack downloaded%%'")[0]["n"] == 1


@pytest.mark.parametrize("lang", ["en", "ms", "zh", "ta"])
def test_pdf_renders_in_every_language_with_letterhead_chop_and_the_note(env, monkeypatch, lang):
    e = env
    monkeypatch.setenv("JSSEZ_FINPACK", "1")
    e.sql("update tenants set chop_data_url=%s, letterhead_data_url=%s", (_png(), _png()))
    seed(e, 12)
    r = e.c.get(f"/api/jssez/financing-pack?lang={lang}", headers=e.O)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    text = "".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)
    assert "LARIS" in text or len(text) > 200
    if lang == "en":
        assert "Not audited" in text and "Financing evidence pack" in text and "Check eligibility" in text
