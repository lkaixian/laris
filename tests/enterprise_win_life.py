"""The whole life of LARIS-Enterprise.exe on a real Windows, with nothing installed beforehand. Used by .github/workflows/enterprise.yml only: it installs for the
current user, uses ports 80, 443, 5000 and 9000, and DELETES the LARIS it installed.
  python tests/enterprise_win_life.py <LARIS-Enterprise-2026.0.11.ALPHA.exe> <LARIS-Enterprise-2026.0.11.BETA.exe> <folder for the test key>"""
import ctypes
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import issue_license  # noqa: E402
import release  # noqa: E402
from src import license as lic  # noqa: E402

if os.environ.get("GITHUB_ACTIONS") != "true":
    sys.exit("only for a throwaway CI machine: it deletes a LARIS installation")
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
EXE, EXE2, FX = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve()
USUAL = Path(os.environ["LOCALAPPDATA"]) / "LARIS Enterprise"
HOME = Path(os.environ["SystemDrive"] + "\\") / "Shop data" / "LARIS Enterprise"  # the whole life runs in a folder the person chose
API, PW = "http://127.0.0.1:5000", "a-Long-unusual-passphrase-42"
QUIET = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
T0 = time.time()


def must(what, ok, seen=""):
    if not ok:
        raise SystemExit(f"WRONG: {what} {seen}")
    print(f"ok  {time.time() - T0:4.0f}s  {what}")


def ver():
    return (HOME / "current").read_text().strip()


def laris(*a, env=None, version=None, good=True):
    v = HOME / "versions" / (version or ver())
    print("---", "laris", *a)
    r = subprocess.run([v / "runtime" / "python.exe", "-X", "utf8", v / "enterprise" / "win.py", *map(str, a)], env={**os.environ, **(env or {})}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", timeout=900)
    print(r.stdout.rstrip())
    if good is not None:
        must(f"{a[0]} {'succeeds' if good else 'is refused'}", (r.returncode == 0) == good)
    return r.stdout


def call(path, body=None, token="", method=None):
    q = urllib.request.Request(API + path, None if body is None else json.dumps(body).encode(), method=method, headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(q, timeout=60) as r:
        return json.load(r)


def sign_in(user, pw):
    try:
        return call("/api/login", {"username": user, "password": pw}).get("token")
    except urllib.error.HTTPError:
        return None


def status():
    return json.loads(laris("status", "--json").strip().splitlines()[-1])


def ready():
    try:
        return urllib.request.urlopen(API + "/ready", timeout=4).status == 200
    except OSError:
        return False


def until(f, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        if x := f():
            return x
        time.sleep(0.5)
    return None


def setting(k):
    return re.search(rf"(?m)^{k}='(.*)'$", (HOME / ".env").read_text(encoding="utf-8"))[1]


def sql(q):
    env = {**os.environ, "PGPASSWORD": setting("POSTGRES_PASSWORD"), "PGCLIENTENCODING": "UTF8"}
    # the query goes in by stdin: psql reads its command line in the old Windows code page, which has no Chinese or Cyrillic
    return subprocess.run([HOME / "versions" / ver() / "pgsql/bin/psql.exe", "-h", "127.0.0.1", "-p", setting("LARIS_DB_PORT"), "-U", "laris", "-d", "laris", "-XAt", "-v", "ON_ERROR_STOP=1"], input=q, env=env, capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


def procs(text):
    """Process ids of what LARIS runs with `text` on its command line."""
    q = f"Get-CimInstance Win32_Process | Where-Object {{ $_.Name -like 'python*' -and $_.CommandLine -like '*win.py*{text}' }} | ForEach-Object ProcessId"
    return subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, text=True).stdout.split()


def window():
    return ctypes.windll.user32.FindWindowW(None, "LARIS Enterprise")


def close_window():
    ctypes.windll.user32.PostMessageW(window(), 0x10, 0, 0)
    return until(lambda: not window(), 20)


def press_install(shot):
    """The one page of Setup: which folder. Finds its Install button and presses it."""
    u = ctypes.windll.user32
    form = until(lambda: (w := u.FindWindowW("TWizardForm", None)) and u.IsWindowVisible(w) and w, 60)
    must("Setup asks where LARIS goes", form)
    time.sleep(2)
    picture(shot)
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def look(w, _):
        t = ctypes.create_unicode_buffer(100)
        u.GetWindowTextW(ctypes.c_void_p(w), t, 100)
        if u.IsWindowVisible(ctypes.c_void_p(w)) and t.value.replace("&", "").strip(" >") in ("Install", "Next"):
            found.append(w)
        return True
    u.EnumChildWindows(ctypes.c_void_p(form), look, None)
    must("it has one button to go on", len(found) == 1, found)
    u.PostMessageW(ctypes.c_void_p(found[0]), 0xBD11, 0, 0)


def picture(name):
    subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -A System.Windows.Forms, System.Drawing; $b = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $i = New-Object Drawing.Bitmap $b.Width, $b.Height; "
                    f"[Drawing.Graphics]::FromImage($i).CopyFromScreen(0, 0, 0, 0, $i.Size); $i.Save('{name}')"])


def task(name):
    return subprocess.run(["schtasks", "/query", "/tn", name], capture_output=True).returncode == 0


def autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            return winreg.QueryValueEx(k, "LARIS Enterprise")[0]
    except FileNotFoundError:
        return ""


def main():
    FX.mkdir(parents=True, exist_ok=True)
    public = issue_license.keygen(FX / "vendor.pem")
    private = issue_license.load_private(FX / "vendor.pem")
    licence = lic.sign(private, "owner@ci.example.test", "enterprise", 10, 30, "CI")

    # ---- the one file
    full = FX / "full"
    full.mkdir()
    (full / "photo.jpg").write_text("not ours")
    for wrong, why in (full, "a folder with other files"), (Path(os.environ["USERPROFILE"]) / "OneDrive" / "LARIS", "a folder that is synced"):
        r = subprocess.run([EXE, *QUIET, f"/DIR={wrong}"], timeout=120)
        must(f"{why} is refused", r.returncode and not (wrong / "current").exists())
    p = subprocess.Popen([EXE, f"/DIR={HOME}", f"/LOG={FX / 'setup.log'}"])  # as with a double click and the folder typed in
    press_install("setup-folder.png")
    p.wait(180)
    must("a double click unpacks LARIS and opens its window", until(window, 60))
    must("the window closes", close_window())
    must("nothing runs before setup", not ready() and not (HOME / ".env").exists())
    t = time.time()
    subprocess.run([EXE], timeout=60)
    must(f"the second double click opens the window without unpacking ({time.time() - t:.1f}s)", until(window, 60) and time.time() - t < 25)
    close_window()
    must("it is in the Start menu", (Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/LARIS Enterprise.lnk").exists())

    # ---- setup
    checks = json.loads(laris("check", "--json").strip().splitlines()[-1])
    must("this computer passes", not [c for c in checks if c["level"] == "FAIL"])
    shop, boss = "Kedai \u660e & Sons 100%", "Aminah O'Neil"
    names = {"LARIS_BUSINESS": shop, "LARIS_OWNER_NAME": boss, "LARIS_OWNER_PASSWORD": PW, "LARIS_LICENCE_KEY": licence}
    first = ["install", "--offline", "--public-key", public, "--owner-user", "ciowner", "--owner-email", "owner@ci.example.test"]
    out = laris(*first, env=names)
    must("the password is not in the output", PW not in out)
    must("setup puts the licence in by itself", "Your licence is in use already" in out and licence not in out and until(ready, 90))
    laris(*first, env=names, good=False)
    tok = sign_in("ciowner", PW)
    must("the owner can sign in", tok)
    got = call("/api/license", token=tok)
    must("the Enterprise key is active", got["status"] == "active" and got["plan"] == "enterprise")
    subprocess.run([sys.executable, str(ROOT / "tests" / "enterprise_2fa.py"), API, "ciowner"], env={**os.environ, "PW": PW}, check=True)
    try:
        call("/api/me", token=tok)
        must("switching two-step on signs every other device out", False)
    except urllib.error.HTTPError as err:
        must("switching two-step on signs every other device out", err.code == 401)
    must("the tool lists the device that waits, and lets any device in again", "waiting" in laris("devices") and "any device may sign in" in laris("devices", "off"))
    tok = sign_in("ciowner", PW)
    who = status()["whose"]
    must("it says whose LARIS this is", who["business"] == shop and who["owner"] == boss and who["email"] == "owner@ci.example.test" and licence.endswith(who["key"]))
    must("the same key goes in from here too", "Enterprise licence of owner@ci.example.test" in laris("licence", env={"LARIS_VALUE": licence}) and until(ready, 90))
    must("the shop builder is in this build", len(call("/api/shop", token=tok)["designs"]) >= 7)
    look = {"font": "classic", "corners": "square", "products": "list", "header": "centre"}
    call("/api/settings/shop-page", {"slug": "ci-shop", "show_logo": False, "colors": None, "blocks": [], "look": look, "tagline": "Signs since 1998"}, tok, "PUT")
    call("/api/settings/shop", {"enabled": True}, tok, "PUT")
    must("the public shop page shows what the owner made", "Signs since 1998" in json.dumps(call("/api/public/shop/ci-shop")))
    must("the business name arrived in its own alphabet", sql("select coalesce(display_name, name) from tenants") == shop)
    must("letters of other alphabets change case in the database", sql("select lower('\u00c9\u0416')") == "\u00e9\u0436")
    must("times are UTC, as on Linux", sql("show timezone") == "UTC")
    must("it starts when you sign in", "serve" in autostart() and task("LARIS Enterprise"))

    # ---- it looks after itself
    def ps(code):
        return subprocess.run(["powershell", "-NoProfile", "-Command", code], capture_output=True, text=True).stdout.strip()
    laris("stop")
    must("stopped by the owner, nothing brings it back", not task("LARIS Enterprise") and autostart() == "" and not until(ready, 8))
    laris("start", env={"LARIS_BEAT": "1"})
    app = procs(" app")
    ps("Add-Type -Name N -Namespace W -MemberDefinition '[DllImport(\"ntdll.dll\")] public static extern int NtSuspendProcess(System.IntPtr h);'; " + f"[W.N]::NtSuspendProcess((Get-Process -Id {app[0]}).Handle)")
    must("LARIS hangs", not ready())
    must("a LARIS that hangs is started again", until(lambda: ready() and procs(" app") != app, 150))
    must("and the overview says so", "did not answer any more" in laris("overview"))
    for p in procs(" serve"):
        subprocess.run(["taskkill", "/F", "/PID", str(p)], capture_output=True)
    must("without its keeper LARIS ends too", until(lambda: not ready(), 60))
    subprocess.run(["schtasks", "/run", "/tn", "LARIS Enterprise"])
    must("and the task brings it back", until(ready, 120))
    for p in procs(" serve*"):  # the task runs it as serve --watch
        subprocess.run(["taskkill", "/F", "/PID", str(p)], capture_output=True)
    subprocess.run(["schtasks", "/delete", "/tn", "LARIS Enterprise", "/f"])  # as after an update from a version that did not have it
    must("ended, with nothing to bring it back", until(lambda: not ready(), 60) and not task("LARIS Enterprise"))
    subprocess.Popen(autostart())
    must("signing in starts LARIS, and that puts a missing task back", until(lambda: ready() and task("LARIS Enterprise"), 120))
    laris("startup", "boot")
    must("it can start with the computer", task("LARIS Enterprise with the computer") and "with the computer" in laris("startup") and until(ready, 120))
    must("and then does not belong to the person who is signed in", ps("(Get-CimInstance Win32_Process -Filter \"Name='cmd.exe'\" | Where-Object CommandLine -like '*serve --watch*').SessionId") == "0")
    laris("stop")
    must("stopped by the owner, that task leaves it off", subprocess.run(["schtasks", "/run", "/tn", "LARIS Enterprise with the computer"]).returncode == 0 and not until(ready, 12))
    laris("start")
    laris("startup", "signin")
    must("and back again", not task("LARIS Enterprise with the computer") and until(ready, 120))
    try:
        call("/api/signup", {"business_name": "Stranger Shop", "owner_name": "Stranger Person", "email": "stranger@example.com", "password": PW, "trade_template": "made_to_order"})
        must("a stranger cannot make a business here", False)
    except urllib.error.HTTPError as e:
        must("a stranger cannot make a business here", e.code == 403)
    net = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    for port in "5000", setting("LARIS_DB_PORT"):
        at = set(re.findall(rf"TCP\s+(\S+):{port}\s+\S+\s+LISTENING", net))
        must(f"port {port} answers this computer only", at == {"127.0.0.1"}, at)
    for p in ".", "versions", ".env", "backups", "backup-config", "pgdata", "logs":
        who = subprocess.run(["icacls", HOME / p], capture_output=True, text=True).stdout
        must(f"{p} is private", not re.search(r"BUILTIN\\Users|Everyone|Authenticated Users", who), who)

    # ---- the health check, support files, text recognition
    must("the health check reaches the database and the licence", "[PASS] business separation" in laris("doctor"))
    laris("doctor", "--bundle")
    log = next(HOME.glob("laris-diagnostics-*-log.txt")).read_text(encoding="utf-8")
    must("the support files hold no secret", list(HOME.glob("laris-diagnostics-*.zip")) and not [k for k in ("SECRET_KEY", "POSTGRES_PASSWORD", "LARIS_APP_PASSWORD") if setting(k) in log])
    v = HOME / "versions" / ver()
    code = ("import sys, io; sys.path.insert(0, '.'); from PIL import Image, ImageDraw, ImageFont; from src import ocr; i = Image.new('RGB', (900, 200), 'white');"
            "ImageDraw.Draw(i).text((40, 60), 'INVOICE 2026', fill='black', font=ImageFont.load_default(80)); b = io.BytesIO(); i.save(b, 'PNG'); print([x['text'] for x in ocr.ocr_image(b.getvalue())])")
    r = subprocess.run([v / "runtime/python.exe", "-X", "utf8", "-c", code], cwd=v, env={**os.environ, "TESS_DIR": str(v / "tesseract"), "TESSDATA_PREFIX": str(v / "tesseract/tessdata")}, capture_output=True, text=True)
    must("it reads text in a picture with its own Tesseract", "INVOICE" in r.stdout, r.stdout + r.stderr[-600:])

    # ---- settings, passwords
    laris("config", "set", "LOG_LEVEL", "DEBUG")
    must("a setting is saved", setting("LOG_LEVEL") == "DEBUG" and "SECRET_KEY = (set, hidden)" in laris("config", "list"))
    laris("config", "unset", "LOG_LEVEL")
    laris("reset-owner", env={"LARIS_USER": boss, "LARIS_SIGNIN": "boss", "LARIS_NEW_PASSWORD": PW + "-new"})
    must("the new password works and the old one does not", sign_in("boss", PW + "-new") and not sign_in("ciowner", PW))

    # ---- it recovers by itself
    app = procs(" app")
    subprocess.run(["taskkill", "/f", "/pid", app[0]], capture_output=True)
    must("LARIS comes back after it crashed", until(lambda: ready() and procs(" app") not in ([], app), 90))
    for p in procs(" serve"):
        subprocess.run(["taskkill", "/f", "/pid", p], capture_output=True)
    must("nothing is left answering when its keeper is killed", until(lambda: not ready(), 40))
    laris("start")
    must("and it starts again on the same database", sign_in("boss", PW + "-new"))

    # ---- backup and restore
    laris("backup")
    dump = max(HOME.glob("backups/laris-2*.sql.gz"), key=lambda p: p.stat().st_mtime)
    sql("update users set username = 'changed' where username = 'boss'")
    laris("restore", dump, good=False)
    for name, data in ("cut.sql.gz", dump.read_bytes()[:-2000]), ("foreign.sql.gz", gzip.compress(gzip.decompress(dump.read_bytes()) + b"\\! echo hacked\n")), ("wrong.sql.gz", gzip.compress(gzip.decompress(dump.read_bytes()) + b"select no_such_thing;\n")):
        (FX / name).write_bytes(data)
        laris("restore", FX / name, "--confirm", "restore", good=False)
        must(f"{name}: the data is as it was, and LARIS runs", sign_in("changed", PW + "-new"))
    laris("restore", dump, "--confirm", "restore")
    must("the backup is back", sign_in("boss", PW + "-new") and not sign_in("changed", PW + "-new"))

    # ---- encrypted copies, on a storage server of our own
    store = FX / "store"
    (store / "shop").mkdir(parents=True)
    s3 = subprocess.Popen([v / "rclone.exe", "serve", "s3", "--addr", "127.0.0.1:9000", "--auth-key", "ciid,cisecretcisecret", str(store)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(3)
    off = {"OFFSITE_ENDPOINT": "http://127.0.0.1:9000", "OFFSITE_BUCKET": "shop", "OFFSITE_KEY_ID": "ciid", "OFFSITE_SECRET": "cisecretcisecret"}
    out = laris("offsite", "Shop bucket", env=off)
    must("the copy was sent and proven to restore", "restores." in laris("drill") and "Shop bucket gets a copy" in out and "cisecret" not in out)
    enc = next(store.rglob("laris-*.enc"))
    must("no readable copy left the computer", not list(store.rglob("*.gz")) and b"CREATE TABLE" not in enc.read_bytes())
    ssl = r"C:\Program Files\Git\usr\bin\openssl.exe"
    subprocess.run([ssl, "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-pass", f"file:{HOME / 'backup-config' / 'backup.key'}", "-in", enc, "-out", FX / "opened.gz"], check=True)
    must("a Linux server could open it", b"CREATE TABLE" in gzip.decompress((FX / "opened.gz").read_bytes()))
    # ---- a second place, on another disk, with its own times and contents
    usb = FX / "usb disk"
    usb.mkdir()
    laris("places", "add", "folder", "Shop USB", "--path", usb, "--what", "settings", "--at", "03:00,15:30", "--days", "mon,fri")
    laris("places", "change", "Shop USB", "--move", "first")
    laris("backup")
    seen = json.loads(laris("places", "--json").strip().splitlines()[-1])["places"]
    must("three places, in the owner's order, all with a copy", [p["name"] for p in seen] == ["Shop USB", "This computer", "Shop bucket"] and all(p["ok"] and p["copies"] for p in seen))
    must("a copy without photos restores as well", "restores." in laris("places", "test", "Shop USB"))
    laris("places", "get", "Shop USB")
    laris("restore", next(HOME.glob("backups/laris-from-folder*.sql.gz")), "--confirm", "restore")
    must("and LARIS runs on it", sign_in("boss", PW + "-new"))
    s3.terminate()
    s3.wait()
    must("one place that fails does not stop the others", "Shop bucket: failed" in laris("backup", good=False) and json.loads(laris("places", "--json").strip().splitlines()[-1])["places"][1]["ok"])
    laris("places", "remove", "Shop bucket")
    must("its keys are gone", "cisecret" not in (HOME / "backup-config" / "rclone.conf").read_text())
    laris("places", "remove", "Shop USB")

    # ---- an AI service on this computer, with a name and a key of its own
    ai = subprocess.Popen([sys.executable, Path(__file__).with_name("ai_stand_in.py"), "8901"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    at = "http://localhost:8901/v1"
    laris("ai", "add", "Office AI", "--url", at, "--text", "small", env={"LARIS_VALUE": "wrongwrong"}, good=False)
    out = laris("ai", "add", "Office AI", "--url", at, "--text", "small", "--photo", "eyes", "--voice", "none", "--limit", "50", env={"LARIS_VALUE": "cikeycikey"})
    must("the key is not shown", "cikey" not in out and "SAVE=" not in out)
    seen = json.loads(laris("ai", "--json").strip().splitlines()[-1])["services"]
    must("it is in the list with its limit", [(x["name"], x["limit"], x["has_key"]) for x in seen] == [("Office AI", 50, True)])
    must("and it answers", "messages: works (small)" in laris("ai", "test", "Office AI"))
    must("LARIS runs with it", sign_in("boss", PW + "-new"))
    laris("ai", "remove", "Office AI")
    ai.terminate()

    # ---- Telegram and WhatsApp: only what needs neither of them
    must("neither is connected yet", laris("chats").count("not connected") == 2)
    must("a bad bot token is refused", "does not look like a bot token" in laris("chats", "telegram", env={"LARIS_VALUE": "nonsense"}, good=False))
    laris("chats", "whatsapp", "--number", "12ab", env={"LARIS_VALUE": "x", "LARIS_VALUE2": "y"}, good=False)
    laris("chats", "telegram", "off")

    # ---- limits, kept by Windows
    laris("limits", "--cores", "1", "--memory", "3", "--disk", "50", "--at", "80")
    must("LARIS runs within its limits", sign_in("boss", PW + "-new"))
    seen = {}

    def measured():
        seen.update(json.loads(laris("limits", "--json").strip().splitlines()[-1]))
        return seen["now"].get("cpu") is not None and seen["now"].get("memory")
    must("what it uses is measured, with its database", until(measured, 200), str(seen))
    must("the limits are kept", seen["limits"] == {"cores": 1, "memory": 3, "disk": 50, "at": 80} and seen["now"]["cpu"] <= 1.1 and 50 << 20 < seen["now"]["memory"] < 3 << 30, str(seen))
    laris("limits", "--cores", "999", good=False)
    laris("limits", "--cores", "0", "--memory", "0", "--disk", "0")
    must("and it runs without them", sign_in("boss", PW + "-new"))

    # ---- HTTPS
    laris("domain", "laris.localhost")
    seen = until(lambda: subprocess.run(["curl.exe", "-sk", "--noproxy", "*", "--resolve", "laris.localhost:443:127.0.0.1", "-o", "NUL", "-w", "%{http_code}", "https://laris.localhost/ready"], capture_output=True, text=True).stdout == "200", 60)
    must("HTTPS answers on its own address", seen, (HOME / "logs/https.log").read_text(encoding="utf-8")[-1500:] if not seen else "")
    laris("domain", "none")
    must("and is off again", not subprocess.run(["tasklist", "/fi", "imagename eq caddy.exe", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout.count("caddy.exe"))

    # ---- a home page of the business's own
    laris("site", "on")
    page = lambda x="": urllib.request.urlopen(f"{API}/site/{x}", timeout=20)  # noqa: E731
    must("the starter page is served, sealed off, with the business's name", "Staff sign-in" in page().read().decode() and page().headers["Content-Security-Policy"].startswith("sandbox") and "Kedai \u660e &amp; Sons" in page("info.xml").read().decode())
    must("and the bare address leads there", "data-home" in urllib.request.urlopen(API + "/", timeout=20).read().decode())
    php = shutil.which("php-cgi") or r"C:\tools\php\php-cgi.exe"
    laris("site", "php", ROOT, good=False)
    if Path(php).exists():
        laris("site", "php", php)
        (HOME / "site" / "try.php").write_text(f"<?php echo PHP_SAPI, '|', @file_get_contents('{(HOME / '.env').as_posix()}') === false ? 'shut' : 'OPEN', '|', getenv('SECRET_KEY') ? 'LEAK' : 'clean', '|', function_exists('exec') ? 'RUNS' : 'none';")
        got = page("try.php?a=1").read().decode()
        must("a PHP page runs, and reaches neither LARIS's passwords nor other programs", got == "cgi-fcgi|shut|clean|none", got)
        laris("site", "php", "off")
    else:
        print("??  no PHP on this computer: PHP pages were not tried")
    laris("site", "off")

    # ---- updates
    bad = FX / "LARIS-Enterprise-2026.0.11.BETA.exe"
    shutil.copy(EXE2, bad)
    laris("update", bad, good=False)  # no signature
    sig = json.dumps(release.sign_file(private, EXE2, "2026.0.11.BETA"))
    Path(f"{bad}.sig").write_text(sig)
    with open(bad, "ab") as f:
        f.write(b"x")
    must("a changed file is refused because of its signature", "REFUSED: the file does not match" in laris("update", bad, good=False) and ver() == "2026.0.11.ALPHA")
    r = subprocess.run([sys.executable, ROOT / "scripts/release.py", "sign", EXE2, "--key", FX / "vendor.pem"], capture_output=True, text=True)
    must("the vendor can sign the program", r.returncode == 0, r.stderr)
    # the laris command
    laris("path", "on")
    new = subprocess.run(["powershell", "-NoProfile", "-Command", "$env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + $env:Path; Set-Location C:\\; laris status"], capture_output=True, text=True).stdout
    must("laris works in any command window", "running" in new, new)

    # damage, and a repair from the file of the same version
    code = HOME / "versions" / ver()
    must("nothing is damaged", "as it should be" in laris("repair", "--check"))
    (code / "tesseract" / "tesseract.exe").unlink()
    app = next(f for f in (code / "src").iterdir() if f.stem.split(".")[0] == "app" and f.suffix in (".py", ".pyd"))  # compiled (.pyd) or, -Fast, source
    app.rename(app.with_suffix(".was"))  # LARIS runs and holds the compiled file: Windows lets it be renamed, not written to
    app.write_bytes(b"broken")
    lnk = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/LARIS Enterprise.lnk"
    lnk.unlink()
    must("it finds the damage", "2 damaged" in laris("repair", "--check"))
    (FX / "one.sig").write_text(json.dumps(release.sign_file(private, EXE, "2026.0.11.ALPHA")))
    laris("repair", EXE, "--sig", FX / "one.sig")
    must("it is repaired, runs, and the data is there", ready() and "as it should be" in laris("repair", "--check") and lnk.exists() and sql("select count(*) from users") != "0")
    must("Windows still knows one LARIS to uninstall", (HOME / "unins000.exe").exists() and not (HOME / "repair").exists())

    # over the internet: our site is this folder
    site = FX / "site" / "download" / "enterprise"
    site.mkdir(parents=True)
    shutil.copy(EXE2, site / EXE2.name)
    (site / "latest.json").write_text(json.dumps({"version": "2026.0.11.BETA", "files": [{"name": EXE2.name, "size": EXE2.stat().st_size, "sha256": release.digest(EXE2), "sig": json.loads(sig)}]}))
    web = subprocess.Popen([sys.executable, "-m", "http.server", "9100", "--bind", "127.0.0.1", "--directory", FX / "site"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    laris("config", "set", "LARIS_CLOUD_URL", "http://127.0.0.1:9100")
    must("it says that there is a newer version", "2026.0.11.BETA is out" in laris("update", "--check") and status()["newest"] == "2026.0.11.BETA" and ver() == "2026.0.11.ALPHA")
    must("the owner chooses the time, and it says whose clock that is", "clock of this computer" in laris("update", "--auto", "3:30") and status()["auto_at"] == "03:30")
    must("it can be told to update by itself", status()["auto"])
    laris("update", "--auto", "off")
    laris("update")
    web.terminate()
    laris("config", "unset", "LARIS_CLOUD_URL")
    must("the download is tidied away", not (HOME / "updates").exists())
    must("the update is installed, with the data", ver() == "2026.0.11.BETA" and sign_in("boss", PW + "-new") and "2026.0.11.BETA" in autostart())
    laris("update", EXE2, good=False)
    broken = HOME / "versions" / "2026.0.11"
    shutil.copytree(HOME / "versions" / "2026.0.11.BETA", broken)
    (broken / "VERSION").write_text("2026.0.11\n")
    (broken / "src" / "app.py").write_text("raise RuntimeError('broken on purpose')\n")
    w = (broken / "enterprise" / "win.py").read_text(encoding="utf-8")
    (broken / "enterprise" / "win.py").write_text(w.replace("start(420)", "start(25)"), encoding="utf-8")
    must("an update that does not start undoes itself", "runs version 2026.0.11.BETA as before" in laris("switch", version="2026.0.11", good=False) and ver() == "2026.0.11.BETA" and sign_in("boss", PW + "-new"))
    shutil.rmtree(broken)
    sql("update users set username = 'after' where username = 'boss'")
    laris("rollback", "--with-data")
    must("back on the old version with the old data", ver() == "2026.0.11.ALPHA" and sign_in("boss", PW + "-new"))
    laris("rollback", good=False)

    # ---- removing
    laris("uninstall", good=False)
    laris("uninstall", "--keep-data", "--confirm", "uninstall")
    must("nothing runs or starts by itself, the data is kept", not ready() and not autostart() and not procs("serve*") and (HOME / "pgdata" / "PG_VERSION").exists())
    r = subprocess.run(["cmd", "/c", HOME / "laris.cmd", "start"], capture_output=True, text=True)
    must("laris.cmd start brings everything back", r.returncode == 0 and sign_in("boss", PW + "-new"), r.stdout + r.stderr)
    laris("uninstall", "--confirm", "uninstall")
    last = next(Path.home().glob("laris-final-backup-*"))
    must("the database is gone and the last backup is there", not (HOME / "pgdata").exists() and not (HOME / ".env").exists() and (last / "laris.sql.gz").stat().st_size > 1000 and (last / "env").exists())
    laris(*first, env=names)
    laris("restore", last / "laris.sql.gz", "--confirm", "restore")
    must("a new installation takes the last backup", sign_in("boss", PW + "-new"))
    subprocess.run([HOME / "unins000.exe", *QUIET], timeout=300)
    must("Windows removes the program", until(lambda: not (HOME / "versions").exists(), 180))
    must("and keeps settings, data and backups", (HOME / ".env").exists() and (HOME / "pgdata" / "PG_VERSION").exists() and list(HOME.glob("backups/*.sql.gz")) and not ready() and not autostart())
    subprocess.run([EXE, *QUIET], timeout=600, check=True)
    laris("start")
    must("installing it again brings LARIS back", sign_in("boss", PW + "-new"))
    laris("uninstall", "--confirm", "uninstall")
    subprocess.run([HOME / "unins000.exe", *QUIET], timeout=300)
    forgotten = lambda: subprocess.run(["reg", "query", r"HKCU\Software\LARIS Enterprise"], capture_output=True).returncode != 0  # noqa: E731  the last thing its uninstaller does
    must("Windows removes the program again", until(lambda: not (HOME / "versions").exists() and forgotten(), 180))
    must("the backups and the home page are left", list(HOME.glob("backups/*.sql.gz")) and (HOME / "site" / "index.html").exists())
    print("    left:", sorted(p.name for p in HOME.iterdir()))
    subprocess.run([EXE, *QUIET, f"/DIR={HOME}", f"/LOG={FX / 'setup.log'}"], timeout=600, check=True)
    must("and LARIS can go into that folder again", (HOME / "versions" / "2026.0.11.ALPHA" / "unpacked").exists())
    subprocess.run([HOME / "unins000.exe", *QUIET], timeout=300)
    must("Windows removes the program once more", until(lambda: not (HOME / "versions").exists() and forgotten(), 180))
    subprocess.run([EXE, *QUIET], timeout=600, check=True)
    must("with nothing chosen, and nothing left from before, LARIS goes into your user folder", (USUAL / "versions" / "2026.0.11.ALPHA" / "unpacked").exists() and not (HOME / "versions").exists())
    print("ALL GOOD")


try:
    main()
except BaseException:
    picture("screen.png")
    if (FX / "setup.log").exists():
        print("======== setup.log\n" + (FX / "setup.log").read_text(encoding="utf-8", errors="replace")[-3000:])
    for f in sorted((HOME / "logs").glob("*.log")):
        print(f"======== {f.name}\n" + f.read_text(encoding="utf-8", errors="replace")[-5000:])
    raise
