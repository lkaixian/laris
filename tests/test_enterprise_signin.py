"""Signing in with a LARIS account from the setup: the Windows tool, the Docker tool and the Linux tool against the same small website (what src/api/installer.py answers)."""
import json
import shutil
import sys
import threading
from pathlib import Path

import pytest
import signin_site
from signin_site import ME
from test_enterprise_ps1 import SHELLS, run  # noqa: F401
from test_enterprise_sh import BASH, box, sh  # noqa: F401
from test_enterprise_win import home, wb, win, windows  # noqa: F401

@pytest.fixture
def site():
    s = signin_site.site()
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()


# ---- Windows without Docker
@windows
def test_windows_keeps_the_answer_and_tells_the_window(home, site, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(win.time, "sleep", lambda s: None)
    monkeypatch.setattr(win.webbrowser, "open", lambda u: pytest.fail("the window opens the browser itself"))
    assert win.main(["signin", "--json", "--site", site.base]) in (0, None)
    out = capsys.readouterr().out
    assert f"OPEN {site.base}/#/installer?code=BCDF-GHJK" in out and "LARIS1" not in out
    told = json.loads(next(x for x in out.splitlines() if x.startswith("SIGNED "))[7:])
    assert told["found"] is True and told["email"] == ME["email"] and "key" not in told
    assert win.account()["key"] == ME["key"] and site.asked[-1][1] == {"device": "secret"}


@windows
def test_windows_an_installed_laris_takes_the_licence_at_once(home, site, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(win.time, "sleep", lambda s: None)
    used = []
    monkeypatch.setattr(win, "use_licence", lambda key, owner="": used.append(key))
    win.DONE.write_text("x")
    win.main(["signin", "--json", "--site", site.base])
    assert used == [ME["key"]]
    site.answers[:] = [ME | {"key": None, "plan": None, "seats": None, "until": None}]
    win.main(["signin", "--json", "--site", site.base])
    assert used == [ME["key"]] and "No licence key found for siti@example.com" in capsys.readouterr().out and not win.account()


@windows
def test_windows_refused_late_and_a_strange_address(home, site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(win.time, "sleep", lambda s: None)
    for answer, words in (("refused", "pressed No"), ("gone", "in time")):
        site.answers[:] = [{"state": answer}]
        with pytest.raises(wb.Problem, match=words):
            win.signin(site.base, False)
    for bad in ("http://laris.example", "https://x.example/path", "file:///c:/x"):
        with pytest.raises(wb.Problem, match="https://"):
            win.signin(bad, False)
    site.code = "bad"
    with pytest.raises(wb.Problem, match="not ours"):
        win.signin(site.base, False)


# ---- Windows with Docker
@pytest.mark.skipif(not SHELLS, reason="needs PowerShell")
def test_docker_keeps_the_answer_and_tells_the_window(run, site):  # noqa: F811
    p = run(f"$Json = $true; Invoke-Signin '{site.base}'; (Get-Account).name -ceq \"Siti $([char]0x660E)\"; (Get-Account).key")
    lines = p.stdout.splitlines()
    told = json.loads(next(x for x in lines if x.startswith("SIGNED "))[7:])
    assert told["found"] is True and told["seats"] == 50 and lines[-2:] == ["True", ME["key"]]
    assert f"OPEN {site.base}/#/installer?code=BCDF-GHJK" in lines and "LARIS1" not in "".join(lines[:-1])


@pytest.mark.skipif(not SHELLS, reason="needs PowerShell")
def test_docker_refused_and_no_key(run, site):  # noqa: F811
    site.answers[:] = [{"state": "refused"}]
    p = run(f"$Json = $true; Invoke-Signin '{site.base}'", check=False)
    assert p.returncode and "pressed No" in p.stdout + p.stderr
    site.answers[:] = [ME | {"key": None}]
    p = run(f"$Json = $true; [IO.File]::WriteAllText($DoneFile, 'x'); Invoke-Signin '{site.base}'; Test-Path $AccountFile")
    assert "No licence key found for siti@example.com" in p.stdout and p.stdout.split()[-1] == "False"


# ---- Linux
def _curl():
    return BASH is not None and shutil.which("curl") is not None


@pytest.mark.skipif(not _curl(), reason="needs bash and curl")
def test_linux_keeps_the_answer(box, site):  # noqa: F811
    p = sh(box, f"unset DISPLAY WAYLAND_DISPLAY; cmd_signin {site.base}; signed email; signed business; signed key")
    assert f"{site.base}/#/installer?code=BCDF-GHJK" in p.stdout and "Licence found: Enterprise, 50 people, until 2028-01-03" in p.stdout
    assert p.stdout.splitlines()[-3:] == [ME["email"], ME["business"], ME["key"]]
    if sys.platform != "win32":
        assert oct((box / ".env.account").stat().st_mode & 0o777) == "0o600"


@pytest.mark.skipif(not _curl(), reason="needs bash and curl")
def test_linux_refused_and_a_strange_address(box, site):  # noqa: F811
    site.answers[:] = [{"state": "refused"}]
    assert "pressed No" in sh(box, f"cmd_signin {site.base}", check=False).stderr
    assert "https://" in sh(box, "cmd_signin http://laris.example", check=False).stderr
    site.code = "x$(id)"
    p = sh(box, f"cmd_signin {site.base}", check=False)
    assert p.returncode and "not ours" in p.stderr and not (box / ".env.account").exists()


def test_the_kept_answer_never_reaches_git_or_an_image():
    root = Path(__file__).resolve().parent.parent
    assert all(".env.*" in (root / f).read_text().split() for f in (".gitignore", ".dockerignore"))
