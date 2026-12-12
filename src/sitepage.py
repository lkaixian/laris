"""Shared frame for the server-rendered public pages (/status, /privacy, /terms, /data-deletion): header with a way back, links between them, footer.
No script, so the Content-Security-Policy stays strict: 'back' goes to the LARIS home page."""
from html import escape

CSS = """@font-face{font-family:Ubuntu;font-weight:400;font-display:swap;src:url(/fonts/ubuntu-400.ttf)}@font-face{font-family:Ubuntu;font-weight:500 600;font-display:swap;src:url(/fonts/ubuntu-500.ttf)}@font-face{font-family:Ubuntu;font-weight:700;font-display:swap;src:url(/fonts/ubuntu-700.ttf)}
:root{color-scheme:light;--ink:#16231d;--muted:#3d5a4d;--line:#d5e0d9;--accent:#0f5c47;--bg:#f4f8f5;--card:#fff;--tint:#e1f0e8}
*{box-sizing:border-box}body{margin:0;font:15px/1.65 Ubuntu,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:linear-gradient(160deg,#021626,#063d62) fixed}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:radial-gradient(518px circle at 18% 13%,rgb(0 180 216/.8),transparent),radial-gradient(518px circle at 93% 42%,rgb(4 102 168/.8),transparent),radial-gradient(518px circle at 44% 97%,rgb(77 210 234/.8),transparent),linear-gradient(160deg,#021626,#063d62)}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header{position:sticky;top:0;z-index:1;background:var(--bg);border-bottom:1px solid var(--line)}footer{background:var(--bg);border-top:1px solid var(--line);color:var(--muted)}
.bar{max-width:72rem;margin:0 auto;padding:.5rem 1rem;display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;align-items:center;justify-content:space-between}
.bar a{display:inline-flex;min-height:44px;align-items:center}.brand img{height:32px}
nav{display:flex;flex-wrap:wrap;gap:.25rem}header nav a{padding:0 .8rem;border-radius:8px;color:var(--ink);text-decoration:none;font-weight:500}header nav a:hover{background:var(--tint)}
header nav a[aria-current]{background:var(--tint);color:var(--accent);box-shadow:inset 0 -2px var(--accent)}footer nav{gap:0 1.2rem}
main{max-width:56rem;margin:1.2rem auto;padding:2rem clamp(1rem,4vw,2.5rem);background:rgb(255 255 255/.9);border:1px solid rgb(255 255 255/.6);border-radius:28px;box-shadow:0 34px 68px -34px rgb(0 10 20/.6)}
@media(max-width:60rem){main{margin:.5rem;border-radius:20px;padding:1.2rem 1rem}}
h1{font-size:1.9rem;line-height:1.25;margin:.4rem 0}h2{margin-top:2.2rem;font-size:1.25rem;border-top:1px solid var(--line);padding-top:1.2rem}h3{font-size:1.05rem;margin-bottom:.2rem}
table{border-collapse:collapse;width:100%;font-size:.92rem;margin:1rem 0;background:var(--card)}th,td{border:1px solid var(--line);padding:.5rem .6rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:var(--tint)}
.meta{color:var(--muted);font-size:.92rem}.note{background:var(--tint);border-left:4px solid var(--accent);border-radius:8px;padding:.6rem 1rem;margin:1rem 0}
.toc{columns:2;font-size:.95rem}@media(max-width:600px){.toc{columns:1}}
.panel{border:1px solid var(--line);border-radius:18px;background:var(--card);box-shadow:0 6px 18px rgb(22 35 29/.06);padding:.4rem 1.2rem .8rem;margin:1.2rem 0}.panel h2{border:0;padding:0;margin:.9rem 0 .4rem;font-size:1.1rem}
.actions{display:flex;flex-wrap:wrap;gap:.6rem}.actions a{display:inline-flex;min-height:44px;align-items:center;padding:0 1.2rem;border-radius:8px;text-decoration:none;font-weight:600;background:var(--accent);color:#fff}
.scroll{overflow-x:auto}.up{font-size:.85rem}html{scroll-behavior:smooth}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""

LINKS = (("/", "LARIS home"), ("/#/pricing", "Pricing"), ("/download", "Download"), ("/status", "Status"), ("/privacy", "Privacy"), ("/terms", "Terms"), ("/data-deletion", "Delete my data"))


def shell(title: str, body: str, *, head: str = "", css: str = "", path: str = "") -> str:
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{h}"{current if h == path else ""}>{l}</a>' for h, l in LINKS[1:])
    foot = "".join(f'<a href="{h}">{l}</a>' for h, l in LINKS)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{head}'
            f'<title>{escape(title)}</title><style>{CSS}{css}</style>'
            f'<header><div class="bar"><a class="brand" href="/" aria-label="LARIS home"><img src="/brand/laris-logo.png" alt="LARIS"></a>'
            f'<nav aria-label="Pages"><a href="/">&larr; Back to LARIS</a>{nav}</nav></div></header>'
            f'<main id="main">{body}</main>'
            f'<footer><div class="bar"><span>LARIS by SPARK SURGE</span><nav aria-label="Footer">{foot}</nav></div></footer></html>')
