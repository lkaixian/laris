"""Mailtrap says an address refused an email: the order paper or the quote shows it, once, and nobody can say it in Mailtrap's name."""
import hashlib
import hmac
import json

from src import mailer, push
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import hand_job, proforma, seed_quote

KEY = "ab" * 16


def tell(e, *events, key=KEY):
    raw = json.dumps({"events": list(events)}).encode()
    return e.c.post("/webhooks/mail", content=raw, headers={"Mailtrap-Signature": hmac.new(key.encode(), raw, hashlib.sha256).hexdigest(), "Content-Type": "application/json"}).status_code


def test_a_refused_email_shows_on_its_paper(env, monkeypatch):
    e, told = env, []
    monkeypatch.setattr(push, "notify", lambda tid, event, **kw: told.append((event, kw["url"])))
    job = hand_job(e, "100.00")
    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Buyer", "email": "buyer@example.test"}, headers=e.S).json()["id"]
    e.sql("update jobs set party_id=%s where id=%s", (cust, job))
    d = proforma(e, job, deposit_pct=30).json()
    r = e.c.post(f"/api/deal-docs/{d['id']}/send", json={"channel": "email"}, headers=e.O).json()
    about = e.svc.mailed[-1]["about"]
    assert r["status"] == "sent" and about == f"order/{d['id']}"
    sent = lambda: e.c.get(f"/api/jobs/{job}/chain", headers=e.O).json()["sent"][d["id"]]  # noqa: E731
    now = e.sql("select extract(epoch from now())::float8 as t")[0]["t"]
    ev = {"event": "bounce", "timestamp": now + 5, "event_id": "ev-1", "message_id": "m-1", "email": "buyer@example.test", "custom_variables": {"about": "/" + about}}
    assert tell(e, ev) == 404  # not set up
    monkeypatch.setenv("MAILTRAP_WEBHOOK_SECRET", KEY)
    assert tell(e, ev, key="cd" * 16) == 401 and sent()["status"] == "sent"
    assert tell(e, {**ev, "event": "delivery"}, {**ev, "event": "soft bounce"}, {**ev, "custom_variables": None}, {**ev, "custom_variables": {"about": "/order/not-an-id"}}) == 200 and sent()["status"] == "sent"
    assert tell(e, ev) == 200 and tell(e, ev) == 200  # Mailtrap may say it twice
    assert (sent()["status"], sent()["detail"]) == ("failed", "[not delivered]") and told == [("mail_failed", f"/#/deals/{job}")]
    assert "buyer@" not in str(e.sql("select detail from deal_doc_sends"))
    assert e.c.post("/webhooks/mail", content=b"x", headers={"Mailtrap-Signature": hmac.new(KEY.encode(), b"x", hashlib.sha256).hexdigest()}).status_code == 400


def test_a_refused_quote_shows_on_the_quote(env, monkeypatch):
    e, told = env, []
    monkeypatch.setattr(push, "notify", lambda tid, event, **kw: told.append(event))
    monkeypatch.setenv("MAILTRAP_WEBHOOK_SECRET", KEY)
    q = seed_quote(e)
    ev = {"event": "reject", "timestamp": 1, "event_id": "ev-2", "custom_variables": {"about": f"/quote/{q}"}}
    assert tell(e, ev) == 200 and tell(e, ev) == 200 and told == ["mail_failed"]
    assert e.c.get(f"/api/documents/{q}", headers=e.O).json()["messages"][0]["body"] == "[not delivered]"


def test_the_reference_travels_with_the_email(monkeypatch):
    seen = []
    monkeypatch.setenv("MAILTRAP_API_TOKEN", "x")
    monkeypatch.setattr(mailer.httpx, "post", lambda url, json, **k: seen.append(json) or type("R", (), {"is_success": True})())
    mailer.send("a@b.test", "s", "t", about="order/1"), mailer.send("a@b.test", "s", "t")
    assert seen[0]["custom_variables"] == {"about": "/order/1"} and "custom_variables" not in seen[1]
