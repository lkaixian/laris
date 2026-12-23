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


def render(rels: list | None = None) -> str:
    m = manifest() if rels is None else None
    if m and m.get("files"):
        rows = "".join(f'<tr><td><a class="dl" href="/download/files/{escape(f["name"])}">{escape(f["name"])}</a></td><td>{_size(f["size"])}</td><td><code>{escape(f["sha256"][:16])}…</code></td></tr>' for f in m["files"])
        got = (f'<h2>Latest: {escape(_title(m["version"], m.get("prerelease")))}</h2><table><tr><th>File</th><th>Size</th><th>SHA-256 (start)</th></tr>{rows}</table>'
               '<p class="meta">Hosted on this server. The desktop app tells you here when a newer version is out.</p>')
    elif (r := latest(releases() if rels is None else rels)):
        rows = "".join(
            f'<tr><td><a class="dl" href="{escape(a["browser_download_url"])}">{escape(a["name"])}</a></td><td>{_size(a.get("size"))}</td></tr>'
            for a in r.get("assets", []) if str(a.get("browser_download_url", "")).startswith("https://github.com/lkaixian/laris/"))
        tag = escape(_title(str(r["tag_name"]).removeprefix("desktop-v"), r.get("prerelease")))
        got = f'<h2>Latest: {tag}</h2><table><tr><th>File</th><th>Size</th></tr>{rows}</table>'
    else:
        got = ('<div class="note"><b>No download is published yet.</b> The first beta is being tested. '
               'Until then, use LARIS in your browser: it has every feature.</div>')
    body = f"""<h1>Download LARIS</h1>
<p class="meta">Desktop app (beta). Most people do not need it: LARIS works in any browser, on a phone too.</p>
<p>The desktop app is a native program (not a browser in a window) for people who work in LARIS all day. It starts fast, has keyboard shortcuts (Ctrl+K to jump to any screen),
and Dark, Light and High contrast themes. It covers most of the screens in the web app, in English and Bahasa Malaysia, and in Chinese from version 2026.3.</p>
<p class="actions"><a href="/#/login">Use LARIS in your browser</a></p>
<section class="panel">{got}</section>
<section class="panel"><h2>Install</h2>
<ul><li><b>Windows 10 or 11 (64-bit):</b> unzip and run <code>laris-desktop.exe</code>. It is not code-signed yet, so Windows may warn: choose More info, then Run anyway.</li>
<li><b>Linux (64-bit x86):</b> unpack the <code>.tar.gz</code> and run <code>./laris-desktop</code>. It needs GTK 3 and OpenSSL 3 (on Debian or Ubuntu: <code>sudo apt install libgtk-3-0 libssl3</code>).</li>
<li>Not available yet: macOS, ARM computers, phones and tablets. Use the browser there.</li></ul></section>
<section class="panel"><h2>Sign in</h2><p>Use the same account as the website. The server address is already <code>https://laris.larmkx.com</code>. The app keeps no password on your computer.</p></section>
<p>All releases and the source: <a href="https://github.com/lkaixian/laris/releases">github.com/lkaixian/laris/releases</a>. This is a beta: please <a href="https://github.com/lkaixian/laris/issues">send feedback</a>.</p>"""
    return shell("Download LARIS", body, path="/download")
