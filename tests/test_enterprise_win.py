"""LARIS Enterprise for Windows (enterprise/win.py, backups.py): what can be checked without PostgreSQL. The whole life runs in tests/enterprise_win_life.py."""
import contextlib
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

ENT = Path(__file__).resolve().parent.parent / "enterprise"
sys.path.insert(0, str(ENT))
import win  # noqa: E402
import backups as wb  # noqa: E402

windows = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


@pytest.fixture
def home(tmp_path, monkeypatch):
    for n, v in {"HOME": "", "ENV": ".env", "DONE": ".installed", "CURRENT": "current", "PREVIOUS": "previous", "DATA": "pgdata", "BACKUPS": "backups", "CONFIG": "backup-config", "LOGS": "logs", "RUN": "run"}.items():
        monkeypatch.setattr(win, n, tmp_path / v if v else tmp_path)
    monkeypatch.setattr(win, "schtasks", lambda *a, admin=False: False)  # never the tasks of the computer the tests run on; GitHub's Linux has none
    return tmp_path


@windows
def test_a_server_set_up_before_we_moved_uses_the_new_address(home):
    win.save({"LARIS_CLOUD_URL": win.OLD_SITE, "A": "1"})
    win.main(["config", "get", "A"])
    assert win.settings()["LARIS_CLOUD_URL"] == win.SITE
    win.save({"LARIS_CLOUD_URL": "https://elsewhere.test"})  # anybody else's choice stays
    win.main(["config", "get", "A"])
    assert win.settings()["LARIS_CLOUD_URL"] == "https://elsewhere.test"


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
    assert "whether LARIS is running" in text and "version" in text and "used by" not in text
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


def test_the_overview_counts_what_went_wrong_since_the_start(home, monkeypatch, capsys):
    win.LOGS.mkdir()
    win.RUN.mkdir()
    (home / ".env").write_text("A='1'\n")
    (home / "current").write_text("2026.0.4.ALPHA")
    (win.RUN / "started").write_text("2026-12-20T09:00:00")
    (win.RUN / "update.json").write_text('{"version": "2026.0.9", "at": "2026-12-25T10:00"}')
    (win.LOGS / "app.log").write_text("ERROR:    from before\n2026-12-20T09:00:00 LARIS 2026.0.4.ALPHA starts\n" + SAMPLE)
    monkeypatch.setattr(win, "answers", lambda *a: True)
    monkeypatch.setattr(win, "script", lambda *a, **k: (True, 'noise\n[{"level": "ok", "name": "Licence", "text": "Enterprise", "go": ""}]'))
    assert win.main(["overview", "--json"]) == 0
    o = json.loads(capsys.readouterr().out)
    rows = {r["name"]: r for r in o["rows"]}
    assert rows["Licence"]["text"] == "Enterprise" and rows["Version"]["go"] == "Updates" and "since 20 Dec" not in rows["Running since"]["text"]
    assert rows["Log"]["text"].startswith("2 errors and 3 warnings") and len(o["log"]) == 3 and "from before" not in str(o)
    monkeypatch.setattr(win, "script", lambda *a, **k: (False, "Traceback"))
    assert win.main(["overview"]) == 0 and "health check" in capsys.readouterr().out


def test_nobody_is_asked_when_there_is_no_keyboard(monkeypatch):
    with open(os.devnull) as nul:  # isatty() says yes to it on Windows
        monkeypatch.setattr(sys, "stdin", nul)
        assert not win.keyboard() and win.asked("LARIS_NOT_SET", "?") == ""


def test_versions_compare_as_numbers():
    assert win.newer("2.0.10", "2.0.9") and win.newer("2.1", "2.0.9") and not win.newer("2.0", "2.0.0") and not win.newer("1.9.9", "2.0.0")
    line = ["2.0.0", "2026.0.0.ALPHA", "2026.0.0.BETA", "2026.0.0.RC", "2026.0.0", "2026.0.1.ALPHA"]
    assert all(win.newer(b, a) and not win.newer(a, b) and not win.newer(a, a) and win.VERSION.fullmatch(b) for a, b in zip(line, line[1:]))
    assert not any(win.VERSION.fullmatch(v) for v in ("2026.0.0.alpha", "2026.0.0.ALPHA/..", "2026.0.0.X", "ALPHA", "2026"))


@pytest.fixture
def shop(home, monkeypatch):
    """Our download page: what it offers, and which bytes were asked for."""
    import http.server
    import threading
    exe = bytes(range(256)) * 9000
    s = {"sha256": hashlib.sha256(exe).hexdigest(), "sig": {"version": "2026.0.9", "sha256": "x", "sig": "y"}, "cut": 0, "asked": [], "lists": []}

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            at = int((self.headers.get("Range") or "bytes=0-")[6:-1])
            if "latest.json" in self.path:
                s["lists"].append(self.path)
                f = {"name": "LARIS-Enterprise-2026.0.9.exe", "size": len(exe), "sha256": s["sha256"], "sig": s["sig"]}
                body, at = json.dumps({"version": "2026.0.9", "files": [{"name": "LARIS-Enterprise-Docker-2026.0.9.exe"}, f]}).encode(), 0
            else:
                body = exe[at:]
                s["asked"].append(at)
            self.send_response(206 if at else 200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body[:s["cut"] or None])
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    win.RUN.mkdir()
    (home / "current").write_text("2026.0.4.ALPHA")
    monkeypatch.setattr(win, "settings", lambda: {"LARIS_CLOUD_URL": f"http://127.0.0.1:{srv.server_port}", **s.get("set", {})})
    s["exe"] = exe
    yield s
    srv.shutdown()


def test_a_broken_download_goes_on_where_it_stopped(home, shop):
    f = win.offered()
    assert f["version"] == "2026.0.9" and win.noted()["version"] == "2026.0.9"
    shop["cut"] = 1_500_000
    with pytest.raises(wb.Problem, match="goes on from there"):
        win.fetch(f)
    shop["cut"] = 0
    exe = win.fetch(f)
    assert exe.read_bytes() == shop["exe"] and shop["asked"] == [0, 1_500_000]
    assert json.loads(exe.with_name(exe.name + ".sig").read_text()) == shop["sig"]
    assert win.fetch(f) == exe and len(shop["asked"]) == 2  # it is here already


def test_a_damaged_or_unsigned_download_is_not_used(home, shop):
    shop["sha256"] = "0" * 64
    with pytest.raises(wb.Problem, match="damaged"):
        win.fetch(win.offered())
    assert not list((home / "updates").iterdir())
    shop["sig"] = None
    with pytest.raises(wb.Problem, match="not signed"):
        win.fetch(win.offered())


@pytest.fixture
def ahead(home, shop, monkeypatch):
    """A nightly server that is ahead of the release 2026.0.9, with stand-ins for the database and Setup."""
    did = []

    class Box:
        def local(self):
            did.append("backup")
            return home / "backups" / f"d{did.count('backup')}.sql.gz"

    class Pg:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def sql(self, q, db="laris"):
            if "alter database" in q or "drop database" in q:
                did.append(q.replace("alter database ", "").replace(" rename to ", ">"))
    (home / "current").write_text("2026.0.12.ALPHA")
    for v in "2026.0.12.ALPHA", "2026.0.9":
        (home / "versions" / v).mkdir(parents=True)
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    monkeypatch.setattr(win, "save", lambda d: shop.setdefault("set", {}).update({k: v or "" for k, v in d.items()}))
    monkeypatch.setattr(win, "database", Pg)
    monkeypatch.setattr(win, "backups", lambda pg: Box())
    monkeypatch.setattr(win, "genuine", lambda f, s: (Path(f), "2026.0.9"))
    monkeypatch.setattr(win, "version_of", lambda f: f.name)
    monkeypatch.setattr(win, "app_env", lambda *a: {})
    monkeypatch.setattr(win, "stop", lambda *a: did.append("stop"))
    monkeypatch.setattr(win, "start", lambda *a: did.append("start " + win.current()))
    shop["copy"] = (0, "9 tables copied and compared.\nSTAYS BEHIND tenants.new: 3 values\n")

    def run(a, **k):
        did.append("copy" if "--to" in a else "unpack")
        return subprocess.CompletedProcess(a, *(shop["copy"] if "--to" in a else (0, "")))
    monkeypatch.setattr(win.subprocess, "run", run)
    return did


def test_a_channel_is_chosen_and_nothing_is_installed(home, shop, ahead, capsys):
    assert win.main(["channel", "nightly"]) == 0
    assert win.channel() == "nightly" and shop["lists"][-1].endswith("latest.json?channel=nightly")
    assert win.main(["channel", "--now"]) != 0  # only back to the release
    assert win.main(["channel", "release"]) == 0
    assert shop["lists"][-1].endswith("latest.json") and "channel release --now" in capsys.readouterr().out and not ahead


def test_going_back_to_the_release_takes_the_data_along(home, shop, ahead, capsys):
    assert win.main(["channel", "release", "--now"]) == 0
    out = capsys.readouterr().out
    assert "tenants.new: 3 values" in out and "LARIS is now 2026.0.9." in out and win.current() == "2026.0.9"
    order = [x for x in ahead if "drop" not in x]
    assert order == ["unpack", "backup", "stop", "backup", "copy", "laris>laris_ahead; laris_new>laris", "stop", "start 2026.0.9"]
    assert json.loads((home / "previous").read_text()) == {"version": "2026.0.12.ALPHA", "dump": str(home / "backups" / "d2.sql.gz")}  # rollback --with-data has all of it


def test_data_that_does_not_fit_changes_nothing(home, shop, ahead, capsys):
    shop["copy"] = (1, "ERROR: users holds something that version does not know (users_check). Nothing was changed.\n")
    assert win.main(["channel", "release", "--now"]) != 0
    said = capsys.readouterr()
    assert "Users holds something" in said.out + said.err and win.current() == "2026.0.12.ALPHA" and ahead[-1] == "start 2026.0.12.ALPHA" and not [x for x in ahead if ">" in x]


def test_a_release_that_does_not_start_gives_the_old_database_back(home, shop, ahead, monkeypatch):
    def start(*a):
        ahead.append("start " + win.current())
        if win.current() == "2026.0.9":
            raise wb.Problem("no")
    monkeypatch.setattr(win, "start", start)
    assert win.main(["channel", "release", "--now"]) != 0
    assert [x for x in ahead if ">" in x] == ["laris>laris_ahead; laris_new>laris", "laris>laris_new; laris_ahead>laris"]
    assert win.current() == "2026.0.12.ALPHA" and ahead[-1] == "start 2026.0.12.ALPHA"


def test_updates_install_themselves_only_when_asked_to_and_once(home, shop, monkeypatch):
    ran, hour = [], [3]

    class Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 25, hour[0])
    win.LOGS.mkdir()
    monkeypatch.setattr(win, "datetime", Now)
    monkeypatch.setattr(win, "wall", Now.now)
    monkeypatch.setattr(win.subprocess, "Popen", lambda a, **k: ran.append(a[-1]))
    win.look_for_update()
    assert not ran and win.noted()["version"] == "2026.0.9"
    shop["set"], hour[0] = {"AUTO_UPDATE": "1"}, 12
    win.look_for_update()
    assert not ran  # in the middle of the day
    hour[0] = 4
    win.look_for_update()
    win.look_for_update()
    assert ran == ["update"]
    base = shop["set"]
    for at, h, runs in (("22:30", 4, False), ("22:30", 23, True), ("22:30", 1, True), ("22:30", 2, False), ("99:99", 3, True)):  # the owner's time, also past midnight
        shop["set"], hour[0] = base | {"UPDATE_AT": at}, h
        (win.RUN / "update.json").write_text(json.dumps({k: v for k, v in win.noted().items() if k != "tried"}))
        ran.clear()
        win.look_for_update()
        assert bool(ran) is runs, (at, h)
    shop["set"] = {"AUTO_UPDATE": "1", "LARIS_CLOUD_URL": ""}
    (win.RUN / "update.json").unlink()
    win.look_for_update()
    assert not win.noted()  # offline: nobody is contacted


@windows
def test_the_owner_chooses_the_time_of_updates(home, monkeypatch, capsys):
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    (home / ".env").write_text("A=1\n")
    assert win.main(["update", "--auto", "3:30"]) == 0
    said = capsys.readouterr().out
    assert "at 03:30, by the clock of this computer" in said and "UTC" in said and win.settings()["UPDATE_AT"] == "03:30" and win.settings()["AUTO_UPDATE"] == "1"
    assert win.main(["update", "--auto", "25:00"]) != 0 and win.settings()["UPDATE_AT"] == "03:30"
    win.main(["update", "--auto", "off"])
    assert "AUTO_UPDATE" not in win.settings() and win.update_at() == "03:30"  # kept for the next time
    assert abs((win.wall() - datetime.now()).total_seconds()) < 5


@windows
def test_the_laris_command_is_put_on_the_path_and_taken_off(home, monkeypatch, capsys):
    import winreg
    key = r"Software\LARIS-test-path"
    monkeypatch.setattr(win, "USER_ENV", key)
    monkeypatch.setattr(win, "BIN", home / "bin")
    mine = r"%USERPROFILE%\bin;C:\Tools"
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "Path", 0, winreg.REG_EXPAND_SZ, mine)
        assert win.main(["path"]) == 0 and "not on your PATH" in capsys.readouterr().out
        win.main(["path", "on"])
        win.main(["path", "on"])
        assert win._paths() == (f"{mine};{home / 'bin'}", winreg.REG_EXPAND_SZ)  # once, and what was there is as it was
        (home / "laris.cmd").write_text("@echo said %*\n")
        assert subprocess.run([str(home / "bin" / "laris.cmd"), "status", "a b"], capture_output=True, text=True).stdout.strip() == 'said status "a b"'
        win.main(["path", "off"])
        assert win._paths()[0] == mine and not (home / "bin").exists()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


def test_every_command_says_what_it_does(capsys):
    commands = win.parser().commands
    listed = " ".join(win.GROUPS.values()).split()
    assert set(listed) == {n for n, c in commands.items() if not c.description.startswith("(")} and len(listed) == len(set(listed))
    assert win.main(["help"]) == 0
    out = capsys.readouterr().out
    assert all(commands[n].description in out and len(commands[n].description) > 20 for n in listed)


def test_repair_replaces_only_what_is_damaged(home, shop, monkeypatch, capsys):
    v, code = "2026.0.9", home / "versions" / "2026.0.9"
    files = {"src/app.py": b"app", "web/dist/index.html": b"page", "enterprise/windows/laris.cmd": b"c", "enterprise/windows/open.ps1": b"o", "enterprise/windows/laris.ico": b"i"}

    def unpack(to):
        for n, b in files.items():
            (to / n).parent.mkdir(parents=True, exist_ok=True)
            (to / n).write_bytes(b)
        (to / "files.sha256").write_text("".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in files.items()))
    unpack(code)
    (home / "current").write_text(v)
    (home / ".env").write_text("SECRET_KEY='kept'\n")
    did, real = [], subprocess.run

    def run(a, *k, **kw):
        if "/unpack=1" not in a:
            return real(a, *k, **kw)
        unpack(Path(a[-1][5:]) / "versions" / v)
    monkeypatch.setattr(win.subprocess, "run", run)
    monkeypatch.setattr(win, "genuine", lambda f, s: (Path(f), v))
    for n in "stop", "start", "protect", "make_shortcut":
        monkeypatch.setattr(win, n, lambda *a, n=n: did.append(n))
    monkeypatch.setattr(win, "shortcut", lambda: home / "no.lnk")

    class Pg:
        def sql(self, q):
            did.append(q)
    monkeypatch.setattr(win, "database", lambda: contextlib.nullcontext(Pg()))
    monkeypatch.setattr(win, "backups", lambda pg: type("B", (), {"local": lambda s: "dump"})())
    assert win.damaged(code) == []
    (code / "src/app.py").write_bytes(b"xxx")
    (code / "web/dist/index.html").unlink()
    assert win.main(["repair", "--check"]) == 0 and "2 damaged or missing: src/app.py, web/dist/index.html" in capsys.readouterr().out and not did
    assert win.main(["repair"]) == 0
    assert win.damaged(code) == [] and shop["asked"] == [0] and (home / "laris.cmd").read_bytes() == b"c"
    assert did[0] == "stop" and did[-1] == "start" and "make_shortcut" in did and "reindex database laris" in did
    assert "kept" in (home / ".env").read_text() and not (home / "repair").exists()
    (home / "current").write_text("2026.0.8")  # our site has another version: say so and touch nothing
    unpack(home / "versions" / "2026.0.8")
    (home / "versions/2026.0.8/src/app.py").unlink()
    did.clear()
    assert win.main(["repair"]) == 1 and not did and "Updates" in capsys.readouterr().out


@windows
def test_the_start_menu_entry_can_be_made_again(home, monkeypatch, tmp_path):
    (home / "it's").mkdir()
    lnk = home / "it's" / "L.lnk"
    monkeypatch.setattr(win, "shortcut", lambda: lnk)
    win.make_shortcut()
    seen = subprocess.run(["powershell", "-NoProfile", "-Command", f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{str(lnk).replace(chr(39), chr(39) * 2)}'); $s.TargetPath; $s.Arguments"], capture_output=True, text=True).stdout
    assert "conhost.exe" in seen and f'-File "{home / "open.ps1"}"' in seen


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
    src.write_bytes(gzip.compress(b"CREATE TABLE a (b text);\n"))
    for _ in range(300):  # openssl's format has no seal: about 1 wrong key in 256 looks right, and check_dump, which follows, catches that one
        key.write_text("some words\n")
        wb.encrypt(src, tmp_path / "b", key)
        key.write_text("other words")
        with pytest.raises(wb.Problem):
            wb.decrypt(tmp_path / "b", tmp_path / "c", key)
            wb.check_dump(tmp_path / "c")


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


class FakePg:
    flags = 0


def _places(tmp_path, monkeypatch, remote=""):
    """Backup places without PostgreSQL: a dump is a small file that says which one it is."""
    n = [0]

    def fake(pg, out):
        n[0] += 1
        # hex, not raw bytes: a random "line" that starts with a backslash is rightly refused by check_dump
        out.write_bytes(gzip.compress(f"CREATE TABLE a (b text); -- {n[0]}\n-- {os.urandom(1500).hex()}\n".encode()))
        return out
    monkeypatch.setattr(wb, "dump", fake)
    (tmp_path / "b").mkdir(exist_ok=True)
    (tmp_path / ".env").write_text("A='1'\n")
    return wb.Places(FakePg(), tmp_path / "b", tmp_path / "c", remote, tmp_path / "no.exe", settings=tmp_path / ".env"), n


def test_a_failed_backup_is_written_down_for_the_health_check(tmp_path, monkeypatch):
    from src import backup_state
    b, _ = _places(tmp_path, monkeypatch, "offsite:b/laris")
    got = b.run()
    assert [p["id"] for p, _ in got] == ["here", "offsite"] and got[0][1] is None and "no backup key" in got[1][1]
    m = json.loads((tmp_path / "b" / ".last-run.json").read_text())
    assert m["ok"] is False and m["local_ok"] and "no backup key" in m["error"]
    assert backup_state.assess(str(tmp_path / "b"))["code"] == "backup_failed"
    assert b.run() == []  # the good one is done for today, the bad one waits an hour
    b.save([b.find("here")])
    b.run(["here"])
    assert backup_state.assess(str(tmp_path / "b"))["code"] == "backup_offsite_off"


def test_backup_places_have_their_own_times_contents_and_turn(tmp_path, monkeypatch, capsys):
    from src import backup_state
    b, dumps = _places(tmp_path, monkeypatch)
    usb, nas = tmp_path / "usb", tmp_path / "nas"
    usb.mkdir(), nas.mkdir()
    assert wb.cli(b, ["add", "folder", "Shop USB", "--path", str(usb), "--what", "settings", "--at", "3:00,15:30", "--days", "mon,fri"]) == 0
    assert wb.cli(b, ["add", "folder", "Office", "--path", str(nas)]) == 0
    assert "backup.key" in capsys.readouterr().out and dumps[0] == 2  # each got its first copy at once
    for bad in (["add", "folder", "Office", "--path", str(nas)], ["add", "folder", "X", "--path", str(tmp_path / "b")], ["add", "folder", "X", "--path", str(tmp_path / "none")], ["change", "Office", "--at", "25:00"],
                ["change", "Office", "--days", "someday"], ["change", "Office", "--keep", "0"], ["change", "here", "--off"], ["remove", "here"], ["test", "nobody"]):
        with pytest.raises(wb.Problem):
            wb.cli(b, bad)
    monkeypatch.setattr(wb.Places, "put", lambda *a: (_ for _ in ()).throw(wb.Problem("the disk is full")))
    with pytest.raises(wb.Problem, match="was not added.*disk is full"):
        wb.cli(b, ["add", "folder", "Full", "--path", str(tmp_path)])
    monkeypatch.undo()
    dumps[0], n = 2, dumps
    monkeypatch.setattr(wb, "dump", lambda pg, out: (n.__setitem__(0, n[0] + 1), out.write_bytes(gzip.compress(b"CREATE TABLE a (b text);\n-- " + os.urandom(1500).hex().encode())), out)[2])
    assert len(b.load()) == 3
    # what is in a copy: encrypted, and the settings only where they were asked for
    assert not [f for f in [*usb.iterdir(), *nas.iterdir()] if b"CREATE TABLE" in f.read_bytes()] and not list(nas.glob("*.zip*"))
    wb.decrypt(next(usb.glob("*.extra.zip.enc")), tmp_path / "x.zip", b.key)
    with zipfile.ZipFile(tmp_path / "x.zip") as z:
        assert z.namelist() == ["settings.env"]
    # the owner's order, and a missing disk does not hold up the others
    b.save([p for p in b.load()])
    wb.cli(b, ["change", "office", "--move", "first"])
    (usb / wb.SEAL).unlink()
    got = b.run(["here", "folder1", "folder2"])
    assert [p["name"] for p, _ in got] == ["Office", "This computer", "Shop USB"] and dumps[0] == 3  # one dump for all three
    assert [bool(why) for _, why in got] == [False, False, True] and "plugged in" in got[2][1]
    assert backup_state.assess(str(tmp_path / "b"))["code"] == "backup_failed"
    (usb / wb.SEAL).write_text("")
    assert not any(why for _, why in b.run(["folder1"]))
    assert wb.cli(b, ["get", "Office"]) == 0
    assert gzip.decompress(next((tmp_path / "b").glob("laris-from-folder2-*.sql.gz")).read_bytes()).startswith(b"CREATE TABLE")
    wb.cli(b, ["remove", "Office"])
    assert list(nas.glob("*.enc")) and len(b.load()) == 2
    capsys.readouterr()
    wb.cli(b, ["--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["key"] and out["places"][1]["copies"] >= 1 and out["places"][1]["at"] == ["03:00", "15:30"] and "path" not in out["places"][1]


def test_two_restore_tests_at_the_same_time_do_not_meet(tmp_path, monkeypatch):
    b, _ = _places(tmp_path, monkeypatch)
    usb = tmp_path / "usb"
    usb.mkdir()
    b.add("folder", "Shop USB", str(usb))
    p = b.find("Shop USB")
    assert not b.run([p["id"]])[0][1]
    now, used, there = int(time.time()), [], set()
    old, young = f"laris_drill_{now - 2 * 86400}_7", f"laris_drill_{now - 60}_8"
    there |= {old, young}

    class Pg(FakePg):
        def sql(self, q, database="laris"):
            if "pg_database" in q:
                return "\n".join(sorted(there))
            if q.startswith("drop"):
                there.discard(q.split()[4])
            return "20"

    def load(pg, path, database):
        assert database not in there, "being accessed by other users"
        there.add(database)
        used.append(database)
        if len(used) == 1:  # the monthly test starts while the owner's is loading
            with monkeypatch.context() as m:
                m.setattr(wb.os, "getpid", lambda: 4242)
                assert "restores" in b.drill(p)
    b.pg = Pg()
    monkeypatch.setattr(wb, "load", load)
    assert "restores" in b.drill(p)
    assert len(set(used)) == 2 and there == {young}  # both cleaned up, and the one from two days ago as well


def test_when_a_place_is_due():
    now = datetime(2026, 12, 26, 12, 0)  # a Saturday
    p = {"id": "x", "on": True, "at": ["03:00", "15:30"], "days": []}
    due = lambda x, p=p, now=now: wb.Places.due(None, p, x, now)  # noqa: E731
    at = lambda *a: datetime(*a).astimezone().isoformat()  # noqa: E731
    ok = lambda *a: {"at": at(*a), "last_ok": at(*a), "ok": True}  # noqa: E731
    assert due({}) and not due(ok(2026, 12, 26, 3, 1)) and due(ok(2026, 12, 25, 15, 31)) and due(ok(2026, 12, 26, 3, 1), now=datetime(2026, 12, 26, 15, 30))
    assert not due({}, {**p, "on": False}) and due(ok(2027, 1, 9, 1, 0))  # off; a clock that was wrong
    week = {**p, "days": ["mon", "fri"], "at": ["03:00"]}
    assert not due(ok(2026, 12, 25, 3, 5), week) and due(ok(2026, 12, 24, 3, 5), week)
    assert wb.slot(week, now, 1) == datetime(2026, 12, 28, 3, 0) and wb.slot(week, now, -1) == datetime(2026, 12, 25, 3, 0)
    fail = {"at": at(2026, 12, 26, 11, 30), "last_ok": at(2026, 12, 25, 15, 31), "ok": False}
    assert not due(fail) and due({**fail, "at": at(2026, 12, 26, 10, 59)})  # tried again after an hour
    daily = {**p, "at": []}
    assert due(ok(2026, 12, 25, 11, 0), daily) and not due(ok(2026, 12, 25, 13, 0), daily)


def test_a_copy_without_files_keeps_every_row(tmp_path):
    big = b"\\\\x" + b"ab" * 4000
    src, out = tmp_path / "a", tmp_path / "b"
    src.write_bytes(gzip.compress(b"COPY public.listings (id, image, note) FROM stdin;\n1\t" + big + b"\tmy note\n2\t\\N\tno picture\n\\.\nCOPY public.keys (id, image_text, public_key) FROM stdin;\n1\tx\t" + big + b"\n\\.\n"))
    wb.without_files(src, out)
    rows = gzip.decompress(out.read_bytes()).split(b"\n")
    assert rows[1].split(b"\t") == [b"1", wb.TINY, b"my note"] and rows[2] == b"2\t\\N\tno picture"
    assert rows[5].endswith(big)  # a key is not a picture
    sql = "".join(p.read_text(encoding="utf-8") for p in Path("db").rglob("*.sql"))
    known = {b.decode() for b in wb.BLOBS} | {"content", "public_key", "approval_key", "credential_id", "salt", "sealed"}  # a new column with files in it belongs in BLOBS, or here
    assert set(re.findall(r"(?m)^\s*(?:alter table .*?add column (?:if not exists )?)?(\w+)\s+bytea", sql)) <= known


def test_reach_it_from_anywhere(home, monkeypatch, capsys):
    (home / ".env").write_text("APP_PUBLIC_URL='http://127.0.0.1:5000'\n", encoding="utf-8")
    (home / "cloudflared.exe").write_text("")
    calls, reply = [], [(True, "kedai-ali.laris.test\ntunnel-token")]
    monkeypatch.setattr(win, "protect", lambda p: None)
    monkeypatch.setattr(win, "live", lambda: home)
    monkeypatch.setattr(win, "database", contextlib.nullcontext)
    monkeypatch.setattr(win, "cmd_restart", lambda a=None: calls.append(("restart", win.settings().get("ANYWHERE"))))
    monkeypatch.setattr(win, "script", lambda *a, **k: calls.append(a[1:]) or reply[-1])
    monkeypatch.setattr(win, "answers", lambda url, s=5: calls.append(url) or True)
    assert win.main(["anywhere", "kedai-ali"]) == 0
    assert calls == [("take", "kedai-ali"), ("restart", "kedai-ali.laris.test"), "https://kedai-ali.laris.test/ready"]
    out = capsys.readouterr().out
    assert "https://kedai-ali.laris.test" in out and "tunnel-token" not in out
    assert win.settings() == {"APP_PUBLIC_URL": "https://kedai-ali.laris.test", "ANYWHERE": "kedai-ali.laris.test", "TUNNEL_TOKEN": "tunnel-token"}
    assert win.public_url() == "https://kedai-ali.laris.test"
    assert win.main(["config", "list"]) == 0 and "tunnel-token" not in capsys.readouterr().out
    assert win.main(["domain", "shop.example.com"]) == 1 and "Turn that off first" in capsys.readouterr().out
    # closing: the tunnel stops before the address is given back, and a service that does not answer can be asked again
    calls.clear()
    reply.append((False, "ERROR: the LARIS licence service did not answer."))
    assert win.main(["anywhere", "off"]) == 1 and "still kept for you" in capsys.readouterr().out
    assert calls == [("restart", None), ("back",)] and win.settings() == {"APP_PUBLIC_URL": win.LOCAL}
    reply.append((True, "ok"))
    assert win.main(["anywhere", "off"]) == 0 and calls[2:] == [("back",)]
    # a refusal changes nothing
    reply.append((False, "ERROR: That address is taken."))
    capsys.readouterr()
    assert win.main(["anywhere", "taken"]) == 1 and capsys.readouterr().out == "ERROR: That address is taken.\n"
    assert win.settings() == {"APP_PUBLIC_URL": win.LOCAL}


def test_the_levels_of_the_tunnel_log():
    assert [win.level_of(f"2026-12-25T10:00:00Z {x} something") for x in ("INF", "WRN", "ERR")] == ["INFO", "WARNING", "ERROR"]


def test_a_home_page_of_your_own(home, monkeypatch, capsys):
    (home / ".env").write_text("A='1'\n", encoding="utf-8")
    code = home / "versions" / "x"
    shutil.copytree(ENT / "site", code / "enterprise" / "site")
    monkeypatch.setattr(win, "protect", lambda p: None)
    monkeypatch.setattr(win, "live", lambda: code)
    monkeypatch.setattr(win, "database", contextlib.nullcontext)
    monkeypatch.setattr(win, "cmd_restart", lambda a=None: None)
    monkeypatch.setattr(win, "script", lambda *a, **k: (True, "<info><name>Kedai \u660e</name></info>"))
    assert win.main(["site"]) == 0 and capsys.readouterr().out.startswith("Off")
    assert win.main(["site", "on"]) == 0
    assert {p.name for p in (home / "site").iterdir()} == {"index.html", "style.css", "page.js", "info.xml"}
    assert "\u660e" in (home / "site" / "info.xml").read_text(encoding="utf-8") and win.settings()["SITE_DIR"] == str(home / "site")
    (home / "site" / "index.html").write_text("mine")
    assert win.main(["site", "off"]) == 0 and "SITE_DIR" not in win.settings()
    assert win.main(["site", "on"]) == 0 and (home / "site" / "index.html").read_text() == "mine"  # never written over
    for bad in home, home / "backups", home.parent:
        assert win.main(["site", "on", str(bad)]) == 1
    assert win.settings()["SITE_DIR"] == str(home / "site")
    capsys.readouterr()
    assert win.main(["site", "php", str(home / "php-cgi.exe")]) == 1 and "windows.php.net" in capsys.readouterr().out


def test_whose_laris_this_is_and_another_licence(home, monkeypatch, capsys):
    (home / ".env").write_text("ILMU_BASE_URL='https://x.test/api/cloud/v1'\nILMU_API_KEY='old'\nRUNPOD_API_KEY='old'\n", encoding="utf-8")
    assert win.main(["licence"]) == 0 and "Start LARIS once" in capsys.readouterr().out
    win.RUN.mkdir()
    monkeypatch.setattr(win, "running", lambda: False)
    (win.RUN / "whose.json").write_text('{"business": "Kedai Ali", "text": "Kedai Ali, owner Ali. No licence key yet."}', encoding="utf-8")  # as it was when the database last ran
    assert win.main(["status", "--json"]) == 0 and json.loads(capsys.readouterr().out)["whose"]["business"] == "Kedai Ali"
    assert win.main(["licence"]) == 0 and "belongs to Kedai Ali, owner Ali" in capsys.readouterr().out
    calls, reply = [], [(False, "ERROR: this key was issued to b@x.test")]
    monkeypatch.setattr(win, "protect", lambda p: None)
    monkeypatch.setattr(win, "database", contextlib.nullcontext)
    monkeypatch.setattr(win, "cmd_restart", lambda a=None: calls.append("restart"))
    monkeypatch.setattr(win, "script", lambda *a, env=None, **k: calls.append((a, env)) or reply[-1])
    assert win.main(["licence", "LARIS1.new"]) == 1 and "restart" not in calls and win.settings()["ILMU_API_KEY"] == "old"
    reply.append((True, "noise\nKedai Ali now uses the Enterprise licence of b@x.test."))
    assert win.main(["licence", "LARIS1.new", "--owner", "Ali B"]) == 0
    assert calls[-2:] == [(("scripts/licence.py", "use", "Ali B"), {"LARIS_LICENCE_KEY": "LARIS1.new"}), "restart"]
    assert win.settings()["ILMU_API_KEY"] == win.settings()["RUNPOD_API_KEY"] == "LARIS1.new" and "LARIS1.new" not in capsys.readouterr().out
    win.save({"ANYWHERE": "ali.laris.test"})
    assert win.main(["licence", "LARIS1.new"]) == 1 and "anywhere off" in capsys.readouterr().out


# ---------------------------------------------------------------- starting by itself, and mending what hangs
def test_the_heart_ends_only_what_really_hangs():
    h, one, two = win.Heart(), object(), object()
    assert [h.look(one, False, False, 0) for _ in range(39)] == [""] * 39  # a long first start, with a big update of the database
    assert h.look(one, True, True, 0) == ""
    assert [h.look(one, False, False, 0) for _ in range(4)] == ["", "", "", "app"]
    assert h.look(two, False, False, 0) == ""  # the new one starts with a clean sheet
    h.look(two, True, True, 0)
    assert [h.look(two, False, False, 0) for _ in range(3)] == [""] * 3 and h.look(two, True, True, 0) == "" and h.look(two, False, False, 0) == ""
    h.look(two, True, True, 0)
    looks = [h.look(two, True, False, 100.0) for _ in range(25)]
    assert looks.index("db") == 9 and looks.count("db") == 1  # not again and again
    assert "db" in [h.look(two, True, False, 4000.0) for _ in range(10)]


def test_what_was_mended_is_written_down(home, monkeypatch):
    monkeypatch.setattr(win, "live", lambda: home)
    win.RUN.mkdir()
    p = win.Part("app", lambda: [sys.executable, "-c", "raise SystemExit(3)"], lambda: None)
    p.keep()
    p.p.wait(20)
    p.keep()
    p.next, p.why = 1.0, "LARIS ran but did not answer any more."
    p.keep()
    p.p.wait(20)
    p.keep()
    assert [w for _, w in win.restarts()] == ["LARIS ended by itself (code 3).", "LARIS ran but did not answer any more."] and not p.why


@windows
def test_what_is_off_on_purpose_stays_off(home, monkeypatch):
    started = []
    monkeypatch.setattr(win, "serve", lambda: started.append(1) or 0)
    win.RUN.mkdir()
    look = lambda: win.main(["serve", "--watch"])  # noqa: E731
    look()
    assert not started  # not set up yet
    win.DONE.write_text("x")
    for who in ("owner", str(os.getpid())):
        (win.RUN / "off").write_text(who)
        look()
        assert not started
    done = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True).stdout.strip()
    (win.RUN / "off").write_text(done)  # an update that broke off: its program is gone
    look()
    assert started == [1]
    lock = win._lock()
    look()
    lock.close()
    assert started == [1]


@pytest.fixture
def tasks(home, monkeypatch):
    """Windows' task list, as a set of names; nothing on this computer is changed."""
    have, asked = set(), []

    def fake(*a, admin=False):
        what, name = a[0], a[2]
        if what in ("/create", "/delete"):
            asked.append((what, name, admin))
            if admin and fake.no:
                return False
            (have.add if what == "/create" else have.discard)(name)
        return what in ("/create", "/delete") or name in have
    fake.no, fake.have, fake.asked = False, have, asked
    monkeypatch.setattr(win, "protect", lambda p: None)  # Windows only
    monkeypatch.setattr(win, "schtasks", fake)
    monkeypatch.setattr(win, "_sid", lambda: "S-1-5-21-1")
    monkeypatch.setattr(win, "_until", lambda what, s: what())
    monkeypatch.setattr(win, "_lock", lambda: open(home / "lock", "a+b"))  # LARIS is not running
    monkeypatch.setattr(win, "live", lambda: home)
    monkeypatch.setattr(win, "autostart", lambda on: fake.asked.append(("autostart", on)))
    win.RUN.mkdir()
    win.ENV.write_text("A='1'\n")
    return fake


def test_the_owner_chooses_when_it_starts(tasks, capsys):
    assert win.startup() == "signin" and win.main(["startup", "boot"]) == 0 and win.startup() == "boot"
    assert ("/create", win.EARLY, True) in tasks.asked
    win.main(["startup", "off"])
    assert win.startup() == "off" and win.settings()["AUTOSTART"] == "off" and win.EARLY not in tasks.have
    win.main(["startup", "signin"])
    assert win.startup() == "signin" and "AUTOSTART" not in win.settings()
    tasks.no = True
    capsys.readouterr()
    assert win.main(["startup", "boot"]) == 1 and "nothing was changed" in capsys.readouterr().out and win.startup() == "signin"


@windows
def test_the_tasks_windows_gets(home, monkeypatch):
    import xml.etree.ElementTree as X
    monkeypatch.setattr(win, "HOME", home / "a & b")
    monkeypatch.setattr(win, "live", lambda: home / "a & b" / "versions" / "2026.0.4")
    q = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    for early in (False, True):
        t = X.fromstring(win.task_xml(early, "S-1-5-21-1").replace('encoding="UTF-16"', ""))
        get = lambda p, t=t: (t.find(f".//t:{p}", q) if t.find(f".//t:{p}", q) is not None else None)  # noqa: E731
        assert get("Interval").text == "PT5M" and get("ExecutionTimeLimit").text == "PT0S" and get("MultipleInstancesPolicy").text == "IgnoreNew"
        assert get("RunLevel").text == "LeastPrivilege" and get("LogonType").text == ("S4U" if early else "InteractiveToken") and (get("BootTrigger") is not None) == early
        assert get("Arguments").text.endswith('serve --watch"' if early else "serve --watch") and "a & b" in get("Arguments").text
        assert (get("SecurityDescriptor") is not None) == early
        assert get("Command").text.lower().endswith("cmd.exe" if early else "pythonw.exe")


def test_docker_ends_a_laris_that_hangs(tmp_path):
    sys.path.insert(0, str(ENT.parent / "scripts"))
    import healthy
    s, seen = "", []
    for alive in [False] * 5 + [True] + [False] * 4:
        s, stuck = healthy.judge(s, "7-100", alive)
        seen.append(stuck)
    assert seen == [False] * 9 + [True]
    assert healthy.judge(s, "7-200", False) == ("7-200 0 1", False)  # another start
    for n, cmd in (("1", b"docker-init\0--\0python\0-m\0uvicorn\0src.app:app"), ("7", b"python\0-m\0uvicorn\0src.app:app"), ("90", b"python\0scripts/healthy.py")):
        (tmp_path / n).mkdir()
        (tmp_path / n / "cmdline").write_bytes(cmd)
        (tmp_path / n / "stat").write_text(f"{n} (py thon) S " + " ".join(str(i) for i in range(4, 40)))
    assert healthy.laris(tmp_path) == (7, "22")


def test_the_ai_services_of_the_owner(home, monkeypatch, capsys):
    (home / ".env").write_text("AI_SERVICES_KEYS='old='\n", encoding="utf-8")
    calls, reply = [], [(True, "Mine is number 1.\nSAVE=bmV3PT0=")]
    monkeypatch.setattr(win, "protect", lambda p: None)
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    monkeypatch.setattr(win, "running", lambda: True)
    monkeypatch.setattr(win, "cmd_restart", lambda a=None: calls.append("restart"))
    monkeypatch.setattr(win, "script", lambda *a, env=None, **k: calls.append((a, env, win.os.environ.get("LARIS_VALUE"))) or reply[-1])
    monkeypatch.setenv("LARIS_VALUE", "top-secret")
    assert win.main(["ai", "add", "My AI", "--url", "http://localhost:11434/v1", "--text", "small"]) == 0
    out = capsys.readouterr().out
    assert "Mine is number 1." in out and "SAVE" not in out and "secret" not in out and win.settings()["AI_SERVICES_KEYS"] == "bmV3PT0="
    assert calls == [(("scripts/ai.py", "add", "My AI", "--url", "http://localhost:11434/v1", "--text", "small"), {"AI_SERVICES_KEYS": "old="}, "top-secret"), "restart"]
    assert win.main(["ai", "own", "key-2"]) == 0 and calls[-2][0] == ("scripts/ai.py", "own") and calls[-2][2] == "key-2"
    reply.append((False, "ERROR: it refused the key"))
    assert win.main(["ai", "change", "Mine", "--off"]) == 1 and calls[-1] != "restart" and "refused the key" in capsys.readouterr().out


def test_devices_go_to_their_script(home, monkeypatch):
    calls = []
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    monkeypatch.setattr(win, "script", lambda *a, **k: calls.append(a) or ("off" not in a, ""))
    assert win.main(["devices"]) == win.main(["devices", "approve", "3fa9c1d2", "--business", "Kedai Ali"]) == 0 and win.main(["devices", "off"]) == 1
    assert [c[1:] for c in calls] == [(), ("approve", "3fa9c1d2", "--business", "Kedai Ali"), ("off",)] and {c[0] for c in calls} == {"scripts/devices.py"}


def test_telegram_and_whatsapp_of_the_owner(home, monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    monkeypatch.setattr(win, "script", lambda *a, **k: calls.append((a, win.os.environ.get("LARIS_VALUE"), win.os.environ.get("LARIS_VALUE2"))) or ("off" not in a, ""))
    monkeypatch.setenv("LARIS_VALUE", "one-secret"), monkeypatch.setenv("LARIS_VALUE2", "two-secret")
    assert win.main(["chats"]) == 0 and calls[-1][0] == ("scripts/chats.py",)
    assert win.main(["chats", "telegram"]) == 0 and calls[-1][:2] == (("scripts/chats.py", "telegram"), "one-secret")
    assert win.main(["chats", "whatsapp", "--number", "12345", "--business", "Kedai Ali", "--json"]) == 0
    assert calls[-1] == (("scripts/chats.py", "whatsapp", "--number", "12345", "--business", "Kedai Ali", "--json"), "one-secret", "two-secret")
    assert win.main(["chats", "telegram", "off"]) == 1 and "secret" not in capsys.readouterr().out
    assert win.main(["chats", "telegram", "off", "--bot", "ali_bot"]) == 1 and calls[-1][0] == ("scripts/chats.py", "telegram", "off", "--bot", "ali_bot")
    # making one waits for a person, so what it says is shown as it comes, and no token is asked for
    monkeypatch.setattr(win, "python", lambda *a: [win.sys.executable, "-c", f"print('OPEN', {a!r})"])
    monkeypatch.setattr(win, "live", lambda: home)
    monkeypatch.setattr(win, "app_env", lambda env: None)
    assert win.main(["chats", "telegram", "new"]) == 0 and "OPEN ('scripts/chats.py', 'telegram', 'new')" in capsys.readouterr().out


def test_limits_are_saved_and_kept_by_windows(home, monkeypatch, capsys):
    (home / ".env").write_text("LIMIT_MEMORY='4'\n", encoding="utf-8")
    calls, reply = [], ["Saved.\nSET LIMIT_CORES=2\nSET LIMIT_MEMORY="]
    monkeypatch.setattr(win, "protect", lambda p: None)
    monkeypatch.setattr(win, "assert_installed", lambda: None)
    monkeypatch.setattr(win, "running", lambda: True)
    monkeypatch.setattr(win, "database", contextlib.nullcontext)
    monkeypatch.setattr(win, "cmd_restart", lambda a=None: calls.append("restart"))
    monkeypatch.setattr(win, "script", lambda *a, **k: calls.append((a, win.os.environ.get("LARIS_VALUE"))) or (reply[-1][:5] != "ERROR", reply[-1]))
    assert win.main(["limits", "--cores", "2", "--memory", "0"]) == 0
    assert calls == [(("scripts/limits.py", "--cores", "2", "--memory", "0"), None), "restart"] and capsys.readouterr().out.strip() == "Saved."
    assert win.settings()["LIMIT_CORES"] == "2" and "LIMIT_MEMORY" not in win.settings()
    reply.append("ERROR: no")
    monkeypatch.setenv("LARIS_VALUE", "https://hooks.test/secret")
    assert win.main(["limits", "tell", "hook"]) == 1 and calls[-1] == (("scripts/limits.py", "tell", "hook"), "https://hooks.test/secret")


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_windows_holds_a_program_to_its_limits():
    child = """import ctypes, sys; from src import watch
a = watch.windows_job(); m, s = ctypes.c_size_t(), ctypes.c_size_t(); k = ctypes.windll.kernel32; k.GetCurrentProcess.restype = ctypes.c_void_p
k.GetProcessAffinityMask(ctypes.c_void_p(k.GetCurrentProcess()), ctypes.byref(m), ctypes.byref(s))
try: x = bytearray(1200 << 20); got = 'got it'
except MemoryError: got = 'refused'
print(bin(m.value).count('1'), got, a[0] > 0, 5 << 20 < a[1] < 1 << 30)"""
    code = f"import subprocess, sys; sys.path.insert(0, 'enterprise'); import win; assert win.box_in(1, 1); subprocess.run([sys.executable, '-c', {child!r}])"
    r = subprocess.run([sys.executable, "-c", code], cwd=Path(win.__file__).parent.parent, env={**os.environ, "PYTHONPATH": "."}, capture_output=True, text=True)
    assert r.stdout.split() == ["1", "refused", "True", "True"], r.stdout + r.stderr


def test_every_command_in_the_support_guides_exists():
    """The samples and tables of web/src/help/support.ts against both tools: the Windows one by its parser, the Linux one by its list."""
    import re
    root = Path(__file__).resolve().parent.parent
    ts = (root / "web/src/help/support.ts").read_text(encoding="utf-8").replace("\\n", "\n").replace("\\\\", "\\")
    linux = set(re.findall(r"(?:^|;;)\s*([a-z-]+)\)", (root / "enterprise/laris.sh").read_text(encoding="utf-8").partition('case "$c" in')[2], re.M))
    subs = {c for a in win.parser()._actions if a.dest == "command" or getattr(a, "choices", None) for c in (a.choices or ())}
    used = set(re.findall(r"(?:^|['\n]|sudo )laris ([a-z-]+)(?= [-a-zA-Z0-9]|['\n])", ts[ts.index("art('enterprise-choose'"):]))
    assert len(used) > 20 and used - subs <= {"security", "help"} and used - linux <= {"help"}, (used - subs, used - linux)
