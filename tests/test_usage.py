"""scripts/usage.py: what the Usage page of an own server says."""
import json
import sys
from pathlib import Path

from support.fixtures import env, pg_url  # noqa: F401

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import usage  # noqa: E402


def test_usage_in_numbers_and_in_words(env, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    u = usage.usage({"program": 3 * 1024 ** 3, "backups": 2048}, 10 * 1024 ** 3, 100 * 1024 ** 3)
    assert [x["key"] for x in u["disk"]] == ["program", "database", "backups", "logs"] and u["disk"][1]["bytes"] > 1_000_000 and u["rows"] > 0
    assert u["places"] == [] and "Backup places:" not in usage.words(u)
    at = "2026-12-26T03:00:05+08:00"
    (tmp_path / ".places.json").write_text(json.dumps({"places": [
        {"id": "here", "kind": "here", "name": "This computer", "on": True, "ok": True, "last_ok": at, "next": at, "bytes": 5 * 1024 ** 2, "copies": 3, "late_after": at},
        {"id": "s31", "kind": "s3", "name": "My bucket", "on": False, "ok": False, "error": "no answer"}]}))
    u = usage.usage({}, 0, 0)
    said = "\n".join(usage.words(u))
    assert "This computer: 5 MB in 3 copies, last 2" in said and "My bucket: no copy yet, paused. PROBLEM: no answer" in said
    assert "late_after" not in u["places"][0]
    env.sql("select 1")
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "")
    assert [p["name"] for p in env.c.get("/api/storage", headers=env.O).json()["backup"]["places"]] == ["This computer", "My bucket"]
    monkeypatch.setenv("LICENSE_ISSUER_EMAIL", "a@b.test")  # our own service never shows where its copies go
    assert "places" not in env.c.get("/api/storage", headers=env.O).json()["backup"]
