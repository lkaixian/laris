"""LARIS Enterprise for Windows (enterprise/win.py, win_backup.py): what can be checked without PostgreSQL. The whole life runs in tests/enterprise_win_life.py."""
import gzip
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

ENT = Path(__file__).resolve().parent.parent / "enterprise"
sys.path.insert(0, str(ENT))
import win  # noqa: E402
import win_backup as wb  # noqa: E402

windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


@pytest.fixture
def home(tmp_path, monkeypatch):
    for n, v in {"HOME": "", "ENV": ".env", "DONE": ".installed", "CURRENT": "current", "PREVIOUS": "previous", "DATA": "pgdata", "BACKUPS": "backups", "CONFIG": "backup-config", "LOGS": "logs", "RUN": "run"}.items():
        monkeypatch.setattr(win, n, tmp_path / v if v else tmp_path)
    return tmp_path


@windows
def test_settings_are_private_and_survive_a_change(home):
    win.save({"A_KEY": "x$y \"z\" #1", "B": "2"})
    win.save({"A_KEY": "new=1", "C": "明", "B": None})
    assert win.settings() == {"A_KEY": "new=1", "C": "明"}
    assert win.ENV.read_text(encoding="utf-8") == "A_KEY='new=1'\nC='明'\n"
    who = subprocess.run(["icacls", str(win.ENV)], capture_output=True, text=True).stdout
    assert "(I)" not in who and "BUILTIN\\Users" not in who and "Everyone" not in who, who
    for k, v in (("B", "a'b"), ("B", "a\nC='3'"), ("b", "1")):
        with pytest.raises(wb.Problem):
            win.save({k: v})


def test_help_typos_and_what_is_only_for_laris_itself(capsys):
    assert win.main(["help"]) == win.main([]) == 0
    text = capsys.readouterr().out
    assert "is LARIS running" in text and "version" in text and "used by" not in text
    assert win.main(["help", "logs"]) == 0 and "--follow" in capsys.readouterr().out
    assert win.main(["sttaus"]) == 2
    assert 'Did you mean "status"?' in capsys.readouterr().out


def test_a_followed_log_shows_new_whole_lines_and_survives_a_new_file(home, monkeypatch, capsys):
    win.LOGS.mkdir()
    log = win.LOGS / "app.log"
    log.write_bytes(b"old\n")
    turns = [lambda: log.open("ab").write(b"one\nha"), lambda: log.open("ab").write(b"lf\n"), lambda: log.write_bytes(b"new\n")]

    def sleep(_):
        if not turns:
            raise KeyboardInterrupt
        turns.pop(0)()
    monkeypatch.setattr(win.time, "sleep", sleep)
    assert win.main(["logs", "app", "--follow"]) == 1
    assert capsys.readouterr().out.splitlines()[1:] == ["old", "one", "half", "new", "Stopped."]
    assert win.main(["logs"]) == 0  # and without --follow it ends by itself


SAMPLE = """2026-12-25 10:00:01,120 INFO laris: started
INFO:     127.0.0.1:50123 - "GET /ready HTTP/1.1" 200 OK
WARNING:  slow answer
2026-12-25 10:00:02.001 UTC [4120] LOG:  checkpoint starting: time
2026-12-25 10:00:03.001 UTC [4120] FATAL:  the database system is shutting down
{"level":"warn","ts":1,"msg":"certificate"}
ERROR:    Exception in ASGI application
Traceback (most recent call last):
  File "app.py", line 1
2026-12-25T10:00:04 backup failed: no space
LARIS ended with code 1; starting it again in 2 s"""
LEVEL = ["INFO", "INFO", "WARNING", "INFO", "ERROR", "WARNING", "ERROR", "ERROR", "ERROR", "ERROR", "WARNING"]


def test_the_log_can_show_only_some_levels(home, capsys):
    got, was = [], "INFO"
    for x in SAMPLE.splitlines():
        got.append(was := win.level_of(x, was))
    assert got == LEVEL
    win.LOGS.mkdir()
    (win.LOGS / "app.log").write_text(SAMPLE, encoding="utf-8")
    assert win.main(["logs", "app", "--level", "warning,error"]) == 0
    said = capsys.readouterr().out
    assert "slow answer" in said and 'line 1' in said and "GET /ready" not in said
    assert win.main(["logs", "app"]) == 0 and "GET /ready" in capsys.readouterr().out
    assert win.main(["logs", "app", "--level", "loud"]) == 1


@windows
def test_the_window_sorts_the_log_the_same_way(tmp_path):
    src = (ENT / "windows" / "laris-gui.ps1").read_text()
    fn = src[src.index("function Get-LogLevel"):src.index("function Get-ShownLevels")]
    (tmp_path / "s.txt").write_text(SAMPLE)
    r = subprocess.run(["powershell", "-NoProfile", "-Command", fn + f"\n$w = 'INFO'; foreach ($l in Get-Content '{tmp_path / 's.txt'}') {{ $w = Get-LogLevel $l $w; $w }}"], capture_output=True, text=True)
    assert r.stdout.split() == LEVEL, r.stderr


def test_nobody_is_asked_when_there_is_no_keyboard(monkeypatch):
    with open(os.devnull) as nul:  # isatty() says yes to it on Windows
        monkeypatch.setattr(sys, "stdin", nul)
        assert not win.keyboard() and win.asked("LARIS_NOT_SET", "?") == ""


def test_versions_compare_as_numbers():
    assert win.newer("2.0.10", "2.0.9") and win.newer("2.1", "2.0.9") and not win.newer("2.0", "2.0.0") and not win.newer("1.9.9", "2.0.0")
    line = ["2.0.0", "2026.0.0.ALPHA", "2026.0.0.BETA", "2026.0.0.RC", "2026.0.0", "2026.0.1.ALPHA"]
    assert all(win.newer(b, a) and not win.newer(a, b) and not win.newer(a, a) and win.VERSION.fullmatch(b) for a, b in zip(line, line[1:]))
    assert not any(win.VERSION.fullmatch(v) for v in ("2026.0.0.alpha", "2026.0.0.ALPHA/..", "2026.0.0.X", "ALPHA", "2026"))


def test_only_a_version_that_is_still_there_can_be_gone_back_to(home):
    win.PREVIOUS.write_text(json.dumps({"version": "2.0.0", "dump": "x"}))
    assert win.previous() == {}
    (home / "versions" / "2.0.0").mkdir(parents=True)
    assert win.previous()["version"] == "2.0.0"


@pytest.mark.parametrize("word", ["restore", "uninstall"])
def test_what_destroys_data_needs_its_word(home, word, monkeypatch, capsys):
    win.ENV.write_text("A='1'\n")
    monkeypatch.setattr(sys, "stdin", None)
    f = home / "d.sql.gz"
    f.write_bytes(gzip.compress(b"select 1;\n"))
    assert win.main([word, *([str(f)] if word == "restore" else [])]) == 1
    assert f"needs --confirm {word}" in capsys.readouterr().out and win.ENV.exists()
    with open(os.devnull) as nul:  # a script with no input: a plain sentence, not a traceback
        monkeypatch.setattr(sys, "stdin", nul)
        assert win.main([word, *([str(f)] if word == "restore" else [])]) == 1
    assert f"needs --confirm {word}" in capsys.readouterr().out and win.ENV.exists()


@windows
def test_a_second_copy_does_not_start(home):
    a = win._lock()
    assert a and win._lock() is None and win.running()
    a.close()
    assert not win.running()


def test_a_part_that_ends_is_started_again(home, monkeypatch):
    monkeypatch.setattr(win, "live", lambda: home)
    p = win.Part("app", lambda: [sys.executable, "-c", "print('hello')"], lambda: None)
    p.keep()
    first = p.p
    first.wait(20)
    p.keep()
    assert p.p is first and p.next > 0  # not at once: it waits a second first
    p.next = 1.0
    p.keep()
    assert p.p is not first
    p.p.wait(20)


def test_encryption_is_the_one_openssl_uses(tmp_path):
    key, src = tmp_path / "k", tmp_path / "a"
    key.write_text("some words\n")
    for size in 0, 15, 16, (1 << 20) + 5:
        src.write_bytes(b"x" * size)
        wb.encrypt(src, tmp_path / "b", key)
        wb.decrypt(tmp_path / "b", tmp_path / "c", key)
        assert (tmp_path / "c").read_bytes() == src.read_bytes()
    exe = shutil.which("openssl") or r"C:\Program Files\Git\usr\bin\openssl.exe"
    if Path(exe).exists():
        subprocess.run([exe, "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", f"file:{key}", "-in", str(tmp_path / "b"), "-out", str(tmp_path / "d")], check=True)
        assert (tmp_path / "d").read_bytes() == src.read_bytes()
    key.write_text("other words")
    with pytest.raises(wb.Problem):
        wb.decrypt(tmp_path / "b", tmp_path / "c", key)


def test_a_backup_with_foreign_commands_or_damage_is_not_loaded(tmp_path):
    f = tmp_path / "d.sql.gz"
    good = b"\\restrict abc123\nCREATE TABLE a (b text);\nCOPY public.a (b) FROM stdin;\n\\\\! not a command, a row\ncopied from program x\n\\.\nSELECT 1;\n\\unrestrict abc123\n"
    f.write_bytes(gzip.compress(good))
    wb.check_dump(f)
    for bad in b"\\! calc\n", b"COPY a TO PROGRAM 'calc';\n", b"select pg_read_file('x');\n":
        f.write_bytes(gzip.compress(good + bad))
        with pytest.raises(wb.Problem, match="not part of a LARIS backup"):
            wb.check_dump(f)
    for broken in gzip.compress(good)[:-12], b"not gzip", gzip.compress(b""):
        f.write_bytes(broken)
        with pytest.raises(wb.Problem):
            wb.check_dump(f)


def test_old_backups_go_but_never_the_newest_seven():
    now = datetime(2026, 12, 23)
    old = [f"laris-202601{d:02}-010203.sql.gz" for d in range(1, 11)]
    assert wb.prune(old + ["laris-before-restore-20260101-010203.sql.gz", "x"], 90, wb.LOCAL_NAME, now) == old[:3]
    assert wb.prune(old + ["laris-20270101-010203.sql.gz"], 90, wb.LOCAL_NAME, now) == []  # a clock that was wrong once: touch nothing


def test_a_failed_backup_is_written_down_for_the_health_check(tmp_path, monkeypatch):
    from src import backup_state
    b = wb.Backups(None, tmp_path, tmp_path, "offsite:b/laris", tmp_path / "no.exe")

    def fake(pg, out):
        out.write_bytes(b"x" * 2000)
        return out
    monkeypatch.setattr(wb, "dump", fake)
    with pytest.raises(wb.Problem, match="no backup key"):
        b.run()
    m = json.loads((tmp_path / ".last-run.json").read_text())
    assert m["ok"] is False and m["local_ok"] and m["step"] == "encrypt"
    assert backup_state.assess(str(tmp_path))["code"] == "backup_failed"
    b.remote = ""
    b.run()
    assert backup_state.assess(str(tmp_path))["code"] == "backup_offsite_off" and not b.due()


