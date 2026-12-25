"""The shop's own words go out with its papers, by email and in messages, and the owner sees the email first."""
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import hand_job, proforma, seed_quote

P = "/api/settings/mail-words"


def test_the_shops_words_go_with_the_paper(env):
    e = env
    put = lambda kind, text: e.c.put(P, json={"kind": kind, "text": text}, headers=e.O)  # noqa: E731
    assert put("proforma", " Bank in to the shop account only. \n\n <b>Thanks</b> ").json()["words"] == {"proforma": "Bank in to the shop account only.\n<b>Thanks</b>"}
    assert put("quote", "Free delivery this month.").status_code == 200
    assert e.c.put(P, json={"kind": "other", "text": "x"}, headers=e.O).status_code == 422 and put("quote", "x" * 501).status_code == 422
    assert e.c.get(P, headers=e.S).status_code == 403
    job = hand_job(e, "100.00")
    cust = e.c.post("/api/contacts", json={"role": "customer", "name": "Buyer", "email": "buyer@example.test", "contact": "012-345 6789"}, headers=e.S).json()["id"]
    e.sql("update jobs set party_id=%s where id=%s", (cust, job))
    d = proforma(e, job, deposit_pct=30).json()
    send = lambda way: e.c.post(f"/api/deal-docs/{d['id']}/send", json={"channel": way}, headers=e.O).json()  # noqa: E731
    assert send("email")["status"] == "sent"
    text, html = e.svc.outbox[-1][2:4]
    assert "Bank in to the shop account only." in text and "&lt;b&gt;Thanks&lt;/b&gt;" in html and "<b>Thanks" not in html and "Free delivery" not in text
    assert "Bank in to the shop account only.\n" in send("whatsapp")["text"]
    assert put("proforma", " ").json()["words"] == {"quote": "Free delivery this month."}  # empty takes it away
    assert send("email")["status"] == "sent" and "Bank in" not in e.svc.outbox[-1][2]


def test_telegram_messages_speak_the_shops_language(env, monkeypatch):
    from src import db, quote_send
    from test_api import PART, TG_SECRET, tr
    e = env
    e.stock_costs()
    e.sql("update tenants set doc_language='ms'")
    e.c.put(P, json={"kind": "quote", "text": "Penghantaran percuma."}, headers=e.O)
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", TG_SECRET)
    e.ai.payload = {"items": [PART]}
    upd = {"update_id": 1, "message": {"message_id": 5, "date": 1700000000, "chat": {"id": 4242}, "text": "need 10 small parts"}}
    assert e.c.post("/webhooks/telegram", json=upd, headers={"X-Telegram-Bot-Api-Secret-Token": TG_SECRET}).status_code == 200
    q = e.sql("select id, tenant_id from documents where direction='out' and status='draft'")[0]
    assert tr(e, q["id"], "approved").status_code == 200 and tr(e, q["id"], "sent").json()["status"] == "sent"
    body = next(x[2] for x in reversed(e.svc.sent) if x[0] == "telegram")
    assert "Sebut harga" in body and "Jumlah keseluruhan: MYR 320.00" in body and "Penghantaran percuma." in body and "Quotation" not in body
    with db.tx("owner", "test", tenant=str(q["tenant_id"])) as c:
        assert "sekadar bertanya" in quote_send.followup_text(c, q["id"])


def test_the_owner_sees_the_email_first(env):
    e, n = env, len(env.svc.outbox)
    for kind in ("quote", "proforma", "invoice", "receipt", "delivery_order"):
        r = e.c.post(P + "/preview", json={"kind": kind, "text": "Words of <i>ours</i>"}, headers=e.O)
        assert r.status_code == 200, r.text
        assert "Words of &lt;i&gt;ours&lt;/i&gt;" in r.json()["html"] and "Sample Customer" in r.json()["html"] and "SAMPLE-001" in r.json()["subject"]
    assert len(e.svc.outbox) == n and e.c.get(P, headers=e.O).json()["words"] == {}
