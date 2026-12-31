"""enterprise/laris.ps1: the parts that need no Docker. The Docker parts run in CI (.github/workflows/enterprise.yml)."""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ENT = Path(__file__).resolve().parent.parent / "enterprise"
SHELLS = [s for s in ("powershell", "pwsh") if shutil.which(s)]  # Windows PowerShell 5.1 and PowerShell 7, whichever this machine has
pytestmark = pytest.mark.skipif(not SHELLS, reason="needs PowerShell")


@pytest.fixture(params=SHELLS or [None])
def run(request, tmp_path):
    root = tmp_path / "LARIS Enterprise"  # a space in the path, as in a real install
    (root / "enterprise").mkdir(parents=True)
    shutil.copy(ENT / "laris.ps1", root / "enterprise")
    (root / "VERSION").write_text("2.0.0\n")

    def go(script, check=True, **env):
        p = subprocess.run([request.param, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                            f"$env:LARIS_PS_SOURCE_ONLY='1'; . '{root / 'enterprise' / 'laris.ps1'}'; {script}"],
                           capture_output=True, text=True, cwd=root, env={**os.environ, **env}, stdin=subprocess.DEVNULL)
        if check:
            assert p.returncode == 0 and not p.stderr, p.stderr + p.stdout
        return p
    go.root = root
    return go


def test_settings_roundtrip_with_awkward_values(run):
    web = json.dumps({"apiKey": "AIza-x", "projectId": "a"})
    run("Set-Setting WEB $env:V; Set-Setting SECRET_KEY 'a b=c$d'; Set-Setting SCHEDULER 1; Set-Setting SCHEDULER 0", V=web)
    raw = (run.root / ".env").read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw  # Docker Compose reads this file on Linux too
    assert raw.decode() == f"WEB='{web}'\nSECRET_KEY='a b=c$d'\nSCHEDULER='0'\n"
    assert run("Get-Setting WEB").stdout.strip() == web
    run("Remove-Setting SCHEDULER")
    assert "SCHEDULER" not in (run.root / ".env").read_text() and run("Get-Setting SECRET_KEY").stdout.strip() == "a b=c$d"


def test_the_settings_file_is_private(run):
    run("Set-Setting A 1")
    if os.name == "nt":
        acl = subprocess.run(["icacls", str(run.root / ".env")], capture_output=True, text=True).stdout
        others = ("Users:", "Everyone:", "Authenticated Users:", "(I)")  # any group that holds other people, or anything inherited
        assert "Administrators:(F)" in acl and not [o for o in others if o in acl], acl
    else:
        assert (run.root / ".env").stat().st_mode & 0o777 == 0o600


def test_a_secret_that_exists_is_never_replaced(run):
    # continuing an install that stopped halfway: a new database password would lock LARIS out of its own database
    assert run("Set-SecretOnce POSTGRES_PASSWORD one; Set-SecretOnce POSTGRES_PASSWORD two; Get-Setting POSTGRES_PASSWORD").stdout.strip() == "one"
    a, b = run("New-Secret; New-Secret").stdout.split()
    assert re.fullmatch("[0-9a-f]{48}", a) and a != b


def test_bad_names_and_values_are_refused(run):
    for bad in ("Set-Setting lower x", "Set-Setting NAME \"it's\"", "Assert-Domain 'https://x.example'", "Assert-Domain 'a b'"):
        assert run(bad, check=False).returncode != 0, bad
    run("Assert-Domain 'laris.yourcompany.com'")


def test_config_never_shows_secrets(run):
    out = run("Set-Setting POSTGRES_PASSWORD hunter2hunter2; Set-Setting APP_PUBLIC_URL 'https://x.example'; Invoke-Config; $A1='get'; $A2='POSTGRES_PASSWORD'; Invoke-Config").stdout
    assert "hunter2" not in out and "APP_PUBLIC_URL = https://x.example" in out and "POSTGRES_PASSWORD = (set, hidden)" in out


def test_replacing_the_code_removes_old_files_and_keeps_the_customers_own(run):
    r = run.root
    for f, t in {"src/old.py": "x", "src/keep.py": "old", "enterprise/license_public.key": "K", ".env": "A='1'\n", "backups/laris-1.sql.gz": "d"}.items():
        (r / f).parent.mkdir(exist_ok=True)
        (r / f).write_text(t)
    new = r.parent / "new"
    for f, t in {"src/keep.py": "new", "src/sub/a.py": "a", "enterprise/laris.ps1": "# new", "VERSION": "2.0.1"}.items():
        (new / f).parent.mkdir(parents=True, exist_ok=True)
        (new / f).write_text(t)
    run(f"Set-Code '{new}'")
    assert not (r / "src/old.py").exists() and (r / "src/keep.py").read_text() == "new" and (r / "src/sub/a.py").exists()
    assert (r / "enterprise/license_public.key").read_text() == "K" and (r / "VERSION").read_text() == "2.0.1"
    assert (r / ".env").exists() and (r / "backups/laris-1.sql.gz").exists()


def test_a_kept_version_can_be_unpacked_again(run):
    (run.root / "src").mkdir()
    (run.root / "src/a.py").write_text("one")
    out = run("Set-Location $Root; Save-Previous 'dump'; $t = Expand-Tar \"$Prev/source.tar.gz\" 0; Get-Content \"$t/src/a.py\"; Remove-Item $t -Recurse").stdout
    assert out.strip().endswith("one") and (run.root / ".previous/version").read_text() == "2.0.0"


def test_uninstall_needs_the_word(run):
    (run.root / ".env").write_text("A='1'\n")
    for extra in ("", "$Yes=$true;"):
        p = run(f"{extra} Invoke-Uninstall", check=False)
        assert p.returncode != 0 and "ConfirmWord" in p.stderr + p.stdout and (run.root / ".env").exists()


def test_the_windows_tool_has_every_command_of_the_linux_one():
    names = lambda s: set(re.findall(r"^\s+'?([a-z-]+)'?\s*(?:\)| \{)", s, re.M))  # noqa: E731
    sh = (ENT / "laris.sh").read_text(encoding="utf8")
    linux = set(re.findall(r"(?:^\s+|;; )([a-z-]+)\) cmd_", sh[sh.index("main() {"):], re.M)) | {"version"}
    ps = (ENT / "laris.ps1").read_text(encoding="utf8")
    windows = names(ps[ps.index("switch ($Command)"):])
    assert len(linux) >= 17 and linux - {"setup", "move", "menu", "watch", "aitools", "mcp", "channel"} <= windows, linux - windows  # AI control is not in the Docker edition yet; it updates from files, so it has no channels; on Windows: Setup.exe asks for the folder, the window is the menu, and Docker Desktop looks after LARIS


def test_scripts_are_plain_ascii():
    # Windows PowerShell 5.1 reads a file without a BOM in the local code page, so any other character would come out wrong
    for f in [ENT / "laris.ps1", *(ENT / "windows").glob("*.ps1")]:
        f.read_text(encoding="ascii")


def test_what_runs_inside_a_container_gets_its_words_whole_and_no_input(run):
    fake = "function Get-Box($s) { \"box-$s\" }; function docker { Write-Host ($args -join '|') };"
    out = run(fake + "Box db psql -U laris -Atc 'select 1'; [void](BoxOk app -e PW python x.py 'Kedai & Sons' --email a@b.c); [void](BoxOk db sh -c 'set -o pipefail; a | b -v X=1 -q')").stdout
    assert out.split("\n")[:3] == ["exec|box-db|psql|-U|laris|-Atc|select 1", "exec|-e|PW|box-app|python|x.py|Kedai & Sons|--email|a@b.c", "exec|box-db|sh|-c|set -o pipefail; a | b -v X=1 -q"]
    src = (ENT / "laris.ps1").read_text()
    assert "exec -T" not in src


def test_alpha_beta_rc_and_final_come_in_that_order(run):
    line = "'2.0.0', '2026.0.0.ALPHA', '2026.0.0.BETA', '2026.0.0.RC', '2026.0.0', '2026.0.1.ALPHA'"
    assert run(f"$l = {line}; 1..5 | ForEach-Object {{ (Get-Rank $l[$_]) -gt (Get-Rank $l[$_ - 1]) }}").stdout.split() == ["True"] * 5
    same = [(ENT / f).read_text(encoding="utf-8").replace("\r", "").partition("function Get-Rank")[2].partition("\n}\n")[0] for f in ("laris.ps1", "windows/open.ps1")]
    assert same[0] and same[0] == same[1]


@pytest.mark.skipif(os.name != "nt", reason="Windows only")
def test_the_laris_command_is_put_on_the_path_and_taken_off(run):
    import winreg
    key, mine = r"Software\LARIS-test-path-ps", r"%USERPROFILE%\bin;C:\Tools"

    def seen():
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, "Path")
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as k:
            winreg.SetValueEx(k, "Path", 0, winreg.REG_EXPAND_SZ, mine)
        assert "True" in run(f"$EnvKey = '{key}'; Set-OnPath $true; Set-OnPath $true; Test-OnPath").stdout
        assert seen() == (rf"{mine};{run.root}\bin", winreg.REG_EXPAND_SZ)
        assert subprocess.run([str(run.root / "bin" / "laris.cmd"), "version"], capture_output=True, text=True).stdout.strip() == "2.0.0"
        run(f"$EnvKey = '{key}'; Set-OnPath $false")
        assert seen()[0] == mine and not (run.root / "bin").exists()
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


def test_reach_it_from_anywhere(run):
    run("Set-Setting APP_PUBLIC_URL http://127.0.0.1:5000")
    fake = ("function Invoke-Apply { \"applied $(Get-Setting 'COMPOSE_PROFILES')\" }; function Test-Url($u) { \"tried $u\" | Out-Host; $true }; function DcQuiet { \"dc $args\" | Out-Host; $true }; "
            "function Box { if ($args -contains 'take') { 'kedai-ali.laris.test'; 'tunnel-token' } else { 'ok' } }; ")
    out = run(fake + "$A1 = 'kedai-ali'; Invoke-Anywhere").stdout
    assert "https://kedai-ali.laris.test" in out and "applied anywhere" in out and "tunnel-token" not in out
    env = (run.root / ".env").read_text()
    assert "ANYWHERE='kedai-ali.laris.test'" in env and "TUNNEL_TOKEN='tunnel-token'" in env and "APP_PUBLIC_URL='https://kedai-ali.laris.test'" in env
    assert "Turn that off first" in run(fake + "$A1 = 'shop.example.com'; try { Invoke-Domain } catch { $_.Exception.Message }").stdout
    assert "Off." in run(fake + "$A1 = 'off'; Invoke-Anywhere").stdout
    assert (run.root / ".env").read_text() == "APP_PUBLIC_URL='http://127.0.0.1:5000'\n"
    assert "taken" in run(fake + "function Box { 'ERROR: That address is taken.' }; $A1 = 'taken'; try { Invoke-Anywhere } catch { $_.Exception.Message }").stdout
    assert "ANYWHERE" not in (run.root / ".env").read_text()


def test_a_home_page_of_your_own(run):
    shutil.copytree(ENT / "site", run.root / "enterprise" / "site")
    run("Set-Setting A 1")
    fake = "function Invoke-Apply { }; function DcOk { $true }; function Box { '<info><name>Kedai</name>'; '</info>' }; "
    run(fake + "$A1 = 'on'; $A2 = ''; Invoke-Site")
    env = (run.root / ".env").read_text()
    assert "SITE_DIR='/site'" in env and "SITE_FOLDER='./site'" in env and "Kedai" in (run.root / "site" / "info.xml").read_text() and (run.root / "site" / "index.html").exists()
    run(fake + "$A1 = 'php'; $A2 = 'on'; Invoke-Site; $A1 = 'off'; $A2 = ''; Invoke-Site")
    assert (run.root / ".env").read_text() == "A='1'\nSITE_PHP='php-cgi'\n"


def test_the_ai_services_of_the_owner(run):
    fake = """function Assert-Installed {}; function Get-Box($s) { "box-$s" }; function Invoke-Apply { 'applied' }; $global:LASTEXITCODE = 0
function docker { [IO.File]::AppendAllText('calls.txt', "$($args -join '|') [$env:LARIS_VALUE] [$env:AI_SERVICES_KEYS]`n"); if ($env:BAD) { 'ERROR: it refused the key'; $global:LASTEXITCODE = 1 } else { 'Mine is number 1.'; if ($args -contains 'add') { 'SAVE=bmV3PT0=' } } }
Set-Location $Root; [Environment]::CurrentDirectory = $Root; Set-Setting AI_SERVICES_KEYS 'old='; """
    p = run(fake + "$A1='add'; $A2='My AI'; $Url='http://localhost:11434/v1'; $Text='small'; $Limit='9'; Invoke-Ai", LARIS_VALUE="top-secret")
    assert p.stdout.split("\n")[0].strip() == "Mine is number 1." and "applied" in p.stdout and "SAVE" not in p.stdout and "secret" not in p.stdout
    call = (run.root / "calls.txt").read_text().strip()
    assert call == "exec|-e|AI_SERVICES_KEYS|-e|LARIS_VALUE|box-app|python|scripts/ai.py|add|My AI|--url|http://localhost:11434/v1|--text|small|--limit|9 [top-secret] [old=]"
    assert "AI_SERVICES_KEYS='bmV3PT0='" in (run.root / ".env").read_text()
    p = run(fake + "$A1='change'; $A2='X'; $Off=$true; Invoke-Ai; \"exit $Exit\"", BAD="1")
    assert "refused the key" in p.stdout and "exit 1" in p.stdout and "applied" not in p.stdout and "AI_SERVICES_KEYS='old='" in (run.root / ".env").read_text()


def test_devices_go_to_their_script(run):
    fake = """function Assert-Installed {}; function Get-Box($s) { "box-$s" }; $global:LASTEXITCODE = 0
function docker { [IO.File]::AppendAllText('calls.txt', "$($args -join '|')`n"); if ($env:BAD) { $global:LASTEXITCODE = 1 } }
Set-Location $Root; [Environment]::CurrentDirectory = $Root; """
    run(fake + "$A1='approve'; $A2='3fa9c1d2'; $Business='Kedai Ali'; Invoke-Devices")
    assert (run.root / "calls.txt").read_text().strip() == "exec|box-app|python|scripts/devices.py|approve|3fa9c1d2|--business|Kedai Ali"
    assert "exit 1" in run(fake + "$A1='off'; Invoke-Devices; \"exit $Exit\"", BAD="1").stdout


def test_telegram_and_whatsapp_of_the_owner(run):
    fake = """function Assert-Installed {}; function Get-Box($s) { "box-$s" }; $global:LASTEXITCODE = 0
function docker { [IO.File]::AppendAllText('calls.txt', "$($args -join '|') [$env:LARIS_VALUE] [$env:LARIS_VALUE2]`n"); if ($env:BAD) { 'ERROR: refused'; $global:LASTEXITCODE = 1 } else { 'done' } }
Set-Location $Root; [Environment]::CurrentDirectory = $Root; """
    p = run(fake + "$A1='whatsapp'; $Number='12345'; $Business='Kedai Ali'; Invoke-Chats; \"left [$env:LARIS_VALUE$env:LARIS_VALUE2]\"", LARIS_VALUE="one-secret", LARIS_VALUE2="two")
    assert "done" in p.stdout and "left []" in p.stdout and "secret" not in p.stdout
    assert (run.root / "calls.txt").read_text().strip() == "exec|-e|LARIS_VALUE|-e|LARIS_VALUE2|box-app|python|scripts/chats.py|whatsapp|--number|12345|--business|Kedai Ali [one-secret] [two]"
    p = run(fake + "$A1='telegram'; $A2='off'; Invoke-Chats; \"exit $Exit\"", BAD="1")
    assert "refused" in p.stdout and "exit 1" in p.stdout


def test_limits_go_into_the_settings_and_docker_takes_them_up(run):
    fake = """function Assert-Installed {}; function Get-Box($s) { "box-$s" }; function Invoke-Apply { 'applied' }; $global:LASTEXITCODE = 0
function docker { [IO.File]::AppendAllText('calls.txt', "$($args -join '|') [$env:LARIS_VALUE]`n"); if ($env:BAD) { 'ERROR: no'; $global:LASTEXITCODE = 1 } elseif ($args -contains '--cores') { 'Saved.'; 'SET CPU_SET=0-1'; 'SET APP_MEM=' } else { 'shown' } }
Set-Location $Root; [Environment]::CurrentDirectory = $Root; Set-Setting APP_MEM '2g'; """
    p = run(fake + "$Cores='2'; $Memory='0'; $At=@('80'); Invoke-Limits")
    assert p.stdout.split() == ["Saved.", "applied"]
    env = (run.root / ".env").read_text()
    assert "CPU_SET='0-1'" in env and "APP_MEM" not in env
    assert (run.root / "calls.txt").read_text().strip() == "exec|-e|LARIS_VALUE|box-app|python|scripts/limits.py|--cores|2|--memory|0|--at|80 []"
    p = run(fake + "$A1='tell'; $A2='hook'; Invoke-Limits; \"exit $Exit\"", BAD="1", LARIS_VALUE="https://x.test/secret")
    assert "ERROR: no" in p.stdout and "exit 1" in p.stdout and "applied" not in p.stdout and "tell|hook [https://x.test/secret]" in (run.root / "calls.txt").read_text()
