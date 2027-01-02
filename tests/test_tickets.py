"""The LARIS help desk: anyone can report without an account, only the link opens a report, only the platform admin sees the desk."""
import io

import pytest
from PIL import Image

from src import logsetup, mailer, scheduler, db, ticket_mail
from src.api import deps
from support.fixtures import env, pg_url  # noqa: F401
from test_license import fresh, on, verified_owner  # noqa: F401
from test_license_admin import admin  # noqa: F401

NEW = {"app": "desktop", "version": "2026.3.1.BETA", "title": "The list is empty", "text": "I opened Quotes and saw nothing."}
A = "/api/admin/tickets"


@pytest.fixture(autouse=True)
def quiet():
    deps.HITS.clear()


def send(e, **kw):
    r = e.c.post("/api/tickets", json={**NEW, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def test_report_answer_and_write_back(env, on, admin, monkeypatch):
    e = env
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    t = send(e, email=" Shop@Example.com ", title="<b>Secret words</b>")
    to_sender, to_team = e.svc.outbox[-2:]
    assert to_sender[0] == "shop@example.com" and t["id"] in to_sender[2] and t["id"] not in to_team[2]
    assert not [m for m in (to_sender, to_team) if "Secret words" in m[1] + m[2] + m[3]]  # nothing typed goes out by email
    p = f"/api/tickets/{t['id']}"
    r = e.c.get(p)
    assert r.json()["status"] == "open" and "email" not in r.json() and r.headers["cache-control"] == "no-store"

    e.c.post(f"{A}/{t['no']}/reply", json={"text": "ask Wei first", "note": True}, headers=admin)
    assert e.c.post(f"{A}/{t['no']}/reply", json={"text": "Please update to the new version."}, headers=admin).json()["status"] == "waiting"
    sub, body = e.svc.outbox[-1][1:3]
    assert "We answered your report" in sub and "Please update to the new version." in body and "Secret words" not in sub + body and "are not read" in " ".join(body.split())
    seen = e.c.get(p).json()
    assert [m["author"] for m in seen["messages"]] == ["sender", "team"] and "Wei" not in str(seen)
    assert "Wei" in str(e.c.get(f"{A}/{t['no']}", headers=admin).json())

    e.c.post(f"{A}/{t['no']}/status", json={"status": "closed"}, headers=admin)
    assert e.c.post(f"{p}/messages", json={"text": "It came back."}).json()["status"] == "open"
    assert e.c.post(f"{p}/delete", json={}).status_code == 200 and e.c.get(p).status_code == 404
    assert e.sql("select (select count(*) from ticket_messages) + (select count(*) from tickets) n")[0]["n"] == 0


def test_only_the_admin_sees_the_desk(env, on, admin):
    e = env
    t = send(e)
    for who in (e.S, e.O):
        for m, path, body in (("get", A, None), ("get", f"{A}/{t['no']}", None), ("post", f"{A}/{t['no']}/reply", {"text": "x"}),
                              ("post", f"{A}/{t['no']}/status", {"status": "closed"}), ("post", f"{A}/{t['no']}/delete", {}), ("put", f"{A}/{t['no']}/tags", {"tags": ["bug"]})):
            assert getattr(e.c, m)(path, headers=who, **({} if body is None else {"json": body})).status_code == 404, (path, who)
    d = e.c.get(A, headers=admin).json()
    assert d["counts"]["open"] == 1 and d["rows"][0]["no"] == t["no"] and "text" not in d["rows"][0]
    with db.tx("owner", e.owner, tenant=e.sql("select tenant_id from users where id=%s", (e.O["X-User"],))[0]["tenant_id"]) as c:
        assert c.execute("select count(*) n from tickets").fetchone()["n"] == 0  # the database itself hides the desk from a business
    assert e.c.post(f"{A}/{t['no']}/delete", json={}, headers=admin).status_code == 200


def test_tags_are_for_the_team_and_filter_the_desk(env, on, admin):
    e = env
    a, b, c = send(e), send(e, app="web"), send(e)
    tag = lambda t, *x: e.c.put(f"{A}/{t['no']}/tags", json={"tags": list(x)}, headers=admin)  # noqa: E731
    assert tag(a, "  Bug ", "bug", "Sign-in  page").json()["tags"] == ["bug", "sign-in page"]  # one spelling, each once
    assert tag(b, "bug", "கட்டணம்").json()["known_tags"] == ["bug", "sign-in page", "கட்டணம்"]
    for bad in (["a,b"], [""], ["x" * 31], ["a\nb" * 20], [str(i) for i in range(11)]):
        assert tag(c, *bad).status_code == 422, bad
    look = lambda **q: e.c.get(A, params=q, headers=admin).json()  # noqa: E731
    nos = lambda d: {x["no"] for x in d["rows"]}  # noqa: E731
    d = look()
    assert nos(d) == {a["no"], b["no"], c["no"]} and {x["tag"]: x["n"] for x in d["tags"]} == {"bug": 2, "sign-in page": 1, "கட்டணம்": 1}
    assert nos(look(tag="BUG")) == {a["no"], b["no"]} and look(tag="bug")["counts"]["open"] == 2
    assert nos(look(tag=["bug", "sign-in page"])) == {a["no"]} and nos(look(tag="bug", app="web")) == {b["no"]} and not nos(look(tag="nothing"))
    e.c.post(f"{A}/{a['no']}/status", json={"status": "closed"}, headers=admin)
    assert {x["tag"]: x["n"] for x in look()["tags"]} == {"bug": 1, "sign-in page": 0, "கட்டணம்": 1}
    assert "tags" not in e.c.get(f"/api/tickets/{a['id']}").json() and "sign-in page" not in e.c.get(f"/api/tickets/{a['id']}").text
    assert tag(a).json()["tags"] == [] and len(look()["tags"]) == 2  # a tag nobody uses is gone


def test_priority_support_comes_first(env, on, admin):
    e = env
    old = send(e, email="Shop@pro.example")["no"]
    new = send(e, email="someone@else.example")["no"]
    rows = lambda: [(x["no"], x["priority"]) for x in e.c.get(A, headers=admin).json()["rows"]]  # noqa: E731
    assert rows() == [(new, False), (old, False)]
    e.sql("update users set email='shop@pro.example', email_verified_at=now() where id=%s", (e.owner,))
    plan = lambda p, days: e.sql("update tenants set license_plan=%s, license_expires_at=now() + %s * interval '1 day' where id=(select tenant_id from users where id=%s)", (p, days, e.owner))  # noqa: E731
    plan("pro", 30)
    assert rows() == [(old, True), (new, False)]
    plan("pro", -1)                                # it ran out
    assert rows() == [(new, False), (old, False)]
    plan("standard", 30)
    assert rows() == [(new, False), (old, False)]


def test_files(env, on, admin):
    e = env
    t = send(e)
    p = f"/api/tickets/{t['id']}/files"
    im = Image.new("RGB", (3000, 1000), "navy")
    exif = im.getexif()
    exif[0x010F] = "PhoneMaker"
    raw = io.BytesIO()
    im.save(raw, "JPEG", exif=exif)
    f = e.c.post(p, files={"file": ("../../my screen.jpg", raw.getvalue(), "image/jpeg")}).json()["files"][0]
    assert f["picture"] and f["name"] == "my screen.webp"
    got = e.c.get(f"{p}/{f['id']}")
    assert Image.open(io.BytesIO(got.content)).size == (1800, 600) and b"PhoneMaker" not in got.content
    assert e.c.post(p, files={"file": ("x.html", b"<script>1</script>", "text/html")}).status_code == 415
    assert e.c.post(p, files={"file": ("x.png", b"<svg/>", "image/png")}).status_code == 415
    z = e.c.post(p, files={"file": ("laris-support.zip", b"PK..", "application/zip")}).json()["files"][1]
    r = e.c.get(f"/api/tickets/{e.c.get(A + '/' + str(t['no']), headers=admin).json()['id']}/files/{z['id']}")
    assert r.headers["content-type"] == "application/octet-stream" and r.headers["content-disposition"].startswith("attachment") and r.content == b"PK.."
    other = send(e)
    assert e.c.get(f"/api/tickets/{other['id']}/files/{z['id']}").status_code == 404  # a file opens only with its own report
    for _ in range(4):
        e.c.post(p, files={"file": ("a.log", b"x", "text/plain")})
    assert e.c.post(p, files={"file": ("a.log", b"x", "text/plain")}).json()["error"]["code"] == "too_many"


def test_refusals(env, on, admin, monkeypatch):
    e = env
    bad = lambda **kw: e.c.post("/api/tickets", json={**NEW, **kw})  # noqa: E731
    assert bad(website="http://spam").status_code == 422 and bad(email="nope").json()["error"]["code"] == "bad_email" and bad(text="  ").status_code == 422
    assert bad(app="toaster").status_code == 422
    deps.HITS.clear()
    assert [bad().status_code for _ in range(7)] == [201] * 6 + [429]
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL")  # a customer's own server: it has no desk and says where ours is
    deps.HITS.clear()
    assert bad().status_code == 404 and e.c.get("/api/ticket-desk").json()["here"] is False


def test_old_reports_go(env, on, admin):
    e = env
    old, quiet_, fresh_ = send(e), send(e), send(e)
    e.sql("update tickets set status='closed', updated_at=now() - interval '13 months' where id=%s", (old["id"],))
    e.sql("update tickets set status='waiting', updated_at=now() - interval '61 days' where id=%s", (quiet_["id"],))
    with db.tx("owner", "system:scheduler", tenant=db.ALL_TENANTS) as c:
        scheduler.purge_stale(c)
    assert {str(r["id"]): r["status"] for r in e.sql("select id, status from tickets")} == {quiet_["id"]: "closed", fresh_["id"]: "open"}


def test_answering_by_email(env, on, admin, monkeypatch):
    e, sent = env, []
    monkeypatch.setattr(mailer, "enabled", lambda: True)
    monkeypatch.setattr(mailer, "send", lambda *a, **kw: sent.append((a, kw)) or True)
    monkeypatch.setenv("MAILTRAP_INBOUND_ADDRESS", "desk@in.example")
    monkeypatch.setenv("MAILTRAP_INBOUND_ID", "7")
    t = send(e, email="ali@example.com", lang="ms")
    e.c.post(f"{A}/{t['no']}/reply", json={"text": "Sila kemas kini.\nKemudian cuba lagi.", "close": True}, headers=admin)
    to, subject, text = e.svc.outbox[-1][:3]
    assert e.svc.mailed[-1]["reply_to"] == "desk@in.example" and "menutup laporan" in subject and "Kemudian cuba lagi." in text
    box = {
        "3": {"subject": "Re: " + subject, "from": "Ali <ali@example.com>", "text_body": f"Masih sama.\n\nPada Jum, 25 Dis 2026, LARIS\n<desk@in.example> menulis:\n\n> {ticket_mail.CUT} x\n> {t['id']}", "attachments": [{"filename": "a.png"}]},
        "2": {"subject": "Automatic reply: " + subject, "from": "Ali <ali@example.com>", "text_body": "I am away"},
        "1": {"subject": "Harga?", "from": "New Person <New@Example.com>", "html_body": "<style>p{}</style><p>Berapa &amp; bila?</p><p>Terima kasih</p>"},
        "0": {"subject": f"Re: x [{t['no']}-000000000000]", "from": "bad@example.com", "text_body": "guessing the key"},
        "bad": {"subject": 1, "from": "x@example.com", "text_body": 5},  # the oldest, and it cannot be read: those after it are
    }
    asked = []
    monkeypatch.setattr(ticket_mail, "_get", lambda path, **kw: asked.append(path) or (box[path[1:]] if path else {"data": [{"id": i} for i in box], "last_id": None}))
    assert ticket_mail.collect() == 3 and ticket_mail.collect() == 0  # nothing is taken twice
    d = e.c.get(f"{A}/{t['no']}", headers=admin).json()
    assert d["status"] == "open" and [(m["author"], m["body"], m["by_mail"]) for m in d["messages"]][2] == ("sender", "Masih sama.", True)
    assert d["messages"][3]["author"] == "note" and "guessing" not in str(d) and "away" not in str(d)
    rows = e.c.get(f"{A}?q=new@example", headers=admin).json()["rows"]
    n = e.c.get(f"{A}/{rows[0]['no']}", headers=admin).json()
    assert len(rows) == 1 and n["title"] == "Harga?" and n["email"] == "new@example.com" and n["messages"][0]["body"] == "Berapa & bila?\nTerima kasih"
    assert [a[0] for a, _ in sent] == [ticket_mail.os.environ["LICENSE_ISSUER_EMAIL"].lower()] * 3 and "Masih" not in str(sent)  # the team hears of it, without the words
    assert e.c.get(f"{A}?q=%25", headers=admin).json()["rows"] == []


def test_only_the_new_words_of_a_reply_are_kept(monkeypatch):
    monkeypatch.setenv("MAILTRAP_INBOUND_ADDRESS", "desk@in.example")
    monkeypatch.setenv("MAILTRAP_INBOUND_ID", "7")
    for lang in ticket_mail.W:
        subject, text, html = ticket_mail.mail({"no": 1001, "mail_key": "abcdef012345", "lang": lang}, "https://x.example/#/ticket/1", "Please update.", True)
        assert ticket_mail.KEY.search(subject).groups() == ("1001", "abcdef012345")
        said, wrote = "It works.\n\nThank you", "On Fri, 25 Dec 2026, LARIS <desk@in.example> wrote:"
        for m in ({"text_body": f"{said}\n\n{wrote}\n\n" + "\n".join("> " + x for x in text.splitlines())}, {"text_body": f"{said}\n\n{wrote}\n{text}"},
                  {"text_body": f"{said}\n\nFrom: LARIS\nSent: Friday\nTo: Ali\nSubject: {subject}\n\n{text}"},
                  {"html_body": f"<div>It works.<br><br>Thank you</div><br><div>{wrote.replace('<', '&lt;').replace('>', '&gt;')}<br></div><blockquote>{html}</blockquote>"}):
            assert ticket_mail.words(m) == said, (lang, m)
    assert ticket_mail.words({"text_body": "Steps in 2026:\n1. open\n\nit says:"}) == "Steps in 2026:\n1. open\n\nit says:"


def test_ready_answers(env, on, admin):
    e, p = env, "/api/admin/ticket-answers"
    assert e.c.get(p, headers=e.O).status_code == 404 and e.c.put(p, json={"name": "a", "body": "b"}, headers=e.O).status_code == 404
    e.c.put(p, json={"name": "Update", "body": "Old"}, headers=admin)
    rows = e.c.put(p, json={"name": "Update", "body": "Please update."}, headers=admin).json()["rows"]
    assert [(x["name"], x["body"]) for x in rows] == [("Update", "Please update.")]
    assert e.c.delete(f"{p}/{rows[0]['id']}", headers=admin).json()["rows"] == []


def test_the_link_stays_out_of_the_log():
    assert logsetup.mask_path("/api/tickets/0d3c/files/9") == "/api/tickets/***/files/9"
