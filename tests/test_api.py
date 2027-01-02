import csv
import hashlib
import hmac
import io
import json
import uuid
from decimal import Decimal

from openpyxl import load_workbook

from src import db, pipeline, scheduler
from src.api import webhooks
from src.api.deps import STAFF_HIDE
from support.fixtures import env, pg_url  # noqa: F401

PNG = b"\x89PNG\r\n\x1a\nimg"
PART = {"item_key": "print_part_small", "qty": 10}
WA_SECRET, WA_VERIFY, TG_SECRET = "wa-secret", "wa-verify", "tg-secret"


def keys(x, acc=None):
    acc = set() if acc is None else acc
    if isinstance(x, dict):
        for k, v in x.items():
            acc.add(k)
            keys(v, acc)
    elif isinstance(x, list):
        for v in x:
            keys(v, acc)
    return acc


def seed_quote(e):
    return e.sql("select id from documents where direction='out'")[0]["id"]


def make_draft(e, **kw):
    e.stock_costs()
    r = e.enquire([PART], **kw)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def tr(e, doc, to, who=None, **kw):
    return e.c.post(f"/api/documents/{doc}/transition", json={"to": to, **kw}, headers=who or e.O)


# ---------------------------------------------------------------- secrecy
def test_staff_never_sees_cost_or_margin(env):
    e = env
    e.shock()
    qid = seed_quote(e)
    e.sql("insert into tenant_fields(tenant_id,key,label,type,owner_only) select tenant_id,'internal_note','Note','text',true from users limit 1")
    e.sql("update document_lines set attrs = '{\"internal_note\":\"secret\"}' where document_id=%s", (qid,))
    pages = [e.c.get(u, headers=e.S).json() for u in ("/api/tracker", f"/api/documents/{qid}", "/api/fields", "/api/audit", "/api/me")]
    in_doc = e.sql("select id from documents where direction='in' limit 1")[0]["id"]
    pages.append(e.c.get(f"/api/documents/{in_doc}", headers=e.S).json())
    for p in pages:
        assert not (keys(p) & STAFF_HIDE), keys(p) & STAFF_HIDE
    assert "internal_note" not in json.dumps(pages)
    d = e.c.get(f"/api/documents/{qid}", headers=e.S).json()
    assert "provenance" not in d and d["doc"]["flags"] == {"needs_review": False}
    assert d["lines"][0]["unit_price"] == "60.0000"  # selling price is fine for staff
    old = e.c.get(f"/api/documents/{in_doc}", headers=e.S).json()  # supplier prices hidden once past review
    assert old["doc"]["total"] is None and all(l["unit_price"] is None for l in old["lines"])
    assert "cost_item" not in json.dumps(e.c.get("/api/audit", headers=e.S).json())
    for u in ("/api/alerts/stale-costs", "/api/cost-items", "/api/field-proposals",
              f"/api/export/bom.xlsx?quote_id={qid}", f"/api/export/po.csv?quote_id={qid}"):
        assert e.c.get(u, headers=e.S).status_code == 403, u
    # owner does see all of it
    o = e.c.get(f"/api/documents/{qid}", headers=e.O).json()
    assert {"provenance"} <= keys(o) and o["doc"]["flags"]["cost_is_stale"] is True
    assert "internal_note" in o["lines"][0]["attrs"]
    assert any(f["key"] == "internal_note" for f in e.c.get("/api/fields", headers=e.O).json())


def test_me_auth_and_errors(env):
    e = env
    me = e.c.get("/api/me", headers=e.O).json()
    assert me["role"] == "owner" and me["org"] == {"name": "SAMPLE Signage Works (synthetic)", "brand_color": None, "logo_url": None}
    assert e.c.get("/api/me").json()["role"] == "staff"  # default role
    r = e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "x"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "no_user"
    assert e.c.get("/api/me", headers={"X-Role": "owner", "X-User": e.staff}).status_code == 403  # staff cannot claim owner
    assert e.c.get("/api/documents/00000000-0000-0000-0000-000000000000", headers=e.O).status_code == 404


def test_views_one_row_per_line(env):
    rows = env.sql("select * from v_quote_margin")  # 40 x (29 materials + 8.50 labour/machine) = 1500 of 2400
    assert len(rows) == 1 and rows[0]["line_cost"] == 1500 and rows[0]["line_margin"] == 900 and rows[0]["margin_pct"] == Decimal("37.50")


# ---------------------------------------------------------------- transitions + flow
def test_staff_cannot_approve_and_illegal_is_409(env):
    e = env
    d = make_draft(e)
    r = tr(e, d, "approved", e.S)
    assert r.status_code == 403
    assert tr(e, d, "sent", e.O).status_code == 409  # draft -> sent not allowed
    assert tr(e, d, "approved", e.O).status_code == 200
    assert e.sql("select status from documents where id=%s", (d,))[0]["status"] == "approved"


def test_owner_flow_with_audit_and_send(env, monkeypatch):
    e = env
    e.stock_costs()
    # customer enquiry arrives on telegram (customer = unknown chat id), draft is created by the pipeline
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    e.ai.payload = {"items": [PART]}
    upd = {"update_id": 1, "message": {"message_id": 5, "date": 1700000000, "chat": {"id": 4242}, "text": "need 10 small parts"}}
    assert e.c.post("/webhooks/telegram", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": TG_SECRET}).status_code == 200
    assert e.svc.sent[0][:2] == ("telegram", "4242")
    draft = e.c.get("/api/tracker", headers=e.O).json()["sent"]
    d = next(x for x in draft if x["status"] == "draft")
    last = e.c.get("/api/audit", headers=e.O).json()[-1]["id"]
    assert tr(e, d["id"], "approved").status_code == 200
    assert tr(e, d["id"], "sent").json()["status"] == "sent"
    ev = e.c.get(f"/api/audit?after={last}", headers=e.O).json()
    assert [x["event"] for x in ev if x["entity"] == "documents"] == ["status draft->approved", "status approved->sent"]
    assert all(x["actor"] == "SAMPLE Owner" for x in ev)
    ch, to, body = e.svc.sent[-1]
    assert (ch, to) == ("telegram", "4242") and "Total: MYR 320.00" in body and "cost" not in body.lower()
    det = e.c.get(f"/api/documents/{d['id']}", headers=e.O).json()
    assert {m["direction"] for m in det["messages"]} == {"in", "out"}
    assert det["lines"][0]["unit_price"] == "32.0000" and det["provenance"][0]["supplier"].startswith("SAMPLE Supplier B")
    assert e.c.post(f"/api/documents/{d['id']}/transition", json={"to": "sent"}, headers=e.O).status_code == 409


def test_sent_by_hand_does_not_message_the_customer(env, monkeypatch):
    e = env
    e.stock_costs()
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    e.ai.payload = {"items": [PART]}
    upd = {"update_id": 2, "message": {"message_id": 6, "date": 1700000000, "chat": {"id": 4343}, "text": "need 10 small parts"}}
    assert e.c.post("/webhooks/telegram", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": TG_SECRET}).status_code == 200
    d = next(x for x in e.c.get("/api/tracker", headers=e.O).json()["sent"] if x["status"] == "draft")
    assert tr(e, d["id"], "approved").status_code == 200
    n = len(e.svc.sent), len(e.svc.docs)
    r = e.c.post(f"/api/documents/{d['id']}/transition", json={"to": "sent", "deliver": False}, headers=e.O)
    assert r.status_code == 200 and r.json()["status"] == "sent" and "delivery" not in r.json()
    assert (len(e.svc.sent), len(e.svc.docs)) == n


def test_inbound_review_flow_and_line_rules(env):
    e = env
    e.ai.payload = {"supplier_name": "S", "doc_no": "X1", "issued_on": "2026-01-01",
                    "lines": [{"description": "mystery thing", "qty": 2, "uom": "pcs", "unit_price": 3, "amount": 6}]}
    doc = e.c.post("/api/documents/ingest", data={"text": "t"}, headers=e.S).json()
    assert doc["status"] == "parsed" and doc["flags"]["needs_review"] is True
    ln = e.c.get(f"/api/documents/{doc['id']}", headers=e.S).json()["lines"][0]
    assert ln["needs_review"] and ln["item_key"] is None
    url = f"/api/documents/{doc['id']}/lines/{ln['id']}"
    assert e.c.post(url, json={"unit_price": "3.5"}, headers=e.S).status_code == 403  # step 105: changing a price needs view_costs, staff has none by default
    assert e.c.post(url, json={"unit_price": "3.5"}, headers=e.O).json()["unit_price"] == "3.5000"
    r = e.c.post(url, json={"item_key": "screw_m4", "needs_review": False}, headers=e.S)
    assert r.status_code == 200 and r.json()["unit_price"] is None and r.json()["item_key"] == "screw_m4"  # staff never see the supplier price
    assert e.c.post(url, json={"price_source": "owner_override"}, headers=e.S).status_code == 422  # unknown key
    assert e.c.post(url, json={"qty": -1}, headers=e.S).status_code == 422
    assert tr(e, doc["id"], "reviewed", e.S).status_code == 200
    assert e.c.post(url, json={"qty": 3}, headers=e.S).status_code == 409  # locked after review
    assert tr(e, doc["id"], "accepted", e.S).status_code == 403
    assert tr(e, doc["id"], "accepted", e.O).status_code == 200
    # out line price: rules, or the owner's own while it is a draft
    q = seed_quote(e)
    ql = e.sql("select id from document_lines where document_id=%s", (q,))[0]["id"]
    url = f"/api/documents/{q}/lines/{ql}"
    assert e.c.post(url, json={"unit_price": 1}, headers=e.S).status_code == 403  # staff never; the owner only while the quote is a draft (tests/test_line_unit.py)
    assert e.c.post(url, json={"unit_price": 1}, headers=e.O).status_code == 409


# ---------------------------------------------------------------- stale alerts
def test_stale_alert_shows_400_delta(env):
    e = env
    assert e.c.get("/api/alerts/stale-costs", headers=e.O).json() == []  # seed alone: nothing stale
    e.shock()
    a = e.c.get("/api/alerts/stale-costs", headers=e.O).json()
    assert len(a) == 1
    assert (a[0]["item_key"], a[0]["old_cost"], a[0]["current_cost"], a[0]["margin_delta"], a[0]["status"]) == \
        ("acrylic_3mm_sheet", "100.0000", "140.0000", "-400.0000", "sent")
    assert a[0]["quote_no"] == "SAMPLE-QT-0001" and a[0]["customer"].startswith("SAMPLE Customer")
    cost = e.c.get("/api/cost-items", headers=e.O).json()
    assert {c["item_key"]: c["unit_cost"] for c in cost}["acrylic_3mm_sheet"] == "140.0000"
    assert e.c.get("/api/tracker", headers=e.O).json()["sent"][0]["flags"]["cost_is_stale"] is True


# ---------------------------------------------------------------- pricing safety
def test_price_key_injection_and_ai_failure_create_nothing(env):
    e = env
    e.stock_costs()
    n = lambda: e.sql("select count(*) n from documents")[0]["n"]  # noqa: E731
    before = n()
    for bad in ({**PART, "unit_price": 1}, {**PART, "attrs": {"discount": 90}}, {**PART, "Price": 1}):
        r = e.enquire([bad])
        assert r.status_code == 422 and r.json()["error"]["code"] == "price_injection", r.text
    assert e.enquire([{"item_key": "no_such_recipe", "qty": 1}]).status_code == 422
    assert e.enquire([{"item_key": "plywood_shelf", "qty": 1}]).json()["error"]["code"] == "missing_cost"
    e.ai.fail = True
    r = e.enquire([PART])
    assert r.status_code == 503 and r.json()["error"]["code"] == "ilmu_unavailable"
    assert n() == before and e.sql("select count(*) n from enquiries")[0]["n"] == 0


def test_margin_guard_flags_line_and_basis_is_stored(env):
    e = env
    e.sql("update tenants set min_margin_pct = 60")
    d = make_draft(e)
    det = e.c.get(f"/api/documents/{d}", headers=e.O).json()
    assert det["lines"][0]["needs_review"] is True and det["doc"]["flags"]["needs_review"] is True
    assert len(det["provenance"]) == 2  # pla + box (machine hours have no cost_item)
    assert all(p["item_key"] for p in det["provenance"])  # each cost row names its item, so a line with several cost items can be told apart
    assert e.c.post(f"/api/documents/{d}/lines/{det['lines'][0]['id']}", json={"needs_review": False}, headers=e.S).status_code == 403
    assert e.c.post(f"/api/documents/{d}/lines/{det['lines'][0]['id']}", json={"needs_review": False}, headers=e.O).status_code == 200


# ---------------------------------------------------------------- webhooks
def wa_post(e, payload, secret=WA_SECRET, sig=None):
    raw = json.dumps(payload).encode()
    h = sig if sig is not None else "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return e.c.post("/webhooks/whatsapp", content=raw, headers={"X-Hub-Signature-256": h, "Content-Type": "application/json"})


def wa_msg(**m):
    return {"entry": [{"changes": [{"value": {"messages": [{"id": "wamid.in1", "from": "60111222333", "timestamp": "1700000000", **m}]}}]}]}


def test_whatsapp_signature_and_verify(env, monkeypatch):
    e = env
    e.ai.payload = {"items": [PART]}
    p = wa_msg(type="text", text={"body": "hi"})
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", WA_VERIFY)
    before = e.sql("select count(*) n from messages")[0]["n"]
    assert wa_post(e, p, sig="sha256=" + "0" * 64).status_code == 403
    assert wa_post(e, p, secret="wrong").status_code == 403
    assert e.c.post("/webhooks/whatsapp", json=p).status_code == 403  # no header
    assert e.ai.calls == 0 and e.sql("select count(*) n from messages")[0]["n"] == before  # nothing parsed or stored
    monkeypatch.delenv("WHATSAPP_APP_SECRET")
    assert wa_post(e, p).status_code == 403  # fail closed when no secret configured
    ok = e.c.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": WA_VERIFY, "hub.challenge": "777"})
    assert ok.status_code == 200 and ok.text == "777"
    assert e.c.get("/webhooks/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"}).status_code == 403
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    assert e.c.post("/webhooks/telegram", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": ""}).status_code == 403
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    assert e.c.post("/webhooks/telegram", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": "nope"}).status_code == 403


def test_whatsapp_routing_dedupe_and_read_receipt(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.stock_costs()
    e.sql("update parties set contact='+60 11-1222 333' where role='customer'")  # known customer by digits
    # voice note from the customer -> transcript -> draft
    e.svc.media["M1"] = (b"audio", "audio/ogg")
    monkeypatch.setattr("src.pipeline.ilmu.transcribe", lambda *a, **k: "ten small parts please")
    e.ai.payload = {"items": [PART]}
    assert wa_post(e, wa_msg(type="audio", audio={"id": "M1"})).status_code == 200
    assert wa_post(e, wa_msg(type="audio", audio={"id": "M1"})).status_code == 200  # provider retry
    drafts = [d for d in e.c.get("/api/tracker", headers=e.O).json()["sent"] if d["status"] == "draft"]
    assert len(drafts) == 1 and drafts[0]["party"]["name"].startswith("SAMPLE Customer")
    # send it, then the read receipt marks it read
    d = drafts[0]["id"]
    tr(e, d, "approved")
    tr(e, d, "sent")
    wamid = e.sql("select external_id from messages where document_id=%s and direction='out'", (d,))[0]["external_id"]
    st = {"entry": [{"changes": [{"value": {"statuses": [{"id": wamid, "status": "read", "timestamp": "1700000100"}]}}]}]}
    assert wa_post(e, st).status_code == 200
    row = e.sql("select status, read_at from documents where id=%s", (d,))[0]
    assert row["status"] == "read" and row["read_at"] is not None
    # supplier text -> inbound document in the received lane
    e.sql("update parties set contact='+60-000-0000001' where name like 'SAMPLE Supplier A%%'")
    e.ai.payload = {"doc_no": "A-9", "issued_on": "2026-01-02", "lines": [
        {"description": "plywood 12mm", "qty": 1, "uom": "sheet", "unit_price": 40, "amount": 40}]}
    assert wa_post(e, {"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.in2", "from": "600000000001", "timestamp": "1", "type": "text", "text": {"body": "quote A-9 ..."}}]}}]}]}).status_code == 200
    rec = e.c.get("/api/tracker", headers=e.O).json()["received"]
    assert any(x["doc_no"] == "A-9" and x["status"] == "parsed" for x in rec)


# ---------------------------------------------------------------- dynamic fields
def test_field_proposal_approve_flow(env):
    e = env
    e.ai.payload = {"doc_no": "F-1", "issued_on": "2026-01-02", "lines": [
        {"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5, "amount": 5, "Colour Code": "RAL 9005"}]}
    doc = e.c.post("/api/documents/ingest", data={"text": "t", "supplier": "Acme"}, headers=e.S).json()["id"]
    line = e.c.get(f"/api/documents/{doc}", headers=e.O).json()["lines"][0]
    assert line["attrs_unmapped"] == {"colour_code": "RAL 9005"} and line["attrs"] == {}
    assert e.c.get(f"/api/documents/{doc}", headers=e.S).json()["lines"][0]["attrs_unmapped"] == {}  # staff: owner-only
    assert e.c.get("/api/field-proposals", headers=e.S).status_code == 403
    props = e.c.get("/api/field-proposals", headers=e.O).json()
    assert [(p["key"], p["status"], p["sample_values"]) for p in props] == [("colour_code", "pending", ["RAL 9005"])]
    assert e.c.post(f"/api/field-proposals/{props[0]['id']}/decide", json={"decision": "approve"}, headers=e.S).status_code == 403
    last = e.c.get("/api/audit", headers=e.O).json()[-1]["id"]
    r = e.c.post(f"/api/field-proposals/{props[0]['id']}/decide", json={"decision": "approve", "type": "text", "label": "Colour code"}, headers=e.O)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    assert any(f["key"] == "colour_code" and f["label"] == "Colour code" for f in e.c.get("/api/fields", headers=e.S).json())
    line = e.c.get(f"/api/documents/{doc}", headers=e.S).json()["lines"][0]
    assert line["attrs"] == {"colour_code": "RAL 9005"} and line["attrs_unmapped"] == {}
    assert any("field approve" in x["event"] for x in e.c.get(f"/api/audit?after={last}", headers=e.O).json())
    assert e.c.post(f"/api/field-proposals/{props[0]['id']}/decide", json={"decision": "ignore"}, headers=e.O).status_code == 409


# ---------------------------------------------------------------- extraction edge cases
def test_ingest_ocr_confidence_and_failures(env):
    e = env

    class Ocr:
        def ocr_image(self, b):
            return [{"text": "x", "conf": 0.5, "bbox": [0, 0, 5, 5]}, {"text": "y", "conf": 0.6, "bbox": [9, 0, 12, 5]}]

        def pdf_text(self, b):
            return ""
    e.svc.ocr = Ocr()
    e.ai.payload = {"doc_no": "O-1", "issued_on": "2026-01-02", "lines": [
        {"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5, "amount": 5}]}
    r = e.c.post("/api/documents/ingest", files={"file": ("a.png", PNG, "image/png")}, headers=e.S)
    assert r.status_code == 201
    ln = e.c.get(f"/api/documents/{r.json()['id']}", headers=e.O).json()["lines"][0]
    assert ln["needs_review"] and ln["ocr_confidence"] == "0.550"
    n = e.sql("select count(*) n from documents")[0]["n"]
    assert e.c.post("/api/documents/ingest", files={"file": ("a.pdf", b"%PDF", "application/pdf")}, headers=e.S).json()["error"]["code"] == "scanned_pdf"
    e.ai.fail = True
    assert e.c.post("/api/documents/ingest", data={"text": "t"}, headers=e.S).status_code == 503
    assert e.sql("select count(*) n from documents")[0]["n"] == n


# ---------------------------------------------------------------- exports
def test_exports(env):
    e = env
    q = seed_quote(e)
    r = e.c.get(f"/api/export/bom.xlsx?quote_id={q}", headers=e.O)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    ws = load_workbook(io.BytesIO(r.content)).active
    rows = list(ws.iter_rows(values_only=True))
    assert rows[0][3] == "Material"
    ac = next(x for x in rows if x[3] == "acrylic_3mm_sheet")
    assert (ac[4], ac[8], ac[9]) == (10, 100, 1000)  # 40 boards x 0.25 sheet at the frozen RM100
    assert rows[-1][-1] == 1160
    po = list(csv.DictReader(io.StringIO(e.c.get(f"/api/export/po.csv?quote_id={q}", headers=e.O).text)))
    assert {(x["item_key"], x["qty"], x["amount"]) for x in po} == {("acrylic_3mm_sheet", "10.000", "1000.0000"), ("vinyl_roll", "20.000", "160.0000")}
    d = make_draft(e)
    assert e.c.get(f"/api/export/bom.xlsx?quote_id={d}", headers=e.O).status_code == 409  # not sent yet


# ---------------------------------------------------------------- scheduler
def test_scheduler_followup_then_expiry(env):
    e = env
    q = seed_quote(e)
    assert scheduler.run_once() == {"expired": 0, "followups": 0, "purged": 0, "reminders": 0}  # just sent
    e.sql("update documents set sent_at = now() - interval '3 days' where id=%s", (q,))
    assert scheduler.run_once() == {"expired": 0, "followups": 1, "purged": 0, "reminders": 0}
    assert scheduler.run_once()["followups"] == 0  # once per quote
    e.sql("update documents set valid_until = current_date - 1 where id=%s", (q,))
    assert scheduler.run_once()["expired"] == 1
    assert e.sql("select status from documents where id=%s", (q,))[0]["status"] == "expired"
    assert any(x["event"] == "status sent->expired" and x["actor"] == "system:scheduler" for x in e.c.get("/api/audit", headers=e.O).json())


# ---------------------------------------------------------------- margin includes labour/machine (code-review H1)
def test_margin_includes_machine_cost(env):
    e = env
    d = make_draft(e)  # print_part_small x10 @ RM32: materials 3.50 + 16 machine = 20/unit
    row = e.sql("select * from v_quote_margin where quote_id=%s", (d,))[0]
    assert (row["line_total"], row["line_cost"], row["line_margin"], row["margin_pct"]) == (320, 200, 120, Decimal("37.50"))
    assert e.sql("select other_cost_per_unit o from document_lines where document_id=%s", (d,))[0]["o"] == 16
    prov = e.c.get(f"/api/documents/{d}", headers=e.O).json()["provenance"]
    assert {p["line_margin"] for p in prov} == {"120.0000"}


def test_signboard_recipe_prices_like_the_seed(env):
    e = env
    r = e.enquire([{"item_key": "signboard_60x30", "qty": 40}])
    assert r.status_code == 201, r.text
    ln = e.c.get(f"/api/documents/{r.json()['id']}", headers=e.O).json()["lines"][0]
    assert ln["unit_price"] == "60.0000"


# ---------------------------------------------------------------- stale alerts: real margin loss only
def test_stale_alerts_ignore_cost_drops_and_drafts(env):
    e = env
    e.enquire([{"item_key": "signboard_60x30", "qty": 40}])  # draft priced on RM100 acrylic
    e.shock(price=60)  # cost DROP: no alert at all
    assert e.c.get("/api/alerts/stale-costs", headers=e.O).json() == []
    e.shock(price=140, doc_no="QA-2026-0162")  # rise: only the sent QT-0001 alerts, never the draft
    assert [a["quote_no"] for a in e.c.get("/api/alerts/stale-costs", headers=e.O).json()] == ["SAMPLE-QT-0001"]


# ---------------------------------------------------------------- webhook routing (fix 6)
def test_staff_handle_routes_to_supplier_pipeline(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.sql("update users set channel_handle='+60 12-999 0001' where role='staff'")
    parties = e.sql("select count(*) n from parties")[0]["n"]
    e.ai.payload = {"supplier_name": "Forwarded Co", "doc_no": "FW-1", "issued_on": "2026-01-02", "lines": [
        {"description": "plywood 12mm", "qty": 1, "uom": "sheet", "unit_price": 40, "amount": 40}]}
    msg = {"entry": [{"changes": [{"value": {"messages": [
        {"id": "wamid.s1", "from": "60129990001", "timestamp": "1", "type": "text", "text": {"body": "quote FW-1 ..."}}]}}]}]}
    assert wa_post(e, msg).status_code == 200
    rec = e.c.get("/api/tracker", headers=e.O).json()["received"]
    assert any(x["doc_no"] == "FW-1" and x["status"] == "parsed" for x in rec)
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 0  # not treated as a customer enquiry
    assert e.sql("select count(*) n from parties where role='customer'")[0]["n"] == 1  # only the seeded customer
    assert e.sql("select count(*) n from parties")[0]["n"] == parties + 1  # the supplier party from the document
    assert e.sql("select created_by from documents where doc_no='FW-1'")[0]["created_by"] == uuid.UUID(e.staff)


def test_unknown_sender_is_rate_limited(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    monkeypatch.setenv("WHATSAPP_TENANT_ID", e.sql("select id from tenants")[0]["id"].__str__())
    e.stock_costs()
    e.ai.payload = {"items": [PART]}
    before = e.ai.calls
    for i in range(12):
        assert wa_post(e, {"entry": [{"changes": [{"value": {"messages": [{"id": f"wamid.spam{i}", "from": "60188887777", "timestamp": "1",
                                                                       "type": "text", "text": {"body": "10 small parts"}}]}}]}]}).status_code == 200
    assert e.ai.calls - before == 20  # 10 allowed x (availability check + extraction); the other two never reached ILMU
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 10


# ---------------------------------------------------------------- hardening
def test_bearer_token_gates_api(env, monkeypatch):
    e = env
    monkeypatch.setenv("APP_TOKEN", "s3cret")
    assert e.c.get("/api/tracker", headers=e.O).json()["error"]["code"] == "bad_token"
    assert e.c.get("/api/tracker", headers={**e.O, "Authorization": "Bearer wrong"}).status_code == 401
    assert e.c.get("/api/tracker", headers={**e.O, "Authorization": b"Bearer s\xe9cret"}).status_code == 401  # non-ASCII: 401, not 500
    assert e.c.get("/api/tracker", headers={**e.O, "Authorization": "Bearer s3cret"}).status_code == 200
    assert e.c.get("/health").status_code == 200 and e.c.get("/api/me", headers={"X-Role": "owner"}).status_code == 401


def test_reads_need_a_user_except_me(env):
    e = env
    assert e.c.get("/api/tracker", headers={"X-Role": "owner"}).json()["error"]["code"] == "no_user"
    assert e.c.get("/api/me", headers={"X-Role": "owner"}).status_code == 200


def test_staff_cannot_read_supplier_chat_text(env):
    e = env
    e.ai.payload = {"doc_no": "M-1", "issued_on": "2026-01-02", "lines": [
        {"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5, "amount": 5}]}
    doc = e.c.post("/api/documents/ingest", data={"text": "PLA black RM5 secret price"}, headers=e.S).json()["id"]
    assert e.c.get(f"/api/documents/{doc}", headers=e.S).json()["messages"] == []
    assert "secret price" in json.dumps(e.c.get(f"/api/documents/{doc}", headers=e.O).json()["messages"])
    assert "tax_total" not in e.c.get(f"/api/documents/{doc}", headers=e.S).json()["doc"]


def test_upload_limits_and_content_hash(env):
    e = env
    e.ai.payload = {"doc_no": "H-1", "issued_on": "2026-01-02", "lines": [
        {"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5, "amount": 5}]}
    assert e.c.post("/api/documents/ingest", files={"file": ("x.pdf", b"MZ not a pdf", "application/pdf")}, headers=e.S).status_code == 415
    assert e.c.post("/api/documents/ingest", data={"text": "x"}, headers={**e.S, "Content-Length": "99999999"}).status_code == 413
    assert e.c.post("/api/documents/ingest", data={"text": "same bytes"}, headers=e.S).status_code == 201
    e.ai.payload["doc_no"] = "H-2"  # a different number does not hide an identical source
    r = e.c.post("/api/documents/ingest", data={"text": "same bytes"}, headers=e.S)
    assert r.status_code == 409 and r.json()["error"]["code"] == "duplicate"
    sha = hashlib.sha256(b"same bytes").hexdigest()
    assert e.sql("select count(*) n from documents where extraction->>'source_sha256'=%s", (sha,))[0]["n"] == 1


def test_webhook_body_cap_and_non_ascii_secret(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    r = e.c.post("/webhooks/whatsapp", content=b"x" * 1_000_001, headers={"X-Hub-Signature-256": "sha256=00"})
    assert r.status_code == 413
    r = e.c.post("/webhooks/telegram", json={}, headers={"X-Telegram-Bot-Api-Secret-Token": b"caf\xe9"})
    assert r.status_code == 403


# ---------------------------------------------------------------- correctness (fix list 13-17)
def test_quote_numbers_are_sequential_and_unique(env):
    e = env
    e.stock_costs()
    nos = [e.enquire([PART]).json()["doc_no"] for _ in range(3)]
    assert len(set(nos)) == 3 and nos == sorted(nos)
    assert nos[2].endswith(f"{int(nos[0][-4:]) + 2:04d}")


def test_enquiry_bounds(env):
    e = env
    e.stock_costs()
    for bad in ({"item_key": "print_part_small", "qty": 10 ** 9}, {"item_key": "print_part_small", "qty": "lots"}):
        e.ai.payload = {"items": [bad]}
        assert e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "x"}, headers=e.S).status_code == 422
    e.ai.payload = {"items": [{"item_key": "print_part_small", "qty": 2, "attrs": {"note": "x" * 500, "nested": {"a": 1}}}]}
    r = e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "x"}, headers=e.S)
    assert r.status_code == 201


def test_junk_extraction_line_does_not_sink_document(env):
    e = env
    e.ai.payload = {"doc_no": "J-1", "lines": ["???", {"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5,
                                                         "amount": 5, "ocr_confidence": "high"}]}
    r = e.c.post("/api/documents/ingest", data={"text": "junk"}, headers=e.S)
    assert r.status_code == 201
    assert e.sql("select issued_on from documents where doc_no='J-1'")[0]["issued_on"] is not None  # defaults to today


def test_database_error_while_sending_keeps_sent_status(env, monkeypatch):
    e = env
    d = make_draft(e, headers=e.S)
    tr(e, d, "reviewed", e.S)
    tr(e, d, "approved")

    def boom(conn, *a, **k):
        conn.execute("select 1/0")  # a database error after the "message went out": aborts the transaction unless a savepoint contains it
        return True
    monkeypatch.setattr(pipeline, "send_quote", boom)
    r = tr(e, d, "sent")
    assert r.status_code == 200 and r.json()["status"] == "sent" and r.json()["delivery"] == "failed"
    assert e.sql("select status from documents where id=%s", (d,))[0]["status"] == "sent"


def test_send_failure_is_reported(env):
    e = env
    d = make_draft(e, headers=e.S)
    tr(e, d, "reviewed", e.S)
    tr(e, d, "approved")
    e.sql("update enquiries set channel='telegram' where id=(select enquiry_id from documents where id=%s)", (d,))
    e.sql("update parties set contact='4242' where id=(select party_id from documents where id=%s)", (d,))
    e.svc.send = lambda *a: (_ for _ in ()).throw(RuntimeError("down"))
    r = tr(e, d, "sent")
    assert r.status_code == 200 and r.json()["status"] == "sent" and r.json()["delivery"] == "failed"


def test_big_supplier_price_jump_is_flagged_for_review(env):
    e = env
    doc = e.shock(price=140)  # RM100 -> RM140 on the seeded acrylic
    flags = e.sql("select extraction->'doc_flags' f from documents where id=%s", (doc,))[0]["f"]
    assert any(f.startswith("price_jump:acrylic_3mm_sheet:+40%") for f in flags)
    e.ai.payload["doc_no"] = "J-2"
    e.ai.payload["lines"][0]["unit_price"] = 142
    e.ai.payload["lines"][0]["amount"] = 1420
    d2 = e.c.post("/api/documents/ingest", data={"text": "small change"}, headers=e.S).json()["id"]
    f2 = e.sql("select extraction->'doc_flags' f from documents where id=%s", (d2,))[0]["f"]
    assert not any(x.startswith("price_jump") for x in f2)


def test_quote_pdf_has_selling_price_and_no_cost(env):
    e = env
    q = seed_quote(e)
    for who in (e.S, e.O):
        r = e.c.get(f"/api/documents/{q}/pdf", headers=who)
        assert r.status_code == 200 and r.content[:5] == b"%PDF-" and "SAMPLE-QT-0001" in r.headers["content-disposition"]
    in_doc = e.sql("select id from documents where direction='in' limit 1")[0]["id"]
    assert e.c.get(f"/api/documents/{in_doc}/pdf", headers=e.O).status_code == 404


def test_pii_is_redacted_before_the_llm_but_prices_survive():
    from src.pipeline import redact
    t = "Call 012-345 6789 or +60123456789, a@b.my, IC 900101-14-5678. 10 pcs @ RM 12.50, quote Q-0123-4567-89"
    r = redact(t)
    assert "345 6789" not in r and "a@b.my" not in r and "900101" not in r and "123456789" not in r
    assert "10 pcs @ RM 12.50" in r and "Q-0123-4567-89" in r


def test_owner_can_erase_a_customer(env):
    e = env
    d = make_draft(e)
    cust = e.sql("select party_id from documents where id=%s", (d,))[0]["party_id"]
    e.sql("update parties set contact='+60123456789', phone='+60123456789', tg_username='aina', email='a@b.my', pending_info='{}', bank_details='1234', address='1 Jalan Test' where id=%s", (cust,))
    assert e.c.post(f"/api/parties/{cust}/erase", headers=e.S).status_code == 403
    r = e.c.post(f"/api/parties/{cust}/erase", headers=e.O)
    assert r.status_code == 200 and r.json()["messages_erased"] >= 1
    row = e.sql("select * from parties where id=%s", (cust,))[0]
    assert row["name"].startswith("Erased customer")
    # a column added to parties later must be thought about here: it is either cleared by erasing or says nothing about the person
    about_nobody = {"id", "tenant_id", "role", "name", "created_at", "credit_limit", "payment_terms_days", "profile_tries"}
    assert {k for k, v in row.items() if v is not None} <= about_nobody, row
    assert set(row) - about_nobody == {
        "contact", "phone", "tg_username", "email", "notes", "attention", "address", "ssm_no", "sst_no", "tin", "postcode", "city", "state_code", "referred_by", "price_list", "price_tier", "bank_details",
        "pending_enquiry", "pending_info", "pending_info_at"}
    # one erased before that, and one who is still a customer
    from src import db
    e.sql("update parties set phone='+60123456789' where role='customer'")
    e.sql((db.DB_DIR / "migrations" / "0091_erased_customers.sql").read_text(encoding="utf-8"))
    assert e.sql("select phone from parties where id=%s", (cust,))[0]["phone"] is None and e.sql("select count(*) n from parties where role='customer' and phone is null")[0]["n"] == 1
    assert e.sql("select count(*) n from messages where body <> '[erased]' and enquiry_id in (select id from enquiries where party_id=%s)", (cust,))[0]["n"] == 0
    assert e.sql("select count(*) n from documents where id=%s", (d,))[0]["n"] == 1  # the quote record stays
    sup = e.sql("select id from parties where role='supplier' limit 1")[0]["id"]
    assert e.c.post(f"/api/parties/{sup}/erase", headers=e.O).status_code == 409


def test_model_calls_are_logged_without_prices(env):
    e = env
    make_draft(e)
    e.ai.payload = {"doc_no": "L-1", "lines": [{"description": "pla black", "qty": 1, "uom": "kg", "unit_price": 5, "amount": 5}]}
    e.c.post("/api/documents/ingest", data={"text": "log me"}, headers=e.S)
    rows = e.sql("select action, payload from ai_actions order by created_at")
    assert {"extract_items", "parse_receipt_lines"} <= {r["action"] for r in rows}
    assert "unit_price" not in json.dumps(rows)


# ---------------------------------------------------------------- follow-ups (owner approves the chase)
def sent_quote_on_telegram(e):
    d = make_draft(e, channel="telegram")
    e.sql("update parties set contact='4242' where id=(select party_id from documents where id=%s)", (d,))
    tr(e, d, "approved")
    assert tr(e, d, "sent").json()["delivery"] == "delivered"
    e.sql("update documents set sent_at = now() - interval '3 days' where id=%s", (d,))
    return d


def test_followup_is_suggested_then_owner_sends(env):
    e = env
    d = sent_quote_on_telegram(e)
    assert scheduler.run_once()["followups"] >= 1
    assert e.c.get("/api/followups", headers=e.S).status_code == 403  # step 105: the list needs manage_followups, staff has none by default
    fu = [x for x in e.c.get("/api/followups", headers=e.O).json() if x["document_id"] == d][0]
    assert fu["suggested_text"].startswith("Hi ") and "RM" not in fu["suggested_text"] and "MYR" in fu["suggested_text"]
    assert (fu["days_waiting"], fu["heat"]) == (3, "waiting")  # sent 3 days ago: the tracker's heat bands
    assert "cost" not in json.dumps(fu).lower()
    act = lambda who, a: e.c.post(f"/api/followups/{fu['id']}", json={"action": a}, headers=who)
    assert act(e.S, "send").status_code == 403
    n = len(e.svc.sent)
    assert act(e.O, "send").json()["state"] == "sent" and len(e.svc.sent) == n + 1
    assert e.svc.sent[-1][:2] == ("telegram", "4242") and e.svc.sent[-1][2] == fu["suggested_text"]
    assert act(e.O, "send").status_code == 404  # already handled, never twice
    assert not [x for x in e.c.get("/api/followups", headers=e.O).json() if x["id"] == fu["id"]]


def test_followup_skip_and_failed_send_stays_pending(env):
    e = env
    d = sent_quote_on_telegram(e)
    scheduler.run_once()
    fid = [x for x in e.c.get("/api/followups", headers=e.O).json() if x["document_id"] == d][0]["id"]
    e.svc.send = lambda *a: (_ for _ in ()).throw(RuntimeError("down"))
    assert e.c.post(f"/api/followups/{fid}", json={"action": "send"}, headers=e.O).status_code == 503
    assert e.sql("select state from followups where id=%s", (fid,))[0]["state"] == "pending"
    assert e.c.post(f"/api/followups/{fid}", json={"action": "skip"}, headers=e.O).json()["state"] == "skipped"


def test_margin_report_owner_only_and_adds_up(env):
    e = env
    e.shock()  # sent seed quote now has stale cost
    d = make_draft(e)
    assert e.c.get("/api/reports/margin", headers=e.S).status_code == 403
    rep = e.c.get("/api/reports/margin?days=30", headers=e.O).json()
    rows = e.sql("select sum(line_total) rev, sum(line_cost) cost from v_quote_margin where quote_id=%s", (d,))[0]
    assert Decimal(rep["revenue"]) >= rows["rev"] and Decimal(rep["margin"]) == Decimal(rep["revenue"]) - Decimal(rep["cost"])
    assert rep["outcomes"].get("draft", 0) >= 1 and rep["stale_quotes"] >= 1 and Decimal(rep["stale_margin_lost"]) < 0
    assert rep["lowest_margin"] and e.c.get("/api/reports/margin?days=0", headers=e.O).status_code == 422


# ---------------------------------------------------------------- job board
def test_job_board_flow(env):
    e = env
    d = sent_quote_on_telegram(e)
    assert tr(e, d, "read").status_code == 200
    assert tr(e, d, "accepted").status_code == 200
    assert tr(e, d, "job_created").status_code == 200
    new = lambda: e.c.get("/api/dashboard", headers=e.O).json()["new_orders"]
    assert new() == 1  # first in "Needs you" until somebody starts it, for three days
    e.sql("update jobs set created_at = now() - interval '4 days' where quote_id=%s", (d,))
    assert new() == 0
    jobs = e.c.get("/api/jobs", headers=e.S).json()
    j = [x for x in jobs if x["quote_id"] == d][0]
    assert j["status"] == "todo" and j["customer"] and j["summary"] and "cost" not in json.dumps(j).lower()
    assert e.c.post(f"/api/jobs/{j['id']}", json={"status": "doing"}, headers=e.S).json()["status"] == "doing"
    assert e.c.post(f"/api/jobs/{j['id']}", json={"status": "bogus"}, headers=e.S).status_code == 422
    assert e.c.post(f"/api/jobs/{uuid.uuid4()}", json={"status": "done"}, headers=e.S).status_code == 404
    assert [x["status"] for x in e.c.get("/api/jobs", headers=e.O).json() if x["id"] == j["id"]] == ["doing"]
    assert any(x["entity"] == "jobs" for x in e.c.get("/api/audit", headers=e.O).json())


# ---------------------------------------------------------------- manual entry (fallback when OCR / the model fail)
def test_manual_supplier_document_goes_through_review(env):
    e = env
    body = {"supplier": "Hand Keyed Sdn Bhd", "doc_no": "HK-1", "lines": [
        {"description": "3mm acrylic sheet", "qty": 10, "uom": "sheet", "unit_price": 150, "item_key": "acrylic_3mm_sheet"}]}
    e.ai.fail = True  # no model needed
    r = e.c.post("/api/documents/manual", json=body, headers=e.S)
    assert r.status_code == 201 and r.json()["status"] == "parsed" and r.json()["doc_no"] == "HK-1"
    ln = e.c.get(f"/api/documents/{r.json()['id']}", headers=e.O).json()["lines"][0]
    assert ln["item_key"] == "acrylic_3mm_sheet" and ln["unit_price"] == "150.0000"
    assert e.c.post("/api/documents/manual", json=body, headers=e.S).status_code == 409  # same entry twice
    assert e.ai.calls == 0
    bad = {**body, "doc_no": "HK-2", "lines": [{**body["lines"][0], "qty": 0}]}
    assert e.c.post("/api/documents/manual", json=bad, headers=e.S).status_code == 422
    assert e.c.post("/api/documents/manual", json={**body, "lines": []}, headers=e.S).status_code == 422


def test_unreadable_enquiry_gets_a_clarifying_question(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.ai.payload = {"items": []}
    assert wa_post(e, wa_msg(type="text", text={"body": "hi, how much?"})).status_code == 200
    ch, to, body = e.svc.sent[-1]
    assert (ch, to) == ("whatsapp", "60111222333") and "Acrylic signboard" in body and "quantity" in body
    assert e.sql("select count(*) n from ai_actions where action='ask_clarification'")[0]["n"] == 1
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 0  # nothing half-created


# ---------------------------------------------------------------- settings
def test_settings_owner_only_validated_audited_and_on_pdf(env):
    e = env
    assert e.c.get("/api/settings", headers=e.S).status_code == 403
    assert e.c.post("/api/settings", json={"min_margin_pct": 30}, headers=e.S).status_code == 403
    assert e.c.post("/api/settings", json={"min_margin_pct": 100}, headers=e.O).status_code == 422
    assert e.c.post("/api/settings", json={"max_discount_pct": 50}, headers=e.O).status_code == 422  # not editable here
    assert e.c.post("/api/settings", json={"sst_registered": True}, headers=e.O).json()["error"]["code"] == "sst_no_needed"
    r = e.c.post("/api/settings", json={"min_margin_pct": 30, "ssm_no": "202001000001", "address": "1 Jalan Test, KL",
                                         "sst_registered": True, "sst_no": "W10-1234-56789012"}, headers=e.O)
    assert r.status_code == 200 and r.json()["min_margin_pct"] == "30.00"
    assert e.c.get("/api/settings", headers=e.O).json()["ssm_no"] == "202001000001"
    assert any("settings changed" in x["event"] for x in e.c.get("/api/audit", headers=e.O).json())
    q = seed_quote(e)
    assert e.c.get(f"/api/documents/{q}/pdf", headers=e.S).status_code == 200
    # the new floor really is what the margin guard uses
    e.stock_costs()
    assert e.c.post("/api/settings", json={"min_margin_pct": 99}, headers=e.O).status_code == 200
    d = e.enquire([PART]).json()["id"]
    assert e.c.get(f"/api/documents/{d}", headers=e.O).json()["lines"][0]["needs_review"] is True


def test_old_chat_text_is_purged_but_documents_stay(env, monkeypatch):
    e = env
    d = make_draft(e)
    e.sql("update messages set created_at = now() - interval '200 days'")
    monkeypatch.setenv("RETENTION_DAYS", "0")
    assert scheduler.run_once()["purged"] == 0  # 0 = keep forever
    monkeypatch.setenv("RETENTION_DAYS", "180")
    n = scheduler.run_once()["purged"]
    assert n >= 1
    assert e.sql("select count(*) n from messages where body <> '[expired]'")[0]["n"] == 0
    assert scheduler.run_once()["purged"] == 0  # idempotent
    assert e.sql("select count(*) n from documents where id=%s", (d,))[0]["n"] == 1


# ---------------------------------------------------------------- per-tenant WhatsApp routing
def test_whatsapp_number_decides_the_tenant(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.stock_costs()
    e.sql("update tenants set wa_phone_number_id='PN1'")
    e.sql("""insert into tenants(name, trade_template, min_margin_pct, wa_phone_number_id) values ('Other Shop', 'made_to_order', 20, 'PN2')""")
    e.ai.payload = {"items": [PART]}

    def send(pn, mid):
        msg = wa_msg(id=mid, type="text", text={"body": "10 small parts"})
        msg["entry"][0]["changes"][0]["value"]["metadata"] = {"phone_number_id": pn}
        n = len(e.svc.sent)
        assert wa_post(e, msg).status_code == 200
        return [m for m in e.svc.sent[n:] if not m[2].startswith("Privacy notice")]  # first contact gets the notice first

    ok = send("PN1", "wamid.a")
    assert ok and "received your enquiry" in ok[0][2]
    assert e.svc.via[-1] == "PN1"  # the reply leaves from the number the customer wrote to
    other = send("PN2", "wamid.b")
    assert e.svc.via[-1] == "PN2"  # tenant 2 has no cost book: it must NOT borrow tenant 1's costs
    assert other and "could not process" in other[0][2]
    assert send("PN9", "wamid.c") == []  # a number nobody owns is ignored once numbers are mapped
    assert e.sql("select count(*) n from enquiries")[0]["n"] == 2  # the enquiry of PN1 and the raw message tenant 2 could not process (kept for its owner)


# ---------------------------------------------------------------- per-user API tokens
def test_user_token_sets_identity_and_ignores_headers(env, monkeypatch):
    from src.api.deps import token_hash
    e = env
    e.sql("update users set token_sha256=%s where id=%s", (token_hash("owner-tok"), e.owner))
    e.sql("update users set token_sha256=%s where id=%s", (token_hash("staff-tok"), e.staff))
    O, S = {"Authorization": "Bearer owner-tok"}, {"Authorization": "Bearer staff-tok"}
    me = e.c.get("/api/me", headers=O).json()
    assert me["role"] == "owner" and me["id"] == e.owner
    assert e.c.get("/api/alerts/stale-costs", headers=O).status_code == 200  # no X-Role, no X-User
    # a staff token cannot claim to be the owner
    lie = {**S, "X-Role": "owner", "X-User": e.owner}
    assert e.c.get("/api/me", headers=lie).json()["role"] == "staff"
    assert e.c.get("/api/alerts/stale-costs", headers=lie).status_code == 403
    # writes use the token's user (audit actor), tokens work with the DB guard
    d = make_draft(e, headers=S)
    assert tr(e, d, "approved", S).status_code == 403
    assert tr(e, d, "approved", O).status_code == 200
    assert e.sql("select approved_by from documents where id=%s", (d,))[0]["approved_by"] == uuid.UUID(e.owner)
    # a token that matches nothing is refused even in demo mode; the hash column never leaks
    assert e.c.get("/api/me", headers={"Authorization": "Bearer nope", **e.O}).json()["error"]["code"] == "bad_token"
    assert "token" not in json.dumps(e.c.get("/api/me", headers=O).json())
    monkeypatch.setenv("REQUIRE_USER_TOKEN", "1")
    assert e.c.get("/api/tracker", headers=e.O).status_code == 401  # headers alone no longer work
    assert e.c.get("/api/tracker", headers=O).status_code == 200


# ---------------------------------------------------------------- accounts, login, sessions
def test_login_sessions_and_user_management(env):
    from src import auth
    e = env
    assert e.c.get("/api/auth/config").json() == {"login_required": False}  # demo mode until an account has a password
    e.sql("update users set username='boss', password_hash=%s where id=%s", (auth.hash_password("correct horse 1"), e.owner))
    assert e.c.get("/api/auth/config").json() == {"login_required": True}
    bad = e.c.post("/api/login", json={"username": "boss", "password": "nope"})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "bad_credentials"
    assert e.c.post("/api/login", json={"username": "ghost", "password": "nope"}).json()["error"]["message"] == bad.json()["error"]["message"]
    ok = e.c.post("/api/login", json={"username": "BOSS", "password": "correct horse 1"}).json()  # username is case-insensitive
    O = {"Authorization": "Bearer " + ok["token"]}
    assert ok["user"]["role"] == "owner" and "password" not in json.dumps(ok)
    assert e.sql("select count(*) n from sessions where token_sha256=%s", (auth.token_hash(ok["token"]),))[0]["n"] == 1
    assert e.sql("select count(*) n from sessions where token_sha256=%s", (ok["token"],))[0]["n"] == 0  # stored hashed only
    assert e.c.get("/api/me", headers=O).json()["id"] == e.owner
    # owner creates a staff account; staff signs in and cannot manage users
    mk = e.c.post("/api/users", json={"name": "Aisyah", "username": "aisyah", "role": "staff", "password": "staff pass 123"}, headers=O)
    assert mk.status_code == 201 and "password" not in json.dumps(mk.json())
    assert e.c.post("/api/users", json={"name": "X", "username": "aisyah", "role": "staff", "password": "staff pass 123"}, headers=O).status_code == 409
    assert e.c.post("/api/users", json={"name": "X", "username": "x1", "role": "staff", "password": "short"}, headers=O).status_code == 422
    st = e.c.post("/api/login", json={"username": "aisyah", "password": "staff pass 123"}).json()
    S = {"Authorization": "Bearer " + st["token"]}
    assert e.c.get("/api/users", headers=S).status_code == 403
    assert "aisyah" in [u["username"] for u in e.c.get("/api/users", headers=O).json()]
    # deactivating kills the session at once; the last owner cannot be removed
    uid = mk.json()["id"]
    assert e.c.post(f"/api/users/{uid}", json={"active": False}, headers=O).status_code == 200
    assert e.c.get("/api/me", headers=S).status_code == 401
    assert e.c.post("/api/login", json={"username": "aisyah", "password": "staff pass 123"}).status_code == 401
    assert e.c.post(f"/api/users/{e.owner}", json={"active": False}, headers=O).json()["error"]["code"] == "last_owner"
    assert e.c.post(f"/api/users/{e.owner}", json={"role": "staff"}, headers=O).json()["error"]["code"] == "last_owner"
    # password change signs other devices out; logout ends the session
    other = {"Authorization": "Bearer " + e.c.post("/api/login", json={"username": "boss", "password": "correct horse 1"}).json()["token"]}
    e.confirmed()
    pw = e.c.post("/api/me/password", json={"current": "correct horse 1", "new": "another phrase 22"}, headers={**O, "X-User": e.owner})
    assert pw.status_code == 200 and e.c.get("/api/me", headers=O).status_code == 200  # this device stays signed in
    assert e.c.get("/api/me", headers=other).status_code == 401  # the other device does not
    again = e.c.post("/api/login", json={"username": "boss", "password": "another phrase 22"}).json()
    assert e.c.post("/api/logout", headers={"Authorization": "Bearer " + again["token"]}).status_code == 200
    assert e.c.get("/api/me", headers={"Authorization": "Bearer " + again["token"]}).status_code == 401
    assert any("user created" in x["event"] for x in e.sql("select event from audit_log"))


def test_login_is_rate_limited_and_sessions_expire(env):
    from src import auth
    e = env
    auth._ACCT.clear(); auth._IPS.clear()
    e.sql("update users set username='boss2', password_hash=%s where id=%s", (auth.hash_password("right password 1"), e.owner))
    for _ in range(auth.LIMIT):
        assert e.c.post("/api/login", json={"username": "boss2", "password": "wrong"}).status_code == 401
    assert e.c.post("/api/login", json={"username": "boss2", "password": "right password 1"}).status_code == 429
    auth._ACCT.clear(); auth._IPS.clear()
    tok = e.c.post("/api/login", json={"username": "boss2", "password": "right password 1"}).json()["token"]
    e.sql("update sessions set expires_at = now() - interval '1 minute'")
    assert e.c.get("/api/me", headers={"Authorization": "Bearer " + tok}).status_code == 401


# ---------------------------------------------------------------- contact book
def test_contact_book_crud_search_and_staff_view(env):
    e = env
    mk = lambda who, **b: e.c.post("/api/contacts", json=b, headers=who)
    r = mk(e.S, role="contractor", name="Pak Ali Welding", contact="+60 12-300 4000", email="ali@example.my", notes="does powder coating")
    assert r.status_code == 201
    cid = r.json()["id"]
    assert mk(e.S, role="contractor", name="Pak Ali Welding").status_code == 409
    assert mk(e.S, role="boss", name="X").status_code == 422
    assert e.c.post(f"/api/contacts/{cid}", json={"address": "Lot 5, Klang", "ssm_no": "001"}, headers=e.S).status_code == 200
    assert e.c.post(f"/api/contacts/{cid}", json={"name": None}, headers=e.S).status_code == 422
    assert e.c.post(f"/api/contacts/{uuid.uuid4()}", json={"notes": "x"}, headers=e.S).status_code == 404
    assert e.c.post(f"/api/contacts/{cid}", json={"role": "customer"}, headers=e.S).status_code == 422  # role is not editable
    # search across fields, role filter, and LIKE wildcards are literal
    ids = lambda **p: {x["id"] for x in e.c.get("/api/contacts", params=p, headers=e.S).json()}
    assert cid in ids(q="powder") and cid in ids(q="4000") and cid in ids(q="klang") and cid in ids(q="ALI@")
    assert cid not in ids(q="zzz") and cid in ids(role="contractor") and cid not in ids(role="supplier")
    assert ids(q="%") == set() and ids(q="_") == set()
    # supplier detail: owner sees what they charge, staff see neither value nor costs
    sup = e.sql("select id from parties where role='supplier' limit 1")[0]["id"]
    od = e.c.get(f"/api/contacts/{sup}", headers=e.O).json()
    assert od["current_costs"] and od["recent_documents"] and od["value"] is not None
    sd = e.c.get(f"/api/contacts/{sup}", headers=e.S).json()
    assert "current_costs" not in sd and sd["value"] is None and all(d["total"] is None for d in sd["recent_documents"] if d["direction"] == "in")
    assert not (keys(sd) & STAFF_HIDE - {"stale"}), keys(sd) & STAFF_HIDE
    assert e.c.get(f"/api/contacts/{uuid.uuid4()}", headers=e.S).status_code == 404
    assert any("contact added" in x["event"] for x in e.sql("select event from audit_log"))


def test_global_search(env):
    e = env
    r = e.c.get("/api/search", params={"q": "acrylic"}, headers=e.O).json()
    assert r["documents"] and r["contacts"] and r["cost_items"]
    assert any(c["role"] == "supplier" for c in r["contacts"])
    assert e.c.get("/api/search", params={"q": "SAMPLE-QT"}, headers=e.O).json()["documents"][0]["doc_no"] == "SAMPLE-QT-0001"
    s = e.c.get("/api/search", params={"q": "acrylic"}, headers=e.S).json()
    assert "cost_items" not in s and s["documents"] and not (keys(s) & STAFF_HIDE - {"stale"})
    assert all(d["total"] is None for d in s["documents"] if d["direction"] == "in")  # supplier prices stay hidden for staff
    assert e.c.get("/api/search", params={"q": "a"}, headers=e.O).status_code == 422
    assert e.c.get("/api/search", params={"q": "%%"}, headers=e.O).json()["documents"] == []
    assert e.c.get("/api/search", params={"q": "zzzz-nothing"}, headers=e.O).json()["contacts"] == []


# ---------------------------------------------------------------- assistant (picks an intent; answers come from the database)
def ask(e, who, intent, query=None, **extra):
    e.ai.payload = {"intent": intent, "query": query, **extra}
    return e.c.post("/api/assistant", json={"message": "x"}, headers=who)


def test_assistant_answers_from_data_and_respects_role(env):
    e = env
    e.shock()  # stale cost on the sent seed quote
    r = ask(e, e.O, "stale_costs").json()
    assert "SAMPLE-QT-0001" in json.dumps(r["items"]) and "RM" in r["reply"] and r["source"] == "model"
    assert "SAMPLE-QT-0001" in ask(e, e.O, "search", "SAMPLE-QT").json()["items"][0]["label"]
    assert "Supplier A" in json.dumps(ask(e, e.O, "contacts", "acrylic").json()["items"])
    assert "RM" in ask(e, e.O, "cost_of", "acrylic").json()["reply"]
    assert "attention" not in ask(e, e.O, "attention").json()["reply"] and "cost rise" in ask(e, e.O, "attention").json()["reply"]
    assert ask(e, e.O, "margin_report", days=30).json()["reply"].startswith("Last 30 days")
    assert ask(e, e.O, "jobs").json()["reply"].startswith("Jobs:")
    # staff: no cost or margin through the chat either
    for intent in ("stale_costs", "margin_report", "cost_of"):
        assert "only the owner" in ask(e, e.S, intent, "acrylic").json()["reply"], intent
    att = ask(e, e.S, "attention").json()["reply"]
    assert "cost rise" not in att and "RM" not in att
    s = ask(e, e.S, "search", "acrylic").json()
    assert not (keys(s) & STAFF_HIDE - {"stale"}) and "RM" not in s["reply"]


def test_assistant_never_acts_and_survives_a_bad_model(env):
    e = env
    d = make_draft(e)
    before = e.sql("select status from documents where id=%s", (d,))[0]["status"]
    r = ask(e, e.O, "do_action", "approve QT-1").json()
    assert "cannot approve, price, send or delete" in r["reply"] and r["actions"] == []
    assert e.sql("select status from documents where id=%s", (d,))[0]["status"] == before
    assert ask(e, e.O, "drop_database").json()["intent"] == "help"  # outside the closed list
    e.ai.payload = {"intent": "search", "query": ["not", "a", "string"], "days": True}
    assert e.c.post("/api/assistant", json={"message": "x"}, headers=e.O).status_code == 200
    assert e.sql("select count(*) n from ai_actions where action='assistant_query'")[0]["n"] >= 3
    # model down: labelled keyword fallback
    e.ai.fail = True
    k = e.c.post("/api/assistant", json={"message": "which quotes need a follow up?"}, headers=e.O).json()
    assert k["source"] == "keywords" and k["intent"] == "followups"
    assert e.c.post("/api/assistant", json={"message": "please approve and send everything"}, headers=e.O).json()["intent"] == "do_action"
    assert e.c.post("/api/assistant", json={"message": ""}, headers=e.O).status_code == 422
    assert e.c.post("/api/assistant", json={"message": "x" * 501}, headers=e.O).status_code == 422


def test_assistant_is_rate_limited_and_masks_contact_details(env):
    from src.api import assistant
    e = env
    assistant._HITS.clear()
    for _ in range(assistant.LIMIT):
        assert e.c.post("/api/assistant", json={"message": "jobs?"}, headers=e.O).status_code == 200
    assert e.c.post("/api/assistant", json={"message": "jobs?"}, headers=e.O).status_code == 429
    assistant._HITS.clear()
    seen = []
    real = e.svc.ilmu
    import httpx
    e.svc.ilmu = httpx.Client(transport=httpx.MockTransport(lambda req: (seen.append(req.content.decode()), httpx.Response(200, json={"choices": [{"message": {"content": "{\"intent\": \"help\"}"}}]}))[1]))
    e.c.post("/api/assistant", json={"message": "call 012-345 6789 about a@b.my"}, headers=e.O)
    assert seen and "345 6789" not in seen[0] and "a@b.my" not in seen[0]
    e.svc.ilmu = real


def test_assistant_keyword_fallback_strips_filler(env):
    from src.api.assistant import fallback, phrase
    assert phrase("find supplier for acrylic") == "acrylic" and phrase("who is Pak Ali?") == "Pak Ali"
    assert fallback("how much does acrylic cost")["query"] == "acrylic"
    assert fallback("SAMPLE-QT-0001")["intent"] == "search"


def test_assistant_proposes_a_job_move_and_changes_nothing_until_the_route_is_called(env):
    e = env
    from test_jobs import mkjob
    from test_roles import member, role
    j = str(mkjob(e, "JB-ASK-1"))
    r = ask(e, e.O, "job_move", "jb-ask", to="done").json()
    assert r["actions"] == [{"kind": "job_move", "id": j, "to": "done", "label": r["actions"][0]["label"]}] and "Done" in r["actions"][0]["label"]
    assert "Nothing changes until you confirm" in r["reply"] and e.sql("select status from jobs where id=%s", (j,))[0]["status"] == "todo"
    assert e.c.post(f"/api/jobs/{j}", json={"status": "done"}, headers=e.O).json()["status"] == "done"  # what the app calls after the confirm
    assert ask(e, e.O, "job_move", "JB-ASK-1", to="done").json()["actions"] == [] and "already in Done" in ask(e, e.O, "job_move", "JB-ASK-1", to="done").json()["reply"]
    assert ask(e, e.O, "job_move", "nothing-like-this", to="doing").json()["actions"] == []
    assert "Which column" in ask(e, e.O, "job_move", "JB-ASK-1").json()["reply"]
    assert ask(e, e.O, "job_move", "JB-ASK-1", to="sideways").json()["actions"] == []  # outside the closed list
    none = member(e, role(e, "Viewer", []))
    assert ask(e, none, "job_move", "JB-ASK-1", to="todo").json()["actions"] == []  # never offered to a role that may not do it


def test_assistant_proposes_skipping_a_follow_up_only_with_the_permission(env):
    e = env
    d = sent_quote_on_telegram(e)
    scheduler.run_once()
    no = e.sql("select doc_no from documents where id=%s", (d,))[0]["doc_no"]
    r = ask(e, e.O, "followup_skip", no).json()
    fid = e.sql("select id from followups where document_id=%s", (d,))[0]["id"]
    assert [a["id"] for a in r["actions"]] == [str(fid)] and r["actions"][0]["kind"] == "followup_skip" and no in r["actions"][0]["label"]
    assert e.sql("select state from followups where id=%s", (fid,))[0]["state"] == "pending"
    assert ask(e, e.S, "followup_skip", no).json()["actions"] == []  # staff lack manage_followups by default


def test_assistant_keywords_find_job_moves_and_skips():
    from src.api.assistant import fallback
    assert fallback("move job QT-2026-0005 to done") == {"intent": "job_move", "query": "QT-2026-0005", "to": "done"}
    assert fallback("start the job for Warung Ali")["to"] == "doing"
    assert fallback("skip the follow up for Kopi Corner") == {"intent": "followup_skip", "query": "Kopi Corner"}
    assert fallback("please approve and send everything")["intent"] == "do_action"


def test_dashboard_counts_and_staff_scrub(env):
    e = env
    e.shock()
    o = e.c.get("/api/dashboard", headers=e.O).json()
    assert o["contacts"]["suppliers"] >= 1 and o["contacts"]["customers"] >= 1 and o["contacts"]["contractors"] == 0
    assert o["stale_quotes"] == 1 and Decimal(o["stale_margin_lost"]) == Decimal("-400") and o["recent_documents"] and o["recent_contacts"]
    s = e.c.get("/api/dashboard", headers=e.S).json()
    assert "stale_quotes" not in s and "followups_pending" not in s and s["open_quotes"] >= 1
    assert s["contacts"] == o["contacts"]  # staff still get the contact counts (no scrubbed key names)
    assert not (keys(s) & STAFF_HIDE), keys(s) & STAFF_HIDE


# ---------------------------------------------------------------- customer replies to a sent quote
def test_reply_classifier():
    from src.pipeline import classify_reply as k
    assert k("ok boleh") == "accept" and k("Setuju, proceed") == "accept" and k("tak nak, mahal") == "decline"
    assert k("tak boleh") == "decline" and k("ok but expensive") is None  # mixed: a person decides
    assert k("ok 50 more signboards please") is None  # a number: probably a new order
    assert k("how much for 10 small parts please tell me quickly now") is None and k("") is None


def test_customer_yes_is_recorded_not_acted_on(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    d = make_draft(e, channel="whatsapp")
    e.sql("update parties set contact='60111222333' where id=(select party_id from documents where id=%s)", (d,))
    assert tr(e, d, "approved").status_code == 200 and tr(e, d, "sent").status_code == 200
    n_enq = e.sql("select count(*) n from enquiries")[0]["n"]
    assert wa_post(e, wa_msg(id="wamid.yes", type="text", text={"body": "ok boleh"})).status_code == 200
    assert "akan sahkan" in e.svc.sent[-1][2] and e.sql("select count(*) n from enquiries")[0]["n"] == n_enq  # no new enquiry; a Malay customer gets Malay
    assert e.sql("select status from documents where id=%s", (d,))[0]["status"] == "sent"  # still the owner's call
    for who in (e.O, e.S):
        reps = e.c.get("/api/dashboard", headers=who).json()["customer_replies"]
        assert reps and reps[0]["text"] == "ok boleh" and reps[0]["kind"] == "accept" and reps[0]["doc_no"]
    # a customer with no open quote who says "ok" is not matched to anything: it goes the normal enquiry way
    e.sql("update documents set status='accepted' where id=%s", (d,))
    e.ai.payload = {"items": []}
    wa_post(e, wa_msg(id="wamid.yes2", type="text", text={"body": "ok"}))
    assert "could not tell" in e.svc.sent[-1][2]


def test_contractor_messages_do_not_become_enquiries(env, monkeypatch):
    e = env
    monkeypatch.setenv("WHATSAPP_APP_SECRET", WA_SECRET)
    e.c.post("/api/contacts", json={"role": "contractor", "name": "Pak Ali", "contact": "60111222333"}, headers=e.S)
    n = len(e.svc.sent)
    assert wa_post(e, wa_msg(id="wamid.c1", type="text", text={"body": "10 small parts"})).status_code == 200
    assert len(e.svc.sent) == n and e.sql("select count(*) n from enquiries")[0]["n"] == 0


def test_contacts_csv_owner_only_and_formula_safe(env):
    e = env
    assert e.c.post("/api/contacts", json={"role": "supplier", "name": "x", "notes": "+1"}, headers=e.S).status_code == 403  # step 105: new suppliers need edit_supplier_contacts
    e.c.post("/api/contacts", json={"role": "supplier", "name": "=HYPERLINK(\"x\")", "notes": "+1"}, headers=e.O)
    assert e.c.get("/api/export/contacts.csv", headers=e.S).status_code == 403
    r = e.c.get("/api/export/contacts.csv", headers=e.O)
    rows = list(csv.reader(io.StringIO(r.text)))
    assert r.headers["content-type"].startswith("text/csv") and rows[0][:2] == ["type", "name"] and len(rows) > 3
    assert any(x[1].startswith("'=") and x[7] == "'+1" for x in rows[1:])  # neutralised, not executable in a spreadsheet
    assert any("contact book exported" in x["event"] for x in e.sql("select event from audit_log"))


def test_ready_checks_the_database(env):
    assert env.c.get("/ready").json() == {"status": "ready"} and env.c.get("/health").status_code == 200


# ---------------------------------------------------------------- row-level security (the suite itself runs as laris_app)
def test_database_hides_other_tenants_even_without_a_where_clause(env):
    e = env
    assert e.sql("select current_user u")[0]["u"] == "laris_app"  # the fixture really drops to the app role
    other = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('Other Shop','made_to_order',20) returning id")[0]["id"]
    e.sql("insert into parties(tenant_id, role, name) values (%s,'customer','Other Customer')", (other,))
    mine = str(e.sql("select tenant_id from users where id=%s", (e.owner,))[0]["tenant_id"])
    with db.tx("owner", e.owner, mine) as c:  # request scope, and the query forgets to filter by tenant
        names = [r["name"] for r in c.execute("select name from parties")]
        assert "Other Customer" not in names and names
        assert c.execute("select count(*) n from tenants").fetchone()["n"] == 1
    with db.tx("owner", e.owner, "") as c:  # no tenant set: nothing
        assert c.execute("select count(*) n from documents").fetchone()["n"] == 0
    assert "Other Customer" not in json.dumps(e.c.get("/api/contacts", headers=e.O).json())


# ---------------------------------------------------------------- header demo mode is closed unless it is really a demo
def test_header_mode_rule(env, monkeypatch):
    from src import auth
    e = env
    H = {"X-Role": "owner"}
    assert e.c.get("/api/me", headers=H).status_code == 200 and e.c.get("/api/auth/config").json() == {"login_required": False}  # DEMO_MODE=1, no accounts
    # an account with a password closes it, even with DEMO_MODE=1
    e.sql("update users set username='boss', password_hash=%s where id=%s", (auth.hash_password("correct horse 1"), e.owner))
    assert e.c.get("/api/me", headers=H).status_code == 401 and e.c.get("/api/me", headers=e.O).status_code == 401
    assert e.c.get("/api/auth/config").json() == {"login_required": True}
    tok = e.c.post("/api/login", json={"username": "boss", "password": "correct horse 1"}).json()["token"]
    assert e.c.get("/api/me", headers={"Authorization": "Bearer " + tok}).status_code == 200
    assert e.c.get("/api/me", headers={"Authorization": "Bearer nope", **H}).status_code == 401


def test_header_mode_needs_demo_flag_on_shared_hosts(env, monkeypatch):
    e = env
    monkeypatch.delenv("DEMO_MODE")
    assert e.c.get("/api/me", headers=e.O).status_code == 200  # plain local run
    monkeypatch.setenv("REPL_DEPLOYMENT", "1")
    assert e.c.get("/api/me", headers=e.O).status_code == 401 and e.c.get("/api/auth/config").json() == {"login_required": True}
    monkeypatch.setenv("DEMO_MODE", "1")
    assert e.c.get("/api/me", headers=e.O).status_code == 200 and e.c.get("/api/auth/config").json() == {"login_required": False}
    monkeypatch.delenv("REPL_DEPLOYMENT")
    monkeypatch.delenv("DEMO_MODE")
    monkeypatch.setenv("APP_TOKEN", "s3cret")  # APP_TOKEN alone no longer grants free-choice identity
    A = {"Authorization": "Bearer s3cret"}
    assert e.c.get("/api/me", headers={**A, **e.O}).status_code == 401
    assert e.c.get("/api/me", headers={**A, "X-Role": "owner", "X-User": e.staff}).status_code == 401
    assert e.c.get("/api/auth/config").json() == {"login_required": True}
    monkeypatch.setenv("REQUIRE_USER_TOKEN", "1")
    monkeypatch.setenv("DEMO_MODE", "1")
    assert e.c.get("/api/me", headers=e.O).status_code == 401  # REQUIRE_USER_TOKEN wins over DEMO_MODE


def test_app_token_demo_is_single_tenant(env, monkeypatch):
    e = env
    monkeypatch.setenv("APP_TOKEN", "s3cret")  # DEMO_MODE=1 from the fixture
    A = {"Authorization": "Bearer s3cret"}
    t2 = e.sql("insert into tenants(name, trade_template, min_margin_pct) values ('ZZ Other Shop','made_to_order',20) returning id")[0]["id"]
    u2 = e.sql("insert into users(tenant_id, name, role) values (%s,'Zed','owner') returning id", (t2,))[0]["id"]
    assert e.c.get("/api/me", headers={**A, "X-Role": "owner", "X-User": e.owner}).status_code == 200
    assert e.c.get("/api/me", headers={**A, "X-Role": "owner", "X-User": str(u2)}).status_code == 401


def test_telegram_start_replies_with_help_and_records_nothing(env, monkeypatch):
    e = env
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    n = e.sql("select count(*) n from enquiries")[0]["n"]
    shown = []  # /start goes out with a keyboard (the JS-SEZ check button), which has its own send
    monkeypatch.setattr(webhooks.telegram, "send_message", lambda to, text, reply_markup=None, **k: shown.append((to, text, reply_markup)))
    upd = {"update_id": 9, "message": {"message_id": 9, "date": 1700000000, "chat": {"id": 5151}, "text": "/start"}}
    assert e.c.post("/webhooks/telegram", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": TG_SECRET}).status_code == 200
    assert shown[-1][0] == "5151" and "how much" in shown[-1][1] and shown[-1][2]["keyboard"] == [[{"text": "📋 Check JS-SEZ readiness"}]]
    assert e.sql("select count(*) n from enquiries")[0]["n"] == n


def test_me_reports_whether_telegram_is_linked(env):
    e = env
    assert e.c.get("/api/me", headers=e.O).json()["telegram_linked"] is False
    e.sql("update users set channel_handle='tg:4242' where role='owner'")
    assert e.c.get("/api/me", headers=e.O).json()["telegram_linked"] is True
    e.sql("update users set channel_handle='+60 12-999 0001' where role='owner'")  # a phone number is not a Telegram link
    assert e.c.get("/api/me", headers=e.O).json()["telegram_linked"] is False


def test_me_reports_whether_the_ai_guide_is_on(env):
    e = env
    assert e.c.get("/api/me", headers=e.S).json()["ai_guide"] is False  # no row yet: off
    e.sql("insert into tenant_ai(tenant_id, mode) select id, 'guide' from tenants")
    assert e.c.get("/api/me", headers=e.S).json()["ai_guide"] is True  # staff can see that it is on, not the settings
    e.sql("update tenant_ai set mode='off'")
    assert e.c.get("/api/me", headers=e.S).json()["ai_guide"] is False


def test_raw_material_enquiry_becomes_a_draft_priced_by_the_rules(env):
    e = env
    e.stock_costs()  # pla black RM50/kg in the cost book
    e.ai.payload = {"items": [{"item_key": "pla_1kg_black", "qty": 2}]}
    r = e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "pla hitam 2 kg"}, headers=e.S)
    assert r.status_code == 201, r.text
    line = e.sql("select item_key, qty::float q, uom, unit_price::float p, price_source, description from document_lines where document_id=%s", (r.json()["id"],))[0]
    assert (line["item_key"], line["q"], line["uom"], line["p"], line["price_source"]) == ("pla_1kg_black", 2.0, "kg", 67.5, "cost_item_markup")  # RM50 x 1.35
    assert line["description"] == "pla 1kg black"
    e.ai.payload = {"items": [{"item_key": "screw_m4", "qty": 10}]}  # no cost on file for it: staff must add a supplier quote first
    assert e.c.post("/api/enquiries/simulate", json={"channel": "web", "text": "skru m4"}, headers=e.S).status_code == 422
