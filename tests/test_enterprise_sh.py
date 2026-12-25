"""enterprise/laris.sh: the parts that need no Docker (settings file, version order, help). The Docker parts run in CI (.github/workflows/enterprise.yml)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

BASH = shutil.which("bash")
SRC = Path(__file__).resolve().parent.parent / "enterprise" / "laris.sh"
pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


@pytest.fixture
def box(tmp_path):
    (tmp_path / "enterprise").mkdir()
    shutil.copy(SRC, tmp_path / "enterprise" / "laris.sh")
    return tmp_path


def sh(box, script, check=True):
    p = subprocess.run([BASH, "-c", f'export LARIS_SH_SOURCE_ONLY=1; source "{(box / "enterprise" / "laris.sh").as_posix()}"; {script}'],
                       capture_output=True, text=True, cwd=box)
    if check:
        assert p.returncode == 0, p.stderr
    return p


def test_settings_roundtrip_with_awkward_values(box):
    web = json.dumps({"apiKey": "AIza-x", "authDomain": "a.firebaseapp.com", "projectId": "a"})
    sh(box, f"env_set FIREBASE_WEB_CONFIG '{web}'; env_set SECRET_KEY 'a b=c$d'; env_set SCHEDULER 1")
    assert sh(box, "env_get FIREBASE_WEB_CONFIG").stdout.strip() == web
    assert sh(box, "env_get SECRET_KEY").stdout.strip() == "a b=c$d"
    sh(box, "env_set SCHEDULER 0")
    assert (box / ".env").read_text().count("SCHEDULER=") == 1 and sh(box, "env_get SCHEDULER").stdout.strip() == "0"
    sh(box, "env_unset SCHEDULER")
    assert sh(box, "env_get SCHEDULER").stdout.strip() == "" and "SECRET_KEY" in (box / ".env").read_text()
    if hasattr(__import__("os"), "chmod") and __import__("os").name == "posix":
        assert oct((box / ".env").stat().st_mode & 0o777) == "0o600"  # readable by the owner only


def test_a_bad_name_or_a_quote_is_refused(box):
    assert sh(box, "env_set lower x", check=False).returncode != 0
    assert sh(box, "env_set NAME \"it's\"", check=False).returncode != 0


def test_config_list_and_get_never_show_secrets(box):
    sh(box, "env_set POSTGRES_PASSWORD hunter2hunter2; env_set APP_PUBLIC_URL https://x.example")
    out = sh(box, "cmd_config list").stdout
    assert "hunter2" not in out and "APP_PUBLIC_URL = https://x.example" in out and "POSTGRES_PASSWORD = (set, hidden)" in out
    assert "hunter2" not in sh(box, "cmd_config get POSTGRES_PASSWORD").stdout


def test_version_order(box):
    assert sh(box, "newer 2.0.9 2.0.10").stdout.strip() == "2.0.10"
    assert sh(box, "newer 2.1.0 2.0.10").stdout.strip() == "2.1.0"
    line = ["2.0.0", "2026.0.0.ALPHA", "2026.0.0.BETA", "2026.0.0.RC", "2026.0.0", "2026.0.1.ALPHA"]
    for a, b in zip(line, line[1:]):
        assert sh(box, f"newer {a} {b}; newer {b} {a}").stdout.split() == [b, b]


def test_help_lists_every_stage_of_the_life_of_an_install(box):
    out = sh(box, "cmd_help").stdout
    for word in ("install", "doctor", "update", "security", "rollback", "backup", "restore", "uninstall", "config", "domain"):
        assert word in out


def test_the_changelog_has_a_part_for_this_version():
    root = SRC.parent.parent
    version = (root / "VERSION").read_text(encoding="utf-8").split()[0]
    part = (root / "enterprise" / "CHANGELOG.md").read_text(encoding="utf-8").partition(f"\n## {version}\n")[2].partition("\n## ")[0]
    assert part.count("\n- ") and "\u2014" not in part


def test_the_laris_command_and_never_over_another_program(box):
    f = box / ".local" / "bin" / "laris"
    me = f'HOME="{box.as_posix()}"; path_file() {{ echo "{f.as_posix()}"; }}; '
    sh(box, me + "cmd_path on")
    assert "enterprise/laris.sh" in f.read_text() and f.read_text().startswith("#!/bin/sh\n")
    sh(box, me + "cmd_path off")
    assert not f.exists()
    f.write_text("mine")
    assert sh(box, me + "cmd_path on", check=False).returncode == 1 and f.read_text() == "mine"


def test_reach_it_from_anywhere(box):
    sh(box, "env_set APP_PUBLIC_URL http://127.0.0.1:5000")
    fake = """
apply() { echo "applied $(env_get COMPOSE_PROFILES)"; }; curl() { echo "curl $*" >&2; }; sleep() { :; }
dc() { echo "dc $*" >> calls; case "$*" in *" take "*) printf 'kedai-ali.laris.test\\r\\ntunnel-token\\r\\n' ;; *back) echo ok ;; esac; }
"""
    p = sh(box, fake + "cmd_anywhere kedai-ali")
    assert "https://kedai-ali.laris.test" in p.stdout and "applied anywhere" in p.stdout and "tunnel-token" not in p.stdout
    env = (box / ".env").read_text()
    assert "ANYWHERE='kedai-ali.laris.test'" in env and "TUNNEL_TOKEN='tunnel-token'" in env and "APP_PUBLIC_URL='https://kedai-ali.laris.test'" in env
    assert sh(box, fake + "cmd_domain shop.example.com", check=False).returncode != 0
    sh(box, fake + "cmd_anywhere off")
    calls = (box / "calls").read_text()
    assert calls.index("rm -sf anywhere") < calls.index("anywhere.py back")
    assert (box / ".env").read_text() == "APP_PUBLIC_URL='http://127.0.0.1:5000'\n"
    p = sh(box, fake + "dc() { echo 'ERROR: That address is taken.'; return 1; }; cmd_anywhere taken", check=False)
    assert p.returncode != 0 and "That address is taken." in p.stdout + p.stderr and "ANYWHERE" not in (box / ".env").read_text()


def test_a_home_page_of_your_own(box):
    shutil.copytree(SRC.parent / "site", box / "enterprise" / "site")
    sh(box, "env_set A 1")
    fake = "apply() { :; }; dc() { echo '<info><name>Kedai</name></info>'; }; "
    sh(box, fake + "cd " + f"'{box.as_posix()}'; cmd_site on")
    env = (box / ".env").read_text()
    assert "SITE_DIR='/site'" in env and "SITE_FOLDER='./site'" in env and "Kedai" in (box / "site" / "info.xml").read_text() and (box / "site" / "index.html").exists()
    sh(box, fake + f"cd '{box.as_posix()}'; cmd_site php on; cmd_site off")
    assert (box / ".env").read_text() == "A='1'\nSITE_PHP='php-cgi'\n"
    assert sh(box, fake + "cmd_site nonsense", check=False).returncode != 0
