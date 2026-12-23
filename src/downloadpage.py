"""Public /download: the desktop client builds, read from the project's GitHub releases (cached 10 minutes).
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


CSS = """.get{display:inline-flex;align-items:center;justify-content:center;min-height:54px;padding:0 2rem;border:0;border-radius:999px;background:#121417;font-family:inherit;font-size:1.08rem;font-weight:600;line-height:1.2;color:#fff;cursor:pointer}
main p a.get{color:#fff;text-decoration:none;font-weight:600}main p a.get:hover,button.get:hover{background:#2a2f36;color:#fff}.get:focus-visible,.ask input:focus-visible,summary:focus-visible{outline:3px solid #0a4aa0;outline-offset:2px}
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
        return '<p>New versions are listed at <a href="https://github.com/lkaixian/laris/releases">github.com/lkaixian/laris/releases</a>.</p>'
    err = f'<p class="bad" id="email-bad" role="alert">{escape(bad)}</p>' if bad else ""
    return (f'<form method="post" action="/download/notify"><label for="email">Your email address</label>{err}<div class="ask">'
            f'<input id="email" name="email" type="email" required maxlength="254" autocomplete="email" value="{escape(email)}"{" aria-invalid=true aria-describedby=email-bad" if bad else ""}>'
            '<button class="get" type="submit">Tell me when it is ready</button></div>'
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
        return '<p><a class="get" href="/#/login">Use LARIS in your browser</a></p><p>The desktop app is for computers. On a phone or tablet, LARIS runs in the browser.</p>'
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
    mac = row("mac", "Mac", "") or line("<b>Not available yet</b><br>We can write to you once it is.", "/download?os=mac", "Tell me", "Tell me when the Mac version is ready")
    group = lambda name, rows: f"<h3>{name}</h3>{rows or '<p>No build in this version.</p>'}"  # noqa: E731
    sums = f'<p class="meta">To check that a file arrived undamaged, compare it with the <a href="{escape(by["sums"]["url"])}">list of checksums</a>.</p>' if "sums" in by else ""
    return f'<section class="panel" id="builds"><h2>All builds</h2>{group("Windows 10 and 11", win)}{group("Linux", lin)}{group("macOS", mac)}{sums}</section>'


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
        hero = f'<p class="note"><b>No download is published yet.</b> Until then, {BROWSER.replace("Use", "use")}: it has every feature.</p>{ask}'
    others = ", ".join(f'<a href="/download?os={k}">{v}</a>' for k, v in NAMES.items() if k != os_)
    body = f"""<h1>Download LARIS</h1>
<p class="meta">The desktop app, for people who work in LARIS all day. It is a beta. Most people do not need it: LARIS works in any browser.</p>
<section class="panel hero">{f"<h2>LARIS for {NAMES[os_]}</h2>" if os_ in NAMES else ""}{hero}<p class="meta">On another computer? {others}</p></section>
<h2>What you get</h2><p>It starts fast, has keyboard shortcuts (Ctrl+K finds any screen) and light, dark and high contrast themes. It covers most screens of the website, in English, Bahasa Malaysia and Chinese.</p>
<p>Sign in with the same account as the website. The app tells you when a newer version is here.</p>
{_builds(m["version"], by) if m else ""}
<p>Source code and older versions: <a href="https://github.com/lkaixian/laris/releases">github.com/lkaixian/laris/releases</a>. Something wrong? <a href="https://github.com/lkaixian/laris/issues">Tell us</a>.</p>"""
    return shell("Download LARIS", body, css=CSS, path="/download")


def notice(title: str, html: str) -> str:
    """The small pages behind the confirm link."""
    return shell(title, f'<h1>{escape(title)}</h1>{html}<p><a href="/download">Back to downloads</a></p>', css=CSS, head='<meta name="robots" content="noindex">')
