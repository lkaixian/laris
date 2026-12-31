"""Public /download: the desktop client builds, read from the project's GitHub releases (cached 10 minutes), and /download/android: the Android test app,
put on this server by hand (mobile/release.sh), never from GitHub.
GitHub shows releases only while the repository is public. When it is private, what is on this server stays, and a new version is put here by hand (docs/deploy.md).
Only github.com addresses are ever linked. With no release yet, the page says so."""
import hashlib
import json
import logging
import os
import re
import time
import urllib.request
from html import escape
from pathlib import Path

from .own import own as own_server
from .sitepage import shell

log = logging.getLogger("laris")
DIR = Path(os.environ.get("DOWNLOAD_DIR", "/downloads"))  # a docker volume: the builds are served from here
MAX_FILE = 150 * 1024 * 1024
SAFE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
API = "https://api.github.com/repos/lkaixian/laris/releases?per_page=30"
_cache: tuple[float, list] = (0.0, [])


def releases() -> list:
    global _cache
    if time.time() - _cache[0] < 600:
        return _cache[1]
    try:
        req = urllib.request.Request(API, headers={"User-Agent": "laris-site", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=4) as r:
            data = json.load(r)
        _cache = (time.time(), data if isinstance(data, list) else [])
    except Exception:  # offline or rate limited: keep the last answer, and try again in a minute
        _cache = (time.time() - 540, _cache[1])
    return _cache[1]


def manifest() -> dict | None:
    try:
        return json.loads((DIR / "latest.json").read_text())
    except (OSError, ValueError):
        return None


def file_path(name: str) -> Path | None:
    """Only a file named in the manifest, never a path the visitor made up."""
    m = manifest()
    if m and SAFE.match(name) and any(f["name"] == name for f in m.get("files", [])) and (DIR / name).is_file():
        return DIR / name
    return None


def android() -> dict | None:
    """The Android test app on this server: {version, name, size, sha256}. Its own folder, because sync() clears old files next to the desktop builds."""
    try:
        m = json.loads((DIR / "android" / "latest.json").read_text())
        return m if SAFE.match(m["name"]) and m["name"].endswith(".apk") and (DIR / "android" / m["name"]).is_file() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def android_url(m: dict) -> str:
    return f"/download/android/{m['name']}?v={m['sha256'][:12]}"


def enterprise(list_: str = "latest.json") -> dict | None:
    """The LARIS Enterprise setup files on this server: {version, files: [{name, size, sha256}]}. Put there by hand, like the Android app.
    nightly.json, the same for the nightly channel: a version goes there first, and into latest.json, with the same files, once it has held up."""
    try:
        m = json.loads((DIR / "enterprise" / list_).read_text())
        files = [f for f in m["files"] if SAFE.match(f["name"]) and f["name"].endswith((".exe", ".run")) and (DIR / "enterprise" / f["name"]).is_file()]
        return {"version": m["version"], "files": files} if files else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _rank(v: str) -> list[int]:  # as newer() in enterprise/win.py
    n = [int(x) for x in v.split(".") if x.isdigit()]
    return n + [0] * (3 - len(n)) + [{"ALPHA": 0, "BETA": 1, "RC": 2}.get(v.rsplit(".", 1)[-1], 3)]


def enterprise_latest(nightly: bool = False) -> dict:
    """For `laris update` on a customer's server: the same, with each file's signature (<file>.sig, from scripts/release.py sign) when it is there."""
    all_ = [m for m in (enterprise(), enterprise("nightly.json") if nightly else None) if m]
    m = max(all_, key=lambda x: _rank(x["version"])) if all_ else {"version": None, "files": []}  # nightly is never behind the release

    def signed(f):
        try:
            sig = json.loads((DIR / "enterprise" / (f["name"] + ".sig")).read_text())
        except (OSError, ValueError):
            sig = None
        return {k: f[k] for k in ("name", "size", "sha256")} | {"sig": sig}
    return {"version": m["version"], "files": [signed(f) for f in m["files"]]}


def sync():
    """Scheduler job: copy the newest desktop release's files from GitHub onto this server, so downloads come from here and the
    desktop app can learn about a new version from here. Each file is checked against its size and hashed; old files are removed."""
    r = latest(releases())
    if not r:
        return
    DIR.mkdir(parents=True, exist_ok=True)
    have = manifest() or {}
    if have.get("tag") == r["tag_name"] and all((DIR / f["name"]).is_file() for f in have.get("files", [])):
        return
    files = []
    for a in r.get("assets", []):
        url, name = str(a.get("browser_download_url", "")), str(a.get("name", ""))
        if not (url.startswith("https://github.com/lkaixian/laris/") and SAFE.match(name)) or not 0 < int(a.get("size", 0)) <= MAX_FILE:
            continue
        tmp, h = DIR / (name + ".part"), hashlib.sha256()
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "laris-site"}), timeout=60) as src, open(tmp, "wb") as out:
            while chunk := src.read(1 << 20):
                h.update(chunk)
                out.write(chunk)
        if tmp.stat().st_size != a["size"]:
            tmp.unlink()
            continue
        tmp.replace(DIR / name)
        files.append({"name": name, "size": a["size"], "sha256": h.hexdigest()})
    if files:
        keep = {f["name"] for f in files} | {"latest.json"}
        (DIR / "latest.json.new").write_text(json.dumps({"tag": r["tag_name"], "version": str(r["tag_name"]).removeprefix("desktop-v"),
                                                          "prerelease": bool(r.get("prerelease")), "files": files}))
        (DIR / "latest.json.new").replace(DIR / "latest.json")
        for old in DIR.iterdir():
            if old.is_file() and old.name not in keep:
                old.unlink()
        log.info("downloads: mirrored %s (%d files)", r["tag_name"], len(files))


def safe_sync():
    try:
        sync()
    except Exception as e:  # the page keeps working from GitHub
        log.warning("downloads: mirror failed (%s)", type(e).__name__)


def _size(n) -> str:
    return f"{n / 1048576:.1f} MB" if isinstance(n, int) else ""


def named(version: str) -> str:
    """What people see: 2026.3.0-beta is 2026.3.BETA. latest.json keeps the first form, the only one the 0.2 app can compare."""
    m = re.fullmatch(r"(20\d\d\.\d+)(?:\.0|(\.\d+))(?:-(\w+))?", version)
    return m[1] + (m[2] or "") + (f".{m[3].upper()}" if m[3] else "") if m else version


def latest(rels: list):
    best = [r for r in rels if str(r.get("tag_name", "")).startswith("desktop-v") and not r.get("draft")]
    return best[0] if best else None


def _title(version: str, pre) -> str:
    name = named(version)
    return name + (" (beta)" if pre and "BETA" not in name else "")


def os_of(user_agent: str) -> str:
    """windows | mac | linux (64-bit x86 only, the build we have) | phone | other. An iPad says it is a Mac: the Mac panel also offers the browser."""
    ua = (user_agent or "").lower()
    if any(x in ua for x in ("iphone", "ipad", "ipod", "android", "mobile")):
        return "phone"
    if "windows" in ua:
        return "windows"
    if "macintosh" in ua or "mac os x" in ua:
        return "mac"
    return "linux" if "linux" in ua and not any(x in ua for x in ("aarch64", "arm", "i686", "cros")) else "other"


def kind(name: str) -> str | None:
    """setup | portable (Windows), linux, mac; None for the zip and the checksums, which the page does not offer as a choice."""
    n = name.lower()
    if n.endswith((".dmg", ".pkg")) or "macos" in n:
        return "mac"
    if n.endswith(".exe"):
        return "setup" if "setup" in n else "portable"
    return "linux" if n.endswith((".tar.gz", ".deb", ".rpm", ".appimage")) else None


def _files(rels) -> tuple[dict | None, list]:
    """(release, its files as {name, size, url}): from this server when it has them, else from GitHub (only github.com addresses)."""
    m = manifest() if rels is None else None
    if m and m.get("files"):
        # the file names never change, and Cloudflare and browsers keep a copy for hours: the hash gives every build its own address
        return m, [{"name": f["name"], "size": f["size"], "url": f"/download/files/{f['name']}?v={f.get('sha256', '')[:12]}"} for f in m["files"]]
    r = latest(releases() if rels is None else rels)
    if not r:
        return None, []
    return ({"version": str(r["tag_name"]).removeprefix("desktop-v"), "prerelease": r.get("prerelease")},
            [{"name": a["name"], "size": a.get("size"), "url": a["browser_download_url"]} for a in r.get("assets", [])
             if str(a.get("browser_download_url", "")).startswith("https://github.com/lkaixian/laris/")])


CSS = """.tile{display:block;margin:0 0 .8rem}.get{display:inline-flex;align-items:center;justify-content:center;min-height:54px;padding:.6rem 2rem;border:0;border-radius:999px;background:#121417;font-family:inherit;font-size:1.08rem;font-weight:600;line-height:1.2;color:#fff;cursor:pointer}
main p a.get{text-align:center;color:#fff;text-decoration:none;font-weight:600}main p a.get:hover,button.get:hover{background:#2a2f36;color:#fff}.get:focus-visible,.ask input:focus-visible,summary:focus-visible{outline:3px solid #0a4aa0;outline-offset:2px}
button.get:disabled{background:#d3d9df;color:#4a525b;cursor:not-allowed}
.hero{padding-bottom:1.4rem}.hero p{margin:.6rem 0}.ask{display:flex;flex-wrap:wrap;gap:.6rem;margin:.4rem 0}.ask input{flex:1 1 15rem;min-width:0;min-height:48px;padding:0 1rem;border:1.5px solid #6b7680;border-radius:12px;background:#fff;color:var(--ink);font:inherit}
.ask .get{min-height:48px;font-size:1rem;padding:0 1.4rem}label{font-weight:600}.bad{color:#a11212;font-weight:600}.build{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1.2rem;padding:.9rem 0;border-top:1px solid var(--line)}.build>div{flex:1 1 15rem}.build a.chip{min-height:44px}@media(max-width:600px){.hero .get{width:100%}}"""
BROWSER = '<a href="/#/login">Use LARIS in your browser</a>'
NAMES = {"windows": "Windows", "linux": "Linux", "mac": "Mac"}


def _ask(note: str, bad: str, email: str) -> str:
    """The waiting list form of the Mac panel, or what happened after it was sent."""
    from . import download_notify  # local: it imports this module
    if note:
        return f'<p class="note" role="status">{escape(note)}</p>'
    if not download_notify.on():
        return '<p>New versions are listed at <a href="https://larisniaga.com/download">larisniaga.com/download</a>.</p>'
    err = f'<p class="bad" id="email-bad" role="alert">{escape(bad)}</p>' if bad else ""
    return (f'<form method="post" action="/download/notify"><label for="email">Your email address</label>{err}<div class="ask">'
            f'<input id="email" name="email" type="email" required maxlength="254" autocomplete="email" value="{escape(email)}"{" aria-invalid=true aria-describedby=email-bad" if bad else ""}>'
            '<button class="get" type="submit">Notify me when it is ready</button></div>'
            '<p class="meta">One email when it is ready, then we delete your address. <a href="/privacy">Privacy policy</a></p></form>')


def _hero(os_: str, title: str, by: dict, ask: str) -> str:
    def button(k, name, needs):
        f = by[k]
        return (f'<p><a class="get" href="{escape(f["url"])}">Download for {name}</a></p><p class="meta">Version {title}, {_size(f["size"])}. {needs}</p>')
    if os_ == "windows" and "setup" in by:
        return button("setup", "Windows", "For Windows 10 and 11 (64-bit).") + (
            "<p>Open the file and follow the steps. Already have LARIS? The same file updates it. LARIS is not code-signed yet, so Windows may warn you: choose <b>More info</b>, then <b>Run anyway</b>.</p>")
    if os_ == "linux" and "linux" in by:
        return button("linux", "Linux", "For 64-bit computers (x86). Check your version in the list below.") + "<p>Unpack the file, then run <code>./laris-desktop</code>.</p>"
    if os_ == "mac":
        if "mac" in by:
            return button("mac", "Mac", "")
        return ('<p><button class="get" type="button" disabled>Download for Mac</button></p>'
                f"<p><b>The Mac version is not available yet. Stay tuned.</b> Until then, {BROWSER.replace('Use', 'use')}: it has every feature. This also works on an iPad.</p>{ask}")
    if os_ == "phone":
        return ('<p><a class="get" href="/#/login">Use LARIS in your browser</a></p><p>The desktop app is for computers. On a phone or tablet, LARIS runs in the browser.</p>'
                '<p>For Android there is also a test app for customers, jobs, deliveries and payment slips: <a href="/download/android">LARIS Mobile for Android</a>.</p>')
    return ('<p><a class="get" href="#builds">See all builds</a></p><p>We could not tell which computer you have, or there is no build for it. '
            f"Pick one from the list below, or {BROWSER.replace('Use', 'use')}.</p>")


def _builds(version: str, by: dict) -> str:
    """Everything there is, per system, at the bottom of the page."""
    def line(text, url, act, label):
        return f'<div class="build"><div>{text}</div><a class="chip" href="{escape(url)}" aria-label="{label}">{act}</a></div>'

    def row(k, what, who):
        f = by.get(k)
        return line(f"<b>{what}</b>, {_size(f['size'])}<br>{who}", f["url"], "Download", f"Download: {what}") if f else ""
    # 2026.3.0-beta was built on a very new Linux by mistake; every later build is made for glibc 2.35 (checked in desktop.yml)
    linux = ("Ubuntu 26.04, Fedora 44, or an up-to-date Arch or openSUSE Tumbleweed. Older versions cannot start this build."
             if version == "2026.3.0-beta" else "Ubuntu 22.04, Debian 12, Linux Mint 21, Fedora 36, Arch, openSUSE Tumbleweed, or anything newer.")
    win = row("setup", "Installer", "Recommended. Adds LARIS to the Start menu.") + row("portable", "Run without installing", "One file. Good for a quick try or a USB stick.")
    lin = row("linux", "Archive (.tar.gz)", f"{linux} One file for all of them, 64-bit x86.")
    mac = row("mac", "Mac", "") or line("<b>Not available yet</b><br>We can write to you once it is.", "/download?os=mac", "Notify me", "Notify me when the Mac version is ready")
    app, about = android(), "Customers, jobs, deliveries, payment slips and sign-ins. Android 11 or newer."
    phone = (line(f"<b>App (.apk)</b>, {_size(app['size'])}<br>Test version {escape(app['version'])}. {about} <a href=\"/download/android\">How to install it</a>", android_url(app), "Download", "Download: LARIS for Android")
             if app else line(f"<b>Test version</b><br>{about}", "/download/android", "Open", "Open the page of the Android test app"))
    own = line("<b>LARIS Enterprise</b><br>All of LARIS on a computer you own. Needs a licence key from us.", "/download/enterprise", "Open", "Open the page of LARIS Enterprise")
    group = lambda name, rows: f"<h3>{name}</h3>{rows or '<p>No build here right now.</p>'}"  # noqa: E731
    sums = f'<p class="meta">To check that a file arrived undamaged, compare it with the <a href="{escape(by["sums"]["url"])}">list of checksums</a>.</p>' if "sums" in by else ""
    return f'<section class="panel" id="builds"><h2>All builds</h2>{group("Windows 10 and 11", win)}{group("Linux", lin)}{group("macOS", mac)}{group("Android", phone)}{"" if own_server() else group("Your own server", own)}{sums}</section>'


def render(rels: list | None = None, os_: str = "other", note: str = "", bad: str = "", email: str = "") -> str:
    m, files = _files(rels)
    by = {}
    for f in files:
        by.setdefault("sums" if f["name"] == "SHA256SUMS.txt" else kind(f["name"]), f)
    title = escape(_title(m["version"], m.get("prerelease"))) if m else ""
    ask = _ask(note, bad, email) if os_ == "mac" else ""
    if m or os_ == "phone":
        hero = _hero(os_, title, by, ask)
    else:
        hero = f'<p><a class="get" href="https://larisniaga.com/download">Get it from larisniaga.com</a></p>{ask}' if own_server() else f'<p class="note"><b>No download is published yet.</b> Until then, {BROWSER.replace("Use", "use")}: it has every feature.</p>{ask}'
    others = ", ".join(f'<a href="/download?os={k}">{v}</a>' for k, v in NAMES.items() if k != os_)
    body = f"""<img class="tile" src="/brand/laris-app-icon.png" alt="" width="72" height="72"><h1>Download LARIS Desktop</h1>
<p class="meta">The desktop app, for people who work in LARIS all day. It is a beta. Most people do not need it: LARIS works in any browser.</p>
<section class="panel hero">{f"<h2>LARIS Desktop for {NAMES[os_]}</h2>" if os_ in NAMES else ""}{hero}<p class="meta">By installing it you agree to the <a href="/terms/desktop">licence agreement</a>.</p><p class="meta">On another computer? {others}</p><p class="meta">Also here: <a href="/download/android">LARIS Mobile for Android</a>{"" if own_server() else ', <a href="/download/enterprise">LARIS Enterprise</a>'}</p></section>
<h2>What you get</h2><p>It starts fast, has keyboard shortcuts (Ctrl+K finds any screen) and light, dark and high contrast themes. It covers most screens of the website, in English, Bahasa Malaysia and Chinese.</p>
<p>Sign in with the same account as the website. The app tells you when a newer version is here.</p>
{_builds(m["version"] if m else "", by)}
<p>Something wrong? <a href="/#/report?app=desktop">Report a problem</a>.</p>"""
    return shell("Download LARIS Desktop", body, css=CSS, path="/download")


def enterprise_page(desk: bool) -> str:
    """Facts: docs/ENTERPRISE.md. `desk` as in android_page."""
    m = enterprise()
    if m:
        def row(f):
            docker, linux = "Docker" in f["name"], f["name"].endswith(".run")
            what, who = ("Linux", "For a server that is always on: Ubuntu 22.04 or newer, Debian 12 or newer. No window, a menu in the terminal.") if linux else (
                "Windows with Docker", "For a computer that already runs Docker Desktop. Larger companies need a paid Docker plan.") if docker else (
                "Windows", "Nothing else to install, no administrator password. Pick this one if you are not sure.")
            return (f'<div class="build"><div><b>{what}</b>, {_size(f["size"])}<br>{who}<br><span class="meta sum">SHA-256 {escape(f["sha256"])}</span>{command(f["name"]) if linux else ""}</div>'
                    f'<a class="chip" href="/download/enterprise/{escape(f["name"])}?v={escape(f["sha256"][:12])}" aria-label="Download LARIS Enterprise: {what}">Download</a></div>')
        def command(name):
            site = os.environ.get("APP_PUBLIC_URL", "https://larisniaga.com").rstrip("/")
            return f'<br>On the server, type these two lines:<pre><code>curl -fLO {escape(site)}/download/enterprise/{escape(name)}\nsudo bash {escape(name)}</code></pre>'
        get = f'<p class="meta">Version {escape(m["version"])}, an early test version.</p>{"".join(map(row, sorted(m["files"], key=lambda f: ("Docker" in f["name"]) + 2 * f["name"].endswith(".run"))))}'
    elif desk:
        get = '<p class="note"><b>There is no file here at the moment.</b> <a href="/#/enterprise">Ask us for it</a>.</p>'
    else:
        get = '<p><a class="get" href="https://larisniaga.com/download/enterprise">Get it from larisniaga.com</a></p>'
    linux = bool(m) and any(f["name"].endswith(".run") for f in m["files"])  # from that version on, our public key is inside the setup files (scripts/release.py)
    needs = ('<b>You need a licence key from us.</b> You can set LARIS up first and paste the key later.' if linux else
             '<b>You need two things from us first:</b> a licence key and the licence public key. Setup asks for the public key, so LARIS cannot be set up without it.')
    body = f"""<img class="tile" src="/brand/laris-enterprise.png" alt="" width="72" height="72"><h1>LARIS Enterprise</h1>
<p class="meta">All of LARIS on a computer you own: your data, your web address and your backups stay with you. If nobody in your business looks after computers, <a href="/#/welcome">LARIS Cloud</a> suits you better.</p>
<p class="note">{needs} <a href="/#/enterprise">Ask for Enterprise</a>.</p>
<section class="panel hero"><h2>Download the setup file</h2>{get}<p class="meta">By installing it you agree to the <a href="/terms/enterprise">licence agreement</a>.</p></section>
<h2>Install it{" on Windows" if linux else ""}</h2><ol class="steps">
<li>Use a 64-bit computer with Windows 10 (version 1809 or later) or 11, 4 GB of memory and 3 GB of free disk. It has to stay on and signed in: LARIS runs only then.</li>
<li>Open the file. It is not code-signed yet, so Windows may warn you: choose <b>More info</b>, then <b>Run anyway</b>. Go on only if you got the file from this page.</li>
<li>A window checks the computer, asks for the licence, your business and the web address, and sets LARIS up. It shows the owner's password once: write it down.</li>
<li>Sign in, open Licence and paste the licence key.</li></ol>
<p>Already have it? The same file updates it. It asks before it changes anything and backs up your data first.</p>
<h2>Good to know</h2><ul class="steps">
<li>It is an early version. Try it next to the way you work now before you move over.</li>
<li>To check a file in PowerShell: <code>Get-FileHash</code> and the name of the file. The result must be the SHA-256 shown above.</li>
{"<li>On Linux the setup file checks itself for damage, checks Docker and offers to install it, and updates a LARIS that is already there.</li>" if linux else '<li>For Linux there is an edition with commands. <a href="/#/enterprise">Ask us for the file</a>.</li>'}</ul>
<p>Guides with pictures: <a href="/#/support/enterprise-choose">Which edition to pick</a>, <a href="/#/support/enterprise-windows">Windows</a>, <a href="/#/support/enterprise-docker">Windows with Docker</a>, <a href="/#/support/enterprise-linux">Linux</a>. Something wrong? <a href="{"" if desk or m else "https://larisniaga.com"}/#/report">Tell us</a>.</p>"""
    return shell("LARIS Enterprise", body, css=CSS + ".steps{padding-left:1.3rem}.steps li{margin:.7rem 0;padding-left:.3rem}.sum{overflow-wrap:anywhere;font-size:.82rem}.build>div{min-width:0}.build pre code{background:none;padding:0}.build pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:.5rem 0 0;padding:.75rem;border:1px solid rgba(128,128,128,.4);border-radius:8px;font-size:.85rem}", path="/download")


def notice(title: str, html: str, back: tuple[str, str] = ("/download", "Back to downloads")) -> str:
    """The small pages behind the confirm link."""
    return shell(title, f'<h1>{escape(title)}</h1>{html}<p><a href="{back[0]}">{back[1]}</a></p>', css=CSS, head='<meta name="robots" content="noindex">')


# Pictures of the guides (web/public/help, sizes in web/src/help/pictures.ts), so there is one set to keep up to date.
SCREENS = '<div class="screens">' + "".join(
    f'<figure><img src="/help/{name}.webp" width="{w}" height="{h}" loading="lazy" alt="{alt}"><figcaption>{text}</figcaption></figure>' for name, w, h, alt, text in (
        ("android-work-2-0", 390, 460, "The app shows a customer's message with buttons to call, open WhatsApp and make a draft quote.", "Answer a customer"),
        ("android-work-2-2", 390, 440, "The app lists jobs that are late and due today, each with To do, Doing and Done.", "Move jobs along"),
        ("android-work-3-1", 390, 620, "The app shows a delivery order with a signature drawn in the box.", "Get a delivery signed"),
        ("android-work-4-2", 390, 470, "The app shows an amount, a reference and the button Record this payment.", "Record a payment"))) + '</div><p class="meta">Pictures show sample data.</p>'
ANDROID_CSS = """.screens{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1.25rem;align-items:start;margin:1.25rem 0 .5rem}.screens figure{margin:0}.screens img{display:block;width:100%;max-width:300px;height:auto;border-radius:14px;border:1px solid rgba(128,128,128,.35)}.screens figcaption{margin-top:.5rem;font-weight:600}
.two{display:grid;gap:1rem 3rem}.qr svg{width:180px;height:180px;shape-rendering:crispEdges;border-radius:12px;background:#fff}.qr p{max-width:14rem}.steps{padding-left:1.3rem}.steps li{margin:.7rem 0;padding-left:.3rem}.sum{overflow-wrap:anywhere}
@media(min-width:760px){.two{grid-template-columns:1fr auto}}"""


def android_page(os_: str, url: str, desk: bool) -> str:
    """`desk`: this is the server of the LARIS team; a customer's own server sends people there for the file."""
    from . import duitnow
    m = android()
    if m:
        report = f"/#/report?app=android&v={escape(m['version'])}"
        get = (f'<p><a class="get" href="{escape(android_url(m))}">Download the test app</a></p>'
               f'<p class="meta">Version {escape(m["version"])}, {_size(m["size"])}. For Android 11 or newer.</p>')
    elif desk:
        report = "/#/report?app=android"
        get = '<p class="note"><b>The test is not open yet.</b> Want to be one of the first testers? <a href="/#/report?app=android&amp;kind=idea">Write to us</a>.</p>'
    else:
        report = "https://larisniaga.com/#/report?app=android"
        get = '<p><a class="get" href="https://larisniaga.com/download/android">Get it from larisniaga.com</a></p><p>The app works with this server too: choose Our own server and type its address.</p>'
    qr = "" if os_ == "phone" else f'<div class="qr">{"<svg" + duitnow.svg(url).split("<svg", 1)[1]}<p class="meta">On a computer? Point your phone\'s camera here to open this page on the phone.</p></div>'
    body = f"""<img class="tile" src="/brand/laris-app-icon.png" alt="" width="72" height="72"><h1>LARIS Mobile for Android</h1>
<p class="meta">A test version for the work away from your desk: customers, jobs, deliveries and payment slips, and approving sign-ins on your computer. For everything else, {BROWSER.replace("Use", "use")} on the phone.</p>
<section class="panel hero"><div class="two"><div><h2>Try the test app</h2>{get}</div>{qr}</div></section>
<h2>What it does</h2><p>It opens with your fingerprint. See who waits for an answer and call or WhatsApp them, move jobs along, let the customer sign for a delivery on the phone, and record a payment from a photo of the slip. It works with LARIS Cloud and with your company's own LARIS server.</p>{SCREENS}<p>It can also guard your sign-ins. After your password, the computer shows a number. Type it into the app and confirm with your fingerprint or screen lock. Someone who only knows your password cannot get in.</p>
<h2>Install it</h2><ol class="steps">
<li>Press the download button on your phone and open the file. Android asks if your browser may install apps: allow it for this one.</li>
<li>Android may warn that it does not know the app, because it is not in the Play Store. Go on only if you got the file from this page.</li>
<li>Open the app and press Sign in. The website opens: sign in as usual and press Connect this phone.</li>
<li>To approve sign-ins with it: on the website open Account, Two-step sign-in, press Switch on and save the recovery codes it shows. Afterwards take the browser's permission to install apps away again in the phone's settings.</li></ol>
<p>Guides with pictures: <a href="/#/support/android-sign-in">Sign in on the Android app</a> and <a href="/#/support/android-work">Work with the Android app</a>. You need a LARIS account and a screen lock on the phone.</p>
<h2>Good to know</h2><ul class="steps">
<li>Keep your recovery codes somewhere other than this phone. If it is lost, each one signs you in once.</li>
<li>The app asks if it may send notifications. They come only from a LARIS server that has them set up; without them, keep the app open while you sign in.</li>
<li>It does not update itself. Come back to this page for a newer version and install it over the old one.</li>
<li>English and Malay only. There is no iPhone app: on an iPhone, <a href="/#/support/laris-on-a-phone">put LARIS on the home screen</a>.</li></ul>
<p>Something wrong, or an idea? <a href="{report}">Tell us</a>. No account needed.</p>
{f'<p class="meta sum">To check the file: SHA-256 {escape(m["sha256"])}</p>' if m else ""}"""
    return shell("LARIS Mobile for Android", body, css=CSS + ANDROID_CSS, path="/download")
