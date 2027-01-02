"""GET /api/system/health: owner-only, fixed shape, one item per problem, never a secret value."""
import pytest

from src import health, scheduler
from support.fixtures import env, pg_url  # noqa: F401

SECRETS = {"MAILTRAP_API_TOKEN": "sekret-mail-tok", "SECRET_KEY": "sekret-signing-key", "WHATSAPP_TOKEN": "sekret-wa-tok",
           "TELEGRAM_BOT_TOKEN": "sekret-tg-tok", "RUNPOD_API_KEY": "sekret-runpod", "RUNPOD_VISION_URL": "https://sekret.example/v1",
           "APP_PUBLIC_URL": "https://sekret-shop.example", "ILMU_API_KEY": "sekret-ilmu"}


def get(e, headers=None):
    return e.c.get("/api/system/health", headers=headers or e.O)


def codes(e):
    return {i["code"] for i in get(e).json()["items"]}


def test_owner_shape_and_ordering(env, monkeypatch):
    for k in ("MAILTRAP_API_TOKEN", "SECRET_KEY", "SCHEDULER"):
        monkeypatch.delenv(k, raising=False)
    r = get(env)
    assert r.status_code == 200
    j = r.json()
    assert set(j) == {"level", "items", "services"} and j["items"]
    for i in j["items"]:
        assert set(i) == {"level", "code", "message", "fix"} and i["level"] in ("info", "warn", "critical") and i["message"] and i["fix"]
    ranks = [health.RANK[i["level"]] for i in j["items"]]
    assert ranks == sorted(ranks, reverse=True) and j["level"] == j["items"][0]["level"]
    assert {"email_off", "scheduler_off", "secret_key_unset", "demo_mode"} <= {i["code"] for i in j["items"]}


def test_non_owner_refused(env):
    assert get(env, env.S).status_code == 403
    assert env.c.get("/api/system/health", headers={}).status_code == env.c.get("/api/system/scheduler", headers={}).status_code


def test_codes_follow_env(env, monkeypatch):
    monkeypatch.delenv("MAILTRAP_API_TOKEN", raising=False)
    monkeypatch.delenv("MAILTRAP_INBOX_ID", raising=False)
    monkeypatch.delenv("SCHEDULER", raising=False)
    monkeypatch.delenv("REPL_DEPLOYMENT", raising=False)
    monkeypatch.delenv("REPLIT_DEPLOYMENT", raising=False)
    c = codes(env)
    assert "email_off" in c and "scheduler_off" in c and "email_sandbox" not in c and "proxy_not_trusted" not in c
    monkeypatch.setenv("MAILTRAP_API_TOKEN", "x")
    monkeypatch.setenv("MAILTRAP_INBOX_ID", "123")
    monkeypatch.setenv("SCHEDULER", "1")
    c = codes(env)
    assert "email_off" not in c and "scheduler_off" not in c and "email_sandbox" in c
    monkeypatch.setenv("REPL_DEPLOYMENT", "1")
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    monkeypatch.delenv("SECRET_KEY", raising=False)
    j = get(env).json()
    by = {i["code"]: i["level"] for i in j["items"]}
    assert by["proxy_not_trusted"] == "warn" and by["secret_key_unset"] == "critical"


def test_scheduler_failing_and_failed_check_is_skipped(env, monkeypatch):
    assert "scheduler_failing" not in codes(env)  # the fixture starts every test from a clean scheduler state
    monkeypatch.setitem(scheduler.last_run, "errors", 2)
    assert "scheduler_failing" in codes(env)
    monkeypatch.setitem(scheduler.last_run, "errors", 0)
    assert "scheduler_failing" not in codes(env)

    def boom(ctx):
        raise RuntimeError("sekret-in-exception")
    monkeypatch.setattr(health, "CHECKS", (boom, health.email_off))
    monkeypatch.delenv("MAILTRAP_API_TOKEN", raising=False)
    r = get(env)
    assert r.status_code == 200 and [i["code"] for i in r.json()["items"]] == ["email_off"] and "sekret" not in r.text


def test_no_secret_value_in_response(env, monkeypatch, caplog):
    for k, v in SECRETS.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setenv("MAILTRAP_INBOX_ID", "sekret-inbox")
    monkeypatch.setenv("REPL_DEPLOYMENT", "1")
    r = get(env)
    assert r.status_code == 200 and "sekret" not in r.text and "sekret" not in caplog.text


def test_services_list_shape_and_states(env, monkeypatch):
    for k in ("TELEGRAM_BOT_TOKEN", "WHATSAPP_TOKEN", "ILMU_API_KEY", "MAILTRAP_API_TOKEN", "SCHEDULER"):
        monkeypatch.delenv(k, raising=False)
    sv = {s["key"]: s["state"] for s in get(env).json()["services"]}
    assert set(sv) == {"database", "licence", "clock", "scheduler", "rag", "mcp", "ilmu", "vision", "ocr", "email", "telegram", "telegram_helper", "whatsapp", "backups"}
    assert set(sv.values()) <= {"ok", "set", "warn", "down", "off"}
    assert sv["database"] in ("ok", "warn") and sv["ilmu"] == "off" and sv["whatsapp"] == "off" and sv["scheduler"] == "off" and sv["mcp"] == "off"
    monkeypatch.setenv("ILMU_API_KEY", "sekret-ilmu")
    monkeypatch.setenv("SCHEDULER", "1")
    sv = {s["key"]: s["state"] for s in get(env).json()["services"]}
    assert sv["ilmu"] == "set" and sv["scheduler"] in ("ok", "warn")
    assert "sekret-ilmu" not in get(env).text
    monkeypatch.setenv("AI_SERVICES_KEYS", "")
    by = lambda: {s["key"]: s.get("by") for s in get(env).json()["services"]}  # noqa: E731
    for k in ("RUNPOD_VISION_URL", "RUNPOD_API_KEY", "ILMU_BASE_URL"):
        monkeypatch.delenv(k, raising=False)
    assert by()["ilmu"] == by()["vision"] == "ILMU" and by()["email"] is None
    monkeypatch.setenv("RUNPOD_VISION_URL", "https://pod.example/v1")
    monkeypatch.setenv("RUNPOD_API_KEY", "sekret-rp")
    assert by()["vision"] == "Photo reader" and "pod.example" not in get(env).text


def test_a_test_may_leave_the_scheduler_state_dirty():
    scheduler.last_run.update(ok=False, errors=3)
    scheduler.started_at = scheduler.datetime.fromisoformat("2020-01-01T00:00:00+08:00")


def test_the_next_test_starts_clean_whatever_ran_before(env):
    assert scheduler.status()["ok"] is None and scheduler.status()["errors"] == 0 and "scheduler_failing" not in codes(env)


def test_on_our_service_a_shop_owner_sees_only_what_a_shop_can_fix(env, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    server = {f.__name__ for f in health.CHECKS} - {f.__name__ for f in health.SHOP}
    assert "secret_key_unset" in codes(env)  # a business's own server: its owner runs it
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "admin@example.test")
    assert not codes(env) & server and "privacy_dpo_missing" in codes(env)
    env.sql("update users set email='admin@example.test', email_verified_at=now() where role='owner'")
    assert "secret_key_unset" in codes(env)


def test_a_database_error_in_one_check_leaves_the_others(env, monkeypatch):
    monkeypatch.setattr(health, "CHECKS", (lambda ctx: ctx.conn.execute("select no_such_column from tenants"), health.privacy_dpo_missing))
    r = env.c.get("/api/system/health", headers=env.O)
    assert r.status_code == 200 and [i["code"] for i in r.json()["items"]] == ["privacy_dpo_missing"]
