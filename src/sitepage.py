"""Shared frame for the server-rendered public pages (/status, /privacy, /terms, /data-deletion): the same floating glass header as the SPA (no-JS <details> menu on phones), footer links.
One same-origin script (/skin.js) applies the saved background and, when this browser is signed in, turns "Sign in" into "Open LARIS"; so the Content-Security-Policy stays strict."""
from html import escape

from .own import own

CSS = """:root{color-scheme:light;--ink:#121417;--muted:#3c434b;--line:#dbe2e8;--accent:#121417;--bg:#eef4f8;--card:#fff;--tint:#e2f2fa}
*{box-sizing:border-box}body{margin:0;font:15px/1.65 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:var(--ink);background:linear-gradient(160deg,#021626,#063d62) fixed}
body::before{content:"";position:fixed;inset:0;z-index:-1;background:radial-gradient(518px circle at 18% 13%,rgb(0 180 216/.8),transparent),radial-gradient(518px circle at 93% 42%,rgb(4 102 168/.8),transparent),radial-gradient(518px circle at 44% 97%,rgb(77 210 234/.8),transparent),linear-gradient(160deg,#021626,#063d62)}
a{color:var(--accent)}a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
footer{padding:64px 16px 16px;color:#d6e4ec}.foot{max-width:72rem;margin:0 auto;padding:40px 24px 20px;border-radius:28px;background:#06202f;box-shadow:0 34px 68px -34px rgb(0 10 20/.6)}
.foot-top{display:grid;gap:32px}.foot-brand p{max-width:34ch;margin:12px 0;font-size:.95rem;line-height:1.5}.foot-cols{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:28px 20px}
footer h2{margin:0 0 4px;padding:0;border:0;font-size:.95rem;font-weight:700;letter-spacing:0;color:#fff}footer ul{margin:0;padding:0;list-style:none}
footer a{display:inline-flex;min-height:44px;align-items:center;color:inherit;font-size:.92rem;text-decoration:none;overflow-wrap:anywhere}footer a:hover{color:#fff;text-decoration:underline;text-underline-offset:4px}
.foot-end{margin:28px 0 0;padding-top:16px;border-top:1px solid rgb(255 255 255/.16);font-size:.85rem}.foot img{height:28px;width:auto}
@media(min-width:640px){.foot-cols{grid-template-columns:repeat(auto-fit,minmax(130px,1fr))}.foot{padding:48px 40px 20px}}@media(min-width:1024px){.foot-top{grid-template-columns:minmax(0,4fr) minmax(0,9fr);gap:56px}}@media(min-width:640px) and (pointer:fine){footer li a{min-height:34px}}
footer a:focus-visible{outline:3px solid #7fd8ff;outline-offset:2px}
main{max-width:56rem;margin:1.5rem auto;padding:2.4rem clamp(1rem,4vw,2.75rem);background:rgb(255 255 255/.9);border:1px solid rgb(255 255 255/.6);border-radius:28px;box-shadow:0 34px 68px -34px rgb(0 10 20/.6)}
@media(max-width:60rem){main{margin:.5rem;border-radius:20px;padding:1.4rem 1rem}}
h1{font-size:clamp(1.9rem,3.4vw,2.5rem);line-height:1.15;letter-spacing:-.02em;font-weight:700;margin:.2rem 0 .6rem}h2{margin-top:2.4rem;font-size:1.3rem;letter-spacing:-.01em;border-top:1px solid var(--line);padding-top:1.4rem;scroll-margin-top:6rem}h3{font-size:1.05rem;margin-bottom:.2rem}
main p a,main li a,main td a{color:#0a4aa0;font-weight:500;text-decoration-thickness:1px;text-underline-offset:3px}main p a:hover,main li a:hover,main td a:hover{color:#06306b;text-decoration-thickness:2px}
code{font-size:.88em;padding:.1em .4em;border-radius:6px;background:var(--tint)}
table{border-collapse:separate;border-spacing:0;width:100%;font-size:.92rem;margin:1rem 0;background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:0 8px 22px -18px rgb(0 12 24/.5)}
th,td{border-bottom:1px solid var(--line);padding:.7rem .9rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}tr:last-child td{border-bottom:0}th+th,td+td{border-left:1px solid var(--line)}
th{background:var(--tint);font-size:.75rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#2c3a46}tr:nth-child(even) td{background:#f7fafc}tr:hover td{background:#eef6fb}
.meta{color:var(--muted);font-size:.95rem}.note{background:var(--tint);border-left:4px solid var(--accent);border-radius:10px;padding:.7rem 1rem;margin:1rem 0}
.toc{columns:2;column-gap:1.5rem;font-size:.95rem;padding-left:1.6rem}.toc li{break-inside:avoid;margin:.1rem 0}.toc li::marker{color:var(--muted);font-weight:600}
.toc a{display:flex;align-items:center;justify-content:space-between;gap:.5rem;min-height:40px;padding:.3rem .7rem;margin-left:-.3rem;border-radius:12px;color:var(--ink);font-weight:500;text-decoration:none;transition:background .2s,padding-left .2s}
.toc a::after{content:"›";font-size:1.2rem;opacity:.35;transition:transform .2s,opacity .2s}.toc a:hover,.toc a:focus-visible{background:var(--tint);padding-left:1rem}.toc a:hover::after{opacity:1;transform:translateX(3px)}@media(max-width:600px){.toc{columns:1}}
.panel{border:1px solid var(--line);border-radius:20px;background:var(--card);box-shadow:0 10px 26px -20px rgb(0 12 24/.45);padding:.6rem 1.4rem 1.1rem;margin:1.3rem 0}.panel h2{border:0;padding:0;margin:1rem 0 .5rem;font-size:1.15rem}
.actions{display:flex;flex-wrap:wrap;gap:.6rem}.actions a,a.chip,a.dl{display:inline-flex;align-items:center;gap:.45rem;min-height:44px;padding:0 1.3rem;border-radius:999px;text-decoration:none;font-weight:600;background:#121417;color:#fff;box-shadow:0 8px 18px -12px rgb(0 12 24/.7);transition:transform .2s,background .2s,box-shadow .2s}
.actions a::after{content:"→";transition:transform .2s}.actions a:hover::after{transform:translateX(3px)}.actions a+a{background:#fff;color:var(--ink);border:1.5px solid #121417;box-shadow:none}
.actions a:hover,a.chip:hover,a.dl:hover{transform:translateY(-1px);background:#2a2f36;color:#fff}.actions a+a:hover{background:var(--tint);color:var(--ink)}
a.chip{min-height:38px;padding:0 1rem;font-size:.88rem;background:#fff;color:var(--ink);border:1.5px solid var(--line);box-shadow:none}a.chip:hover{border-color:#121417;background:#fff;color:var(--ink)}
a.dl{min-height:38px;padding:0 1rem;font-size:.88rem;font-weight:600}a.dl::before{content:"↓";font-weight:700}tr:has(.dl) td{vertical-align:middle}tr:has(.dl) td+td{white-space:nowrap}main td a.dl{color:#fff;text-decoration:none}
.actions a:focus-visible,a.chip:focus-visible,a.dl:focus-visible,.toc a:focus-visible{outline:3px solid #0a4aa0;outline-offset:2px}
.who{display:inline-grid;place-items:center;width:28px;height:28px;margin-left:-8px;border-radius:999px;background:#fff;color:#121417;font-size:.75rem;font-weight:700}.scroll{overflow-x:auto}.up{font-size:.85rem}html{scroll-behavior:smooth}@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}.toc a,.actions a,a.chip,a.dl{transition:none}}"""

# The backgrounds and light panel tints of web/src/ocean.css (ocean is the default above): change both together. Smoke needs light text, so it stays white here.
BACKDROPS = {
    "aurora": "radial-gradient(46% 46% at 16% 22%,#14c58b,transparent 64%),radial-gradient(40% 42% at 86% 20%,#6a4cf0,transparent 66%),radial-gradient(50% 46% at 52% 92%,#1b6fe0,transparent 66%),linear-gradient(160deg,#08243a,#0a1f3a)",
    "graphite": "radial-gradient(60% 50% at 30% 20%,#8a8a8a,transparent 70%),linear-gradient(135deg,#25272b,#55555a 55%,#34322f)",
    "sand": "radial-gradient(60% 50% at 25% 20%,#f1e6d3,transparent 70%),linear-gradient(135deg,#d9c9ae,#a98f6f 52%,#5f4d3a)",
    "sunset": "radial-gradient(50% 46% at 20% 18%,#ffc27a,transparent 66%),linear-gradient(135deg,#ff9f5a,#e5607f 55%,#8d4fa8)",
}
TINTS = {"grey": "228 232 236", "champagne": "250 241 224", "ice": "224 240 255", "rose": "255 232 240"}
SKIN = ":root[data-lite] *{-webkit-backdrop-filter:none!important;backdrop-filter:none!important}" + "".join(f':root[data-bg="{k}"] body::before{{background:{v}}}' for k, v in BACKDROPS.items()) + "".join(
    f':root[data-glass="{k}"] .sc-bar,:root[data-glass="{k}"] main{{background:rgb({v}/.88)}}' for k, v in TINTS.items())

# The bar on top, as SITE_NAV in web/src/SiteChrome.tsx: change both together. Product and Community open a panel of tiles (/skin.js); a business's own server has neither, and keeps Status and Support in the bar.
NAV = (("/#/welcome", "Product"), ("/#/support", "Community"), ("/#/developers", "Developers"), ("/download", "Downloads"), ("/#/pricing", "Pricing"))
OWN_NAV = (("/download", "Downloads"), ("/status", "Status"), ("/#/support", "Support"))
# What Product opens: PRODUCTS in web/src/SiteChrome.tsx.
PRODUCTS = (
    ("/#/product/web", "LARIS on the web", "Quotes, orders, invoices and payments in your browser", "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z M3 12h18 M12 3c5 5 5 13 0 18 M12 3c-5 5-5 13 0 18"),
    ("/#/product/builder", "LARIS Builder", "Your website and your forms, made in one place", "M4 20l1-4 11-11 3 3-11 11z M14 7l3 3"),
    ("/#/product/shop", "LARIS Websites", "Pages with your products, where customers ask for a price", "M4 10v10h16V10 M3 10l2-6h14l2 6z M9 20v-5h6v5"),
    ("/#/product/forms", "LARIS Forms", "Forms for customers; their picks become a quote", "M9 4h6v3H9z M7 5H6a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-1 M9 12h6 M9 16h6"),
    ("/#/product/desktop", "LARIS Desktop", "The app for Windows and Linux", "M3 5h18v11H3z M9 20h6 M12 16v4"),
    ("/#/product/android", "LARIS for Android", "Jobs, deliveries and customers on your phone", "M7 3h10v18H7z M11 18h2"),
    ("/#/enterprise", "LARIS Enterprise", "All of LARIS on a server you own", "M4 4h16v7H4z M4 13h16v7H4z M8 7.5h.01 M8 16.5h.01"),
    ("/#/product/ai", "AI tools and API", "Connect Claude, ChatGPT or your own program", "M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z M19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"),
)
# What Community opens: COMMUNITY in web/src/SiteChrome.tsx.
COMMUNITY = (
    ("/#/forum", "Forum", "Ask other shops and our team", "M4 5h16v11H9l-5 4z"),
    ("/#/support", "Learn", "Guides with pictures, and the first steps", "M5 4h6a2 2 0 0 1 2 2v14a2 2 0 0 0-2-2H5z M21 4h-6a2 2 0 0 0-2 2v14a2 2 0 0 1 2-2h6z"),
    ("/#/problems", "Problems and fixes", "What a message means and what to do about it", "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z M21 21l-4.3-4.3"),
    ("/#/community", "Community Edition", "LARIS on your own computer, with the plan you have", "M15 20v-1.5a3.5 3.5 0 0 0-3.5-3.5h-4A3.5 3.5 0 0 0 4 18.5V20 M9.5 12a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7z M19 8v6 M16 11h6"),
    ("/#/report", "Report a bug", "Tell our team. You need no account", "M12 3l10 18H2z M12 10v5 M12 18h.01"),
    ("/#/security", "Security reports", "Found a weakness? Tell us privately", "M6 11h12v9H6z M8 11V8a4 4 0 0 1 8 0v3"),
    ("/status", "Service status", "What works right now, and the last 90 days", "M3 12h4l3-8 4 16 3-8h4"),
)
PAPERS = ("/privacy", "/terms", "/data-deletion")  # part of Support: it is lit in the menu, and each page starts with the way back
# The columns beside the products, as FOOT in web/src/SiteChrome.tsx.
FOOT = (
    ("Resources", (("/#/pricing", "Pricing"), ("/download", "Downloads"), ("/#/developers", "Developers"), ("/#/community", "Community Edition"), ("https://github.com/larisniaga", "GitHub"), ("/#/login", "Sign in"))),
    ("Help", (("/#/support", "Support"), ("/#/problems", "Problems and fixes"), ("/#/report", "Report a problem"), ("/#/security", "Security reports"), ("/status", "Service status"))),
    ("Legal", (("/privacy", "Privacy"), ("/terms", "Terms"), ("/data-deletion", "Delete my data"))),
)
SALES = "larisniagaofficial@gmail.com"  # as in web/src/ContactUs.tsx

SOLD = ("/#/welcome", "/#/pricing", "/#/enterprise", "/#/developers", "/#/community", "/#/forum", "/#/security", "https://github.com/larisniaga", "/terms", "/data-deletion")  # not on a business's own server (src/own.py)


def shell(title: str, body: str, *, head: str = "", css: str = "", path: str = "") -> str:
    cur = lambda h: ' aria-current="page"' if h == path else ' aria-current="true"' if h == "/#/support" and path in PAPERS else ""  # noqa: E731
    if path in PAPERS:
        body = '<p><a class="chip" href="/#/support?at=legal">&larr; Support</a></p>' + body
    kept = lambda links: [x for x in links if not (own() and x[0] in SOLD)]  # noqa: E731
    ico = lambda d: f'<span class="sc-ico"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{d}"/></svg></span>'  # noqa: E731
    chev = '<svg class="sc-chev" aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 9l6 6 6-6"/></svg>'
    tiles = {"Product": PRODUCTS, "Community": COMMUNITY}
    lit = {"Community": path == "/status" or path in PAPERS}
    here = lambda l: ' aria-current="true"' if lit.get(l) else ""  # noqa: E731
    menu = lambda l: (f'<div class="sc-prod"><button type="button" class="sc-link" aria-expanded="false" aria-controls="sc-{l}"{here(l)}>{l}{chev}</button><div class="sc-panel" id="sc-{l}"><div class="sc-grid">'  # noqa: E731
                      + "".join(f'<a class="sc-item" href="{h}"{cur(h)}>{ico(d)}<span><b>{n}</b><small>{x}</small></span></a>' for h, n, x, d in tiles[l]) + '</div></div></div>')
    group = lambda l: f'<details class="sc-group"><summary{here(l)}>{l}{chev}</summary>' + "".join(f'<a class="sc-item" href="{h}">{ico(d)}<b>{n}</b></a>' for h, n, _, d in tiles[l]) + '</details>'  # noqa: E731
    bar = OWN_NAV if own() else NAV
    nav = "".join(menu(l) if l in tiles else f'<a class="sc-link" href="{h}"{cur(h)}>{l}</a>' for h, l in bar)
    rows = "".join(group(l) if l in tiles else f'<a class="sc-row" href="{h}"{cur(h)}>{l}</a>' for h, l in bar)
    enter = '<a class="sc-cta" href="/#/login">Sign in</a>' if own() else '<a class="sc-link" href="/#/login">Sign in</a><a class="sc-cta" href="/#/register">Get started</a>'
    cols = (() if own() else (("Our products", [(h, n) for h, n, _, _ in PRODUCTS]),)) + tuple((t, kept(x)) for t, x in FOOT)
    foot = "".join(f'<div><h2>{t}</h2><ul>' + "".join(f'<li><a href="{h}">{l}</a></li>' for h, l in x) + '</ul></div>' for t, x in cols)
    mail = "" if own() else f'<ul><li><a href="mailto:{SALES}">{SALES}</a></li></ul>'
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="icon" type="image/png" href="/brand/laris-{"enterprise" if own() else "mark"}.png">{head}'
            f'<title>{escape(title)}</title><style>{CSS}{SKIN}{css}</style><link rel="stylesheet" href="/bar.css?v=2"><script src="/skin.js?v=6"></script>'
            f'<header class="sc-head"><div class="sc-bar"><a class="sc-logo" href="/#/welcome" aria-label="LARIS home"><img src="/brand/laris-logo.png" alt="LARIS" width="131" height="28"></a>'
            f'<nav class="sc-nav" aria-label="Pages">{nav}</nav><div class="sc-right">{enter}</div>'
            f'<details class="sc-menu"><summary>Menu</summary><div class="sc-sheet"><nav aria-label="Pages">{rows}</nav><div class="sc-sheet-foot"><span></span>{enter}</div></div></details></div></header>'
            f'<main id="main">{body}</main>'
            f'<footer><div class="foot"><div class="foot-top"><div class="foot-brand"><a href="/#/welcome" aria-label="LARIS home"><img src="/brand/laris-logo-dark.png" alt="LARIS" width="131" height="28"></a>'
            f'<p>Quotes, orders, deliveries and payments for small businesses, in one place.</p>{mail}</div>'
            f'<nav aria-label="Footer" class="foot-cols">{foot}</nav></div><p class="foot-end">LARIS by Solventure Technologies · Johor, Malaysia</p></div></footer></html>')
