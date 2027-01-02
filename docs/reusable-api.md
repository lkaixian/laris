# Price API (reusable building block)

Other Orbyte modules can call price-from-items: send recipe keys and quantities, get selling prices back. It uses the same rules engine
and the same tenant cost book as the dashboard. It is read-only (it never creates a quote) and AI is never involved (`ai_used` is always false).

## Auth

The owner creates a key in Settings (`POST /api/settings/api-keys {"name": "ERP"}`). The full key (`lar_...`) is shown once; only its SHA-256 is stored.
Send it as `X-API-Key: <key>` or `Authorization: Bearer <key>`. A key belongs to one business and prices only from that business's cost book.
Revoke with `DELETE /api/settings/api-keys/{id}`. Limit: 60 requests a minute per key.

## Endpoints

```
curl -H "X-API-Key: $KEY" https://HOST/api/v1/recipes
[{"recipe_key":"signboard_60x30","description":"Acrylic signboard 60x30 cm (papan tanda akrilik)","uom":"pcs"},
 {"recipe_key":"design_service","description":"Design work (per hour)","uom":"hour","fixed_rate":true}]

curl -X POST -H "X-API-Key: $KEY" -H "Content-Type: application/json" https://HOST/api/v1/quote-price \
  -d '{"items":[{"recipe_key":"signboard_60x30","qty":2}],"customer":"Ah Meng"}'
{"lines":[{"recipe_key":"signboard_60x30","description":"...","qty":"2","uom":"pcs","unit_price":"60.00","line_total":"120.00"}],
 "total":"120.00","below_margin_floor":false,"needs_review":[],"ai_used":false,"currency":"RM"}
```

Lists for your own system (`src/api/read_api.py`), each only when the owner ticked it for the key (`reads`: `orders`, `papers`, `customers`; without it 403 `not_allowed`):

| Call | Filters | Pages |
|---|---|---|
| `GET /api/v1/orders` | `status`, `since` | `limit` (50, at most 200), `cursor` = the `next` of the page before |
| `GET /api/v1/papers` | `kind`, `order_id`, `since` | the same |
| `GET /api/v1/customers` | `q` | `limit`, `offset` = the `next_offset` |
| `GET /api/v1/key` | | what the key may do |

`GET /api/v1/openapi.json` is public: the map of these calls for Postman and code generators.

`items`: 1 to 50 entries, `qty` greater than 0 and at most 1,000,000. Money is a string rounded to the cent, like the dashboard.
`needs_review` lists recipe keys that could not be priced (no current supplier cost on file); they are left out of `lines` and `total`.

## Errors

| Status | code | Meaning |
|---|---|---|
| 401 | bad_key | missing, unknown or revoked key (same answer for all) |
| 413 | too_large | body over 16 KB |
| 422 | unknown_recipe | `error.unknown` lists the keys; other 422s are bad quantities or too many items |
| 429 | slow_down | over 60 requests a minute for this key |

## Deliberately not exposed

Costs, margins, supplier names and cost item ids. `below_margin_floor` is only a yes/no.

## Usage

`GET /api/usage` (owner) shows this month's approved quotes, sent quotes and API price calls against a free allowance (`USAGE_FREE_QUOTES`, default 20).
It is for planning; LARIS does not bill anything yet.

Interactive docs for every route are at `/docs` (FastAPI).

## MCP server for an AI tool

`POST /api/mcp` is a Model Context Protocol server that reads, and can suggest a document template if the owner allows it (JSON-RPC over HTTP; `initialize`, `ping`, `tools/list`, `tools/call`). Add `https://<your host>/api/mcp` as a remote MCP server in the AI tool you choose. The tool opens LARIS in the browser, the owner signs in and presses Allow, and there is no key to copy.

- **Browser sign-in** (`src/api/ai_connect.py`): OAuth 2.1 as the MCP specification asks. Discovery at `/.well-known/oauth-protected-resource/api/mcp` and `/.well-known/oauth-authorization-server`, registration without a secret, code with PKCE S256, access tokens of one hour, refresh tokens that work once. Return addresses must be https, or http on the person's own computer. The server needs `APP_PUBLIC_URL`.
- **Several businesses:** one connection can cover up to 10. Each is added by its own owner, signed in to that business. The tools then take a `business` argument and `list_businesses` names them. One call reads one business.
- **Limits per business** (`PATCH /api/settings/api-keys/{id}`, owner): `tools`, `sources` (`quotes`, `contacts`, `catalog`, `costs`, `supplier_docs`), `days` (0, 30, 90, 365 from today; 0 = no end), `paused`, `note` (the owner's own instructions, given to the tool at the start), `name`. They hold for copied keys too.
- **Without a browser** (scripts, tools that cannot sign in): send an MCP key as `Authorization: Bearer lar_...`.

- **Key:** the owner creates it in API access with "This key is for an AI tool" ticked and picks a staff role. The key acts as that role: it can search only the sources the role may read (costs and supplier prices need `view_costs`). It can never act as the owner.
- **Consent:** it works only while the owner has agreed to "Guide plus my data, read by the AI" in AI settings (disclosure version 2). Turning that mode off stops every MCP key at once (403 `ai_consent_required`).
- **Tool:** `search(query)`: short passages from quotes, contacts and catalog, with a link path. Names from the contact book, emails, phone, ID and card numbers are replaced by placeholders that the tool cannot reverse; addresses are not hidden.
- **`list_orders(status, late, limit)`:** orders with status, due date and what is still to pay, names masked. Off until the owner ticks it, also for connections without limits.
- **`get_document_template(kind, start_from)` and `save_document_template(kind, edits | xml, start_from)`:** both need the tick `document_templates`, off until the owner sets it. Always listed; without the tick they answer `not_switched_on` with the steps for the owner. A saved version is a draft: papers change only after the owner presses Use it under Document templates. It passes the same checks as an upload, and may use only the pictures that are in the file already. 60 an hour.
- **`list_forms()`, `get_form(form_id)`, `save_form(form, form_id)`** need the tick `forms`, **`list_form_answers(form_id, limit)`** the tick `form_answers`; both off until the owner sets them. A saved form is a draft: customers see it only after the owner publishes it. Answers come without names and contacts.
- **The owner's own commands** (`/api/settings/ai-commands`, up to 20) are offered as MCP prompts (`prompts/list`, `prompts/get`); `{word}` in the text is an argument.
- **Tools:** `list_products()` and `price_items(items)`: the same answers as `/api/v1/recipes` and `/api/v1/quote-price`. They save nothing; costs and margins are never in them.
- **Not exposed:** any other write, any owner-only section, other businesses' data. Each call is counted on the AI activity table (kind MCP) without its text. 60 requests a minute per key.
