"""LARIS 2.0 wave 2 operations records over the API, against a real (PGlite) database."""
import json
from datetime import timedelta

from src import db, pipeline, scheduler
from support.fixtures import env, pg_url  # noqa: F401
from test_chain_api import err


def test_permit_renewal_reminders_once_per_threshold(env, monkeypatch):
    e = env
    mails = []
    monkeypatch.setattr(scheduler, "send_mail", lambda to, subject, *a, **k: mails.append((to, subject)) or True)
    e.sql("update users set email='owner@example.test', email_verified_at=now() where role='owner'")
    soon = str(pipeline.today_my() + timedelta(days=20))
    pid = e.c.post("/api/permits", json={"name": "Signboard permit", "expires_on": soon}, headers=e.O).json()["id"]
    err(e.c.get("/api/permits", headers=e.S), 403, "owner_only")
    tid = e.sql("select id from tenants")[0]["id"]

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.remind_permits(c, tid)
    assert run() == 1 and "Signboard permit" in mails[0][1]
    assert run() == 0
    assert e.c.delete(f"/api/permits/{pid}", headers=e.O).status_code == 200
    assert e.c.get("/api/permits", headers=e.O).json() == []


def test_daily_briefing_is_off_by_default_and_sent_once_a_day(env, monkeypatch):
    e = env
    tid = e.sql("select id from tenants")[0]["id"]
    monkeypatch.setenv("LARIS_HELPER_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("BRIEFING_HOUR", "0")
    e.sql("update users set channel_handle='tg:42' where role='owner'")

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.send_briefing(c, tid, e.svc)
    assert run() == 0 and e.svc.sent == []
    r = e.c.get("/api/settings/briefing", headers=e.O).json()
    assert r["enabled"] is False and r["linked"] and "Jobs overdue" in r["preview"]
    assert e.c.put("/api/settings/briefing", json={"enabled": True}, headers=e.O).status_code == 200
    assert run() == 1 and e.svc.sent[-1][:2] == ("telegram", "42")
    assert run() == 0
    err(e.c.get("/api/settings/briefing", headers=e.S), 403, "owner_only")


def test_the_owner_picks_the_briefing_lines_and_adds_a_note(env):
    e = env
    body = {"enabled": True, "lines": ["late"], "note": "  Call {Ali} first  "}
    assert e.c.put("/api/settings/briefing", json=body, headers=e.O).status_code == 200
    r = e.c.get("/api/settings/briefing", headers=e.O).json()
    assert r["lines"] == ["late"] and r["note"] == "Call {Ali} first"
    assert r["preview"].splitlines()[1:] == ["Call {Ali} first", "Jobs overdue: 0"]
    # an older client sends only the switch: the choice stays
    assert e.c.put("/api/settings/briefing", json={"enabled": False}, headers=e.O).status_code == 200
    assert e.c.get("/api/settings/briefing", headers=e.O).json()["lines"] == ["late"]
    assert e.c.put("/api/settings/briefing", json={"enabled": True, "lines": ["profit"]}, headers=e.O).status_code == 422
    # clearing everything: no counts and no note
    assert e.c.put("/api/settings/briefing", json={"enabled": True, "lines": None, "note": None}, headers=e.O).status_code == 200
    r = e.c.get("/api/settings/briefing", headers=e.O).json()
    assert r["lines"] == [] and r["note"] == "" and len(r["preview"].splitlines()) == 1


def test_followups_send_themselves_only_when_on_and_within_the_limits(env, monkeypatch):
    from test_api import seed_quote
    e = env
    e.shock()
    q = seed_quote(e)
    e.sql("update documents set sent_at = now() - interval '5 days' where id=%s", (q,))
    eq = e.sql("insert into enquiries(tenant_id, party_id, channel) select tenant_id, party_id, 'telegram' from documents where id=%s returning id", (q,))[0]["id"]
    e.sql("update documents set enquiry_id=%s where id=%s", (eq, q))
    e.sql("update parties set contact='tg:777' where id=(select party_id from documents where id=%s)", (q,))
    e.sql("delete from followups")
    e.sql("insert into followups(document_id, due_at, reason) values (%s, now(), 'x')", (q,))
    tid = e.sql("select id from tenants")[0]["id"]
    monkeypatch.setattr(scheduler, "followup_hours_ok", lambda now: True)

    def run():
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return scheduler.auto_followups(c, tid, e.svc)
    assert run() == 0 and e.svc.sent == []                                   # off by default
    assert e.c.put("/api/settings/followup-auto", json={"enabled": True, "max_value": "0.01"}, headers=e.O).status_code == 200
    assert run() == 0                                                        # over the value limit
    assert e.c.put("/api/settings/followup-auto", json={"enabled": True, "max_value": "100000"}, headers=e.O).status_code == 200
    assert run() == 1 and e.svc.sent[-1][:2] == ("telegram", "777")
    assert run() == 0 and e.sql("select state from followups")[0]["state"] == "sent"
    err(e.c.get("/api/settings/followup-auto", headers=e.S), 403, "owner_only")


def test_waste_log_totals_and_hides_cost_from_staff(env):
    e = env
    body = {"item": "Vinyl", "qty": "2", "uom": "m", "reason": "offcut"}
    assert e.c.post("/api/waste", json={**body, "cost": "12.50"}, headers=e.O).status_code == 201
    err(e.c.post("/api/waste", json={**body, "cost": "1"}, headers=e.S), 403, "permission_required")
    assert e.c.post("/api/waste", json=body, headers=e.S).status_code == 201
    assert e.c.get("/api/waste", headers=e.O).json()["by_reason"] == [{"reason": "offcut", "entries": 2, "cost": "12.50"}]
    staff = e.c.get("/api/waste", headers=e.S).json()
    assert "cost" not in staff["by_reason"][0] and all("cost" not in x for x in staff["entries"])


def test_job_comments(env):
    from test_chain_api import hand_job
    e = env
    j = hand_job(e, "10.00")
    assert e.c.post(f"/api/jobs/{j}/comments", json={"body": "Paint ordered"}, headers=e.S).status_code == 201
    assert [x["body"] for x in e.c.get(f"/api/jobs/{j}/comments", headers=e.O).json()] == ["Paint ordered"]
    from test_rfq import other_tenant
    assert e.c.get(f"/api/jobs/{j}/comments", headers=other_tenant(e)).status_code == 404


def test_delivery_proof_photo_and_place(env):
    from test_chain_api import quote_job
    from test_rfq import JPEG
    e = env
    j = quote_job(e)
    d = e.c.post(f"/api/jobs/{j}/delivery-orders", json={"override_reason": "paid on delivery"}, headers=e.O).json()["id"]
    err(e.c.post(f"/api/deal-docs/{d}/proof", files={"photo": ("a.jpg", b"<svg/>", "image/jpeg")}, headers=e.O), 415, "unsupported_media")
    assert e.c.post(f"/api/deal-docs/{d}/proof", files={"photo": ("a.jpg", JPEG, "image/jpeg")}, data={"lat": "1.485", "lng": "103.76"}, headers=e.O).status_code == 201
    p = e.c.get(f"/api/jobs/{j}/proofs", headers=e.O).json()[0]
    assert p["lat"] == "1.485000" and e.c.get(f"/api/delivery-proofs/{p['id']}/photo", headers=e.O).content == JPEG
    err(e.c.get(f"/api/delivery-proofs/{p['id']}/photo", headers=e.S), 403, "permission_required")


def test_return_is_recorded_and_closed_once(env):
    from test_chain_api import hand_job
    e = env
    j = hand_job(e, "10.00")
    rid = e.c.post(f"/api/jobs/{j}/returns", json={"kind": "rework", "reason": "wrong colour"}, headers=e.S).json()["id"]
    assert e.c.post(f"/api/returns/{rid}/close", json={"resolution": "reprinted"}, headers=e.S).status_code == 200
    err(e.c.post(f"/api/returns/{rid}/close", json={"resolution": "again"}, headers=e.S), 404, "not_found")
    assert e.c.get(f"/api/jobs/{j}/returns", headers=e.O).json()[0]["resolution"] == "reprinted"


def test_customer_feedback_only_after_signing(env, monkeypatch):
    from test_chain_api import quote_job
    e = env
    j = quote_job(e)
    d = e.c.post(f"/api/jobs/{j}/delivery-orders", json={"override_reason": "paid on delivery"}, headers=e.O).json()["id"]
    monkeypatch.setenv("APP_PUBLIC_URL", "https://example.test")
    tok = e.c.post(f"/api/deal-docs/{d}/delivery-link", headers=e.O).json()["url"].rsplit("/", 1)[1]
    url = f"/api/public/delivery/{tok}"
    err(e.c.post(url + "/feedback", json={"rating": 5}), 409, "not_signed")
    assert e.c.post(url + "/sign", json={"name": "Ali Bin Abu", "agree": True}).status_code == 200
    assert e.c.post(url + "/feedback", json={"rating": 6}).status_code == 422
    assert e.c.post(url + "/feedback", json={"rating": 4, "comment": "on time"}).status_code == 201
    r = e.c.get("/api/feedback", headers=e.S).json()
    assert r["n"] == 1 and r["latest"][0]["rating"] == 4


def test_calendar_feed_needs_the_secret_address(env):
    from test_chain_api import hand_job
    e = env
    j = hand_job(e, "10.00", title="Fit, sign")
    e.sql("update jobs set due_on='2026-03-05' where id=%s", (j,))
    state = lambda: e.c.get("/api/settings/calendar-feed", headers=e.O).json()  # noqa: E731
    assert state() == {"on": False, "made_at": None, "read_at": None} and e.c.get("/api/settings/calendar-feed", headers=e.S).status_code == 403
    path = e.c.post("/api/settings/calendar-feed", headers=e.O).json()["path"]
    assert state()["on"] and state()["made_at"] and not state()["read_at"]
    r = e.c.get(path)
    assert r.status_code == 200 and "DTSTART;VALUE=DATE:20260305" in r.text and "Fit\\, sign" in r.text
    assert state()["read_at"]
    assert e.c.get("/api/public/calendar/wrong.ics").status_code == 404
    assert e.c.delete("/api/settings/calendar-feed", headers=e.O).status_code == 200
    assert e.c.get(path).status_code == 404 and state() == {"on": False, "made_at": None, "read_at": None}


def test_webhooks_refuse_private_addresses():
    import pytest
    from src import outbound
    for url in ("http://93.184.216.34/x", "https://127.0.0.1/x", "https://10.1.2.3/", "https://192.168.1.7/", "https://169.254.169.254/", "https://[::1]/",
                "https://[::ffff:10.0.0.1]/", "https://localhost/", "https://user:pw@93.184.216.34/", "https://93.184.216.34:22/", "https://100.64.0.1/"):
        with pytest.raises(ValueError):
            outbound.check_url(url)
    assert outbound.check_url("https://93.184.216.34/hook")[1] == "93.184.216.34"


def test_webhook_events_are_signed_and_sent_once(env, monkeypatch):
    import hashlib
    import hmac
    from datetime import timedelta as td
    from src import outbound, tgbots
    from test_chain_api import hand_job
    e = env
    monkeypatch.setenv("SECRET_KEY", "test-key")
    monkeypatch.setattr(outbound, "LAG", td(0))
    err(e.c.post("/api/webhooks-out", json={"url": "https://127.0.0.1/x"}, headers=e.O), 422, "bad_url")
    r = e.c.post("/api/webhooks-out", json={"url": "https://93.184.216.34/hook"}, headers=e.O).json()
    hand_job(e, "10.00", title="New one")
    tid, got = e.sql("select id from tenants")[0]["id"], []

    def run(send):
        with db.tx("owner", "system:scheduler", tenant=str(tid)) as c:
            return outbound.deliver(c, tid, tgbots.decrypt, send)

    def down(*a):
        raise RuntimeError("the receiver answered 500")
    assert run(down) == 0 and e.c.get("/api/webhooks-out", headers=e.O).json()[0]["failures"] == 1
    assert run(lambda url, body, headers: got.append((body, headers))) == 1
    body, headers = got[0]
    assert b"job.created" in body and headers["X-Laris-Signature"] == "sha256=" + hmac.new(r["secret"].encode(), body, hashlib.sha256).hexdigest()
    assert run(lambda *a: got.append(a)) == 0
    pid = e.sql("select id from parties where role='customer' limit 1")[0]["id"]
    e.sql("insert into enquiries(tenant_id, party_id, channel) values (%s,%s,'telegram')", (tid, pid))
    got.clear()
    assert run(lambda url, body, headers: got.append(json.loads(body))) == 1
    assert (got[0]["event"], got[0]["ref"], set(got[0])) == ("enquiry.created", "telegram", {"event", "id", "ref", "at"})
    # saved in one moment, so with one time: a failure between them, or a full round, skips none and repeats none
    e.sql("insert into enquiries(tenant_id, party_id, channel) select %s,%s,'telegram' from generate_series(1,5)", (tid, pid))
    want, got = {str(x["id"]) for x in e.sql("select id from enquiries order by created_at desc limit 5")}, []

    def second_fails(url, body, headers):
        if len(got) == 1:
            raise RuntimeError("the receiver answered 500")
        got.append(json.loads(body)["id"])
    assert run(second_fails) == 1
    monkeypatch.setattr(outbound, "BATCH", 2)
    assert [run(lambda url, body, headers: got.append(json.loads(body)["id"])) for _ in range(3)] == [2, 2, 0]
    assert len(got) == 5 and set(got) == want


def test_a_missing_or_old_backup_is_reported(tmp_path, monkeypatch):
    import os
    import time
    from src import health
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    assert health.backup_stale(None) is None
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    assert health.backup_stale(None)["code"] == "backup_stale"
    f = tmp_path / "laris-1.sql.gz"
    f.write_bytes(b"x")
    assert health.backup_stale(None)["code"] == "backup_stale"   # a failed dump leaves a tiny file
    f.write_bytes(b"x" * 2000)
    assert health.backup_stale(None) is None
    os.utime(f, (time.time() - 40 * 3600,) * 2)
    assert health.backup_stale(None)["code"] == "backup_stale"


def test_public_status_page_says_only_working_or_not(env):
    r = env.c.get("/status")
    assert r.status_code == 200 and "All services are working" in r.text and "SAMPLE" not in r.text
    from datetime import datetime, timedelta
    from src import pipeline, statuspage
    t = datetime.now(pipeline.MY).replace(hour=12)
    statuspage.sample(t - timedelta(minutes=30))
    statuspage.sample(t)  # 30 minutes with no sample: recorded as an outage
    r = env.c.get("/status")
    assert "LARIS could not be reached" in r.text and "Resolved" in r.text and "(30 min)" in r.text and "30 min of problems" in r.text and "90 days ago" in r.text and "sc-bar" in r.text


def test_status_page_names_an_elevated_error_rate(env, monkeypatch):
    from datetime import datetime, timedelta
    from src import ai_services, pipeline, statuspage
    monkeypatch.setattr(ai_services, "listed", lambda: [{"text": True}])
    statuspage._minutes.clear(), statuspage._elevated.clear(), statuspage._now.__setitem__(slice(None), [0, 0])
    t = datetime.now(pipeline.MY)
    try:
        for _ in range(100):
            statuspage.count("/api/me", 200)
        for _ in range(4):
            statuspage.count("/api/me", 500)
        statuspage.count("/status", 500), statuspage.count("/api/me", 404)  # not the API, and not our fault
        statuspage.sample(t)
        assert "All services are working" in env.c.get("/status").text
        for _ in range(3):
            statuspage.count("/api/me", 503)
        tid = env.sql("select id from tenants")[0]["id"]
        for ok in (True, False, False, False):
            env.sql("insert into ai_calls(tenant_id, kind, provider, ok, ms) values (%s, 'guide', 'x', %s, 1)", (tid, ok))
        statuspage.sample(t + timedelta(minutes=1))
        page = env.c.get("/status").text
        assert page.count("Elevated error rate on the website and API") == 2 and "Elevated error rate in AI features" in page and "Many errors" in page and "could not be reached" not in page
        env.sql("delete from ai_calls")
        for n in range(2, 7):  # five quiet minutes later it is over
            statuspage.sample(t + timedelta(minutes=n))
        page = env.c.get("/status").text
        assert "All services are working" in page and "No current incidents" in page and page.count("Resolved") == 2
    finally:
        statuspage._minutes.clear(), statuspage._elevated.clear()


def test_two_step_sign_in(env, monkeypatch):
    import time
    from src import auth, totp
    e = env
    monkeypatch.setenv("SECRET_KEY", "test-key")
    assert totp.code_at("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30) == "287082"          # the RFC 6238 test value
    e.sql("update users set username='boss', password_hash=%s where role='owner'", (auth.hash_password("a long password 1"),))
    creds = {"username": "boss", "password": "a long password 1"}
    H = {"Authorization": "Bearer " + e.c.post("/api/login", json=creds).json()["token"]}
    err(e.c.post("/api/me/2fa/setup", json={"password": "nope"}, headers=H), 403, "bad_credentials")
    secret = e.c.post("/api/me/2fa/setup", json={"password": creds["password"]}, headers=H).json()["secret"]
    now = totp.code_at(secret, int(time.time()) // 30)
    codes = e.c.post("/api/me/2fa/enable", json={"code": now}, headers=H).json()["recovery_codes"]
    err(e.c.post("/api/login", json=creds), 401, "totp_required")
    err(e.c.post("/api/login", json={**creds, "code": now}), 401, "bad_code")              # a used code cannot be used again
    assert e.c.post("/api/login", json={**creds, "code": codes[0]}).status_code == 200
    err(e.c.post("/api/login", json={**creds, "code": codes[0]}), 401, "bad_code")
    assert e.c.post("/api/me/2fa/disable", json={"password": creds["password"], "code": codes[1]}, headers=H).status_code == 200
    assert e.c.post("/api/login", json=creds).status_code == 200


def test_ip_allowlist_limits_signed_in_use(env, monkeypatch):
    from src import auth
    e = env
    at = {"ip": "203.0.113.9"}
    monkeypatch.setattr(auth, "client_ip", lambda request: at["ip"])
    url = "/api/settings/ip-allowlist"
    err(e.c.put(url, json={"addresses": ["10.0.0.0/8"]}, headers=e.O), 409, "would_lock_you_out")
    err(e.c.put(url, json={"addresses": ["nonsense"]}, headers=e.O), 422, "bad_address")
    assert e.c.put(url, json={"addresses": ["203.0.113.0/24"]}, headers=e.O).status_code == 200
    assert e.c.get("/api/jobs", headers=e.S).status_code == 200
    at["ip"] = "198.51.100.1"
    err(e.c.get("/api/jobs", headers=e.O), 403, "ip_blocked")
    monkeypatch.setenv("IP_ALLOWLIST_OFF", "1")
    assert e.c.get("/api/jobs", headers=e.O).status_code == 200

def test_public_privacy_page(env):
    r = env.c.get("/privacy")
    assert r.status_code == 200 and "LARIS privacy policy" in r.text and "Personal Data Protection Act" in r.text and "sc-bar" in r.text and "Transfers outside Malaysia" in r.text

def test_public_terms_and_data_deletion_pages(env):
    assert "Limit of liability" in env.c.get("/terms").text
    r = env.c.get("/data-deletion")
    assert r.status_code == 200 and "Delete your data" in r.text and "21 days" in r.text and "sc-bar" in r.text


def test_download_page_lists_only_github_release_files(env):
    from src import downloadpage as d
    assert "No download is published yet" in d.render([])
    html = d.render([{"tag_name": "desktop-v0.1.0-beta.2", "prerelease": True, "assets": [
        {"name": "laris-desktop-linux-x86_64.tar.gz", "size": 5242880, "browser_download_url": "https://github.com/lkaixian/laris/releases/download/x/a.tar.gz"},
        {"name": "evil.exe", "size": 1, "browser_download_url": "https://evil.example/evil.exe"}]}])
    assert "a.tar.gz" in html and "5.0 MB" in html and "evil" not in html
    linux = {"name": "laris-desktop-linux-x86_64.tar.gz", "size": 5242880, "browser_download_url": "https://github.com/lkaixian/laris/releases/download/x/a.tar.gz"}
    page = lambda v: d.render([{"tag_name": f"desktop-v{v}", "prerelease": True, "assets": [linux]}], os_="linux")  # noqa: E731
    assert "Version 0.1.0-beta.2 (beta), 5.0 MB" in page("0.1.0-beta.2") and "Version 2026.3.BETA, 5.0 MB" in page("2026.3.0-beta")
    assert "Older versions cannot start this build" in page("2026.3.0-beta") and "Ubuntu 22.04, Debian 12" in page("2026.3.1-beta")
    assert [d.named(v) for v in ("0.2.1", "2026.3.0", "2026.3.1-beta")] == ["0.2.1", "2026.3", "2026.3.1.BETA"]
    assert env.c.get("/download").status_code == 200


def test_downloads_are_served_only_from_the_manifest(env, tmp_path, monkeypatch):
    import json
    from src import downloadpage as d
    monkeypatch.setattr(d, "DIR", tmp_path)
    assert env.c.get("/download/latest.json").json()["files"] == []
    (tmp_path / "a.tar.gz").write_bytes(b"x" * 10)
    (tmp_path / "secret.txt").write_text("no")
    (tmp_path / "latest.json").write_text(json.dumps({"tag": "desktop-v1.0.0", "version": "1.0.0", "files": [{"name": "a.tar.gz", "size": 10, "sha256": "ab" * 32}]}))
    assert env.c.get("/download/files/a.tar.gz").content == b"x" * 10
    assert env.c.get("/download/files/secret.txt").status_code == 404 and env.c.get("/download/files/..%2Fsecret.txt").text != "no"
    assert env.c.get("/download/latest.json").json()["version"] == "1.0.0"
    assert "/download/files/a.tar.gz" in env.c.get("/download").text


UA = {"windows": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/143", "linux": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:145.0) Firefox/145", "mac": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605",
      "phone": "Mozilla/5.0 (Linux; Android 16; K) Chrome/143 Mobile", "other": "Mozilla/5.0 (X11; Linux aarch64) Firefox/145"}


def _builds(d, tmp_path, monkeypatch, *more):
    import json
    names = ["laris-desktop-linux-x86_64.tar.gz", "laris-desktop-windows-x86_64.zip", "laris-desktop.exe", "LARIS-Setup.exe", "SHA256SUMS.txt", *more]
    monkeypatch.setattr(d, "DIR", tmp_path)
    (tmp_path / "latest.json").write_text(json.dumps({"tag": "desktop-v2026.3.1-beta", "version": "2026.3.1-beta", "files": [{"name": n, "size": 10, "sha256": "ab" * 32} for n in names]}))


def test_download_page_shows_one_button_for_the_visitors_system(env, tmp_path, monkeypatch):
    from src import downloadpage as d
    _builds(d, tmp_path, monkeypatch)
    assert {k: d.os_of(v) for k, v in UA.items()} == {k: k for k in UA}
    assert d.os_of("Mozilla/5.0 (X11; CrOS x86_64 1) Chrome/143") == d.os_of("") == "other" and d.os_of("Mozilla/5.0 (iPhone; CPU iPhone OS 26_1 like Mac OS X)") == "phone"

    def page(ua, q=""):
        r = env.c.get("/download" + q, headers={"user-agent": UA[ua]})
        assert r.status_code == 200 and "User-Agent" in r.headers["vary"] and r.text.count('class="get"') == 1  # one main button
        return r.text.split('id="builds"')
    top, bottom = page("windows")
    assert 'class="get" href="/download/files/LARIS-Setup.exe?v=abababababab">Download for Windows<' in top and "laris-desktop.exe" not in top
    assert all(x in bottom for x in ("LARIS-Setup.exe", "laris-desktop.exe", "linux-x86_64.tar.gz", "Not available yet", "SHA256SUMS.txt")) and ".zip" not in bottom
    assert "linux-x86_64.tar.gz" in page("linux")[0] and "Use LARIS in your browser" in page("phone")[0] and "See all builds" in page("other")[0]
    top, _ = page("mac")
    assert 'type="button" disabled>Download for Mac' in top and "not available yet. Stay tuned" in top and "<form" not in top  # email is off here
    assert "Download for Mac" in page("windows", "?os=mac")[0] and "Download for Windows" in page("windows", "?os=nonsense")[0]


def test_mac_waiting_list_needs_a_confirmed_address_and_writes_once(env, tmp_path, monkeypatch):
    import re
    from src import download_notify as n, downloadpage as d, logsetup, mailer
    from src.api.deps import HITS
    e = env
    HITS.clear()
    _builds(d, tmp_path, monkeypatch)
    assert e.c.post("/download/notify", data={"email": "a@shop.example"}).status_code == 404  # no email set up: no form, no list
    monkeypatch.setenv("MAILTRAP_API_TOKEN", "x")
    monkeypatch.setenv("APP_PUBLIC_URL", "https://laris.example")
    assert 'action="/download/notify"' in e.c.get("/download?os=mac").text
    bad = e.c.post("/download/notify", data={"email": '"><b>x'})
    assert bad.status_code == 422 and "does not look like" in bad.text and "<b>x" not in bad.text
    before = len(e.svc.outbox)
    for _ in range(3):  # the third one today sends nothing more, and says the same
        r = e.c.post("/download/notify", data={"email": " Mac@Shop.example "}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/download?os=mac&sent=1"
    assert "Almost done" in e.c.get("/download?os=mac&sent=1").text
    mails = e.svc.outbox[before:]
    assert [m[0] for m in mails] == ["mac@shop.example"] * 2
    path = re.search(r"https://laris\.example(/download/notify/[0-9a-f-]{36})", mails[0][2])[1]
    assert "***" in logsetup.mask_path(path) and path.rsplit("/", 1)[1] not in logsetup.mask_path(path)

    sent = []
    monkeypatch.setattr(mailer, "send", lambda to, *a, **k: sent.append(to) or True)
    _builds(d, tmp_path, monkeypatch, "LARIS-macos.dmg")
    assert "Yes, tell me" in e.c.get(path).text and n.run() == 0  # opening the link (a mail scanner does) confirms nothing
    assert "You are on the list" in e.c.post(path).text
    _builds(d, tmp_path, monkeypatch)
    assert n.run() == 0  # confirmed, but there is no Mac build
    _builds(d, tmp_path, monkeypatch, "LARIS-macos.dmg")
    assert (n.run(), n.run(), sent) == (1, 0, ["mac@shop.example"])  # once, then the address is gone
    assert e.c.get(path).status_code == 404 and e.sql("select count(*) n from download_notify")[0]["n"] == 0
    assert "Download for Mac</a>" in e.c.get("/download?os=mac").text

    link = n.subscribe("b@shop.example").removeprefix("https://laris.example")
    e.c.post(link)
    assert "address is removed" in e.c.post(link + "/remove").text and e.c.get(link).status_code == 404 and e.c.get("/download/notify/nonsense").status_code == 404
    n.subscribe("old@shop.example")
    e.sql("update download_notify set created_at = now() - interval '8 days'")
    n.run()
    assert e.sql("select count(*) n from download_notify")[0]["n"] == 0


def test_the_google_window_can_answer_the_app(env):
    """A Cross-Origin-Opener-Policy that differs between the app and /google.html makes the browser cut window.opener: Google signs in, LARIS never hears of it."""
    assert env.c.get("/google.html").headers.get("cross-origin-opener-policy") == env.c.get("/").headers.get("cross-origin-opener-policy")


def test_android_page_offers_only_the_file_put_there(env, tmp_path, monkeypatch):
    import json
    from src import downloadpage as d
    monkeypatch.setattr(d, "DIR", tmp_path)
    monkeypatch.setattr(d, "releases", lambda: [])  # GitHub does not answer: what lies on this server is still listed
    get = lambda ua="windows": env.c.get("/download/android", headers={"user-agent": UA[ua]}).text.split("<main", 1)[1]  # noqa: E731  the page itself: the menu has pictures too
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    assert "Get it from larisniaga.com" in get()  # a customer's own server
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.test")
    assert "The test is not open yet" in get() and 'class="get"' not in get() and "<svg" in get() and "<svg" not in get("phone")
    box = tmp_path / "android"
    box.mkdir()
    (box / "LARIS-Android-2026.3.BETA.apk").write_bytes(b"PK" * 5)
    (box / "other.apk").write_bytes(b"no")
    (box / "latest.json").write_text(json.dumps({"version": "2026.3.BETA", "name": "LARIS-Android-2026.3.BETA.apk", "size": 10, "sha256": "ab" * 32}))
    assert 'href="/download/android/LARIS-Android-2026.3.BETA.apk?v=abababababab"' in get("phone") and "ab" * 32 in get()
    assert 'href="/download/android/LARIS-Android-2026.3.BETA.apk?v=abababababab" aria-label="Download: LARIS for Android"' in env.c.get("/download", headers={"user-agent": UA["windows"]}).text
    r = env.c.get("/download/android/LARIS-Android-2026.3.BETA.apk")
    assert r.content == b"PK" * 5 and r.headers["content-type"] == "application/vnd.android.package-archive"
    assert env.c.get("/download/android/other.apk").status_code == 404 and env.c.get("/download/android/latest.json").status_code == 404
    (box / "latest.json").write_text(json.dumps({"version": "x", "name": "../secret.apk", "size": 1, "sha256": "ab"}))
    assert "not open yet" in get()


def test_enterprise_page_offers_only_the_files_put_there(env, tmp_path, monkeypatch):
    import json
    from src import downloadpage as d
    monkeypatch.setattr(d, "DIR", tmp_path)
    get = lambda: env.c.get("/download/enterprise").text  # noqa: E731
    monkeypatch.delenv("LICENSE_ISSUER_EMAIL", raising=False)
    assert "Get it from larisniaga.com" in get()  # a customer's own server
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "team@laris.test")
    assert "There is no file here" in get()
    box, names = tmp_path / "enterprise", ["LARIS-Enterprise-Docker-2026.0.4.ALPHA.exe", "LARIS-Enterprise-2026.0.4.ALPHA.exe"]
    box.mkdir()
    for n in [*names, "other.exe"]:
        (box / n).write_bytes(b"MZ" * 4)
    one = lambda n: {"name": n, "size": 8, "sha256": "ab" * 32}  # noqa: E731
    (box / "latest.json").write_text(json.dumps({"version": "2026.0.4.ALPHA", "files": [one(n) for n in [*names, "../secret.exe", "gone.exe"]]}))
    html = get()
    assert html.index(names[1]) < html.index(names[0]) and "ab" * 32 in html and "secret" not in html and "gone.exe" not in html
    assert "two things from us" in html and "sudo bash" not in html
    run = "LARIS-Enterprise-2026.0.4.ALPHA-linux.run"
    (box / run).write_bytes(b"#!" * 4)
    (box / "latest.json").write_text(json.dumps({"version": "2026.0.4.ALPHA", "files": [one(n) for n in [run, *names]]}))
    html = get()
    assert html.index(names[0]) < html.index(run) and f"sudo bash {run}" in html and "two things from us" not in html
    (box / "latest.json").write_text(json.dumps({"version": "2026.0.4.ALPHA", "files": [one(n) for n in names]}))
    assert env.c.get(f"/download/enterprise/{names[1]}").content == b"MZ" * 4
    assert all(env.c.get(f"/download/enterprise/{n}").status_code == 404 for n in ("other.exe", "gone.exe"))
    (box / f"{names[1]}.sig").write_text(json.dumps({"version": "2026.0.4.ALPHA", "sha256": "ab" * 32, "sig": "c2ln"}))
    latest = env.c.get("/download/enterprise/latest.json").json()  # what `laris update` on a customer's server reads
    assert latest["version"] == "2026.0.4.ALPHA" and [(f["name"], bool(f["sig"])) for f in latest["files"]] == [(names[0], False), (names[1], True)]
    (tmp_path / "secret.exe").write_bytes(b"no")
    assert env.c.get("/download/enterprise/..%2Fsecret.exe").content != b"no"
    offered = lambda q="": env.c.get("/download/enterprise/latest.json" + q).json()["version"]  # noqa: E731
    now = offered()
    assert offered("?channel=nightly") == now  # nothing on nightly: the release
    new = "LARIS-Enterprise-2026.0.10.BETA.exe"
    (box / new).write_bytes(b"NN")
    (box / "nightly.json").write_text(json.dumps({"version": "2026.0.10.BETA", "files": [{"name": new, "size": 2, "sha256": "ab" * 32}]}))
    assert offered("?channel=nightly") == "2026.0.10.BETA" and offered() == now and "2026.0.10.BETA" not in get()
    assert env.c.get(f"/download/enterprise/{new}").content == b"NN"
    (box / "nightly.json").write_text(json.dumps({"version": "2026.0.1.ALPHA", "files": [{"name": new, "size": 2, "sha256": "ab" * 32}]}))
    assert offered("?channel=nightly") == now  # an old nightly never holds anybody back
    assert d._rank("2026.0.10.ALPHA") > d._rank("2026.0.9") > d._rank("2026.0.9.RC") > d._rank("2026.0.9.BETA")
    assert 'href="/download/enterprise"' in d.render([]) and 'href="/download/android"' in d.render([])


def test_the_desktop_mirror_clears_old_desktop_files_only(tmp_path, monkeypatch):
    import io
    from src import downloadpage as d
    monkeypatch.setattr(d, "DIR", tmp_path)
    (tmp_path / "android").mkdir()
    (tmp_path / "android" / "a.apk").write_bytes(b"PK")
    (tmp_path / "old.exe").write_bytes(b"old")
    monkeypatch.setattr(d, "releases", lambda: [{"tag_name": "desktop-v9.9.9", "assets": [{"name": "new.exe", "size": 3, "browser_download_url": "https://github.com/lkaixian/laris/x/new.exe"}]}])
    monkeypatch.setattr(d.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"new"))
    d.sync()
    assert (tmp_path / "new.exe").read_bytes() == b"new" and not (tmp_path / "old.exe").exists() and (tmp_path / "android" / "a.apk").is_file()


def test_the_android_page_shows_pictures_that_exist():
    import re
    from src import downloadpage as dl
    from pathlib import Path
    root = Path(__file__).parent.parent
    sizes = (root / "web/src/help/pictures.ts").read_text(encoding="utf-8")
    found = re.findall(r'/help/([\w-]+)\.webp" width="(\d+)" height="(\d+)"', dl.SCREENS)
    assert len(found) == 4
    for name, w, h in found:
        assert (root / f"web/public/help/{name}.webp").is_file() and f"'{name}': [{w},{h}]" in sizes
