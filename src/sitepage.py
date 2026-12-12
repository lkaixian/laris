"""Shared frame for the server-rendered public pages (/status, /privacy, /terms, /data-deletion): the same floating glass header as the SPA (no-JS <details> menu on phones), footer links.
No script, so the Content-Security-Policy stays strict."""
from html import escape

CSS = """@font-face{font-family:Ubuntu;font-weight:400;font-display:swap;src:url(/fonts/ubuntu-400.ttf)}@font-face{font-family:Ubuntu;font-weight:500 600;font-display:swap;src:url(/fonts/ubuntu-500.ttf)}@font-face{font-family:Ubuntu;font-weight:700;font-display:swap;src:url(/fonts/ubuntu-700.ttf)}
:root{color-scheme:light;--ink:#121417;--muted:#3c434b;--line:#dbe2e8;--accent:#121417;--bg:#eef4f8;--card:#fff;--tint:#e2f2fa}
*{box-sizing:border-box}body{margin:0;font:15px/1.65 Inter,Ubuntu,system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:linear-gradient(160deg,#021626,#063d62) fixed}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:radial-gradient(518px circle at 18% 13%,rgb(0 180 216/.8),transparent),radial-gradient(518px circle at 93% 42%,rgb(4 102 168/.8),transparent),radial-gradient(518px circle at 44% 97%,rgb(77 210 234/.8),transparent),linear-gradient(160deg,#021626,#063d62)}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header{position:sticky;top:0;z-index:5;padding:12px 16px 0}.sc-bar{position:relative;max-width:72rem;margin:0 auto;display:flex;align-items:center;gap:12px;padding:6px 6px 6px 18px;border-radius:999px;background:rgb(255 255 255/.82);-webkit-backdrop-filter:blur(18px) saturate(1.4);backdrop-filter:blur(18px) saturate(1.4);border:1px solid rgb(255 255 255/.7);box-shadow:0 18px 40px -24px rgb(0 12 24/.65)}.sc-bar a{text-decoration:none}.brand{display:inline-flex;min-height:44px;align-items:center}.brand img{height:28px;width:auto}.sc-nav{display:none;flex:1;justify-content:center;gap:4px}.sc-nav a{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border-radius:999px;font-weight:600;font-size:.92rem;color:#3c4a56}.sc-nav a:hover{background:rgb(18 20 23/.06);color:var(--ink)}.sc-nav a[aria-current],.sc-row[aria-current]{background:#121417;color:#fff}.sc-cta,.sc-menu summary{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 20px;border-radius:999px;background:#121417;color:#fff;font-weight:600;font-size:.92rem;cursor:pointer;list-style:none}.sc-cta{display:none;margin-left:auto}.sc-menu{margin-left:auto}.sc-menu summary::-webkit-details-marker{display:none}.sc-menu summary::before{content:"☰";font-size:1.05rem}.sc-menu[open] summary::before{content:"✕"}.sc-sheet{position:absolute;left:0;right:0;top:calc(100% + 10px);display:grid;gap:2px;padding:10px;border-radius:28px;background:#fff;box-shadow:0 30px 60px -24px rgb(0 12 24/.7);animation:sc-drop .22s ease-out}.sc-row{display:flex;align-items:center;justify-content:space-between;min-height:52px;padding:0 16px;border-radius:18px;font-weight:600;font-size:1.05rem;color:var(--ink)}.sc-row::after{content:"›";opacity:.5;font-size:1.3rem}.sc-row:hover{background:rgb(18 20 23/.05)}.sc-row.sign{margin-top:6px;background:#121417;color:#fff;justify-content:center}.sc-row.sign::after{content:none}@keyframes sc-drop{from{opacity:0;transform:translateY(-8px) scale(.98)}}@media(min-width:1024px){.sc-nav{display:flex}.sc-cta{display:inline-flex;margin-left:0}.sc-menu{display:none}}footer{color:rgb(255 255 255/.85);margin-top:48px}.foot{max-width:72rem;margin:0 auto;padding:32px 16px 40px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px 24px;border-top:1px solid rgb(255 255 255/.15)}footer nav{display:flex;flex-wrap:wrap;gap:4px 20px;font-size:.9rem;font-weight:500}footer a{color:inherit;text-decoration:none;display:inline-flex;min-height:44px;align-items:center}footer a:hover{color:#fff;text-decoration:underline}.foot img{height:28px;width:auto}.small{width:100%;font-size:.8rem;color:rgb(255 255 255/.6);margin:0}.sc-bar a:focus-visible,.sc-menu summary:focus-visible,footer a:focus-visible{outline:3px solid #7fd8ff;outline-offset:2px}
main{max-width:56rem;margin:1.5rem auto;padding:2rem clamp(1rem,4vw,2.5rem);background:rgb(255 255 255/.9);border:1px solid rgb(255 255 255/.6);border-radius:28px;box-shadow:0 34px 68px -34px rgb(0 10 20/.6)}
@media(max-width:60rem){main{margin:.5rem;border-radius:20px;padding:1.2rem 1rem}}
h1{font-size:1.9rem;line-height:1.25;margin:.4rem 0}h2{margin-top:2.2rem;font-size:1.25rem;border-top:1px solid var(--line);padding-top:1.2rem}h3{font-size:1.05rem;margin-bottom:.2rem}
table{border-collapse:collapse;width:100%;font-size:.92rem;margin:1rem 0;background:var(--card)}th,td{border:1px solid var(--line);padding:.5rem .6rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:var(--tint)}
.meta{color:var(--muted);font-size:.92rem}.note{background:var(--tint);border-left:4px solid var(--accent);border-radius:8px;padding:.6rem 1rem;margin:1rem 0}
.toc{columns:2;font-size:.95rem}@media(max-width:600px){.toc{columns:1}}
.panel{border:1px solid var(--line);border-radius:18px;background:var(--card);box-shadow:0 6px 18px rgb(22 35 29/.06);padding:.4rem 1.2rem .8rem;margin:1.2rem 0}.panel h2{border:0;padding:0;margin:.9rem 0 .4rem;font-size:1.1rem}
.actions{display:flex;flex-wrap:wrap;gap:.6rem}.actions a{display:inline-flex;min-height:44px;align-items:center;padding:0 1.2rem;border-radius:8px;text-decoration:none;font-weight:600;background:var(--accent);color:#fff}
.scroll{overflow-x:auto}.up{font-size:.85rem}html{scroll-behavior:smooth}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}"""

# Same layout, items and order as the SPA header (web/src/SiteChrome.tsx SITE_NAV): change both together.
NAV = (("/#/welcome", "Home"), ("/#/pricing", "Pricing"), ("/status", "Status"), ("/privacy", "Privacy"))
FOOT = (("/#/pricing", "Pricing"), ("/status", "Service status"), ("/download", "Download"), ("/privacy", "Privacy"), ("/terms", "Terms"), ("/data-deletion", "Delete my data"), ("/#/login", "Sign in"))


def shell(title: str, body: str, *, head: str = "", css: str = "", path: str = "") -> str:
    cur = lambda h: ' aria-current="page"' if h == path else ""  # noqa: E731
    nav = "".join(f'<a href="{h}"{cur(h)}>{l}</a>' for h, l in NAV)
    rows = "".join(f'<a class="sc-row" href="{h}"{cur(h)}>{l}</a>' for h, l in NAV)
    foot = "".join(f'<a href="{h}">{l}</a>' for h, l in FOOT)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{head}'
            f'<title>{escape(title)}</title><style>{CSS}{css}</style>'
            f'<header><div class="sc-bar"><a class="brand" href="/#/welcome" aria-label="LARIS home"><img src="/brand/laris-logo.png" alt="LARIS" width="131" height="28"></a>'
            f'<nav class="sc-nav" aria-label="Pages">{nav}</nav><a class="sc-cta" href="/#/login">Sign in</a>'
            f'<details class="sc-menu"><summary>Menu</summary><nav class="sc-sheet" aria-label="Pages">{rows}<a class="sc-row sign" href="/#/login">Sign in</a></nav></details></div></header>'
            f'<main id="main">{body}</main>'
            f'<footer><div class="foot"><a href="/#/welcome" aria-label="LARIS home"><img src="/brand/laris-logo-dark.png" alt="LARIS" width="131" height="28"></a>'
            f'<nav aria-label="Footer">{foot}</nav><p class="small">LARIS by SPARK SURGE · Johor, Malaysia</p></div></footer></html>')
