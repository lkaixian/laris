// The samples on the developer pages. tests/test_developer_pages.py runs the two worked examples and both signature checks.
export const ANSWER = `{
  "lines": [
    {
      "recipe_key": "signboard_60x30",
      "description": "Signboard 60 x 30 cm",
      "qty": "2",
      "uom": "pcs",
      "unit_price": "85.00",
      "line_total": "170.00"
    }
  ],
  "total": "170.00",
  "currency": "RM",
  "below_margin_floor": false,
  "needs_review": [],
  "ai_used": false
}`
export const LANGUAGES = ['curl', 'Python', 'Node.js'] as const
export type Language = typeof LANGUAGES[number]
export const ASK = (host: string): Record<Language, string> => ({
  curl: `# what can be priced
curl -H "X-API-Key: YOUR_API_KEY" \\
  ${host}/api/v1/recipes

# the price of two signboards
curl -X POST ${host}/api/v1/quote-price \\
  -H "X-API-Key: YOUR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"items":[{"recipe_key":"signboard_60x30","qty":2}]}'`,
  Python: `import os, requests

laris = requests.Session()
laris.headers["X-API-Key"] = os.environ["LARIS_API_KEY"]

# what can be priced
products = laris.get("${host}/api/v1/recipes").json()

# the price of two signboards
r = laris.post("${host}/api/v1/quote-price",
               json={"items": [{"recipe_key": "signboard_60x30", "qty": 2}]})
r.raise_for_status()
print(r.json()["total"])`,
  'Node.js': `const headers = {
  'X-API-Key': process.env.LARIS_API_KEY,
  'Content-Type': 'application/json',
}

// what can be priced
const products = await (await fetch('${host}/api/v1/recipes', { headers })).json()

// the price of two signboards
const r = await fetch('${host}/api/v1/quote-price', {
  method: 'POST', headers,
  body: JSON.stringify({ items: [{ recipe_key: 'signboard_60x30', qty: 2 }] }),
})
if (!r.ok) throw new Error((await r.json()).error.message)
console.log((await r.json()).total)`,
})
export const PY = `import hashlib, hmac

def is_from_laris(secret, body, header):
    mac = hmac.new(secret.encode(), body, hashlib.sha256)
    want = "sha256=" + mac.hexdigest()
    return hmac.compare_digest(want, header)

# body = the raw request body, before any JSON parsing
# header = the X-Laris-Signature request header`
export const JS = `import { createHmac, timingSafeEqual } from 'node:crypto'

function isFromLaris(secret, body, header) {
  const mac = createHmac('sha256', secret).update(body)
  const want = Buffer.from('sha256=' + mac.digest('hex'))
  const got = Buffer.from(header ?? '')
  return got.length === want.length && timingSafeEqual(got, want)
}
// body = the raw request body, before any JSON parsing
// header = the X-Laris-Signature request header`
export const MESSAGE = '{"event": "invoice.issued", "id": "3f0c...", "ref": "INV-2026-0012", "at": "2026-12-24T09:30:00+00:00"}'

export const FIRST = (host: string): Record<Language, string> => ({
  curl: `curl -H "X-API-Key: YOUR_API_KEY" \\
  ${host}/api/v1/recipes`,
  Python: `import os, requests

r = requests.get("${host}/api/v1/recipes",
                 headers={"X-API-Key": os.environ["LARIS_API_KEY"]})
r.raise_for_status()
for p in r.json():
    print(p["recipe_key"], p["description"], p["uom"])`,
  'Node.js': `const r = await fetch('${host}/api/v1/recipes', {
  headers: { 'X-API-Key': process.env.LARIS_API_KEY },
})
if (!r.ok) throw new Error((await r.json()).error.message)
for (const p of await r.json()) console.log(p.recipe_key, p.description, p.uom)`,
})
export const RECIPES = `[
  {
    "recipe_key": "signboard_60x30",
    "description": "Signboard 60 x 30 cm",
    "uom": "pcs"
  }
]`
export const PRICE_SERVER = (host: string) => `// price.mjs   run it: LARIS_API_KEY=... node price.mjs
import { createServer } from 'node:http'

// the products your page may ask about
const SHOWN = ['signboard_60x30']

createServer(async (req, res) => {
  const q = new URL(req.url, 'http://localhost').searchParams
  const product = q.get('product'), qty = Number(q.get('qty'))
  // no price: let the page say "ask us"
  let answer = { ask: true }
  if (SHOWN.includes(product) && qty > 0) {
    const r = await fetch('${host}/api/v1/quote-price', {
      method: 'POST',
      headers: {
        'X-API-Key': process.env.LARIS_API_KEY,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        items: [{ recipe_key: product, qty }],
      }),
    }).catch(() => null)
    const price = r?.ok ? await r.json() : null
    if (price && !price.needs_review.length)
      answer = { total: price.total }
  }
  res.writeHead(200, { 'Content-Type': 'application/json' })
  res.end(JSON.stringify(answer))
}).listen(process.env.PORT || 3000)`
export const RECEIVER = `# events.py   run it: LARIS_SECRET=... python events.py
import hashlib, hmac, json, os
from http.server import BaseHTTPRequestHandler, HTTPServer

SECRET = os.environ["LARIS_SECRET"].encode()
# forgotten on a restart: keep it in your database
seen = set()

class Events(BaseHTTPRequestHandler):
    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(min(size, 10_000))
        mac = hmac.new(SECRET, body, hashlib.sha256)
        want = "sha256=" + mac.hexdigest()
        got = self.headers.get("X-Laris-Signature") or ""
        if not hmac.compare_digest(want.encode(), got.encode()):
            return self.send_error(401)
        e = json.loads(body)
        if (e["event"], e["id"]) not in seen:
            seen.add((e["event"], e["id"]))
            # your own work goes here
            with open("events.jsonl", "a") as f:
                f.write(json.dumps(e) + "\\n")
        self.send_response(204)
        self.end_headers()

port = int(os.environ.get("PORT", 8000))
HTTPServer(("127.0.0.1", port), Events).serve_forever()`
export const SEARCH = `POST /api/mcp
Authorization: Bearer YOUR_TOKEN
Content-Type: application/json

{ "jsonrpc": "2.0", "id": 1, "method": "tools/call",
  "params": { "name": "search",
    "arguments": { "query": "signboard" } } }`
export const FOUND = `{ "passages": [
    { "source": "quotes", "id": "3f0c...",
      "title": "Quote QT-2026-0012 for [NAME_1]",
      "text": "sent. Signboard 60 x 30 cm x2 pcs at 85.00",
      "path": "#/doc/3f0c..." } ],
  "denied_sources": ["costs"],
  "truncated_sources": [] }`

export const LISTS = (host: string): Record<Language, string> => ({
  curl: `curl "${host}/api/v1/orders?status=todo&limit=50" \\
  -H "X-API-Key: YOUR_API_KEY"`,
  Python: `import os, requests

at = "${host}/api/v1/orders"
key = {"X-API-Key": os.environ["LARIS_API_KEY"]}
cursor = None
while True:
    r = requests.get(at, headers=key, timeout=10,
                     params={"status": "todo", "cursor": cursor})
    r.raise_for_status()
    for order in r.json()["orders"]:
        print(order["order_no"], order["due_on"], order["balance"])
    cursor = r.json()["next"]
    if not cursor:
        break`,
  'Node.js': `const at = '${host}/api/v1/orders'
const headers = { 'X-API-Key': process.env.LARIS_API_KEY }
let cursor = ''
do {
  const r = await fetch(at + '?status=todo&cursor=' + cursor, { headers })
  if (!r.ok) throw new Error((await r.json()).error.code)
  const { orders, next } = await r.json()
  for (const o of orders) console.log(o.order_no, o.due_on, o.balance)
  cursor = next
} while (cursor)`,
})
export const ORDERS = `{
  "orders": [ {
    "id": "7b1e...",
    "order_no": "QT-2026-0012",
    "title": null,
    "status": "todo",
    "stage": "awaiting_deposit",
    "priority": "normal",
    "created_at": "2026-12-20T10:15:00+08:00",
    "due_on": "2026-12-30",
    "overdue": false,
    "done_at": null,
    "total": "480.00",
    "balance": "480.00"
  } ],
  "next": null
}`
