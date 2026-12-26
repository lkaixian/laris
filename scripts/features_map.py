"""Write docs/features.svg: one treemap. Each bordered box is an area of LARIS, sized by how many features it has;
each cell inside is one feature, coloured by how far it got. The statuses are kept by hand below, from docs/BUILD_LOG.md.
Run: python scripts/features_map.py   (after the live site is updated, move what was under N to G)"""
import html, math

G, N, A, R = "g", "n", "a", "r"
COLOR = {G: "#23803a", N: "#1f6feb", A: "#9a6700", R: "#6e7681"}
LEGEND = {G: "Live now", N: "Built and tested, comes with the next update", A: "Built and tested, not switched on yet (needs an account, a service or a decision)", R: "Not built or not done yet"}


def area(live="", new="", waits="", no=""):
    return [(f.strip(), s) for s, text in ((G, live), (N, new), (A, waits), (R, no)) for f in text.split(";") if f.strip()]


FEATURES = {
    "Enquiries and chat": area("Telegram bot for each shop; Voice notes to text; AI turns a message into lines; Answers 'do you have it?'; Enquiry form and shop QR; Inbox, who answers how fast; "
        "Customers book a visit; Staff linked by Telegram", "", "WhatsApp chat straight in"),
    "Quotes": area("Prices by rules, not by AI; Lowest margin guard; Discount limits; Owner approves; PDF, Excel and CSV; Customer accepts online; Versions, options, add-ons; Price lists, quantity prices; "
        "Other currencies, daily rates; 3D print quote from the file; Follow-ups; Trade templates", "Quote typed by hand; Quote by WhatsApp link; Papers in the shop's language"),
    "Orders and jobs": area("Job board; Late and on-track; Deposit before work; Materials leave stock; Machine and staff bookings; Comments and photos; Customer purchase order", "The next step on every order"),
    "Delivery": area("Delivery order; Signature, photo, place; QR to sign a delivery; Driver's route; Returns and rework; Tracking page"),
    "Papers": area("Your look for each paper; Letterhead and chop", "Your own wording; Email in the shop's look; One link from quote to receipt; Tells you when an email failed", "Copy your look from a photo"),
    "Getting paid": area("Proforma, invoice, receipt; Credit notes; DuitNow QR; Up to 5 own QR codes; Reads the payment slip; Money owed by age; Payment reminders; Matches the bank statement; Repeating invoices; Credit limits",
        "Cash, TNG, cheque by hand; Customer says 'I have paid'; Money given back", "Online payment, Billplz", "Card charged by itself"),
    "Tax and accounting": area("SST sheet; Xero and QuickBooks files", "", "Financing pack; e-Invoice to LHDN; Monthly e-Invoice; Send to Bukku", "e-Invoice digital signature; Supplier bills to Bukku"),
    "Buying and stock": area("Ask suppliers by chat; Prices from Excel, Word, PDF; Compare their answers; Cost rise alerts; Supplier orders, goods in; Supplier scorecards; A page for each supplier; Stock by place and batch; "
        "Barcodes, when to reorder", "Bills to pay; LARIS Connect: orders between shops", "Prices from a photo", "Connect: delivery and invoice too"),
    "Catalogue and shop": area("Online shop, your design; Price tiers by size; Categories and search", "", "Catalogue from one photo; Clean product pictures", "Shopee, Lazada, TikTok Shop"),
    "Customers": area("Everything on one customer; Customer's own page; Loyalty points; Asks for a review; Finds quiet customers; Import from Excel or phone"),
    "Your numbers": area("Business report, targets; Profit on each job; Cash and demand forecast; Business health score; Odd prices, double invoices; Morning briefing"),
    "New markets": area("Checks by kind of buyer; JS-SEZ readiness; Supplier Passport; Energy and carbon record", "", "Opportunity board; Import guide, full cost; Shipping companies"),
    "Sign-in and roles": area("Own roles; Invitations; Several businesses; Two-step sign-in; Passkeys; Approve on your phone; Recovery codes; Allowed networks; Activity log", "Only approved devices; Your own picture; Several two-step ways at once; Two-step for everybody", "Sign in with Google", "Sign in with Apple"),
    "Privacy and data": area("Each business sees its own; Consent and breach records; Export or erase a person; Delete the business; Storage bar; Daily backup; Admin pages hide your records", "",
        "A database for each business", "Checked by a lawyer"),
    "AI and connections": area("Ask LARIS, from your records; AI usage limits; Plugin for AI tools; Price API; Event messages; Calendar feed", "AI search understands questions"),
    "Help and support": area("Guides with pictures; Help desk; Guided tour; Status page; System check; Developer pages", "Shorter menu, clearer Support", "Help desk by email"),
    "Plans and licences": area("Free to Pro plans; Plan finder; Signed licence keys; Custom licences", "Gradient badges", "Pay the plan online, Billplz"),
    "Desktop app (beta)": area("Windows and Linux; Quotes, orders, records; Shop editor; Last data shown offline; English, Malay, Chinese", "Own shortcuts and menu; Your look and Home; Payments, SST, e-Invoice check", "", "Tamil on the desktop"),
    "Android app (beta)": area("Approve sign-ins; Phone alerts; Enquiries, jobs, deliveries; Sign for a delivery", "Several accounts", "", "Chinese and Tamil on the phone; iPhone app"),
    "Own server (alpha)": area("Windows, one file; Docker; Setup window and console; Health check, backup, go back", "Linux, one file; Updates over the internet; Repair; Your own home page", "Reach it from anywhere"),
    "Languages and look": area("English; Malay; Chinese; Tamil; Dark mode; Choice of backgrounds", "Your own colours; Each person's own Home; Errors in 4 languages", "", "Checked by native speakers"),
}

W, PAD, HEAD, TOP = 1000, 6, 20, 116
FONT = 'font-family="sans-serif"'


def tile(items, x, y, w, h):
    """Slice-and-dice: split the sorted list in two halves of near-equal weight along the longer side."""
    if len(items) == 1:
        return [(items[0][0], x, y, w, h)]
    total, acc, k = sum(i[1] for i in items), 0, 0
    while k < len(items) - 1 and acc + items[k][1] / 2 < total / 2:
        acc += items[k][1]; k += 1
    k = max(k, 1)
    f = sum(i[1] for i in items[:k]) / total
    if w >= h:
        return tile(items[:k], x, y, w * f, h) + tile(items[k:], x + w * f, y, w * (1 - f), h)
    return tile(items[:k], x, y, w, h * f) + tile(items[k:], x, y + h * f, w, h * (1 - f))


def cells(n, w, h):
    """Grid columns for n equal cells in w x h so cells are as square as possible."""
    cols = max(1, min(n, round(math.sqrt(n * w / h))))
    return cols, math.ceil(n / cols)


def wrap(s, w):
    cap = max(4, int(w / 6.3)); out, cur = [], ""
    for word in s.split():
        if cur and len(cur) + 1 + len(word) > cap: out.append(cur); cur = word
        else: cur = f"{cur} {word}".strip()
    return out + [cur]


total = sum(len(v) for v in FEATURES.values())
count = {s: sum(1 for v in FEATURES.values() for _, t in v if t == s) for s in COLOR}
H = 1240
items = sorted(((k, len(v)) for k, v in FEATURES.items()), key=lambda i: -i[1])
body = []
for name, x, y, w, h in tile(items, 0, 0, W - 2 * PAD, H):
    x, y = x + PAD, y + TOP
    feats = FEATURES[name]
    cols, rows = cells(len(feats), w - 2 * PAD, h - HEAD - PAD)
    cw, ch = (w - 2 * PAD) / cols, (h - HEAD - PAD) / rows
    g = [f'<rect x="{x + 1:.1f}" y="{y + 1:.1f}" width="{w - 2:.1f}" height="{h - 2:.1f}" rx="4" fill="none" stroke="#8b949e" stroke-width="1.5"/>',
         f'<text x="{x + 8:.1f}" y="{y + 15:.1f}" fill="#fff" {FONT} font-size="12" font-weight="bold">{name} ({len(feats)})</text>']
    for i, (f, st) in enumerate(feats):
        cx, cy = x + PAD + (i % cols) * cw, y + HEAD + (i // cols) * ch
        lines = wrap(f, cw - 8)[:int((ch - 6) / 12)]
        txt = "".join(f'<text x="{cx + 5:.1f}" y="{cy + 14 + j * 12:.1f}" fill="#fff" {FONT} font-size="10.5">{html.escape(l)}</text>' for j, l in enumerate(lines))
        g.append(f'<g><title>{html.escape(f)}: {LEGEND[st]}</title><rect x="{cx + 1:.1f}" y="{cy + 1:.1f}" width="{cw - 2:.1f}" height="{ch - 2:.1f}" rx="2" fill="{COLOR[st]}"/>{txt}</g>')
    body.append("".join(g))

leg = [f'<rect x="{10 + i % 2 * 540}" y="{58 + i // 2 * 22}" width="12" height="12" rx="2" fill="{COLOR[s]}"/>'
       f'<text x="{28 + i % 2 * 540}" y="{68 + i // 2 * 22}" fill="#c9d1d9" {FONT} font-size="12">{LEGEND[s]}: {count[s]}</text>' for i, s in enumerate(COLOR)]
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{TOP + H + 6}" viewBox="0 0 {W} {TOP + H + 6}">'
       f'<rect width="100%" height="100%" fill="#0d1117"/>'
       f'<text x="10" y="24" fill="#fff" {FONT} font-size="16">{total} features in {len(FEATURES)} parts of LARIS, and how far each one got</text>'
       f'<text x="10" y="44" fill="#8b949e" {FONT} font-size="12">Each bordered box is a part of LARIS; the bigger the box, the more features it has. Each coloured cell is one feature.</text>'
       + "".join(leg) + "".join(body) + "</svg>")
open("docs/features.svg", "w", encoding="utf-8").write(svg)
print(total, count)
