"""enterprise/laris.sh: the parts that need no Docker (settings file, version order, help). The Docker parts run in CI (.github/workflows/enterprise.yml)."""
import json
import re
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
    p = subprocess.run([BASH, "-c", f'export LARIS_SH_SOURCE_ONLY=1; source "{(box / "enterprise" / "laris.sh").as_posix()}"; has_systemd() {{ false; }}; {script}'],  # the services of the computer under the test are left alone
                       capture_output=True, text=True, cwd=box)
    if check:
        assert p.returncode == 0, p.stderr
    return p


def test_a_server_set_up_before_we_moved_uses_the_new_address(box):
    sh(box, "env_set LARIS_CLOUD_URL https://laris.larmkx.com; main version")
    assert sh(box, "env_get LARIS_CLOUD_URL").stdout.strip() == "https://larisniaga.com"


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
    line = ["2.0.0", "2026.0.0.ALPHA", "2026.0.0.BETA", "2026.0.0.RC", "2026.0.0", "2026.0.1.ALPHA", "2026.0.9.ALPHA", "2026.0.10.ALPHA", "2026.0.11.ALPHA"]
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


FAKE = """
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; export HOME="$T/home"; mkdir -p "$HOME"
docker() { [ "$1" = volume ] && return 1; return 0; }; preflight() { :; }; fresh_dump() { echo backups/x.sql.gz; }; dc() { echo "$PWD dc $*" >> "$T/calls"; }; wait_ready() { [ ! -e "$ROOT/broken" ]; }
make() { mkdir -p "$1/enterprise" "$1/src" "$1/backups"; cp "$ROOT/enterprise/laris.sh" "$1/enterprise/"; echo "$2" > "$1/VERSION"; echo "$2" > "$1/src/code.py"; }
YES=1; path_file() { echo "$HOME/.local/bin/laris"; }
"""


def test_a_folder_with_something_else_in_it_is_never_used(box):
    sh(box, FAKE + 'mkdir -p "$T/empty"; good_folder "$T/empty"; good_folder "$T/new/deeper"; make "$T/half" 1.0.0; good_folder "$T/half"')
    for bad in ('mkdir "$T/x"; echo 1 > "$T/x/photo"; good_folder "$T/x"', 'make "$T/x" 1.0.0; echo > "$T/x/.env"; good_folder "$T/x"', "good_folder relative", "good_folder /opt/../etc", 'good_folder "/opt/my shop"', "good_folder /"):
        assert sh(box, FAKE + bad, check=False).returncode == 1, bad


def test_moving_takes_everything_and_the_old_folder_can_start_nothing(box):
    out = sh(box, FAKE + """
make "$T/old" 2026.0.4; make "$T/other" 1.0.0; use_root "$T/old"; env_set SECRET_KEY s3; echo dump > backups/a.sql.gz; cmd_path on >/dev/null
( cmd_move "$T/other" ) && exit 9; ( cmd_move "$T/old/inside" ) && exit 9; [ ! -e "$T/calls" ] || exit 9
cmd_move "$T/new/laris"
[ "$(cat "$T/new/laris/backups/a.sql.gz")" = dump ] && [ "$(env_get SECRET_KEY)" = s3 ] && [ "$ROOT" = "$T/new/laris" ] || exit 8
[ ! -e "$T/old/.env" ] && [ "$(cat "$T/old/.moved")" = "$T/new/laris" ] && grep -q "$T/new/laris" "$HOME/.local/bin/laris" || exit 7
sed "s#$T##" "$T/calls" """).stdout
    assert "/old dc stop" in out and "/new/laris dc up -d" in out


def test_a_move_that_fails_goes_back(box):
    p = sh(box, FAKE + """
make "$T/old" 2026.0.4; use_root "$T/old"; env_set A 1; wait_ready() { [ "$ROOT" = "$T/old" ]; }
if ( cmd_move "$T/new" ); then exit 9; fi; [ -f "$T/old/.env" ] && [ ! -e "$T/old/.moved" ] && tail -1 "$T/calls" | sed "s#$T##" """)
    assert "/old dc up -d" in p.stdout and "as before" in p.stdout


def test_an_update_replaces_the_program_and_nothing_else(box):
    sh(box, FAKE + """
make "$T/run" 2026.0.4; make "$T/new" 2026.0.5; echo > "$T/run/src/gone.py"; echo KEY > "$T/run/enterprise/license_public.key"; echo d > "$T/run/backups/a.sql.gz"; echo A=1 > "$T/run/.env"
copy_code "$T/new" "$T/run"
[ "$(cat "$T/run/src/code.py")" = 2026.0.5 ] && [ ! -e "$T/run/src/gone.py" ] && [ "$(cat "$T/run/enterprise/license_public.key")" = KEY ] && [ -f "$T/run/.env" ] && [ -f "$T/run/backups/a.sql.gz" ] && [ ! -e "$T/run/src.old" ]""")


def test_setup_knows_the_laris_that_is_here(box):
    p = sh(box, FAKE + """
make "$T/file" 2026.0.4; make "$T/here" 2026.0.4; echo A=1 > "$T/here/.env"; FOLDER="$T/here"; put_version() { echo "put $(cat "$1/VERSION") over $(version)"; }
use_root "$T/file"; cmd_setup; use_root "$T/file"; echo 2026.0.5 > VERSION; cmd_setup; use_root "$T/file"; echo 2026.0.3 > VERSION; ( cmd_setup ) || echo refused""")
    assert "same version" in p.stdout and "put 2026.0.5 over 2026.0.4" in p.stdout and "refused" in p.stdout and "newer than this file" in p.stderr


def test_an_update_takes_both_kinds_of_file(box):
    sh(box, FAKE + """
make "$T/run" 2026.0.4; make "$T/laris-2026.0.5" 2026.0.5; use_root "$T/run"; env_set A 1; put_version() { echo "$(cat "$1/VERSION")" >> "$T/put"; }
tar -czf "$T/a.tar.gz" -C "$T" laris-2026.0.5; echo {} > "$T/a.tar.gz.sig"
printf '#!/bin/bash\\nSKIP=4\\nexit\\n' > "$T/b.run"; cat "$T/a.tar.gz" >> "$T/b.run"; echo {} > "$T/b.run.sig"; echo nothing > "$T/c.run"; echo {} > "$T/c.run.sig"
( cmd_update "$T/a.tar.gz" ); ( cmd_update "$T/b.run" ); if ( cmd_update "$T/c.run" ); then exit 9; fi; [ "$(tr '\\n' ' ' < "$T/put")" = "2026.0.5 2026.0.5 " ]""")


def test_what_is_wrong_with_docker(box):
    """docker_state with a stand-in: engine version, compose version."""
    def state(engine, compose, more=""):
        return sh(box, f"""docker() {{ case "$*" in --version) echo "Docker version 1{more}" ;; version*) echo '{engine}'; [ -n '{engine}' ] ;; "compose version"*) echo '{compose}'; [ -n '{compose}' ] ;; esac; }}; docker_state""").stdout.strip()
    assert state("29.1.0", "2.40.3") == "ok" and state("24.0.7", "v2.20.0") == "ok" and state("30.0.0-rc.1", "5.0.0") == "ok"
    assert state("20.10.24", "2.40.3") == "old" and state("29.1.0", "2.3.3") == "old" and state("29.1.0", "") == "nocompose"
    assert state("", "2.40.3") in ("off", "denied") and state("5.4.0", "2.40.3", " podman") == "podman"


def test_docker_is_never_installed_without_a_yes(box):
    fake = 'docker_state() { echo missing; }; id() { echo 0; }; command() { [ "$2" = snap ] && return 1; builtin command "$@"; }; apt_docker() { echo INSTALLED; }; os_field() { [ "$1" = id ] && echo %s || echo noble; }; YES=1; '
    p = sh(box, fake % "ubuntu" + "need_docker", check=False)
    assert p.returncode == 1 and "INSTALLED" not in p.stdout and "--install-docker" in p.stderr
    p = sh(box, fake % "fedora" + "INSTALL_DOCKER=1; need_docker", check=False)
    assert p.returncode == 1 and "INSTALLED" not in p.stdout and "docs.docker.com" in p.stderr
    p = sh(box, fake % "ubuntu" + 'INSTALL_DOCKER=1; docker_state() { if [ -e done ]; then echo ok; else echo missing; fi; }; apt_docker() { echo "INSTALLED $*"; touch done; }; need_docker')
    assert "INSTALLED ubuntu noble" in p.stdout


def test_the_log_shows_only_the_levels_asked_for(box):
    sh(box, r"""env_set A 1; dc() { printf '%s\n' 'app-1  | 2026-12-25 INFO started' 'app-1  | 2026-12-25 ERROR broke' 'app-1  |   File "x.py", line 3' 'db-1   | 2026 UTC [1] LOG:  ready' 'caddy-1  | {"level":"warn","msg":"slow"}' 'app-1  | Traceback (most recent call last):' 'app-1  | 2026-12-25 INFO an ERROR in the text'; }
cmd_logs all --level error > e; cmd_logs --level warning,info > w
[ "$(sed 1d e | cut -c1-14 | tr '\n' ';')" = "app-1  | 2026-;app-1  |   Fil;app-1  | Trace;" ] && [ "$(sed 1d w | wc -l)" = 4 ] && ! ( cmd_logs --level loud )""")


def test_the_menu_names_only_commands_that_exist(box):
    text = SRC.read_text(encoding="utf-8")
    known = set(re.findall(r"(?:^\s+|;; )([a-z-]+)\) cmd_", text[text.index("main() {"):], re.M))
    menu = [x.split("|")[2] for x in sh(box, "printf '%s\\n' \"${MENU[@]}\"").stdout.splitlines()]
    assert len(menu) == len(set(menu)) and set(menu) <= known
    assert "status" in subprocess.run([BASH, str(box / "enterprise" / "laris.sh")], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout  # without a terminal: the help, never a question


ONLINE = r"""echo 2026.0.4.ALPHA > VERSION; env_set LARIS_CLOUD_URL https://site.example; printf 'the new version' > file; SUM=$(sha256sum file | cut -d' ' -f1); SIG='{"sig": "s"}'
dc() { printf '%s\n' 2026.0.5.ALPHA LARIS-Enterprise-2026.0.5.ALPHA-linux.run 15 "$SUM" "$SIG"; }
curl() { echo "$*" >> asked; while [ $# -gt 0 ]; do [ "$1" = -o ] && cp file "$2"; shift; done; }
date() { if [ "$1" = +%H:%M ]; then echo "${HOUR:-03}:15"; else command date "$@"; fi; }
eval "real_$(declare -f cmd_update)"; cmd_update() { if [ -n "${1:-}" ] && [ -f "$1" ]; then echo "INSTALL $1"; cat "$1.sig"; else real_cmd_update "$@"; fi; }; YES=1
"""


def test_backups_follow_the_clock_of_the_server(box):
    seen = "docker() { echo \"${LARIS_TZ:-}\"; }; timedatectl() { echo America/New_York; }; "
    assert sh(box, "touch .env; " + seen + "dc up").stdout.strip() == "America/New_York"
    assert sh(box, "env_set LARIS_TZ Asia/Tokyo; " + seen + "dc up").stdout.strip() == ""  # their own setting: docker compose reads it from .env


def test_an_update_over_the_internet(box):
    p = sh(box, ONLINE + "cmd_update --check; [ ! -e asked ]; tell_newer; cmd_update")
    assert "2026.0.5.ALPHA is out" in p.stdout + p.stderr and "INSTALL updates/LARIS-Enterprise-2026.0.5.ALPHA-linux.run" in p.stdout and '{"sig": "s"}' in p.stdout
    assert (box / "asked").read_text().strip().endswith("https://site.example/download/enterprise/LARIS-Enterprise-2026.0.5.ALPHA-linux.run")


def test_the_owner_chooses_the_channel(box):
    ask = ONLINE + 'dc() { echo "DC $*" >> dc.txt; printf \'%s\\n\' "${V:-2026.0.5.ALPHA}" LARIS-Enterprise-x-linux.run 15 "$SUM" "$SIG"; }; '
    p = sh(box, ask + "cmd_channel nightly; [ \"$(env_get CHANNEL)\" = nightly ]; V=2026.0.3.ALPHA cmd_channel release; [ -z \"$(env_get CHANNEL)\" ]")
    assert "2026.0.5.ALPHA is out" in p.stdout and "The newest release version is 2026.0.3.ALPHA, which is older" in p.stdout and "INSTALL" not in p.stdout
    first, second = (box / "dc.txt").read_text().splitlines()
    assert first.endswith("-linux.run nightly") and second.endswith("-linux.run release")
    assert sh(box, ask + "cmd_channel beta", check=False).returncode != 0


@pytest.mark.parametrize("change", ["SUM=0000", "SIG="])
def test_a_damaged_or_unsigned_download_is_not_installed(box, change):
    p = sh(box, ONLINE + change + "; cmd_update", check=False)
    assert p.returncode != 0 and "INSTALL" not in p.stdout and not list(box.glob("updates/*"))


def test_the_nightly_look_installs_only_when_the_owner_wants_it(box):
    out = lambda more: sh(box, ONLINE + more).stdout  # noqa: E731
    assert "INSTALL" not in out("cmd_update --night")
    assert "INSTALL" not in out("env_set AUTO_UPDATE 1; HOUR=14; cmd_update --night")
    assert "INSTALL" not in out("env_set AUTO_UPDATE 1; env_set UPDATE_AT 22:30; cmd_update --night")  # their own time, and it goes on past midnight
    assert "INSTALL" in out("env_set AUTO_UPDATE 1; env_set UPDATE_AT 22:30; HOUR=00; cmd_update --night; rm .update-tried; env_unset UPDATE_AT")
    assert "INSTALL" in out("env_set AUTO_UPDATE 1; cmd_update --night")
    assert "INSTALL" not in out("env_set AUTO_UPDATE 1; cmd_update --night")  # tried once
    assert out("env_unset LARIS_CLOUD_URL; dc() { echo ASKED; }; cmd_update --night").strip() == ""  # offline: nobody is contacted


def test_a_file_is_found_in_the_folder_the_person_is_in(box):
    (box / "Downloads").mkdir()
    (box / "Downloads" / "new file.run").write_text("x")
    script = f'cd "{(box / "Downloads").as_posix()}"; export LARIS_SH_SOURCE_ONLY=1; source "{(box / "enterprise" / "laris.sh").as_posix()}"; cmd_update() {{ printf "%s;" "$@"; }}; main update "new file.run" --force; main update other.run'
    out = subprocess.run([BASH, "-c", script], capture_output=True, text=True).stdout
    assert re.fullmatch(r"/?.*/Downloads/new file\.run;--force;other\.run;", out)


# ---------------------------------------------------------------- starting by itself
DOWN = """env_set A 1; busy() { false; }; dc() { case "$*" in "ps --status running --services") printf 'db\\nbackup\\n' ;; "up -d") echo UP ;; esac; }; """


def test_the_look_every_five_minutes_brings_back_what_is_gone(box):
    p = sh(box, DOWN + "cmd_watch")
    assert "UP" in p.stdout and "started again: app." in (box / ".restarts").read_text()
    assert "UP" not in sh(box, DOWN + "cmd_stop >/dev/null; cmd_watch").stdout  # stopped by the owner
    assert "UP" in sh(box, DOWN + "wait_ready() { true; }; cmd_start >/dev/null; cmd_watch").stdout
    assert "UP" not in sh(box, DOWN + "busy() { true; }; cmd_watch").stdout  # an update is at work
    assert "UP" not in sh(box, DOWN + "touch .setup; cmd_watch").stdout


def test_only_work_that_changes_something_counts_as_busy(box):
    for line, yes in (("1 bash /opt/laris/enterprise/laris.sh", False), ("1 bash /opt/laris/enterprise/laris.sh logs app", False), ("1 /bin/bash /opt/laris/enterprise/laris.sh watch", False),
                      ("1 bash /opt/laris/enterprise/laris.sh restore x.sql.gz", True), ("1 bash /opt/laris/enterprise/laris.sh update --night", True)):
        assert sh(box, f"pgrep() {{ echo '{line}'; }}; if busy; then echo YES; fi").stdout.strip() == ("YES" if yes else ""), line


def test_startup_says_what_is_missing(box):
    p = sh(box, 'env_set A 1; has_systemd() { true; }; systemctl() { echo disabled; }; mended() { :; }; WATCH=/nowhere/x; cmd_startup 2>&1')
    assert "does not start with this computer" in p.stdout and "startup on" in p.stdout

def test_the_ai_services_of_the_owner(box):
    fake = """
apply() { echo applied; }
dc() { echo "$* [$LARIS_VALUE] [$AI_SERVICES_KEYS]" >> calls; [ "${BAD:-}" ] && { echo "ERROR: it refused the key"; return 1; }; echo "Mine is number 1 in the list."; case "$*" in *" add "* | *" own"*) echo "SAVE=bmV3PT0=" ;; esac; }
env_set A 1; env_set AI_SERVICES_KEYS old=
"""
    p = sh(box, fake + "LARIS_VALUE=top-secret cmd_ai add 'My AI' --url http://localhost:11434/v1 --text small")
    assert "number 1" in p.stdout and "applied" in p.stdout and "SAVE" not in p.stdout and "secret" not in p.stdout
    assert "AI_SERVICES_KEYS='bmV3PT0='" in (box / ".env").read_text()
    [call] = (box / "calls").read_text().splitlines()
    assert call == "exec -T -e AI_SERVICES_KEYS -e LARIS_VALUE app python scripts/ai.py add My AI --url http://localhost:11434/v1 --text small [top-secret] [old=]"
    p = sh(box, fake + "cmd_ai own key-2; cmd_ai")
    assert p.stdout.count("applied") == 1 and "ai.py own [key-2]" in (box / "calls").read_text()
    p = sh(box, fake + "BAD=1 cmd_ai add X", check=False)
    assert p.returncode != 0 and "refused the key" in p.stdout and "applied" not in p.stdout and "AI_SERVICES_KEYS='old='" in (box / ".env").read_text()


def test_devices_go_to_their_script(box):
    sh(box, 'env_set A 1; dc() { echo "$*" >> calls; }\ncmd_devices; cmd_devices approve 3fa9c1d2 --business "Kedai Ali"')
    assert (box / "calls").read_text().splitlines() == ["exec -T app python scripts/devices.py", "exec -T app python scripts/devices.py approve 3fa9c1d2 --business Kedai Ali"]


def test_telegram_and_whatsapp_of_the_owner(box):
    fake = 'env_set A 1; dc() { echo "$* [$LARIS_VALUE] [$LARIS_VALUE2]" >> calls; echo done; }\n'
    p = sh(box, fake + "cmd_chats; LARIS_VALUE=one-secret cmd_chats telegram; LARIS_VALUE=a LARIS_VALUE2=b cmd_chats whatsapp --number 12345 --business 'Kedai Ali'; cmd_chats telegram off; cmd_chats telegram new --business 'Kedai Ali'")
    head = "exec -T -e LARIS_VALUE -e LARIS_VALUE2 app python scripts/chats.py"
    assert [x.replace(head, "").strip() for x in (box / "calls").read_text().splitlines()] == ["[] []", "telegram [one-secret] []", "whatsapp --number 12345 --business Kedai Ali [a] [b]", "telegram off [] []", "telegram new --business Kedai Ali [] []"]
    assert "secret" not in p.stdout


def test_limits_go_into_the_settings_and_docker_takes_them_up(box):
    fake = """
apply() { echo applied; }
dc() { echo "$* [$LARIS_VALUE]" >> calls; [ -z "${BAD:-}" ] || { echo "ERROR: no"; return 1; }; case "$*" in *--cores*) printf 'Saved.\\nSET CPU_SET=0-1\\nSET APP_MEM=\\n' ;; *) echo shown ;; esac; }
env_set A 1; env_set APP_MEM 2g
"""
    p = sh(box, fake + "cmd_limits --cores 2 --memory 0; cmd_limits; LARIS_VALUE=https://x.test/secret cmd_limits tell hook")
    assert p.stdout.split() == ["Saved.", "applied", "shown", "shown"]
    env = (box / ".env").read_text()
    assert "CPU_SET='0-1'" in env and "APP_MEM" not in env
    head = "exec -T -e LARIS_VALUE app python scripts/limits.py"
    assert [x.replace(head, "").strip() for x in (box / "calls").read_text().splitlines()] == ["--cores 2 --memory 0 []", "[]", "tell hook [https://x.test/secret]"]
    p = sh(box, fake + "BAD=1 cmd_limits --cores 99", check=False)
    assert p.returncode != 0 and "ERROR: no" in p.stdout and "applied" not in p.stdout


@pytest.mark.skipif(__import__("os").name == "nt", reason="the AI control of Windows is in tests/test_aitools.py and tests/enterprise_gui.ps1")
def test_ai_control_runs_on_the_server_itself(box):
    shutil.copy(SRC.parent / "aitools.py", box / "enterprise")
    shutil.copy(SRC.parent / "backups.py", box / "enterprise")
    (box / ".env").write_text("POSTGRES_PASSWORD='hunter2hunter2'\n")
    out = sh(box, "need_installed() { :; }; cmd_aitools aitools add Claude --may look").stdout
    key = re.search(r"lai_[\w-]+", out)[0]
    assert "restrict,command=" in out and f"LARIS_AI_KEY={key} bash {box}/enterprise/laris.sh mcp" in out  # over SSH that key opens AI control and nothing else
    kept = box / "backup-config" / "ai-tools" / "control.json"
    assert key not in kept.read_text() and oct(kept.stat().st_mode & 0o777) == "0o600" and oct(kept.parent.stat().st_mode & 0o777) == "0o700"
    sh(box, "need_installed() { :; }; cmd_aitools aitools on")
    ask = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    got = json.loads(sh(box, f"need_installed() {{ :; }}; export LARIS_AI_KEY={key}; cmd_aitools mcp <<<'{ask}'").stdout)
    assert {t["name"] for t in got["result"]["tools"]} >= {"health", "log"} and "restart" not in str(got["result"])
