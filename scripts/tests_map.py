"""Write docs/tests.svg: one treemap. Each bordered box is a part of LARIS, sized by its test count; each green square inside is one automated test
(hold the mouse over it for its file). The areas are the first match in AREAS; a test file that matches none lands in "Running and support".
Run: python scripts/tests_map.py   (re-run after adding tests)"""
import collections, math, pathlib, re, subprocess, sys

AREAS = [(name, re.compile(rule)) for name, rule in (
    ("3D printing", "print3d|seed_3dprint"),
    ("Own server", "enterprise|release|own_server|overview|doctor|first_owner|stores|cloud"),
    ("Plans and licences", "license|plan_finder|badge|billing|free_tier"),
    ("Privacy", "privacy|pii|retention|consent|delete_business|no_reading|audit|log_hygiene"),
    ("AI and connections", "ai_|mcp|rag|ilmu|eval|connect$|public_api|missing_info|developer"),
    ("Security and sign-in", "security|hardening|dos_|auth|app_approval|app_role|email_2fa|google|passkeys|two_step|signup|invites|perm|role|rls|webhook_t|bootstrap|step5"),
    ("Documents", "chain_db|doc_|layout|paper|accept|mail_templates|import_sent"),
    ("Money", "receivables|duitnow|billplz|payment|deposits|bills|bukku|accounting|revenue|insights|reports|fx|finpack"),
    ("Tax and e-Invoice", "myinvois|einvoice|tin_|sst"),
    ("Orders and delivery", "chain|jobs|whole_order|flow|track|batch_b|wave2"),
    ("Chat", "telegram|channels|chat_check|bot_"),
    ("New markets", "jssez|opportun|readiness|cohorts|crossborder|shipping|landed|import_guide|passport|packs"),
    ("Buying, stock, catalogue", "suppliers|buyside|ocr|tabular|catalog|listings|availability|rfq"),
    ("Quotes and prices", "pricing|quotes|tiers|line_unit|ask_defaults|templates|validate|wave3|^api$"),
    ("Customers and shop", "customers|contact_import|shop|batch_|features|samples"),
    ("Email, alerts", "mail|push|fcm"),
    ("Running and support", "."),
)]


def lines(folder, ending, rule):
    """How many lines of a program's own tests match, without running its tools."""
    return sum(len(re.findall(rule, f.read_text(encoding="utf-8"), re.M)) for f in pathlib.Path(folder).rglob(ending) if not {"node_modules", "target", "dist", "build"} & set(f.parts))


out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], capture_output=True, text=True).stdout
files = collections.Counter(m.group(1) for l in out.splitlines() if (m := re.match(r"(tests/[^:]+)::", l)))
if not files:
    sys.exit("pytest found no tests:\n" + out[-800:])
areas = collections.defaultdict(list)
for f, n in sorted(files.items()):
    name = f.removeprefix("tests/test_").removesuffix(".py")
    areas[next(a for a, rule in AREAS if rule.search(name))].append((f, n))
areas["Website"].append(("web: npm test", lines("web", "*.test.*", r"^\s*(?:test|it)\(")))
areas["Desktop app"].append(("desktop: cargo test", lines("desktop", "*.rs", r"^\s*#\[test\]") - lines("desktop", "*.rs", r"^\s*#\[ignore")))
areas["Android app"].append(("mobile: flutter test", lines("mobile/test", "*_test.dart", r"^\s*(?:test|testWidgets)\(")))
size = {a: sum(n for _, n in fs) for a, fs in areas.items()}
total = sum(size.values())

W, H, PAD, HEAD, TOP, EXTRA = 1000, 900, 5, 19, 62, 14  # EXTRA: header cost in test-squares, so small areas still fit a label
FONT = 'font-family="sans-serif"'


def tile(items, x, y, w, h):
    """Slice-and-dice: split the sorted list in two halves of near-equal weight along the longer side."""
    if len(items) == 1:
        return [(items[0][0], x, y, w, h)]
    tot, acc, k = sum(i[1] for i in items), 0, 0
    while k < len(items) - 1 and acc + items[k][1] / 2 < tot / 2:
        acc += items[k][1]; k += 1
    k = max(k, 1)
    f = sum(i[1] for i in items[:k]) / tot
    if w >= h:
        return tile(items[:k], x, y, w * f, h) + tile(items[k:], x + w * f, y, w * (1 - f), h)
    return tile(items[:k], x, y, w, h * f) + tile(items[k:], x, y + h * f, w, h * (1 - f))


items = sorted(((a, n + EXTRA) for a, n in size.items()), key=lambda i: -i[1])
body = []
for a, x, y, w, h in tile(items, 0, 0, W - 2 * PAD, H):
    n, x, y = size[a], x + PAD, y + TOP
    bw, bh = w - 2 * PAD, h - HEAD - PAD
    cols = max(1, min(n, round(math.sqrt(n * bw / bh))))
    rows = math.ceil(n / cols)
    cw, ch = bw / cols, bh / rows
    i, squares = 0, ""
    for f, k in areas[a]:
        squares += f"<g><title>{f}: {k} tests</title>" + "".join(
            f'<rect x="{x + PAD + (j % cols) * cw + 1:.1f}" y="{y + HEAD + (j // cols) * ch + 1:.1f}" width="{cw - 2:.1f}" height="{ch - 2:.1f}" rx="2" fill="#2ea043"/>'
            for j in range(i, i + k)) + "</g>"
        i += k
    body.append(f'<g><rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{w - 2:.1f}" height="{h - 2:.1f}" rx="4" fill="none" stroke="#8b949e" stroke-width="1.5"/>'
                f'<text x="{x + 7:.1f}" y="{y + 15:.1f}" fill="#fff" {FONT} font-size="12" font-weight="bold">{a} ({n})</text>{squares}</g>')

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{TOP + H + 6}" viewBox="0 0 {W} {TOP + H + 6}">'
       f'<rect width="100%" height="100%" fill="#0d1117"/>'
       f'<text x="10" y="24" fill="#fff" {FONT} font-size="16">{total:,} automated tests in {len(size)} parts of LARIS</text>'
       f'<text x="10" y="44" fill="#8b949e" {FONT} font-size="12">Each bordered box is one part of LARIS; the bigger the box, the more tests it has. Each green square is one automated test.</text>'
       + "".join(body) + "</svg>")
open("docs/tests.svg", "w", encoding="utf-8").write(svg)
print(total, dict(size), "from", len(files), "test files; everything else:", *(f[11:-3] for f, _ in areas["Running and support"]))
