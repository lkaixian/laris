"""Every shop writes its own numbers (src/numbering.py)."""
from datetime import date

import pytest

from src import numbering as nb, pipeline
from src.errors import ApiError
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import hand_job, pay, proforma, seed_quote

P, DAY = "/api/settings/numbers", date(2026, 12, 5)


def put(e, kind, **body):
    return e.c.put(f"{P}/{kind}", json=body, headers=e.O)


def row(e, kind):
    return next(x for x in e.c.get(P, headers=e.O).json() if x["kind"] == kind)


def test_a_format_and_what_is_refused():
    for fmt, restart, want in (("INV/{YY}{MM}/{0000}", "month", "INV/2612/0007"), ("#{00000}", "never", "#00007"), ("{0} (Kedai Ali) {YYYY}", "year", "7 (Kedai Ali) 2026"),
                               ("a.b_{DD}-{MM}-{YYYY}-{000}", "month", "a.b_05-12-2026-007"), ("  INV   {0000} ", "never", "INV 0007")):
        assert nb.render(nb.check(fmt, restart, DAY), 7, DAY) == want
    assert nb.render("{00}", 12345, DAY) == "12345"  # more digits than zeros: longer, never cut
    for fmt, restart, code in (("INV-{YYYY}", "year", "no_counter"), ("{00}{0}", "never", "no_counter"), ("INV-{0000}", "year", "needs_year"), ("{YYYY}-{0000}", "month", "needs_month"),
                               ("-{0000}", "never", "bad_format"), ("={0000}", "never", "bad_format"), ("A&{0000}", "never", "bad_format"), ("<b>{0000}", "never", "bad_format"),
                               ("{year}{0000}", "never", "bad_format"), ("发票{0000}", "never", "bad_format"), ("A{0000}\u202e", "never", "bad_format"), ("X" * 22 + "{0000}", "never", "too_long")):
        with pytest.raises(ApiError) as x:
            nb.check(fmt, restart, DAY)
        assert x.value.code == code, fmt


def test_a_payment_still_finds_its_paper():
    assert nb.named_in("INV-2026-0001", "DUITNOW ABC INV-2026-0001XY") and nb.named_in("INV/2612/0001", "QR PAY INV26120001 ALI") and nb.named_in("INV/2612/0001", "inv/2612/0001")
    assert nb.named_in("1058", "bayar 1058 ali") and not nb.named_in("1058", "ACC 77105831") and not nb.named_in("1058", "ali")


def test_every_paper_takes_the_shops_number(env, monkeypatch):
    e = env
    a, b, c = (hand_job(e, "50.00") for _ in range(3))
    first = proforma(e, a, deposit_pct=10).json()["doc_no"]
    assert first.startswith("PF-") and row(e, "proforma")["example"] == first[:-1] + "2"  # as it was, and what comes next
    got = put(e, kind="proforma", format="P.{YY}/{000}", restart="year", next_number=1058)
    assert got.status_code == 200 and row(e, "proforma")["example"].endswith("/1058")
    n2 = proforma(e, b, deposit_pct=10).json()["doc_no"]
    assert n2.endswith("/1058") and n2.startswith("P.")
    r = put(e, kind="proforma", next_number=1058)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "number_used")
    put(e, kind="proforma", next_number=1057)  # free, but the one after it is not: it is jumped over
    assert proforma(e, c, deposit_pct=10).json()["doc_no"].endswith("/1057") and row(e, "proforma")["next_number"] == 1059
    assert put(e, kind="receipt", format="{0000}", restart="never", next_number=77).status_code == 200
    assert pay(e, a, "1.00", key="nr-key-0001").json()["receipt"]["doc_no"] == "0077"
    # the letters of older apps do not silently lose against the format
    r = e.c.post("/api/settings", json={"receipt_prefix": "OR"}, headers=e.O)
    assert (r.status_code, r.json()["error"]["code"]) == (409, "own_numbers")
    assert e.c.post("/api/settings", json={"receipt_prefix": "RC", "invoice_prefix": "FA"}, headers=e.O).status_code == 200
    assert put(e, kind="receipt", format="").json()[4]["format"] == "RC-{YYYY}-{0000}" or row(e, "receipt")["restart"] == "never"
    assert put(e, kind="receipt", format="", restart="year").status_code == 200 and not row(e, "receipt")["own"] and row(e, "receipt")["next_number"] == 78
    assert e.sql("select count(*) as n from audit_log where event='settings changed: numbers'")[0]["n"] >= 4
    # who may, and rubbish
    assert e.c.get(P, headers=e.S).status_code == 403 and e.c.put(f"{P}/quote", json={"next_number": 3}, headers=e.S).status_code == 403
    for bad in ({"kind": "other", "next_number": 5}, {"kind": "quote", "next_number": 0}, {"kind": "quote", "restart": "week"}, {"kind": "quote", "format": "x"}):
        assert put(e, **bad).status_code == 422, bad


def test_numbers_start_again_when_they_should(env, monkeypatch):
    e = env
    assert put(e, kind="proforma", format="{YY}{MM}-{00}", restart="month", next_number=9).status_code == 200
    assert put(e, kind="receipt", format="R{0}", restart="never", next_number=9).status_code == 200
    on = lambda d: monkeypatch.setattr(pipeline, "today_my", lambda: d)  # noqa: E731
    seen = []
    today = pipeline.today_my()
    for i, d in enumerate((today, today, date(today.year + 1, 1, 2), date(today.year + 1, 2, 2))):
        on(d)
        j = hand_job(e, "50.00")
        seen.append((proforma(e, j, deposit_pct=10).json()["doc_no"][-2:], pay(e, j, "1.00", key=f"sa-key-{i:04d}").json()["receipt"]["doc_no"]))
    assert seen == [("09", "R9"), ("10", "R10"), ("01", "R11"), ("01", "R12")]


def test_a_quote_whose_own_number_ends_like_a_revision(env):
    e = env
    put(e, kind="quote", format="Q-R{000}", restart="never", next_number=5)
    from src import db
    with db.tx("owner", "test", tenant=e.sql("select id from tenants")[0]["id"]) as c:
        t = c.execute("select id from tenants").fetchone()["id"]
        assert nb.next_no(c, t, "quote") == "Q-R005" and nb.next_no(c, t, "quote") == "Q-R006"
    q = seed_quote(e)
    qid = q["id"] if isinstance(q, dict) else q
    e.sql("update documents set doc_no='Q-R006', status='sent' where id=%s", (qid,))
    lines = [{"id": str(x["id"]), "description": "A", "qty": "1", "uom": "pcs", "unit_price": "10.00"} for x in e.sql("select id from document_lines where document_id=%s", (qid,))]
    r = e.c.post(f"/api/documents/{qid}/revise", json={"lines": lines}, headers=e.O)
    assert r.status_code == 201 and r.json()["doc_no"] == "Q-R006-R2", r.text
