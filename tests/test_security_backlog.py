"""One small check per item of the security and reliability backlog (docs/IMPROVEMENTS.md)."""
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
import yaml
from starlette.applications import Starlette
from starlette.testclient import TestClient

from src import auth, db, logsetup, ocr, outbound, pipeline, scheduler
from src.api import signup
from src.app import SPA
from support.fixtures import env, pg_url  # noqa: F401


def peak_concurrency(fn, calls=6):
    """-> (wrapped stand-in that records how many ran at once, [peak])."""
    lock, now, peak = threading.Lock(), [0], [0]

    def fake(*a, **k):
        with lock:
            now[0] += 1
            peak[0] = max(peak[0], now[0])
        time.sleep(0.05)
        with lock:
            now[0] -= 1
        return fn()
    return fake, peak


def test_at_most_two_scrypt_runs_at_once(monkeypatch):
    fake, peak = peak_concurrency(lambda: b"x" * 32)
    monkeypatch.setattr(auth.hashlib, "scrypt", fake)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(auth.hash_password, ["a long password"] * 6))
    assert peak[0] == 2


@pytest.mark.parametrize("status", [200, 500])
def test_webhook_delivery_never_reads_the_reply_body(monkeypatch, status):
    class Unread(httpx.SyncByteStream):
        def __iter__(self):
            raise AssertionError("the body was read")

    real = httpx.Client
    monkeypatch.setattr(outbound, "check_url", lambda url: ("example.com", "93.184.216.34", url))
    monkeypatch.setattr(outbound.httpx, "Client", lambda **k: real(transport=httpx.MockTransport(lambda req: httpx.Response(status, stream=Unread()))))
    if status == 200:
        outbound.post("https://example.com/hook", b"{}", {})
    else:
        with pytest.raises(RuntimeError, match="answered 500"):
            outbound.post("https://example.com/hook", b"{}", {})


def test_signup_code_is_never_echoed_on_a_server_with_a_public_address(monkeypatch):
    for k in ("MAILTRAP_API_TOKEN", "REPLIT_DEPLOYMENT", "REPL_DEPLOYMENT", "APP_PUBLIC_URL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("SIGNUP_DEV_ECHO", "1")
    assert signup._echo("123456") == {"dev_code": "123456"}
    monkeypatch.setenv("APP_PUBLIC_URL", "https://shop.test")
    assert signup._echo("123456") == {}


def test_signup_can_be_switched_off(env, monkeypatch):
    body = {"business_name": "New Shop", "owner_name": "Ann", "email": "ann@example.test", "password": "a long password 9", "trade_template": "made_to_order"}
    monkeypatch.setenv("SIGNUP_OFF", "1")
    before = env.sql("select count(*) n from tenants")[0]["n"]
    r = env.c.post("/api/signup", json=body)
    assert (r.status_code, r.json()["error"]["code"]) == (403, "signup_off") and env.sql("select count(*) n from tenants")[0]["n"] == before


def test_calendar_token_is_masked_in_the_logs(env, caplog):
    rec = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%s %s %s %s %s", ("1.2.3.4", "GET", "/api/public/calendar/SECRETTOKEN.ics?x=1", "1.1", 200), None)
    logsetup.MaskQuery().filter(rec)
    assert rec.args[2] == "/api/public/calendar/***?***"
    with caplog.at_level(logging.WARNING, logger="laris"):
        assert env.c.get("/api/public/calendar/SECRETTOKEN.ics").status_code == 404  # our own error line prints the path too
    ours = " ".join(x.getMessage() for x in caplog.records if x.name == "laris")
    assert "/api/public/calendar/***" in ours and "SECRETTOKEN" not in ours


def test_login_lock_is_per_address_with_an_account_ceiling(monkeypatch):
    auth._ACCT.clear(); auth._IPS.clear()
    for _ in range(auth.LIMIT):
        auth.failed("boss|6.6.6.6", "6.6.6.6", "boss")
    assert auth.throttled("boss|6.6.6.6", "6.6.6.6", "boss") and not auth.throttled("boss|1.1.1.1", "1.1.1.1", "boss")
    for i in range(auth.ACCOUNT_LIMIT - auth.LIMIT):
        auth.failed(f"boss|10.0.0.{i}", f"10.0.0.{i}", "boss")
    assert auth.throttled("boss|1.1.1.1", "1.1.1.1", "boss")
    auth.cleared("boss")  # password reset
    assert not auth._ACCT and not auth.throttled("boss|6.6.6.6", "6.6.6.6", "boss")


def test_right_password_is_refused_if_the_lock_fell_while_it_was_hashing(env, monkeypatch):
    auth._ACCT.clear(); auth._IPS.clear()
    env.sql("update users set username='boss', password_hash=%s where role='owner'", (auth.hash_password("a long password 9"),))
    real = auth.verify_password

    def slow(password, stored):  # five other wrong guesses finish while this one hashes
        for _ in range(auth.LIMIT):
            auth.failed("boss|testclient", "testclient", "boss")
        return real(password, stored)
    monkeypatch.setattr(auth, "verify_password", slow)
    r = env.c.post("/api/login", json={"username": "boss", "password": "a long password 9"})
    assert r.status_code == 429
    auth._ACCT.clear(); auth._IPS.clear()


def test_ip_allowlist_covers_api_and_mcp_keys(env, monkeypatch):
    key = env.c.post("/api/settings/api-keys", json={"name": "ERP"}, headers=env.O).json()["key"]
    env.sql("update tenants set ip_allowlist=%s", (["203.0.113.0/24"],))
    for r in (env.c.get("/api/v1/recipes", headers={"X-API-Key": key}),
              env.c.post("/api/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}, headers={"X-API-Key": key})):
        assert (r.status_code, r.json()["error"]["code"]) == (403, "ip_blocked")
    monkeypatch.setenv("IP_ALLOWLIST_OFF", "1")  # the operator's way back in still works
    assert env.c.get("/api/v1/recipes", headers={"X-API-Key": key}).status_code == 200


def test_supplier_prices_under_review_need_see_costs(env):
    env.ai.payload = {"doc_no": "P-1", "issued_on": "2026-01-02", "lines": [{"description": "pla", "qty": 1, "uom": "kg", "unit_price": 40, "amount": 40}]}
    doc = env.c.post("/api/documents/ingest", data={"text": "p1", "supplier": "Acme"}, headers=env.S).json()["id"]
    line = env.c.get(f"/api/documents/{doc}", headers=env.S).json()["lines"][0]
    assert line["unit_price"] is None
    assert env.c.post(f"/api/documents/{doc}/lines/{line['id']}", json={"qty": 2}, headers=env.S).json()["unit_price"] is None  # the edit reply too
    assert env.c.get(f"/api/documents/{doc}", headers=env.O).json()["lines"][0]["unit_price"] == "40.0000"


def test_only_the_owner_unblocks_a_supplier(env):
    sid = env.sql("select id from parties where role='supplier' limit 1")[0]["id"]
    url = f"/api/suppliers/{sid}/profile"
    assert env.c.put(url, json={"standing": "preferred"}, headers=env.S).status_code == 200
    assert env.c.put(url, json={"standing": "blocked"}, headers=env.O).status_code == 200
    for to in ("normal", "preferred"):
        assert env.c.put(url, json={"standing": to}, headers=env.S).status_code == 403
    assert env.c.put(url, json={"payment_days": 30}, headers=env.S).status_code == 200  # other fields stay editable
    assert env.c.put(url, json={"standing": "normal"}, headers=env.O).status_code == 200


def compose():
    return yaml.safe_load(Path(__file__).resolve().parents[1].joinpath("docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_containers_are_locked_down():
    for name, s in compose().items():
        assert s["cap_drop"] == ["ALL"] and s["security_opt"] == ["no-new-privileges:true"], name
    assert "latest" not in compose()["tunnel"]["image"] and "cap_add" not in compose()["app"] and "cap_add" not in compose()["tunnel"]


def test_the_database_is_reached_encrypted_and_only_with_its_own_certificate():
    root = Path(__file__).resolve().parents[1]
    s = compose() | {"maker": yaml.safe_load(root.joinpath("docker-compose.stores.yml").read_text(encoding="utf-8"))["services"]["maker"]}
    for name in (n for n, x in s.items() if "@db:5432" in str(x.get("environment"))):
        env = s[name]["environment"]
        assert (env["PGSSLMODE"], env["PGSSLROOTCERT"]) == ("verify-full", "/certs/server.crt") and "dbcert:/certs:ro" in s[name]["volumes"], name
    assert "dbcert:/certs" in s["db"]["volumes"] and "ssl=on" in root.joinpath("scripts/db_tls.sh").read_text(encoding="utf-8")


def test_every_service_has_a_memory_limit():
    assert all(s.get("mem_limit") for s in compose().values())


def test_status_page_shows_a_hung_or_failing_scheduler(env, monkeypatch):
    now = datetime.now(pipeline.MY)
    monkeypatch.setenv("SCHEDULER", "1")
    monkeypatch.setattr(scheduler, "last_run", {"at": None, "ok": None, "errors": 0, "last_error": None})
    monkeypatch.setattr(scheduler, "started_at", now)
    card = lambda: re.search(r"Background tasks</b>.*?class='pill[^']*'>&#\d+; (\w+)", env.c.get("/status").text)[1]
    assert card() == "Working"  # just started
    monkeypatch.setattr(scheduler, "started_at", now - timedelta(hours=2))  # the first pass never finished
    assert card() == "Problem"
    scheduler.last_run.update(at=now.isoformat(), ok=True)
    assert card() == "Working"
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:x@127.0.0.1:1/x")  # a pass that cannot start
    with pytest.raises(Exception):
        scheduler.run_once()
    assert scheduler.status()["ok"] is False


def test_at_most_two_ocr_runs_at_once(monkeypatch):
    fake, peak = peak_concurrency(lambda: [])
    monkeypatch.setattr(ocr, "_paddle", fake)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(ocr.ocr_image, [b""] * 6))
    assert peak[0] == 2


def test_every_transaction_has_lock_and_statement_timeouts(env):
    with db.tx(tenant=db.ALL_TENANTS) as c:
        got = c.execute("select current_setting('lock_timeout') l, current_setting('statement_timeout') s, current_setting('jit') j").fetchone()
    assert got == {"l": "10s", "s": "1min", "j": "off"}  # jit on: 6 s for a customer list of 2 rows on a Raspberry Pi


def test_missing_assets_are_404_and_files_carry_cache_headers(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app-abc123.js").write_text("1")
    (tmp_path / "index.html").write_text("<p>app</p>")
    web = Starlette()
    web.mount("/", SPA(directory=tmp_path, html=True))
    c = TestClient(web)
    assert c.get("/assets/app-abc123.js").headers["cache-control"] == "public, max-age=31536000, immutable"
    assert c.get("/assets/gone-000.js").status_code == 404
    for url in ("/", "/index.html", "/some/page"):
        r = c.get(url)
        assert r.text == "<p>app</p>" and r.headers["cache-control"] == "no-cache", url


def test_ci_uses_the_image_versions_and_still_runs_every_test():
    root = Path(__file__).resolve().parents[1]
    jobs = yaml.safe_load((root / ".github/workflows/ci.yml").read_text(encoding="utf-8"))["jobs"]
    assert set(jobs) == {"checks", "backend-pg", "web", "image-scan"}
    versions = {str(s["with"][k]) for j in jobs.values() for s in j["steps"] for k in ("python-version", "node-version") if k in s.get("with", {})}
    assert versions == {"3.13", "24"} and "python:3.13" in (root / "Dockerfile").read_text()
    groups = "".join(jobs["backend-pg"]["strategy"]["matrix"]["group"])
    assert not [f.name for f in (root / "tests").glob("test_*.py") if not re.match(f"test_[{groups}]", f.name)]


def test_messages_and_followups_are_indexed(env):
    have = {x["indexname"] for x in env.sql("select indexname from pg_indexes where tablename in ('messages', 'followups')")}
    assert {"messages_document_idx", "messages_enquiry_idx", "followups_document_idx"} <= have
