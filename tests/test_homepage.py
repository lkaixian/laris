"""src/homepage.py: a business's own home page on its own server."""
import os
import shutil
import stat
import sys

import pytest

from src import homepage
from support.fixtures import env, pg_url  # noqa: F401

FAKE = """import os, sys
sys.stdout.reconfigure(newline="")
body = sys.stdin.buffer.read().decode()
ini = open(os.path.join(os.environ["PHP_INI_SCAN_DIR"].strip(os.pathsep), "laris.ini"), encoding="utf-8").read()
name = os.path.basename(os.environ["SCRIPT_FILENAME"])
if name == "bad.php":
    print("Fatal", end="")
elif name == "go.php":
    sys.stdout.write("Status: 303 See Other\\r\\nLocation: /site/\\r\\nSet-Cookie: a=1\\r\\nSet-Cookie: b=2\\r\\nX-Other: no\\r\\nContent-Security-Policy: none\\r\\n\\r\\n")
else:
    sys.stdout.write("Content-Type: text/html; charset=UTF-8\\r\\n\\r\\n" + "|".join([os.environ["REQUEST_METHOD"], os.environ["QUERY_STRING"], body, str("SECRET_KEY" in os.environ), str("DATABASE_URL" in os.environ), str("open_basedir" in ini)]))
"""


@pytest.fixture
def site(env, tmp_path, monkeypatch):
    d = tmp_path / "my site"
    shutil.copytree(homepage.Path(__file__).resolve().parent.parent / "enterprise" / "site", d)
    (tmp_path / "secret.txt").write_text("no")
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.setenv("SITE_DIR", str(d))
    monkeypatch.setenv("SECRET_KEY", "x")
    monkeypatch.delenv("SITE_PHP", raising=False)
    env.d = d
    return env


@pytest.fixture
def php(site, tmp_path, monkeypatch):
    (tmp_path / "fake.py").write_text(FAKE)
    exe = tmp_path / ("php-cgi.cmd" if os.name == "nt" else "php-cgi")
    exe.write_text(f'@"{sys.executable}" "{tmp_path / "fake.py"}"\n' if os.name == "nt" else f'#!/bin/sh\nexec "{sys.executable}" "{tmp_path / "fake.py"}"\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("SITE_PHP", str(exe))
    for n in "page", "bad", "go":
        (site.d / f"{n}.php").write_text("<?php secret source")
    return site


def test_the_pages_are_served_and_sealed_off(site):
    c = site.c
    r = c.get("/site/")
    assert r.status_code == 200 and "Staff sign-in" in r.text and r.headers["content-type"].startswith("text/html")
    csp = r.headers["content-security-policy"]
    assert csp.startswith("sandbox ") and "allow-same-origin" not in csp and r.headers["x-frame-options"] == "DENY"
    for f, kind in ("info.xml", "application/xml"), ("page.js", "text/javascript; charset=utf-8"), ("style.css", "text/css; charset=utf-8"):
        r = c.get(f"/site/{f}")
        assert r.status_code == 200 and r.headers["content-type"] == kind and r.headers["access-control-allow-origin"] == "*" and "sandbox" in r.headers["content-security-policy"], f
    assert c.get("/site", follow_redirects=False).headers["location"] == "/site/"
    (site.d / "menu").mkdir()
    (site.d / "menu" / "index.html").write_text("menu")
    assert c.get("/site/menu", follow_redirects=False).headers["location"] == "/site/menu/"
    assert c.get("/site/menu/").text == "menu" and c.post("/site/menu/").status_code == 405
    assert "sandbox" not in c.get("/health").headers["content-security-policy"]


def test_only_known_files_inside_the_folder(site):
    (site.d / ".env").write_text("no")
    (site.d / "notes.bak").write_text("no")
    (site.d / "page.php").write_text("<?php secret source")  # php is off: never shown as text
    for bad in (".env", "notes.bak", "page.php", "%2e%2e/secret.txt", "..%2fsecret.txt", "..%5csecret.txt", "info.xml::$DATA", "nothing.html", "x%00.html", "C:/Windows/win.ini"):
        r = site.c.get(f"/site/{bad}")
        assert r.status_code == 404 and "secret" not in r.text, bad
    if os.name != "nt":
        (site.d / "link.txt").symlink_to(site.d.parent / "secret.txt")
        assert site.c.get("/site/link.txt").status_code == 404


def test_it_is_for_an_own_server_that_turned_it_on(site, monkeypatch):
    monkeypatch.delenv("SIGNUP_OFF")
    assert site.c.get("/site/").status_code == 404
    monkeypatch.setenv("SIGNUP_OFF", "1")
    monkeypatch.delenv("SITE_DIR")
    assert site.c.get("/site/").status_code == 404


def test_php_pages_run_without_our_secrets(php):
    c = php.c
    r = c.post("/site/page.php?a=1", content="name=Ali", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 200 and r.text == "POST|a=1|name=Ali|False|False|True"
    assert "sandbox" in r.headers["content-security-policy"]
    r = c.get("/site/go.php", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/site/" and r.headers.get_list("set-cookie") == ["a=1", "b=2"]
    assert "x-other" not in r.headers and "sandbox" in r.headers["content-security-policy"]
    assert c.get("/site/bad.php").status_code == 502
    for q in "-s", "%2ds", "+-s", "-d+open_basedir":
        assert c.get(f"/site/page.php?{q}").status_code == 400, q
    assert c.post("/site/page.php", content=b"x" * 1_000_001).status_code == 413


@pytest.mark.skipif(not shutil.which("php-cgi"), reason="needs a real php-cgi")
def test_a_real_php_cannot_leave_its_folder(site, monkeypatch):
    monkeypatch.setenv("SITE_PHP", shutil.which("php-cgi"))
    out = (site.d.parent / "secret.txt").as_posix()
    (site.d / "index.php").write_text(f"""<?php session_start(); header('X-A: b'); echo 'hello ', $_POST['n'] ?? 'nobody', '|', @file_get_contents('{out}') === false ? 'shut' : 'OPEN', '|',
        function_exists('exec') || function_exists('proc_open') ? 'RUNS' : 'none', '|', trim(file_get_contents(__DIR__ . '/style.css')) ? 'own' : 'x', '|', getenv('SECRET_KEY') ? 'LEAK' : 'clean';""")
    for r in site.c.get("/site/"), site.c.get("/site/?a=1"):
        assert r.text == "hello nobody|shut|none|own|clean", r.text
    assert site.c.post("/site/index.php", data={"n": "Ali"}).text.startswith("hello Ali|shut")
