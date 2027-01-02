import type { Language } from './code'
import type { S } from './text'

// Every call of the public API, one page each. tests/test_read_api.py compares names, answers and errors here with the real server; the texts are keys of S.
type Word = keyof typeof S
export type Field = [name: string, type: string, what: Word, need?: 'required' | 'optional', values?: string]
type Bad = [status: number, code: string, message: string, more?: object]
export type Api = {
  id: string; how: 'GET' | 'POST'; path: string; name: Word; lead: Word
  tick?: 'orders' | 'papers' | 'customers' | 'form_answers'  // what the owner must tick for the key
  ask?: Record<string, string | number>; send?: object  // the sample's query and body
  query?: Field[]; body?: Field[]; back: Field[]; answer: string; bad: Bad[]
}

export const RECIPES = `[
  {
    "recipe_key": "signboard_60x30",
    "description": "Signboard 60 x 30 cm",
    "uom": "pcs"
  },
  {
    "recipe_key": "site_visit",
    "description": "Site visit",
    "uom": "trip",
    "fixed_rate": true
  }
]`
const PRICES = `{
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
const ORDERS = `{
  "orders": [
    {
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
      "balance": "480.00",
      "customer": {
        "id": "c41d...",
        "name": "Kedai Contoh"
      }
    }
  ],
  "next": null
}`
const PAPERS = `{
  "papers": [
    {
      "id": "3f0c...",
      "kind": "invoice",
      "doc_no": "INV-2026-0012",
      "status": "issued",
      "order_id": "7b1e...",
      "issued_at": "2026-12-24T17:30:00+08:00",
      "subtotal": "480.00",
      "tax_total": null,
      "total": "480.00",
      "lines": [
        {
          "no": 1,
          "description": "Signboard 60 x 30 cm",
          "qty": "6",
          "uom": "pcs",
          "unit_price": "80.00",
          "amount": "480.00"
        }
      ]
    }
  ],
  "next": null
}`
const CUSTOMERS = `{
  "customers": [
    {
      "id": "c41d...",
      "name": "Kedai Contoh",
      "attention": null,
      "phone": "03-0000 0000",
      "email": "kedai@example.com",
      "address": "1, Jalan Contoh",
      "postcode": "50000",
      "city": "Kuala Lumpur"
    }
  ],
  "next_offset": null
}`
const FORM_ANSWERS = `{
  "form_answers": [
    {
      "id": "9a4f...",
      "at": "2027-01-02T10:15:00+08:00",
      "form": {
        "id": "51c8...",
        "title": "Order"
      },
      "name": "Kedai Contoh",
      "enquiry_id": "c0d2...",
      "answers": [
        {
          "question_id": "a1b2c3",
          "question": "What would you like, and how many?",
          "type": "product",
          "value": "50 x T-shirt (S)",
          "pictures": 0,
          "picks": [
            {
              "name": "T-shirt",
              "size": "S",
              "qty": "50"
            }
          ]
        }
      ]
    }
  ],
  "next": null
}`
const KEY = `{
  "business": "Kedai Papan Tanda",
  "name": "Website",
  "reads": [
    "prices",
    "orders"
  ],
  "expires_at": null
}`

const noKey: Bad = [401, 'bad_key', 'missing or invalid API key']
const slow: Bad = [429, 'slow_down', 'at most 60 requests a minute per key', { retryable: true, retry_after: 60 }]
const unticked = (kind: string): Bad => [403, 'not_allowed', `This key may not read ${kind}. The owner can allow it in LARIS: Connect to external platforms, API keys, Change.`]
const wrong = (field: string, message: string): Bad => [422, 'invalid_request', `${field}: ${message}`, { fields: [{ field, message }] }]
const SINCE: Field = ['since', 'date-time', 'pSince', 'optional'], LIMIT: Field = ['limit', 'integer', 'pLimit', 'optional'], CURSOR: Field = ['cursor', 'string', 'pCursor', 'optional']
const NEXT: Field = ['next', 'string | null', 'fNext']

export const APIS: Api[] = [
  { id: 'recipes', how: 'GET', path: '/api/v1/recipes', name: 'aRecipes', lead: 'cRecipes', answer: RECIPES, bad: [noKey, slow],
    back: [['[].recipe_key', 'string', 'f1'], ['[].description', 'string', 'f2'], ['[].uom', 'string', 'f3'], ['[].fixed_rate', 'boolean', 'f4']] },
  { id: 'quote-price', how: 'POST', path: '/api/v1/quote-price', name: 'aPrice', lead: 'cPrice', answer: PRICES, send: { items: [{ recipe_key: 'signboard_60x30', qty: 2 }] },
    body: [['items', 'array', 'q1', 'required'], ['items[].recipe_key', 'string', 'q2', 'required'], ['items[].qty', 'number', 'q3', 'required'], ['customer', 'string', 'q4', 'optional']],
    back: [['lines[].recipe_key', 'string', 'f1'], ['lines[].description', 'string', 'f2'], ['lines[].qty', 'decimal', 'fQty'], ['lines[].uom', 'string', 'f3'], ['lines[].unit_price', 'decimal', 'a2'],
      ['lines[].line_total', 'decimal', 'a3'], ['total', 'decimal', 'a4'], ['currency', 'string', 'a8'], ['below_margin_floor', 'boolean', 'a6'], ['needs_review[]', 'string', 'a5'], ['ai_used', 'boolean', 'a7']],
    bad: [noKey, [422, 'unknown_recipe', 'unknown recipe_key: nope', { unknown: ['nope'] }], slow] },
  { id: 'orders', how: 'GET', path: '/api/v1/orders', name: 'aOrders', lead: 'rOrd', tick: 'orders', answer: ORDERS, ask: { status: 'todo', limit: 50 },
    query: [['status', 'string', 'pStatus', 'optional', 'todo, doing, done'], SINCE, LIMIT, CURSOR],
    back: [['orders[].id', 'uuid', 'fId'], ['orders[].order_no', 'string', 'fNo'], ['orders[].title', 'string | null', 'fTitle'], ['orders[].status', 'string', 'fWork', undefined, 'todo, doing, done'],
      ['orders[].stage', 'string', 'fStage', undefined, 'awaiting_deposit, in_production, delivered, awaiting_payment, paid'], ['orders[].priority', 'string', 'fPriority', undefined, 'low, normal, high'],
      ['orders[].created_at', 'date-time', 'fMade'], ['orders[].due_on', 'date | null', 'fDue'], ['orders[].overdue', 'boolean', 'fLate'], ['orders[].done_at', 'date-time | null', 'fDone'],
      ['orders[].total', 'decimal | null', 'fTotal'], ['orders[].balance', 'decimal | null', 'fOwed'], ['orders[].customer.id', 'uuid', 'fWho'], ['orders[].customer.name', 'string', 'fName'], NEXT],
    bad: [noKey, unticked('orders'), wrong('status', "Input should be 'todo', 'doing' or 'done'"), slow] },
  { id: 'papers', how: 'GET', path: '/api/v1/papers', name: 'aPapers', lead: 'rPap', tick: 'papers', answer: PAPERS, ask: { kind: 'invoice', limit: 50 },
    query: [['kind', 'string', 'pKind', 'optional', 'proforma, delivery_order, invoice, receipt, credit_note'], ['order_id', 'uuid', 'pOrder', 'optional'], SINCE, LIMIT, CURSOR],
    back: [['papers[].id', 'uuid', 'fId'], ['papers[].kind', 'string', 'fKind', undefined, 'proforma, delivery_order, invoice, receipt, credit_note'], ['papers[].doc_no', 'string', 'fDoc'],
      ['papers[].status', 'string', 'fState', undefined, 'issued, signed, void'], ['papers[].order_id', 'uuid', 'fOf'], ['papers[].issued_at', 'date-time', 'fIssued'], ['papers[].subtotal', 'decimal', 'fSub'],
      ['papers[].tax_total', 'decimal | null', 'fTax'], ['papers[].total', 'decimal', 'fSum'], ['papers[].lines[].no', 'integer', 'fLine'], ['papers[].lines[].description', 'string', 'f2'], ['papers[].lines[].qty', 'decimal', 'fQty'],
      ['papers[].lines[].uom', 'string', 'f3'], ['papers[].lines[].unit_price', 'decimal', 'a2'], ['papers[].lines[].amount', 'decimal', 'fAmount'], NEXT],
    bad: [noKey, unticked('papers'), wrong('kind', "Input should be 'proforma', 'delivery_order', 'invoice', 'receipt' or 'credit_note'"), slow] },
  { id: 'customers', how: 'GET', path: '/api/v1/customers', name: 'aCustomers', lead: 'rCus', tick: 'customers', answer: CUSTOMERS, ask: { q: 'kedai', limit: 50 },
    query: [['q', 'string', 'pQ', 'optional'], LIMIT, ['offset', 'integer', 'pOffset', 'optional']],
    back: [['customers[].id', 'uuid', 'fId'], ['customers[].name', 'string', 'fName'], ['customers[].attention', 'string | null', 'fAttn'], ['customers[].phone', 'string | null', 'fPhone'], ['customers[].email', 'string | null', 'fMail'],
      ['customers[].address', 'string | null', 'fAddress'], ['customers[].postcode', 'string | null', 'fPost'], ['customers[].city', 'string | null', 'fCity'], ['next_offset', 'integer | null', 'fNextO']],
    bad: [noKey, unticked('customers'), wrong('limit', 'Input should be less than or equal to 200'), slow] },
  { id: 'form-answers', how: 'GET', path: '/api/v1/form-answers', name: 'aForm', lead: 'rForm', tick: 'form_answers', answer: FORM_ANSWERS, ask: { limit: 50 },
    query: [['form_id', 'uuid', 'pForm', 'optional'], SINCE, LIMIT, CURSOR],
    back: [['form_answers[].id', 'uuid', 'fId'], ['form_answers[].at', 'date-time', 'fAt'], ['form_answers[].form.id', 'uuid', 'fForm'], ['form_answers[].form.title', 'string', 'fFormT'], ['form_answers[].name', 'string | null', 'fAName'],
      ['form_answers[].enquiry_id', 'uuid | null', 'fEnq'], ['form_answers[].answers[].question_id', 'string', 'fQid'], ['form_answers[].answers[].question', 'string', 'fQ'],
      ['form_answers[].answers[].type', 'string', 'fQt', undefined, 'short, long, choice, choices, date, number, size, product, photo'], ['form_answers[].answers[].value', 'string', 'fVal'], ['form_answers[].answers[].pictures', 'integer', 'fPics'],
      ['form_answers[].answers[].picks[].name', 'string', 'fPick'], ['form_answers[].answers[].picks[].size', 'string | null', 'fPickS'], ['form_answers[].answers[].picks[].qty', 'decimal', 'fQty'], NEXT],
    bad: [noKey, unticked('form_answers'), wrong('limit', 'Input should be less than or equal to 200'), slow] },
  { id: 'key', how: 'GET', path: '/api/v1/key', name: 'aKey', lead: 'rKey', answer: KEY, bad: [noKey, slow],
    back: [['business', 'string', 'fBiz'], ['name', 'string', 'fKeyName'], ['reads[]', 'string', 'fReads', undefined, 'prices, orders, papers, customers, form_answers'], ['expires_at', 'date-time | null', 'fEnds']] },
]

/** The body of an error answer, as src/app.py makes it. */
export const errorBody = ([, code, message, more]: Bad) => JSON.stringify({ error: { code, message, request_id: 'a806a0438d9c', retryable: false, ...more } }, null, 2)

/** The same request in each language. */
export function request(host: string, a: Api): Record<Language, string> {
  const url = host + a.path, query = a.ask ? '?' + new URLSearchParams(Object.entries(a.ask).map(([k, v]) => [k, String(v)])) : ''
  const spaced = (x: object) => JSON.stringify(x).replace(/([:,])(?=["\d[{])/g, '$1 ')
  return {
    curl: `curl ${a.send ? '-X POST ' : ''}"${url}${query}" \\\n  -H "X-API-Key: YOUR_API_KEY"${a.send ? ` \\\n  -H "Content-Type: application/json" \\\n  -d '${spaced(a.send)}'` : ''}`,
    Python: `import os, requests

r = requests.${a.send ? 'post' : 'get'}(
    "${url}",
    headers={"X-API-Key": os.environ["LARIS_API_KEY"]},${a.ask ? `\n    params=${spaced(a.ask)},` : ''}${a.send ? `\n    json=${spaced(a.send)},` : ''}
    timeout=10,
)
r.raise_for_status()
print(r.json())`,
    'Node.js': `const r = await fetch('${url}${query}', {${a.send ? "\n  method: 'POST'," : ''}
  headers: {
    'X-API-Key': process.env.LARIS_API_KEY,${a.send ? "\n    'Content-Type': 'application/json'," : ''}
  },${a.send ? `\n  body: JSON.stringify(${spaced(a.send)}),` : ''}
})
if (!r.ok) throw new Error((await r.json()).error.message)
console.log(await r.json())`,
  }
}
