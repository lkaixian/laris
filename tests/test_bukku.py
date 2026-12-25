"""The link to Bukku, against a stand-in that answers as their documents say. The real database, no network."""
import re
from datetime import timedelta
from decimal import Decimal as D

import httpx
import pytest

from src import pipeline
from src.api import bukku
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err, hand_job, pay, quote_job

ACCOUNTS = [{"id": 1, "code": "4000", "name": "Sales", "type": "income"}, {"id": 2, "name": "Cash and bank", "type": "current_assets", "children": [
    {"id": 21, "name": "Cash", "type": "current_assets", "system_type": "bank_cash", "currency_code": "MYR"}, {"id": 22, "name": "Maybank", "type": "current_assets", "system_type": "bank_cash", "currency_code": "MYR"}]}]


class Bukku:
    """Contacts and transactions in memory. `lose`: the next write is done, but the answer never arrives."""

    def __init__(self):
        self.docs, self.contacts, self.calls, self.lose, self.down, self.refuse = [], [], [], False, False, None

    def reply(self, status, body):
        return httpx.Response(status, json=body)

    def request(self, method, url, headers=None, json=None, params=None, timeout=None):
        path = url.removeprefix("https://api.bukku.my")
        assert path != url and headers["Company-Subdomain"] == "kedai"
        self.calls.append((method, path, json))
        if self.down:
            raise httpx.ConnectError("no")
        if headers["Authorization"] != "Bearer " + "t" * 40:
            return self.reply(401, {})
        if path == "/v2/lists":
            return self.reply(200, {"accounts": {"items": ACCOUNTS}, "tax_codes": {"items": [{"id": 5, "code": "SV8", "rate": 8}, {"id": 6, "code": "OLD", "rate": 6, "is_archived": True}]}, "payment_methods": {"items": []}})
        if path == "/contacts" and method == "GET":
            return self.reply(200, {"contacts": [c for c in self.contacts if params["search"].lower() in c["legal_name"].lower()]})
        if path == "/contacts":
            self.contacts.append({**json, "id": 100 + len(self.contacts)})
            return self.reply(201, {"contact": self.contacts[-1]})
        kind, _, no = re.fullmatch(r"/sales/(\w+)(/(\d+))?", path).groups()
        if method == "GET" and not no:
            return self.reply(200, {"transactions": [x for x in self.docs if x["kind"] == kind and params["search"] in x["number"]]})
        if no:
            x = next(d for d in self.docs if d["id"] == int(no) and d["kind"] == kind)
            if method == "PATCH":
                x.update(json)
            return self.reply(200, {"transaction": x})
        if self.refuse and self.refuse in json["number"]:
            return self.reply(400, {"message": "The period is locked."})
        amount = D(str(json.get("amount") or 0))
        for i in json.get("form_items", []):
            if i["type"] is None:
                line = (D(str(i["quantity"])) * D(str(i["unit_price"])) * (1 - D(i.get("discount", "0%")[:-1]) / 100)).quantize(D("0.01"), "ROUND_HALF_UP")
                amount += line + ((line * 8 / 100).quantize(D("0.01"), "ROUND_HALF_UP") if i.get("tax_code_id") else 0)
        amount = amount or sum(D(str(i["amount"])) for i in json.get("deposit_items", []))
        x = {**json, "kind": kind, "id": 1000 + len(self.docs), "amount": float(amount), "balance": float(amount)}
        for l in json.get("link_items", []):
            to = next(d for d in self.docs if d["id"] == l["target_transaction_id"])
            assert to["status"] == "ready" and 0 < l["apply_amount"] <= to["balance"] + 0.001, "Bukku takes only what is open"
            to["balance"] = round(to["balance"] - l["apply_amount"], 2)
        self.docs.append(x)
        if self.lose:
            self.lose = False
            raise httpx.ReadTimeout("lost")
        return self.reply(200, {"transaction": x})

    def of(self, kind):
        return [x for x in self.docs if x["kind"] == kind]


@pytest.fixture
def there(env, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "a test key, for this test only")
    b = Bukku()
    monkeypatch.setattr(bukku.httpx, "request", b.request)
    return b


def connect(e, **kw):
    r = e.c.put("/api/settings/bukku", json={"subdomain": "https://Kedai.bukku.my/", "token": "t" * 40}, headers=e.O)
    assert r.status_code == 200 and "t" * 40 not in r.text, r.text
    body = {"income": 1, "tax": 5, "cash": 21, "transfer": 22, "start_on": pipeline.today_my().replace(day=1).isoformat(), **kw}
    r = e.c.put("/api/settings/bukku/choices", json=body, headers=e.O)
    assert r.status_code == 200 and r.json()["ready"], r.text


def send(e):
    r = e.c.post("/api/bukku/send", headers=e.O)
    assert r.status_code == 200, r.text
    return r.json()


def bill(e, job):
    r = e.c.post(f"/api/jobs/{job}/invoice", json={"override_reason": "collected by hand"}, headers=e.O)
    assert r.status_code == 201, r.text
    return r.json()


def test_a_sale_goes_to_bukku_once_and_adds_up(env, there):
    e = env
    err(e.c.post("/api/bukku/send", headers=e.O), 409, "bukku_off")
    err(e.c.put("/api/settings/bukku", json={"subdomain": "kedai", "token": "x" * 40}, headers=e.O), 422, "bukku_rejected")
    assert e.c.put("/api/settings/bukku", json={"subdomain": "kedai", "token": "t" * 40}, headers=e.S).status_code == 403
    connect(e)
    assert [x["name"] for x in e.c.get("/api/settings/bukku/choices", headers=e.O).json()["money"]] == ["Cash", "Maybank"]
    err(e.c.put("/api/settings/bukku/choices", json={"income": 21, "start_on": "2026-01-01"}, headers=e.O), 422, "bad_choice")
    assert e.sql("select token_enc from tenant_bukku")[0]["token_enc"].count("t" * 40) == 0

    job = hand_job(e)
    assert pay(e, job).status_code == 201  # a deposit from before there is an invoice, and before the start date
    w = e.c.get("/api/bukku", headers=e.O).json()
    assert (w["left"], w["held"]) == (0, 0)
    inv = bill(e, job)
    assert e.c.get("/api/bukku", headers=e.O).json()["waiting"] == {"invoice": 1, "payment": 1, "credit_note": 0, "refund": 0}

    there.lose = True  # the invoice arrives, its answer does not
    assert send(e)["stopped"] and send(e) == {"sent": 2, "failed": 0, "left": 0, "stopped": None}
    (i,), (p,) = there.of("invoices"), there.of("payments")
    assert (i["number"], i["status"], D(str(i["amount"])), i["myinvois_action"]) == (inv["doc_no"], "ready", D(inv["total"]), "NORMAL")
    assert p["deposit_items"][0]["account_id"] == 22 and D(str(i["balance"])) == D(inv["total"]) - 300 and len(there.contacts) == 1
    n = len(there.calls)
    assert send(e) == {"sent": 0, "failed": 0, "left": 0, "stopped": None} and len(there.calls) == n  # nothing to do, nothing asked

    # money given back: a credit note, and the refund out of the same account
    assert pay(e, job, "700.01", purpose="balance").status_code == 201
    r = e.c.post(f"/api/jobs/{job}/credit-notes", json={"amount": "200.00", "reason": "Scratched", "refund_method": "transfer"}, headers=e.O)
    assert r.status_code == 201, r.text
    assert send(e)["sent"] == 3
    (cn,), (back,) = there.of("credit_notes"), there.of("refunds")
    assert i["balance"] == 0 and cn["balance"] == 0 and back["deposit_items"][0]["amount"] == 200 and back["number"] == cn["number"] + "-R"
    assert "link_items" not in cn  # the invoice was paid in full, so the credit is what the refund uses


def test_sst_a_mistake_taken_back_and_what_bukku_does_not_take(env, there):
    e = env
    connect(e, transfer=None)
    job = quote_job(e)
    inv = bill(e, job)
    paid = pay(e, job, "10.00", paid_on=pipeline.today_my().isoformat()).json()
    out = send(e)
    assert (out["sent"], out["failed"]) == (1, 1), (out, e.c.get("/api/bukku", headers=e.O).json())
    (i,) = there.of("invoices")
    assert D(str(i["amount"])) == D(inv["total"]) and i["status"] == "ready"
    assert all(("tax_code_id" in x) == bool(inv["tax_total"] and D(inv["tax_total"])) for x in i["form_items"] if x["type"] is None and x["description"] != "Rounding")
    (p,) = e.c.get("/api/bukku", headers=e.O).json()["problems"]
    assert p["note"] == "Choose which Bukku account gets money paid by transfer."
    assert "Bukku" in e.c.get("/api/bukku", headers={**e.O, "Accept-Language": "ms"}).json()["problems"][0]["note"]
    connect(e)  # the same company: what was sent is remembered
    assert send(e)["sent"] == 1 and len(there.of("invoices")) == 1

    pid = e.sql("select id from payments where job_id=%s", (job,))[0]["id"]
    assert e.c.post(f"/api/payments/{pid}/reverse", json={"reason": "wrong amount"}, headers=e.O).status_code in (200, 201), paid
    assert send(e)["sent"] == 1 and there.of("payments")[0]["status"] == "void"

    two = bill(e, hand_job(e, "50.00", "Name card"))
    there.refuse = two["doc_no"]
    assert send(e)["failed"] == 1
    assert e.c.get("/api/bukku", headers=e.O).json()["problems"][0]["note"] == "Bukku: The period is locked."
    there.refuse, there.down = None, True
    assert send(e)["stopped"].startswith("Bukku could not be reached")
    there.down = False
    assert send(e)["sent"] == 1

    # another business sees nothing of it, and disconnecting forgets the token
    assert e.c.delete("/api/settings/bukku", headers=e.O).json() == {"configured": False}
    assert not e.sql("select 1 from tenant_bukku") and not e.sql("select 1 from bukku_sent")
    connect(e)
    n = len(there.docs)
    send(e), send(e)
    assert len(there.docs) == n  # found again by their numbers


def test_an_invoice_older_than_the_start_date(env, there, monkeypatch):
    e = env
    today = pipeline.today_my()
    job = hand_job(e, "80.00", "Sticker")
    inv = bill(e, job)
    connect(e, start_on=(today + timedelta(days=1)).isoformat())
    assert e.c.get("/api/bukku", headers=e.O).json()["left"] == 0  # the old invoice stays out
    monkeypatch.setattr(pipeline, "today_my", lambda: today + timedelta(days=2))
    assert pay(e, job, "80.00", purpose="balance", paid_on=(today + timedelta(days=2)).isoformat()).status_code == 201
    assert send(e)["failed"] == 1 and "older than your start date" in e.c.get("/api/bukku", headers=e.O).json()["problems"][0]["note"]
    there.docs.append({"id": 7, "kind": "invoices", "number": inv["doc_no"], "amount": 80.0, "balance": 80.0, "status": "ready"})  # typed in there by the bookkeeper
    assert send(e)["sent"] == 1 and there.docs[0]["balance"] == 0


def test_lines_come_to_the_same_cents():
    doc = lambda total, tax=None, *lines: {"total": D(total), "tax_total": tax and D(tax), "lines": [dict(zip(("description", "qty", "uom", "unit_price", "discount_pct", "amount"), l), is_header=False) for l in lines]}
    ch = {"income": 1, "tax": 5, "tax_rate": "8"}
    (a,) = bukku.items(doc("45.00", None, ("Paper", "100", "pcs", "0.45", None, "45.00")), ch)
    assert (a["quantity"], a["unit_price"], "tax_code_id" in a) == (100, 0.45, False)
    (a,) = bukku.items(doc("0.33", None, ("Dots", "3", "pcs", "0.111111", None, "0.33")), ch)
    assert (a["quantity"], a["unit_price"]) == (1, 0.33) and "3 pcs x 0.111111" in a["description"]
    *_, gap = bukku.items(doc("10.81", "0.80", ("Print", "1", "lot", "10.00", None, "10.00")), ch)
    assert gap["unit_price"] == 0.01 and "tax_code_id" not in gap
    with pytest.raises(bukku.Refused):
        bukku.items(doc("10.60", "0.60", ("Print", "1", "lot", "10.00", None, "10.00")), ch)
    with pytest.raises(bukku.Refused):
        bukku.items(doc("10.80", "0.80", ("Print", "1", "lot", "10.00", None, "10.00")), {"income": 1})
