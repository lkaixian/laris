"""Backup health from the files the backup scripts leave (src/backup_state.py), on /status and in the owner's System status. No database needed."""
import json
import os
import time
from datetime import datetime, timedelta, timezone

import pytest

from src import backup_state, health, statuspage
from support.fixtures import env, pg_url  # noqa: F401

NOW = time.time()


def iso(hours_ago):
    return (datetime.fromtimestamp(NOW, timezone.utc) - timedelta(hours=hours_ago)).isoformat()


def folder(tmp_path, dump_hours=1, run=None, drill=None):
    if dump_hours is not None:
        f = tmp_path / "laris-20260101-000000.sql.gz"
        f.write_bytes(b"x" * 2048)
        os.utime(f, (NOW - dump_hours * 3600,) * 2)
    if run is not None:
        (tmp_path / ".last-run.json").write_text(json.dumps(run))
    if drill is not None:
        (tmp_path / ".last-drill.json").write_text(json.dumps(drill))
    return str(tmp_path)


def good_run(**kw):
    return {"ok": True, "remote_configured": True, "last_remote_ok_at": iso(2), **kw}


def lvl(d):
    return backup_state.assess(d, NOW)["level"], backup_state.assess(d, NOW)["code"]


def test_a_server_with_its_own_places(tmp_path):
    def with_(*places, drill=None):
        d = folder(tmp_path, drill=drill)
        (tmp_path / ".places.json").write_text(json.dumps({"places": places}))
        return lvl(d)
    here = {"id": "here", "name": "This computer", "on": True, "ok": True, "late_after": iso(-3)}
    usb = {**here, "id": "folder1", "name": "Shop USB"}
    assert with_(here) == ("warn", "backup_offsite_off") and with_(here, {**usb, "on": False, "ok": False}) == ("warn", "backup_offsite_off")
    assert with_(here, usb) == ("ok", "backup_ok")
    assert with_(here, {**usb, "late_after": iso(1)}) == ("warn", "backup_offsite_old")
    assert with_({**here, "late_after": iso(1)}, usb) == ("bad", "backup_stale")
    assert with_(here, {**usb, "ok": False, "error": "x"}) == ("bad", "backup_failed") and "Shop USB" in backup_state.assess(str(tmp_path), NOW)["message"]
    assert with_(here, usb, drill={"ok": False, "at": iso(1)}) == ("bad", "restore_drill_failed")


def test_no_folder_means_no_opinion(tmp_path):
    assert backup_state.assess("", NOW) is None


def test_every_state(tmp_path_factory):
    t = lambda: tmp_path_factory.mktemp("b")  # noqa: E731
    assert lvl(folder(t(), dump_hours=40, run=good_run())) == ("bad", "backup_stale")  # nothing new on this machine for 36 h
    assert lvl(folder(t(), dump_hours=None)) == ("bad", "backup_stale")  # an empty folder
    assert lvl(folder(t(), run={"ok": False, "error": "failed at step: upload", "remote_configured": True})) == ("bad", "backup_failed")
    assert lvl(folder(t(), run=good_run(), drill={"ok": False, "at": iso(5)})) == ("bad", "restore_drill_failed")
    assert lvl(folder(t())) == ("warn", "backup_offsite_off")  # fresh local dump, no run record: still only on this machine
    assert lvl(folder(t(), run={"ok": True, "remote_configured": False})) == ("warn", "backup_offsite_off")
    assert lvl(folder(t(), run=good_run(last_remote_ok_at=iso(31)))) == ("warn", "backup_offsite_old")
    assert lvl(folder(t(), run=good_run(last_remote_ok_at=iso(29)))) == ("ok", "backup_ok")  # 30 h is the line
    assert lvl(folder(t(), run=good_run(last_remote_ok_at=None))) == ("warn", "backup_offsite_old")
    assert lvl(folder(t(), run=good_run(), drill={"ok": True, "at": iso(24 * 41)})) == ("warn", "restore_drill_due")
    assert lvl(folder(t(), run=good_run(), drill={"ok": True, "at": iso(24 * 10)})) == ("ok", "backup_ok")
    assert lvl(folder(t(), run=good_run())) == ("ok", "backup_ok")  # no drill yet is not nagged about, until off-site has run for 40 days
    assert lvl(folder(t(), run=good_run(first_remote_ok_at=iso(24 * 41)))) == ("warn", "restore_drill_due")
    assert lvl(folder(t(), run=good_run(first_remote_ok_at=iso(24 * 41)), drill={"ok": True, "at": iso(24)})) == ("ok", "backup_ok")
    assert lvl(folder(t(), run=good_run(last_remote_ok_at=iso(-48)))) == ("warn", "backup_offsite_old")  # a time in the future (wrong clock) proves nothing


def test_a_tiny_dump_is_not_a_backup_and_garbage_markers_are_ignored(tmp_path):
    (tmp_path / "laris-20260101-000000.sql.gz").write_bytes(b"x")
    (tmp_path / ".last-run.json").write_text("not json")
    assert backup_state.assess(str(tmp_path), NOW)["code"] == "backup_stale"


def test_health_and_status_page_use_it(tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", folder(tmp_path))  # a fresh local dump and nothing off-site
    assert health.backup_stale(None) is None
    w = health.backup_offsite(None)
    assert w["level"] == "warn" and w["code"] == "backup_offsite_off" and "this machine only" in w["message"]
    assert statuspage.current(True)["backups"] == "warn"
    assert "this machine only" in statuspage.reason("backups", "warn")
    (tmp_path / ".last-run.json").write_text(json.dumps({"ok": False, "error": "failed at step: dump", "remote_configured": True}))
    assert health.backup_stale(None)["level"] == "critical" and statuspage.current(True)["backups"] is False
    (tmp_path / ".last-run.json").write_text(json.dumps(good_run(last_remote_ok_at=datetime.now(timezone.utc).isoformat())))
    assert health.backup_stale(None) is None and health.backup_offsite(None) is None and statuspage.current(True)["backups"] is True
    monkeypatch.delenv("BACKUP_DIR")
    assert "backups" not in statuspage.current(True)


@pytest.mark.parametrize("tail", ["", "<b>"])
def test_status_note_is_escaped(tail, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUP_DIR", folder(tmp_path, run={"ok": False, "error": "x" + tail, "remote_configured": True}))
    assert "<b>" not in statuspage.reason("backups", False)


def test_public_status_page_shows_amber_and_red(env, monkeypatch, tmp_path):
    monkeypatch.setenv("BACKUP_DIR", folder(tmp_path))
    page = env.c.get("/status").text
    assert "Attention" in page and "Backups stay on this machine only." in page and "All services are working" in page  # amber is a warning, not an outage
    (tmp_path / ".last-run.json").write_text(json.dumps({"ok": False, "error": "failed at step: upload", "remote_configured": True}))
    page = env.c.get("/status").text
    assert "Problem" in page and "Some services have a problem" in page and "failed at step: upload" in page
