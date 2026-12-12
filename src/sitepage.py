"""Shared frame for the server-rendered public pages (/status, /privacy, /terms, /data-deletion): header with a way back, links between them, footer.
No script, so the Content-Security-Policy stays strict: 'back' goes to the LARIS home page."""
from html import escape

CSS = """:root{color-scheme:light;--ink:#1c2430;--muted:#5b6675;--line:#8884;--accent:#0f6e5a;--bg:#fff;--tint:#f3f6f5}
*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header,footer{border-color:var(--line);border-style:solid;border-width:0 0 1px}footer{border-width:1px 0 0;margin-top:3rem}
.bar{max-width:52rem;margin:0 auto;padding:.7rem 1rem;display:flex;flex-wrap:wrap;gap:.4rem 1.2rem;align-items:center;justify-content:space-between}
.bar a{display:inline-flex;min-height:44px;align-items:center}.brand{font-weight:700;text-decoration:none;color:var(--ink)}.brand img{height:26px;margin-right:.5rem}
nav{display:flex;flex-wrap:wrap;gap:0 1.2rem}nav a[aria-current]{font-weight:700;text-decoration:none;box-shadow:inset 0 -3px var(--accent)}main{max-width:52rem;margin:0 auto;padding:1.5rem 1rem}
h1{font-size:1.9rem;line-height:1.25;margin:.4rem 0}h2{margin-top:2.2rem;font-size:1.25rem;border-top:1px solid var(--line);padding-top:1.2rem}h3{font-size:1.05rem;margin-bottom:.2rem}
table{border-collapse:collapse;width:100%;font-size:.92rem;margin:1rem 0}th,td{border:1px solid var(--line);padding:.5rem .6rem;text-align:left;vertical-align:top}th{background:var(--tint)}
.meta{color:var(--muted);font-size:.92rem}.note{background:var(--tint);border-left:4px solid var(--accent);padding:.6rem 1rem;margin:1rem 0}
.toc{columns:2;font-size:.95rem}@media(max-width:600px){.toc{columns:1}}.back{font-weight:600}
.panel{border:1px solid var(--line);border-radius:12px;background:var(--tint);padding:.2rem 1.2rem .8rem;margin:1.2rem 0}.panel h2{border:0;padding:0;margin:.9rem 0 .4rem;font-size:1.1rem}
.actions{display:flex;flex-wrap:wrap;gap:.6rem}.actions a{display:inline-flex;min-height:44px;align-items:center;padding:0 1rem;border:1px solid var(--accent);border-radius:8px;text-decoration:none;font-weight:600;background:var(--bg)}
.scroll{overflow-x:auto}.up{font-size:.85rem}html{scroll-behavior:smooth}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""

LINKS = (("/", "LARIS home"), ("/#/pricing", "Pricing"), ("/download", "Download"), ("/status", "Status"), ("/privacy", "Privacy"), ("/terms", "Terms"), ("/data-deletion", "Delete my data"))


def shell(title: str, body: str, *, head: str = "", css: str = "", path: str = "") -> str:
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{h}"{current if h == path else ""}>{l}</a>' for h, l in LINKS[1:])
    foot = "".join(f'<a href="{h}">{l}</a>' for h, l in LINKS)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{head}'
            f'<title>{escape(title)}</title><style>{CSS}{css}</style>'
            f'<header><div class="bar"><a class="brand" href="/" aria-label="LARIS home"><img src="/brand/laris-logo.png" alt="">LARIS</a>'
            f'<nav aria-label="Pages"><a class="back" href="/">&larr; Back to LARIS</a>{nav}</nav></div></header>'
            f'<main id="main">{body}</main>'
            f'<footer><div class="bar"><nav aria-label="Footer">{foot}</nav></div></footer></html>')
