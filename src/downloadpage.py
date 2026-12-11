"""Public /download: the desktop client builds, read from the project's GitHub releases (cached 10 minutes).
Only github.com addresses are ever linked. With no release yet, the page says so."""
import json
import time
import urllib.request
from html import escape

from .sitepage import shell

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


def _size(n) -> str:
    return f"{n / 1048576:.1f} MB" if isinstance(n, int) else ""


def latest(rels: list):
    best = [r for r in rels if str(r.get("tag_name", "")).startswith("desktop-v") and not r.get("draft")]
    return best[0] if best else None


def render(rels: list | None = None) -> str:
    r = latest(releases() if rels is None else rels)
    if r:
        rows = "".join(
            f'<tr><td><a href="{escape(a["browser_download_url"])}">{escape(a["name"])}</a></td><td>{_size(a.get("size"))}</td></tr>'
            for a in r.get("assets", []) if str(a.get("browser_download_url", "")).startswith("https://github.com/lkaixian/laris/"))
        tag = escape(str(r["tag_name"]).removeprefix("desktop-v"))
        got = f'<h2>Latest: {tag}{" (beta)" if r.get("prerelease") else ""}</h2><table><tr><th>File</th><th>Size</th></tr>{rows}</table>'
    else:
        got = ('<div class="note"><b>No download is published yet.</b> The first beta is being tested. '
               'Until then, use LARIS in your browser: it has every feature.</div>')
    body = f"""<h1>Download LARIS</h1>
<p class="meta">Desktop app (beta). Most people do not need it: LARIS works in any browser, on a phone too.</p>
<p>The desktop app is a native program (not a browser in a window) for people who work in LARIS all day. It starts fast, has keyboard shortcuts (Ctrl+P to jump to any screen),
and Dark, Light and High contrast themes. It covers most of the screens in the web app, in English and Bahasa Malaysia.</p>
{got}
<h2>Install</h2>
<ul><li><b>Windows 10 or 11 (64-bit):</b> unzip and run <code>laris-desktop.exe</code>. It is not code-signed yet, so Windows may warn: choose More info, then Run anyway.</li>
<li><b>Linux (64-bit x86):</b> unpack the <code>.tar.gz</code> and run <code>./laris-desktop</code>. It needs GTK 3 and OpenSSL 3 (on Debian or Ubuntu: <code>sudo apt install libgtk-3-0 libssl3</code>).</li>
<li>Not available yet: macOS, ARM computers, phones and tablets. Use the browser there.</li></ul>
<h2>Sign in</h2><p>Use the same account as the website. The server address is already <code>https://laris.larmkx.com</code>. The app keeps no password on your computer.</p>
<p>All releases and the source: <a href="https://github.com/lkaixian/laris/releases">github.com/lkaixian/laris/releases</a>. This is a beta: please <a href="https://github.com/lkaixian/laris/issues">send feedback</a>.</p>"""
    return shell("Download LARIS", body)
