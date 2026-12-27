"""The limits an own server's owner sets, what LARIS uses, and the alerts (src/watch.py, scripts/limits.py). Nothing here reaches the network."""
import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from scripts import limits
from src import db, watch
from src.api.deps import Ctx
from src import health
from support.fixtures import env, pg_url  # noqa: F401
from test_telegram_bots import BOT_A, TG, tge  # noqa: F401

GB = watch.GB
HOOK = "https://hooks.slack.com/services/T0/B0/very-secret"


@pytest.fixture
def own(tge, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    for k in ("LICENSE_ISSUER_EMAIL", "LIMIT_CORES", "LIMIT_MEMORY", "BACKUP_DIR", "MAILTRAP_API_TOKEN", "LARIS_HELPER_BOT_TOKEN"):  # a company's own server has no helper bot
        monkeypatch.delenv(k, raising=False)
    tge.sql("delete from users where tenant_id=%s returning id", (tge.att,))
    now = {"cpu": 0.0, "mem": GB, "disk": GB, "free": 80 * GB, "t": 0.0, "health": {}, "share": 0}
    monkeypatch.setattr(watch, "together", lambda: (now["cpu"], now["mem"], now["share"]))
    monkeypatch.setattr(watch, "stored", lambda c: now["disk"])
    monkeypatch.setattr(watch, "machine", lambda: {"cores": 8, "memory": 16 * GB, "disk": 100 * GB, "free": now["free"]})
    monkeypatch.setattr(watch, "_health", lambda b: dict(now["health"]))
    monkeypatch.setattr(watch.time, "monotonic", lambda: now["t"])
    told = []
    monkeypatch.setattr(watch, "_hook", lambda url, text, http=None: told.append((url, text)))
    watch._past.clear(), watch._streak.clear(), watch._slow.update(n=0, disk=0, health={})
    tge.now, tge.told = now, told
    start = datetime(2026, 12, 26, tzinfo=timezone.utc)

    def minutes(n, cores=0.1):
        for _ in range(n):
            now["t"] += 60
            now["cpu"] += cores * 60
            watch._slow["n"] = 0  # storage and the rest are read at every look here
            tge.open = watch.look(tge.svc, start + timedelta(seconds=now["t"]))
        return list(tge.open)
    tge.minutes = minutes
    yield tge
    watch.full = False
    watch._past.clear(), watch._streak.clear(), watch._slow.update(n=0, disk=0, health={})


def run(capsys, *a, good=True):
    code = limits.main(list(a))
    out = capsys.readouterr().out
    assert (code == 0) == good, out
    return out


def test_a_container_is_measured_as_docker_does():
    v2 = {"memory.current": "1000\n", "memory.stat": "anon 5\ninactive_file 300\n", "cpu.stat": "usage_usec 2500000\nuser_usec 1\n", "memory.max": "1400\n"}
    v1 = {"memory/memory.usage_in_bytes": "1000\n", "memory/memory.stat": "total_inactive_file 100\n", "cpuacct/cpuacct.usage": "3000000000\n", "memory/memory.limit_in_bytes": "9223372036854771712\n"}
    assert watch.container(v2.get) == (2.5, 700, 0.5) and watch.container(v1.get) == (3.0, 900, 0) and watch.container(lambda n: None) == (None, None, 0)


def test_the_owner_is_told_once_when_it_begins_and_once_when_it_is_over(own, monkeypatch, capsys):
    monkeypatch.setenv("LARIS_VALUE", HOOK)
    out = run(capsys, "tell", "hook", "--json")
    assert "very-secret" not in out and json.loads(out)["to"]["hook"] == "hooks.slack.com" and own.told[0][0] == HOOK
    assert "very-secret" not in str(own.sql("select to_enc, settings, open from server_watch"))
    own.told.clear()
    monkeypatch.setenv("LIMIT_CORES", "2")
    assert own.minutes(4, cores=1.9) == [] and own.minutes(1, cores=0.1) == []  # a busy moment is no news
    assert own.minutes(12, cores=1.9) == ["cpu"] and len(own.told) == 1
    assert "1.9 of 2 processor cores" in own.told[0][1]
    assert own.minutes(20) == ["cpu"] and len(own.told) == 1
    assert own.minutes(20) == [] and len(own.told) == 2 and "Back to normal" in own.told[1][1]
    own.now["share"] = 0.95  # one part of LARIS has filled its own share, while together they use little
    assert own.minutes(6) == ["memory"] and "95 % of the memory" in own.told.pop()[1]
    own.now["share"] = 0.1
    assert own.minutes(31) == [] and own.told.pop()
    own.now["health"] = {"backup_stale": ("There is no database backup.\nLook at the backups.", 1)}
    assert own.minutes(3) == ["backup_stale"] and len(own.told) == 3 and "Look at the backups." in own.told[2][1]


def test_an_alert_that_did_not_arrive_is_tried_again(own, monkeypatch, capsys):
    monkeypatch.setenv("LARIS_VALUE", HOOK)
    run(capsys, "tell", "hook")
    tries = []

    def down(url, text, http=None):
        tries.append(1)
        raise httpx.ConnectError(url)
    good = watch._hook
    monkeypatch.setattr(watch, "_hook", down)
    own.now["free"] = GB
    assert own.minutes(10) == ["free"] and len(tries) == 1  # not every minute
    monkeypatch.setattr(watch, "_hook", good)
    own.told.clear()
    own.minutes(10)
    assert len(own.told) == 1 and "1.0 GB is free" in own.told[0][1]


def test_past_the_storage_limit_new_files_are_refused_and_the_rest_works(own, capsys):
    run(capsys, "--disk", "10")
    own.now["disk"] = 9.5 * GB
    assert own.minutes(1) == ["disk"] and not watch.full
    own.now["disk"] = 11 * GB
    assert "disk_full" in own.minutes(1) and watch.full
    r = own.c.post("/api/listings", files={"file": ("a.jpg", b"x", "image/jpeg")}, headers=own.O)
    assert r.status_code == 413 and r.json()["error"]["code"] == "server_full"
    assert own.c.get("/api/storage", headers=own.O).status_code == 200
    with db.tx("owner", "x", tenant=str(own.seed_t)) as c:  # as a request does: it sees one business and not the server's own table
        assert c.execute("select count(*) n from server_watch").fetchone()["n"] == 0
        it = health.limit_near(Ctx(conn=c, role="owner", user_id=None, tenant_id=own.seed_t, name="x"))
    assert it["code"] == "limit_near" and "11.0 GB" in it["message"]
    run(capsys, "--disk", "0")
    assert own.minutes(1) == [] and not watch.full


def test_the_command_checks_the_limits_and_hands_the_tool_what_docker_needs(own, monkeypatch, capsys):
    monkeypatch.setattr(limits.os, "name", "posix")
    assert run(capsys, "--cores", "2", "--memory", "4").split() == ["Saved.", *(x for s in ("LIMIT_CORES=2", "CPU_SET=0-1", "LIMIT_MEMORY=4", "APP_MEM=2048m", "DB_MEM=1024m", "BACKUP_MEM=512m",
                                                                                                "TUNNEL_MEM=256m", "CADDY_MEM=256m") for x in ("SET", s))]
    assert "SET CPU_SET=\n" in run(capsys, "--cores", "0") and "SET APP_MEM=\n" in run(capsys, "--memory", "0")
    for wrong in (("--cores", "9"), ("--cores", "1.5"), ("--memory", "0.5"), ("--memory", "x"), ("--at", "10"), ("tell",), ("tell", "hook"), ("tell", "email", "--to", "a@b.co"), ("tell", "whatsapp"), ("test",)):
        monkeypatch.setenv("LARIS_VALUE", "http://example.com/x")
        assert "ERROR:" in run(capsys, *wrong, good=False)
    own.minutes(2)
    out = run(capsys, "--at", "80")
    assert "80 %" in out and "0.1 cores" in out and "8 cores" in out and "80.0 GB free of 100.0 GB" in out
    monkeypatch.setattr(limits.os, "name", "nt")
    assert run(capsys, "--cores", "2").split() == ["Saved.", "SET", "LIMIT_CORES=2"]


def test_telegram_goes_to_the_owners_who_linked_it(own, monkeypatch, capsys):
    with db.tx("owner", "x", tenant=db.ALL_TENANTS) as c:
        t = c.execute("select tenant_id from users where role='owner' limit 1").fetchone()["tenant_id"]
    monkeypatch.setattr("src.api.deps.Services", lambda: own.svc)
    assert "Connect your Telegram bot first" in run(capsys, "tell", "telegram", good=False)
    assert own.c.post("/api/settings/telegram/connect", json={"token": BOT_A}, headers=own.O).status_code == 200
    assert "Link my Telegram" in run(capsys, "tell", "telegram", good=False)
    own.sql("update users set channel_handle='tg:777' where role='owner' and tenant_id=%s returning id", (t,))
    assert "Telegram." in run(capsys, "tell", "telegram")
    assert own.svc.sent[-1][:2] == ("telegram", "777")
    assert "no place is set yet" in run(capsys, "tell", "telegram", "off")


def test_the_words_for_each_kind_of_channel():
    seen = []
    http = httpx.Client(transport=httpx.MockTransport(lambda q: (seen.append(json.loads(q.content)), httpx.Response(200))[1]))
    real = watch.__dict__["_hook"]
    real("https://discord.com/api/webhooks/1/x", "hi", http), real("https://chat.googleapis.com/v1/spaces/x", "hi", http)
    assert seen == [{"content": "hi"}, {"text": "hi"}]
