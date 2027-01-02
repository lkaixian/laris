# LARIS API contract (v0, owner = lead; agents must not change it without saying so)

Base `/api`. JSON. Auth is simulated: header `X-Role: owner|staff` and `X-User: <uuid>`. Staff responses NEVER contain cost, margin, supplier cost, or owner_only attrs.
Money is a string with 2-4 decimals (e.g. "123.4000"). Dates ISO-8601. Statuses and directions are the enums in db/schema.sql.

## Types
Doc summary: {id, direction:"in"|"out", kind, doc_no, party:{id,name}, status, issued_on, valid_until, total, currency, updated_at, flags:{cost_is_stale:bool, needs_review:bool}}
Line: {id, line_no, item_key|null, description, qty|null, uom, unit_price|null, discount_pct|null, tax_rate|null, section|null, is_header, needs_review, ocr_confidence|null, attrs:{}, attrs_unmapped:{}, min_qty|null, supplier_sku|null, review_reason|null}   (the last three are owner only: null for staff; min_qty is the supplier price-tier break, >1 = a minimum order quantity)
Provenance (owner only): {line_id, cost_item_id, supplier, source_doc_id, source_doc_no, source_line_id, cost_date, unit_cost, cost_snapshot, current_unit_cost, cost_is_stale, line_margin}

## Endpoints
- GET  /api/me -> {role:"owner"|"staff" (the class), role_key, role_name, permissions:[key], id, name, org:{name, brand_color|null, logo_url|null, time_zone?, utc_offset?}}   (`time_zone` and `utc_offset` in minutes are only there when the business is not on Malaysian time; org = tenant branding for every signed-in role: name = display name else the registered name, brand_color `#rrggbb`, logo_url = an inline `data:image/...` URL, else the `ORG_LOGO_URL` env, else null = initials placeholder; `permissions` drives nav and guards, see docs/roles.md)
- GET  /api/tracker -> {received:[DocSummary], sent:[DocSummary]}   (two lanes, shared states)
- GET  /api/documents/{id} -> {doc:DocSummary+terms, lines:[Line], provenance?:[Provenance] (owner), messages:[{direction,channel,body,at}]}
- POST /api/documents/{id}/transition {to:status, reason?} -> DocSummary   (owner for approve/accept/reject; 403 otherwise; 409 if transition not allowed)
- POST /api/documents/{id}/lines/{lineId} {item_key?, qty?, unit_price?, uom?, needs_review?} -> Line   (review step for 'in' docs; unit_price on 'out' lines is rules-engine only, 403)
- GET  /api/alerts/stale-costs (owner) -> [{quote_id, quote_no, customer, item_key, old_cost, current_cost, margin_delta, status}]
- GET  /api/cost-items (owner) -> [{id,item_key,uom,unit_cost,supplier,source_doc_no,effective_date}]
- GET  /api/fields -> [{key,label,type,unit,options,show_in_grid,sort_order}]  (staff: owner_only removed)
- GET  /api/field-proposals (`decide_field_proposals`) -> [{id,key,sample_values,status}] ; POST /api/field-proposals/{id}/decide {decision:"approve"|"ignore", type?, label?}
- GET  /api/audit?after=<id> -> [{id,at,actor,entity,entity_id,event}]   (poll cursor = last id; also used as the live-update feed). When staff change a supplier line's `unit_price` the event reads `review edit: unit_price (price 40.0000 -> 45.5000)` for the owner; staff see `review edit: unit_price` without the figures
- GET  /api/audit/search?after&before&from&to&actor&module&action&q&limit -> {items:[{id,at,actor,entity,entity_id,event,action}], has_more}   (newest first; `from`/`to` are Malaysian dates, both included; `actor` = a stored actor or a user name; `module` = the entity; `action` = `created` (insert) | `status` (status a->b) | `other`; `q` = words in the event, % and _ taken literally; `limit` 1 to 500, default 100; page back with `before` = smallest id shown, poll with `after` = largest). `view_audit`.
- GET  /api/audit/facets -> {people:[...], modules:[...]}   (filter choices). `view_audit`.
- GET  /api/audit/days?limit=60 -> [{day, entries, people, modules}]   (the log counted per calendar day of the business, newest first, same scrubbing as the feed; `limit` 1 to 366). `view_audit`.
- GET  /api/audit/{id} -> {id,at,actor,entity,entity_id,record,event,action,before,after}   (one entry in full; `record` is `{name}`, what a person calls it, `{own_business:true}` for settings, or empty; `before`/`after` keys holding tokens, passwords, secrets, key hashes or logos read `[hidden]`, money fields are hidden without `view_costs`, long text is cut at 500 characters; another business's entry is 404). `view_audit`.
- GET  /api/audit/export?format=csv|pdf&ids=1,2,3 (or the same filters as search, no ids) -> a file, newest first, at most 1000 entries (more ids = 422 `too_many`; none matching = 404 `nothing_to_export`). Needs `view_audit` and `export_data`. Same scrubbing as the feed; CSV cells are formula-guarded; the export is itself audited ("activity log exported: N entries as csv").
- POST /api/enquiries/simulate {channel, text} -> creates a draft out quote via extraction+rules (demo helper). Limited to 30 requests per user per 10 minutes, shared with `POST /api/documents/ingest`: 429 `slow_down`
- POST /webhooks/telegram , POST /webhooks/telegram/b/{bot_key} (a business's own bot: its own secret header, only that business) , POST /webhooks/telegram/helper (LARIS helper bot: link commands, its own buttons as `callback_query`, /newbot, /support, then the staff pipeline for linked chats; on the server with the help desk the words of anybody else become a report there, and our answer goes back to that chat) , GET+POST /webhooks/whatsapp (Meta verify + inbound; delivery/read status updates documents.read_at). A message that fails processing (anything but a clarification) still gets the apology reply and leaves an audit row `inbound failed: <code or exception type>` (actor `system:webhook`, no text or number) plus the raw message as a new enquiry; a `/catalog` photo is read by the model after the webhook transaction has closed. `POST /api/listings` likewise holds no transaction while the model runs (two short transactions)
- GET  /api/export/bom.xlsx?quote_id= , /api/export/po.csv?quote_id=

Errors: every non-2xx JSON answer is `{error:{code, message, request_id, ...extra}}`; list endpoints return [] when empty. `request_id` is also the `X-Request-Id` response header on every response (a valid inbound `X-Request-Id`, 8-64 of `A-Za-z0-9._-`, is echoed; otherwise the server makes one). Quote it to support: it finds the log lines. Codes added in step 102:
- `422 invalid_request` -> `{message:'<first field>: <problem>', fields:[{field, message}]}` (`field` has no `body.`/`query.` prefix). `message` is still one readable string.
- `409 conflict` -> a database constraint nobody handled: 'That conflicts with something that already exists.' (never a constraint name).
- `503 db_unavailable` -> 'The database is not reachable. Try again in a moment.'
- `500 internal` -> 'Something went wrong on our side. Quote this reference if you contact support.' (no detail, no traceback).
- `404 not_found` -> any method on an unknown `/api/*` or `/webhooks/*` path. A wrong method on a known route is `405 http_error`.
- `/ready` answers `200 {status:'ready'}` or `503 {status:'not_ready', reason:'db_url_missing'|'db_unreachable'|'schema_missing'}` (3 s limit).

## Additions after v0 (all in the repo, all tested in `tests/test_api.py`)

Responses are scrubbed of cost and margin fields for anyone whose role lacks `view_costs` (staff by default) on every endpoint below. "Owner" means owner only. "Any" endpoints that need a permission answer 403 `permission_required` without it (`upload_documents`: ingest and manual; `manage_contacts`: contact create and edit; `edit_supplier_contacts`: a supplier's name or number, 403 `owner_only` kept for old clients; `ask_suppliers`: `POST /api/rfq`; `view_replies_prices`: prices and text in `GET /api/rfq`; `view_costs`: cost items, stale alerts, BOM/PO with `export_data`; `view_reports`: margin report; `manage_followups`: acting on a follow-up; `export_data`: contacts CSV; `view_audit`: the activity feed). Step 105 (a role with no permissions is read-only): `POST /api/documents/{id}/lines/{lid}` needs `upload_documents` (and `view_costs` to send `unit_price`); `POST /api/documents/{id}/transition` needs `upload_documents` for any non-owner (the owner-class moves stay owner-only through the database guard); `POST /api/enquiries/simulate` and `POST /api/jobs/{id}` need `manage_contacts`; `GET /api/followups` needs `manage_followups`; creating a supplier (`POST /api/contacts` with `role: supplier`) needs `edit_supplier_contacts` (403 `permission_required`; editing keeps 403 `owner_only`); `POST /api/listings/.../ask` checks `ask_suppliers` before it looks the product up. Invite audit events carry the invite id and role only, never the email. The full route-to-gate table is in `docs/roles.md`, enforced by `tests/test_permissions.py`.

Accepted risk (audit F10): `GET /api/listings/{id}/image` and `.../items/{item_id}/crop` return the photo to every signed-in role, including one without `view_costs`. The photo may show a printed supplier price list; staff reviewing a catalog need the picture, so it is not scrubbed. The structured `price` and `currency` stay hidden without `view_costs`.

The default staff role holds `manage_contacts`, `upload_documents`, `ask_suppliers` and `view_audit`, which is exactly what staff could do before roles existed.

| Endpoint | Who | What |
|---|---|---|
| `GET /api/auth/config`, `POST /api/login`, `POST /api/logout` | public / any | Accounts. Login returns a session token (stored server side only as SHA-256, expires after `SESSION_HOURS`, default 12). Wrong user and wrong password give the same error. The identifier may be a user name or an email (up to 254 characters; anything longer or unknown is the same 401). An email may have an account in several businesses: body `{username, password, business_id?}`; when the password is correct for MORE THAN ONE active, verified account the answer is `409 {error:{code:"choose_business", message:"Choose which business to sign in to", businesses:[{id:<tenant id>, name}]}}` and no session is created (the list is only ever sent after a correct password; it is not a failed try). Repeat the request with `business_id` set to the chosen `id`; a `business_id` the email has no account in is the same 401. If the password fits only one account, that one is signed in with no list. Success shape is unchanged (`/api/me` gives `org`). 5 failed tries lock a username for 1 minute, doubling to 15 minutes; 30 failed tries per client address per 15 minutes across usernames; both give 429 (`too_many_attempts`) |
| `POST /api/signup` | public | Register a business: `{business_name, owner_name, email, password, trade_template}` (names 2-80 characters, plain text, control characters stripped; email up to 254; `trade_template` = a file key in `config/templates`, 422 `unknown_template` otherwise; password rules as below, the user name for the weak check is the email's part before `@`). Creates the tenant (with the template's fields and the owner/staff roles) and an inactive owner, and emails a 6-digit code. **Always** `202 {ok:true, message:"If this email can be used, we sent a 6-digit code"}`, whether or not the email is already registered. An email that already has accounts in other businesses may register a NEW business (new tenant and owner, inactive until verified); an unverified earlier attempt of the same email that is alone in its own tenant is replaced, a verified account is never touched. 429 `slow_down`: 5 per client address and 3 per email per hour. With `SIGNUP_DEV_ECHO=1` and email off the answer also carries `dev_code` (demo only) |
| `POST /api/signup/verify` | public | `{email, code}` -> `200 {ok:true}`: exactly the account the code belongs to becomes active (no sign-in is issued; the UI sends the person to the login screen). Code: 6 digits, 10 minutes, 5 wrong tries then dead. Every failure is `400 invalid_code` "invalid or expired code" (unknown email, wrong, expired, used, dead) |
| `POST /api/signup/resend` | public | `{email}` -> `202` as signup. Only an unverified signup gets a new code (the old one dies). 429: 3 per email and 10 per client address per 15 minutes |
| `POST /api/password/forgot` | public | `{email}` -> `202` as signup, whether or not the account exists. Only verified, active accounts get a code: ONE code and one mail per email, valid for all of its accounts. 429: 3 per email and 10 per client address per 15 minutes |
| `POST /api/password/reset` | public | `{email, code, new_password}` -> `200 {ok:true}`. Same code rules and the same uniform `400 invalid_code`; 422 `weak_password` (checked before the code is spent). **Applies to every verified, active account with that email (all businesses)**: all get the new password, all API tokens and sessions are revoked, the sign-in locks for the email and each username are cleared. The code is single use for all of them and its 5 wrong tries are counted per email |
| `POST /api/invites` | owner | Invite by email: `{email, role?: role key, role_id?: uuid}` (exactly one of role / role_id; any role of this business, an owner-class one too: the owner decides) -> `201 {id, email, role_key, role_name, status:'pending', created_at, expires_at}` (expires in 7 days). Mails `<APP_PUBLIC_URL, else the request's Host (a plain host[:port] only)>/#/invite?token=<token>` (the token is in the URL fragment; only its SHA-256 is stored). 409 `already_member` (the email already has an account in this business), 409 `seat_limit` (checked now too), 409 `public_url_missing` (no `APP_PUBLIC_URL` and the Host header is not a plain host[:port]; also on resend), 422 `unknown_role` / `role_needed`. A pending invite for the same email is revoked and replaced. 429: 20 per hour per business |
| `GET /api/invites` | owner | `[{id, email, role_key, role_name, status:'pending'\|'accepted'\|'revoked'\|'expired', invited_by_name, created_at, expires_at}]`, newest first, max 100 |
| `POST /api/invites/{id}/resend` | owner | `200` same shape as create (no `invited_by_name`): new token and expiry, the old link dies. Only pending or expired (409 `not_pending`). 429: 3 per hour per invite |
| `DELETE /api/invites/{id}` | owner | `200 {ok:true}`: revoked, the link dies (409 `not_pending` if already accepted / revoked) |
| `POST /api/invites/preview` | public | `{token}` -> `200 {business_name, role_name, email}`. Every failure (unknown, tampered, expired, revoked, used) is the same `404 {error:{code:'invite_invalid', message:'This invitation is no longer valid'}}`. 429: 30 per client address per 15 minutes |
| `POST /api/invites/accept` | public | `{token, name (1-80), username (as a new user), password (10+, not weak)}` -> `201 {ok:true}` (no sign-in is issued). Creates an active user with the invite's role and the invite's email, already verified, so the person can sign in with the user name or the email. Same uniform 404 for a bad token; 409 `seat_limit` / `username_taken` / `already_member`; 422 `weak_password`; a failure leaves the invite usable. Atomic: one token creates one user. 429: 20 per client address per 15 minutes |
| `POST /api/login` also accepts a verified email address as `username` | public | An unverified signup gets the same 401 `bad_credentials` as a wrong password |
| `POST /api/me/password` | any | Change own password (10+ characters, not a very common password, not the username: 422 `weak_password`); other devices and the API token are signed out. Wrong `current` is throttled per user (429) |
| `PUT /api/me/photo` | any | `{photo: data URL of a PNG, JPEG or WebP up to 2 MB, or null}`; kept as a 192 px square JPEG without the file's hidden details. `GET /api/me` and `GET /api/users` return `photo` |
| `GET /api/me/sessions` | any | Own live sessions, one for each browser (`tabs`: how many of its tabs are signed in): `id`, `created_at`, `last_seen_at` (updated at most once a minute, may be null), `user_agent`, `current` |
| `POST /api/me/sessions/revoke-others` | any | Sign out every other device; returns `{"revoked": n}` |
| `DELETE /api/me/sessions/{id}` | any | Sign out one of your own sessions, with every tab of that browser; 404 for anyone else's (also across tenants) |
| `GET/POST /api/users`, `POST /api/users/{id}` | owner | Add people, set password, change role, deactivate. A role is named by `role_id` (uuid) or `role` (a role key such as `owner`, `staff`, `senior-buyer`): exactly one on create, and on edit when changing it (422 `role_needed` / `unknown_role`). Rows carry `telegram_linked` (bool), `role` (class owner\|staff), `role_id`, `role_key`, `role_name`. Changing role, password or active signs the person out everywhere. The last active owner cannot be removed or given a staff-class role (the tenant's owner rows are locked first, so two simultaneous demotions cannot leave none) |
| `GET /api/roles` | owner | `{roles:[{id, key, name, class, is_system, permissions:[key], users}], catalog:[{key, label, description, group, default}], non_assignable:[{key, label}]}`. The owner role lists every permission |
| `POST /api/roles` | owner | `{name, permissions:[key]}` -> 201 role. Always class staff; `key` is a slug of the name. Owner-only keys -> 422 `not_assignable`, unknown keys -> 422 `unknown_permission`, same name -> 409 `name_taken` |
| `PATCH /api/roles/{id}` | owner | `{name?, permissions?}`. The owner role and system role names are immutable (409 `system_role`); the system staff role's permissions are editable. Takes effect on the next request of everyone holding it |
| `DELETE /api/roles/{id}` | owner | Custom roles only; 409 `role_in_use` while anyone holds it, 409 `system_role` for owner and staff, 404 for another tenant's role |
| `GET/POST /api/contacts`, `GET/POST /api/contacts/{id}` | any | Contact book (customer, supplier, contractor). `GET` takes `q` and `role`. Owner also gets `value` and, for a supplier, `current_costs`. Staff may not change a supplier's `name` or `contact` (403 `owner_only`); every `contact` change is audited with the old and new value |
| `GET /api/search?q=` | any | Contacts, documents (number, party, line text); owner also cost items |
| `POST /api/assistant`, `GET /api/assistant/suggestions` | any | Look-up chat. The model picks an intent from a closed list; the answer is built from the database; it never changes data. Without the model it falls back to keywords (`source: "keywords"`) Since row 154 the reply also carries `actions`: for intents `job_move` (query = quote number, title or customer; `to` = `todo`\|`doing`\|`done`) and `followup_skip` it PROPOSES up to 3 `{kind, id, to?, label}`, only for a role that may do it (`manage_contacts` / `manage_followups`). Nothing changes in this call: the app shows a confirm step and then calls `POST /api/jobs/{id}` or `POST /api/followups/{id}` `{"action":"skip"}` itself, building the request from `kind` and `id` only. Approve, price, send and delete stay refused (`do_action`). |
| `GET /api/dashboard` | any | Home numbers; `jobs` counts by status plus `jobs_overdue` and `jobs_due_today` (open jobs, Malaysia date); `track: {overdue, waiting_supplier, waiting_approval}` (items past their on-track rule, ask-supplier replies still waiting, quote drafts waiting for approval; `null` if it could not be computed) |
| `GET /api/documents/{id}/timeline` | `view_audit` | `{events:[{at, kind: created\|status\|message\|sent\|decision, title, actor, detail?}], stage:{status, label, since, days_in_stage, overdue, reason}}`, oldest first, newest 200. `actor` is a name, `system` for scheduler/AI/rules, or null (chat). Customer chat text on a quote is shown; supplier chat text only with `view_costs` (else just `Message received` / `Message sent`, no `detail`). 403 `permission_required` without `view_audit`, 404 for another tenant's document |
| `GET /api/track` | any | Everything in flight, inbound and outbound. Query: `kind` (`all`\|`quote`\|`supplier_doc`\|`rfq`\|`listing`, default all, else 422), `stage` (a status, or `open` = not finished), `overdue=1`, `q` (party or reference, 100 chars), `limit` (default 50, 1 to 200), `offset`. Returns `{items:[{kind, id, ref, party, status, stage_label, since, days_in_stage, overdue, overdue_reason, due_on, total, link}], counts:{outbound:{status:n}, inbound, rfq:{waiting,needs_review,ready,accepted}, listing:{needs_review,confirmed,discarded}}, overdue_total, stats?, has_more}`. Sorted overdue first, then open before finished, then oldest in stage first. `link` is `#/doc/<id>`, `#/ask` or `#/catalog/<listing id>`; `due_on` is a quote's `valid_until`. `total` is a quote's selling total; a supplier document's total needs `view_costs`; an ask-supplier row has a price only with `view_replies_prices` (without it every answered state shows as `needs_review`); a catalog item's price needs `view_costs`. `counts` cover the whole business; `overdue_total` counts overdue items matching `kind`/`stage`/`q`. `stats:{<stage>:{avg_days, n}}` (average days spent in each stage over the last 90 days) only with `view_audit`. Rules and defaults: `docs/tracker.md` Since row 154 each item also has `heat`: `fresh` (0 to 1 days in stage) \| `waiting` (2 to 3) \| `late` (4 to 7) \| `stale` (8 or more), null when finished; query `heat=<band>` filters (else 422), and `heat_counts` counts the bands before the overdue and heat filters. |
| `GET /api/jobs` | any | Job board. For people with `record_payments` each job with an amount also has `stage` (as in its chain) and `balance`. Query: `status`, `assignee` (user id or `me`), `overdue=1`, `due_before=YYYY-MM-DD` (jobs with a due date strictly before it), `limit` (default 200, 1 to 500). 422 on a bad value (`bad_param` for `assignee`). Each job: `id`, `status`, `created_at`, `quote_id`, `quote_no`, `customer`, `total` and `quote_total` (selling), `summary`, `due_on` (date or null), `assignee` (`{id, name}` or null), `priority` (`low`, `normal`, `high`), `notes`, `started_at`, `done_at`, `overdue` (due before today in Asia/Kuala_Lumpur and not done), `days_to_due` (negative when late, null without a date) |
| `GET /api/jobs/agenda` | any | Query `from`, `to` (YYYY-MM-DD, default this Monday to Sunday in Asia/Kuala_Lumpur; only one given = a 7-day range; at most 62 days both ends included, else 422 `bad_range`). Returns `{from, to, days: [{date, weekday, jobs}] (every date in range, high priority first), unscheduled (no due date, not done), overdue (due before `from`, not done)}` |
| `POST /api/jobs` | `manage_contacts` | A job made by hand (row 154): `{title (1 to 200), customer_id?, amount? (>= 0, typed, never rule-priced), due_on?, assignee_id?, priority? (default normal), notes? (2000)}`. `customer_id` must be a customer of this business and `assignee_id` an active person, else 422. Starts in `todo`; audited ("job created by hand" plus the jobs trigger). -> 201 the job. Job rows now also carry `title`, `customer_id`, `manual` (no quote) and `label` (quote number, else title); `quote_id`, `quote_no`, `customer`, `total` may be null for a hand-made job |
| `POST /api/jobs/{id}` | `manage_contacts` | Body, at least one of `status` (`todo`, `doing`, `done`), `due_on` (date or null), `assignee_id` (uuid or null; an active person in the same business, else 422 `bad_assignee`), `priority`, `notes` (max 2000; null or empty clears). Unknown fields 422; `{}` 422 `empty`; nothing changed = 200 and no audit. `started_at` is set at the first move to `doing`; `done_at` when moved to `done` and cleared if reopened. Answers the full job (same shape as the list) |

A job row exists from the moment an outgoing quote is accepted (`status` todo, no due date, no assignee). `job_created` stays a valid owner step for people who still use it; it never makes a second job. A job's reminder email is described in `docs/deploy.md`.
| `GET /api/followups`, `POST /api/followups/{id}` | both `manage_followups` | Suggested chase messages; `{"action": "send" \| "skip"}` Since row 154 each follow-up has `days_waiting` (Malaysian calendar days since the quote was sent) and `heat` (same bands as the tracker); the list is longest wait first. |
| `GET /api/reports/margin?days=N` | `view_reports` | Margin report. Without `view_costs` the response also drops `cost`, `margin`, `margin_pct`, `lowest_margin`, `stale_quotes` and `stale_margin_lost` |
| `GET /api/settings/telegram` | owner | `{helper:{configured, username, link}, bot:{connected, username, name, webhook_ok, last_error, source: "dashboard"\|"environment"\|null, create_link: string\|null, create_blocked: "link_first"\|"unavailable"\|null, create_here?: true (an own server: `/create` below)}, bots:{most: 1\|10, more:[{bot_id, username, name, webhook_ok, last_error, welcome, help, language}]} (the bots beside the first; `most` counts all of them), staff:[{user_id, name, role, linked}]}`. `webhook_ok` / `last_error` are live from Telegram (cached 30 s; null when Telegram cannot be asked). `source: "environment"` = the env bot of this business (`TELEGRAM_TENANT_ID` or the only business) |
| `POST /api/settings/telegram/connect` | owner | `{token}` -> the `bot` object. 422 `bad_token` (bad shape or refused by Telegram), `secret_key_unset`, `public_url_unset`; 502 `telegram_unreachable`; 409 `bot_in_use` (never says which business). Registers the webhook `{APP_PUBLIC_URL}/webhooks/telegram/b/<key>`; replaces this business's previous bot. The token is encrypted and never returned |
| `POST /api/settings/telegram/disconnect` | owner | deletes the webhook (best effort) and the saved bot -> the `bot` object. For the env bot (`source: "environment"`) it deletes the webhook and marks the business (`tenants.server_bot_off`); the server's settings stay. Then `bot.server_bot` is true |
| `POST /api/settings/telegram/server-bot` | owner | gives the env bot back after a disconnect -> the `bot` object; 409 `no_server_bot` |
| `POST /api/settings/telegram/new-token` | owner | Telegram revokes the bot's token (`replaceManagedBotToken`) and LARIS uses the new one -> the `bot` object. 409 `not_managed` when the bot was not made through the LARIS bot; `bot.new_token` = worth trying |
| `POST /api/settings/telegram/bots` | owner | `{token}` -> `bots`: one more bot beside the first (LARIS Enterprise: 10 in all; else 409 `bots_full`). A bot that is there already only gets its new token. `DELETE .../bots/{bot_id}` disconnects one, `POST .../bots/{bot_id}/new-token` as above, `POST .../bots/{bot_id} {welcome?, help?, language?}` = its own words (empty = the shop's); all -> `bots`. Disconnecting the first bot moves the next oldest into its place |
| `POST /api/settings/telegram/create`, `.../created {code}` | owner, own server only | asks larisniaga.com with the licence key for `{link, code}`: the link opens the LARIS bot, which makes the bot; `created` -> `{done}` and connects it when it is there. 503 `cloud_away`, 410 `link_over`, 409 `bots_full`, `licence_first`, `not_managed` |
| `POST /api/cloud/telegram/new {have:[bot_id]}`, `/result {code}`, `/bots {have}` | licence key of an own server | the other side of it (src/own_bots.py): `{link, code}`; `{state: "waiting"}` or `{state: "done", token}` (fetched from Telegram at that moment, never stored); which bots that server still has |
| `POST /api/telegram/app/bot {init, id}`, `/bot/save {init, id, name?, about?, description?, words?}` | signed by Telegram, the owner (or who made it, for an own server) | one bot: what Telegram shows of it, and `words` for shops on this server. 404 for anybody else, 429 `telegram_busy` when Telegram allows no more changes today |
| `POST /api/telegram/app` | signed by Telegram | `{init}` = the Mini App's `initData` (/telegram.html), valid for one hour, else 401 `open_again`. `POST /api/telegram/app/unlink` ends the link, `POST /api/telegram/app/ticket {text, lang}` asks the LARIS team; all three -> `{linked, business, bot, link, why, support}`; `accounts` = `[{shop, own, most, bots:[{id, username, name, main}]}]`; `link` creates the shop's next bot, plus `shops`, `until` and `tickets` (the reports of this chat); `POST /api/telegram/app/ticket/read {init, no}` and `/ticket/say {init, no, text}` -> one report of this chat with its messages, files and `link` (404 for any other chat's; writing opens a closed one again); `why` = `not_linked`\|`not_owner`\|`several`\|`has_bot`\|`unavailable` |
| (one-tap bot creation) | owner, then the helper webhook | `bot.create_link` is `https://t.me/newbot/<helper>/<suggested>_laris_bot?name=<business name>` (Telegram Managed Bots, Bot API 9.6): the owner opens it and confirms; Telegram sends the helper a `managed_bot` update, and the server (matching the creator only through a linked OWNER chat of exactly one business) fetches the token with `getManagedBotToken` and runs the same path as `/connect`, then tells the owner in the helper chat. `create_blocked`: `unavailable` = helper not configured or `getMe.can_manage_bots` is false; `link_first` = this owner has not linked Telegram to the helper yet; null = ready. Failures reach the owner as a plain sentence in the helper chat |
| `GET/POST /api/settings/telegram/bot-settings` | owner | Customer-bot customisation. GET -> `{welcome, help, language: auto\|en\|ms, quick_replies:[str], after_hours:{enabled, message, week:[[[open, close], ...] x 7], holidays:[{from, to, message}]}, reactions, defaults:{welcome, help, after_hours_message}}` (welcome/help: stored text or the default). `enabled:false` = open 24 hours, every day. `week` starts on Monday; a day has 0 to 3 openings as `"HH:MM"` pairs, none = closed; a close at or before the open is on the next day, so 00:00 to 00:00 is the whole day (on the business's own clock); at least one day must be open. `holidays`: at most 30, dates `YYYY-MM-DD` with both ends closed, at most a year each, an own message or the default one; they count also when `enabled` is false, and past ones are dropped on saving. POST takes any subset of those keys (not `defaults`; unknown keys 422) and returns the same view. Limits: welcome 600, help 1000, quick_replies at most 4 of 1-40 chars, after_hours.message 300; control characters are stripped; 422 names the field; `""` for welcome/help = default. Audited (field names only). Applies to the business bot and the env bot: `/start` sends the welcome and a persistent reply keyboard from `quick_replies` (a tap sends its label as text), `/help` the help text, the after-hours note is appended to the enquiry and "Noted" confirmations, `language` picks en/ms for the fixed replies (`auto`: Malay when the customer's text has common Malay words), `reactions:false` turns off the reaction and typing indicator. Plain text, no parse_mode. `after_hours` is the shop's opening hours: it also counts for WhatsApp and for `late` in the inbox |
| `POST /api/users/{id}/telegram-link`, `POST /api/me/telegram-link` | owner for others (404 for a user of another business), any user for themselves | `{url, code, expires_at}`: `https://t.me/<helper>?start=link_<code>`, 8 characters, single use, 15 minutes, a new code voids the older ones. 409 `helper_not_configured` |
| `GET /api/me/telegram-link` | any user | `{linked, until, bot}`; `until` = when a link made for a while ends (`POST /api/me/telegram-link {hours: 1\|24\|168}`) |
| `DELETE /api/users/{id}/telegram-link`, `DELETE /api/me/telegram-link` | same | clears a `tg:` handle -> `{ok:true}` (audited) |
| `GET/POST /api/settings/channels` | owner | GET returns `{wa_phone_number_id, whatsapp_mapped, telegram_mapped, tenants_total_hint}`. POST `{wa_phone_number_id: "<5-32 digits>" \| null}` sets or clears this business's WhatsApp `phone_number_id` (audited). 409 `number_in_use` when another business has it (never says which); 422 for a bad value. `whatsapp_mapped`: a number is set or `WHATSAPP_TENANT_ID` names this business; `telegram_mapped`: `TELEGRAM_TENANT_ID` names this business; `tenants_total_hint`: true when more than one business exists on the deployment. Show a warning when it is true and the channel in use is not mapped: messages from unknown senders are dropped. |
| `GET /api/settings/whatsapp` | owner | `{connected, can_receive, signup}`; `signup`: the button to connect through LARIS works on this server. When connected also `{readable, phone_number_id, number, name, heard_at}`, and `ours: true` (through LARIS) or `{callback, verify_token}` (own app at Meta) |
| `POST /api/settings/whatsapp/connect` | owner | An own app at Meta: `{phone_number_id, token, app_secret}`; 422 `bad_number`/`bad_token`/`bad_secret`, 409 `number_in_use`, 502 `whatsapp_unreachable` |
| `POST /api/settings/whatsapp/signup` | owner | Through LARIS: `{code, waba_id, phone_number_id?}` from Meta's window (`/whatsapp.html`); 409 `signup_off`/`number_in_use`, 422 `signup_failed`/`which_number`/`two_step`. docs/WHATSAPP.md |
| `POST /api/settings/whatsapp/disconnect` | owner | Deletes the token here; through LARIS also tells Meta to send nothing more |
| `GET /api/whatsapp-signup` | public | `{app_id, config_id}` for `/whatsapp.html`, or `{}`; both are public ids |
| `GET/POST /api/settings` | owner | Margin floor, issuer details for the quote PDF and branding: `display_name` (shown name, max 120; the registered `tenants.name` is not editable and the PDF issuer line uses the display name), `app_backdrop` (`ocean|aurora|graphite|sand|sunset|brand`) and `app_glass` (`clear|white|grey|smoke|champagne|ice|rose`), the look everybody starts with, null for the standard one, also in `org` of `/api/me` when set, `brand_color` (`#rrggbb`, stored lowercase), `logo_data_url` (`data:image/png\|jpeg\|webp;base64,...`, at most 200 KB decoded; the real bytes are sniffed and the data URL rebuilt, SVG or anything else -> 415 `unsupported_media`, too big -> 413 `too_large`). `null` clears a branding field back to its fallback. The audit log records `[image]`, never the bytes. Everyone signed in reads the result in `GET /api/me` Quotation defaults (step 106): `quote_validity_days` (1-365, default 30; `null` puts 30 back), `quote_payment_terms` (500) and `quote_terms_text` (2000), both copied onto every new quote and printed on it, `quote_prefix` (`^[A-Z0-9-]{1,8}$`, default `QT`; `null` puts it back; numbering stays one counter per business and year whatever the prefix, so a mid-year change carries on from the highest number), `issuer_email` (254) and `issuer_phone` (40) for the PDF header. `time_zone` (Area/City, default `Asia/Kuala_Lumpur`; `null` puts it back; 422 `unknown_time_zone`): "today", opening hours, due dates, reports and every time in an answer follow it. Licences, plan limits, the help desk and the status page stay on Malaysian time. `null` clears a text field. 422 on a bad value |
| `POST /api/documents/manual` | any | Key in a supplier document by hand |
| `POST /api/documents/ingest` | any | Supplier document (multipart `file`, 10 MB, or form `text`; optional `supplier`, `kind`). The type is sniffed from the bytes, not trusted from the client: PDF (text layer), JPEG/PNG/WebP photo, XLSX (all sheets, first 2000 rows and 40 columns), DOCX (paragraphs and tables) or CSV (comma, semicolon or tab; UTF-8, GB18030 or Windows-1252; recognised by a `.csv` name or a `text/csv` type). Sheets and Word files are read as exact text, so there is no OCR confidence. Old `.xls`/`.doc` -> 415; a corrupt file, a Word file with a DOCTYPE/ENTITY, or a zip over 50 MB unpacked -> 422. Same extraction, validation, duplicate check (sha256 of the bytes) and review as a PDF. The same types work when sent as a document on WhatsApp or Telegram |
| `GET /api/documents/{id}/pdf` | any | Customer quotation PDF (selling prices only). Alias of `export?format=pdf&variant=customer`. Header colour is `brand_color`, the logo sits beside the name, every page says `Page x of y`, the SST line appears only for an SST-registered business whose lines carry a `tax_rate` (no rate is ever invented), terms fall back to the business defaults |
| `GET /api/documents/{id}/preview` | any (same visibility as `/pdf`; out documents only, else 404) | The quotation the PDF and the customer exports are drawn from (one model, so they cannot disagree): `{doc_no, status, customer:{name, attention, address, email}, issued_on, valid_until, currency, lines:[{no, description, qty, uom, unit_price, discount_pct, amount, is_header, section}], subtotal, tax_total (null when no SST applies), total, payment_terms, terms_text, issuer:{name, address, ssm_no, sst_no, email, phone, logo_url (data URL or null), brand_color (effective: stored or `#1f6f4a`), bank_details}, channels:[{channel: email\|whatsapp\|telegram, to_hint (masked, null when unavailable), available, reason? (`no_email` \| `no_contact`)}]}`. Selling prices only; money is a decimal string |
| `GET /api/documents/{id}/export?format=pdf\|xlsx\|csv&variant=customer\|internal` | customer: any role that can read the quote; internal: `export_data` and `view_costs` (403 `permission_required` otherwise) | Defaults `pdf` and `customer`; anything else 400 `bad_param`. Customer XLSX / CSV: issuer, customer, number, dates, the table, totals and terms, values only (no formulas), CSV is UTF-8 with a BOM. Internal (XLSX or CSV; PDF -> 415): adds `Cost`, `Margin`, `Margin %` and `Cost stale` per line plus total cost, margin and an any-stale flag; works for drafts and previews too; audited as `quote exported (internal xlsx)`. Every text cell is formula-injection safe (`src/safe.py`) |
| `POST /api/documents/{id}/whatsapp` | `approve_quotes` | `200 {phone, text}`: a ready message with a fresh customer link, to send from the shop's own WhatsApp. Nothing is sent and the status stays; 409 `not_sendable`, 422 `no_contact`. `GET …/preview` says with `own_whatsapp` whether it can work |
| `POST /api/documents/{id}/send` | `approve_quotes` (403 `permission_required`) | `{channel: email\|whatsapp\|telegram, message?: <=500}` -> `200 {delivery:{channel, status: delivered\|failed\|not_sent, error?}, status}`. Allowed from `approved` (moves it to `sent` through the same code as `/transition`, only when the send worked; a failed send leaves it `approved`) and from `sent`/`read` (resend, status unchanged); else 409 `not_sendable`. The customer PDF is attached: email -> `parties.email` (422 `no_email`), whatsapp -> a non-`tg:` `parties.contact`, telegram -> a `tg:<chat id>` contact (422 `no_contact`). A provider failure is a 200 with `delivery.status: failed` and a plain `error`, never a 5xx. WhatsApp outside the 24h window needs `WHATSAPP_FOLLOWUP_TEMPLATE` (the template carries the text only, no file). 20 sends per hour per business, then 429 `slow_down`. 402 while the licence blocks writes. Audited per send (`quote send by email: delivered`, never the address); the sent message is recorded on the quote (channel `email` is new) with a short note, not the PDF |
| `POST /api/parties/{id}/erase` | `erase_party` | Erase a customer's personal data on request |
| `POST /api/rfq` | any | Ask suppliers (10 per user per 10 minutes, then 429 `slow_down`) (multipart): `image` (JPEG or PNG, 8 MB), `description` (200), `note` (300, optional), `circle` (optional JSON `{x,y,r}`, fractions), `supplier_ids` (repeated; each a supplier of this tenant with a phone or a `tg:<chat id>` contact, else 422). A supplier whose `contact` is `tg:<chat id>` or `telegram:<chat id>` (digits, may be negative for a group) gets the photo and note from the Telegram bot (`sendPhoto`); anyone else gets it on WhatsApp, once-uploaded, from the tenant's WhatsApp number (outside the 24h window it uses `WHATSAPP_RFQ_TEMPLATE`, else that send fails). A Telegram supplier who never pressed Start on the bot fails with `supplier must open the bot and press Start first`. Their replies come in through `/webhooks/telegram` (reply to our photo, or the newest open ask) and are acknowledged on Telegram. `rfq_sends.wamid` holds the provider message id for either channel (Telegram: `chat_id:message_id`). A failed send does not stop the others. -> `201 {rfq_id, sends:[{supplier_id, status:"sent"\|"failed", error}]}` |
| `GET /api/rfq` | any | Newest 100 asks: `[{id, description, note, created_at, image_url, replies:[{reply_id, send_id, supplier_id, supplier_name, text, unit_price, min_qty, tiers:[{min_qty, unit_price}], status}]}]`, one reply row per supplier asked (`waiting` until they answer). Staff get `text ""`, prices null, `tiers []`, and `status` only `waiting` or `needs_review` (answered). Owner status: `waiting`, `needs_review`, `ready`, `accepted` |
| `GET /api/rfq/{id}/image` | any | The photo (own tenant only) |
| `POST /api/rfq/{id}/replies/{reply_id}/accept` | `promote_to_cost_book` | `{item_key}` (`^[a-z][a-z0-9_]{0,60}$`, else 422). Makes an inbound quotation from the reply (one line per price break, uom `pcs`), runs it reviewed -> accepted -> in_cost_book so cost items exist, sets the reply `accepted`. 409 if the reply has no price or is already accepted. -> `{reply_id, status, doc_id}` |
| `POST /api/listings` | staff, owner (`upload_documents`) | Catalog photo (multipart): `image` (JPEG, PNG or WebP, 8 MB), `supplier_id` (optional, a supplier of this tenant, else 422), `note` (300, optional). 10 per user per 10 minutes, then 429 `slow_down`. A vision model finds each product; the server validates it (max 60 items, bbox clamped, price > 0 or null), nulls any `sku` or `price` that OCR did not also read (reasons `unverified_sku`, `unverified_price`; `no_ocr_check` when OCR is unavailable), and stores one JPEG crop (6% padding, long side 600 px) per product. Every item starts `needs_review`. 503 `vision_not_configured` names the env vars to set (`RUNPOD_VISION_URL`, `RUNPOD_API_KEY`); 502 `vision_unavailable` when the model failed twice. -> `201 {listing_id, item_count, items:[item]}` |
| `GET /api/listings` | any | Newest 50: `[{id, party_id, party_name, note, source_channel, created_at, items, to_review, image_url}]` |
| `GET /api/listings/{id}` | any | `{id, party_id, party_name, note, source_channel, created_at, image_url, items:[{id, position, description, labels:[text as printed], sku, sizes, price, currency, bbox:[x0,y0,x1,y1] (0..1 of the photo), status:"needs_review"\|"confirmed"\|"discarded", reasons, item_key, price_tiers:[{size, min_qty, price}], stock_qty, crop_url}]}`. `price` and `currency` are null and `price_tiers` is `[]` without `view_costs`. `stock_qty` is null when the item is not counted. 404 for another tenant's listing |
| `GET /api/listings/{id}/image`, `GET /api/listings/{id}/items/{item_id}/crop` | any | The photo / the product's cropped JPEG (own tenant only) |
| `PATCH /api/listings/{id}/items/{item_id}` | staff, owner | Any of `description` (300), `sku` (80, null clears), `sizes` (max 30), `price` (> 0, needs `view_costs`, else 403), `status` (`confirmed` or `discarded`), `item_key` (`^[a-z][a-z0-9_]{0,60}$`), `price_tiers` (max 50 of `{size?, min_qty? (default 1, > 0), price (> 0)}`; needs `view_costs`, else 403; `[]` or null clears; a `size` must be one of the item's sizes and one price per size and `min_qty`, else 422 `bad_tier`; removing a size that still has a tier is 422 `bad_tier`), `stock_qty` (>= 0, null = not counted). Audited with before and after. -> the item. A customer quote request for the item is priced from these by `src/pricing.py` `catalog_price` (same `pick_tier` rule as supplier tiers); the draft line stays `needs_review` for staff to confirm |
| `POST /api/listings/{id}/items/{item_id}/ask` | `ask_suppliers` | `{supplier_ids, description?, note?}`: the same as `POST /api/rfq` with this product's crop as the photo (same limits, sends and response `{rfq_id, sends}`). Description defaults to the product's description |

Chat: a WhatsApp or Telegram photo whose caption starts with `/catalog` or `catalog`, from a staff handle or a known supplier, creates a listing (reply: how many products are queued) instead of going to document ingest. Any other photo is unchanged.

Supplier replies reach `POST /webhooks/whatsapp`. A text from a supplier is linked to the ask it quotes (`context.id` = our message id), else to that supplier's newest ask still waiting (7 days). The price is read by ILMU from the redacted text; the server decides the status: `ready` only for a positive price (and sane breaks: dearer never at higher volume, ringgit), otherwise `needs_review`; the raw text is always kept. Voice notes and photos are stored `needs_review` (not read); a photo counts only when it quotes our message.

Identity, strongest first: a session or per-user token (`Authorization: Bearer`) decides user, role and tenant from the database and ignores `X-Role` and `X-User`; the shared `APP_TOKEN` or no token, both demo mode only. Demo mode (identity from `X-Role` / `X-User`) is allowed only while no account has a password, `REQUIRE_USER_TOKEN` is not `1`, and `DEMO_MODE=1` or (no `APP_TOKEN` and not a Replit deployment); otherwise 401 `bad_token`. With `APP_TOKEN`, `X-User` must be a user of the first tenant. `GET /api/auth/config` returns `login_required: true` exactly when demo mode is not allowed.

### Licence (step 94; design and threat model in `docs/licensing.md`)

Enforcement is ON only when `LICENSE_PUBLIC_KEY` (or `src/license_public.key`) is set. Otherwise `enforced:false` and nothing below changes. Statuses: `missing`, `active`, `expiring` (14 days or less), `expired`, `invalid`, `clock_unverified`. The four that block (`missing`, `expired`, `invalid`, `clock_unverified`) put an enforced installation in read-only mode.

| Endpoint | Who | Notes |
|---|---|---|
| `GET /api/license/plans` | public | `{plans:[{key, name, seats, price}]}`: starter 3, standard 15, pro and enterprise `null` (no limit on people); `price` like `RM 39 / month` |
| `GET /api/license` | any signed-in user | `{status, plan, seats, seats_used, expires_at, days_left, enforced, read_only, clock:{source:"ntp"\|"system", trusted_at, rollback}\|null}`. Cached 60 s per tenant. Never carries the key. `plan`, `seats`, `expires_at`, `days_left` are null while `missing` / `invalid`; `days_left` is negative once expired |
| `POST /api/license` | owner | `{key}`. 200 + the new status. 422 `invalid_license` for any bad key: message `That licence key is not valid.` plus at most one safe hint in brackets: `(not for this email)`, `(expired)`, `(your account needs a verified email)`. The key's email must equal the owner's verified `users.email`. 409 `license_in_use` (another tenant holds it), `too_many_users` (seats below active users), `clock_unverified` (the system clock is behind the licence clock's watermark; plain offline-too-long no longer blocks activation), `licensing_off` (no public key configured); 429 `slow_down` (10 per hour per tenant). Audited without the key |
| `GET /api/system/scheduler` | owner | `{enabled: bool (env SCHEDULER=1), last_run: iso\|null, ok: bool\|null, errors: int, last_error: string\|null}`: the background job runner (follow-ups, expiry, retention, job reminders). 403 `owner_only` for everyone else |
| `POST /api/license/request` | owner | `{plan: starter\|standard\|pro, seats: 1..1000, note?: 1000}`. 202 `{ok:true, id}`. Stores a request, emails the issuer (`LICENSE_ISSUER_EMAIL`) and a confirmation to the owner when email is on. 422 `email_needed` (owner has no email), 429 `slow_down` (3 per day per tenant). Works while unlicensed |
| `GET /api/license/billing` | owner | `{available, sandbox, prices, addons, photos: {unit, max, sen, bought}\|null, grace_days, subscription\|null, bills:[...]}`. `available:false` = this server takes no plan payments |
| `POST /api/license/quote` | owner | `{plan, period: month\|year, addons:{seats?, storage?, ai?}}` -> `{kind: start\|renew\|change\|later\|same, amount_sen, credit_sen, covers_from, covers_to}` |
| `POST /api/license/checkout` | owner | same body -> `{url}` (the Billplz page) or `{later: date}`. 409 `same_plan`, `too_many_users`, `payment_off`, `licence_withdrawn`; 422 `bad_addon`, `email_needed` |
| `POST /api/license/photos` | owner | `{packs: 1..20}` (500 photo reads each, bought once, used last, never expire) -> `{url}`. 409 `photos_off`, `payment_off`, `licence_withdrawn`; 422 `email_needed` |
| `POST /api/license/refund` | owner | `{bill, sen, pay_to}`: ask back the bill whose `refund.state` is `can`, for the amount shown. The reads or the plan end at once, a yearly plan at the end of its month -> `{sen, pay_by}`. 409 `not_refundable`, `refund_changed` |
| `GET /api/license/admin/refunds`, `POST /api/license/admin/refunds/{bill}/paid` | LARIS team (else 404) | refunds waiting, with the bank account; `{reference}` marks one paid and deletes the account |
| `POST /api/license/renewal` | owner | `{on}`: false cancels at the end of the paid period, true takes that (or a waiting plan change) back |
| `POST /api/license/billing/check` | owner | asks Billplz about the open bill -> `{result: none\|open\|paid\|...}` |

Web issuer page (docs/licensing.md "Issuing from the web page"). `/api/license/admin/*` answers 404 to everyone except an owner whose verified email equals `LICENSE_ISSUER_EMAIL`. The browser signs; the server never sees a private key.

| Endpoint | Notes |
|---|---|
| `GET /api/license/admin/config` (`GET /api/me` says `desk: true` to this account only; the website asks for these routes only then) | `{public_key: string\|null, source: "environment"\|"dashboard"\|null, enforced, features: [key], badges: {plan: {color, name}}}` |
| `PUT /api/license/admin/badges` | `{plan: {color, name?}}` for `free, starter, standard, pro, enterprise`: the badge beside the account name, for everyone on this server. Colours: `COLORS` in `src/license.py`; `none` = no badge. 200 `{ok}`; 422 for an unknown plan or colour |
| `POST /api/license/admin/public-key` | `{public_key (base64 raw Ed25519), confirm?: false}`. 200 = config. 409 `key_from_environment`; 422 `bad_key`; 409 `would_invalidate` with `error.licences: n` when stored licences would stop verifying and `confirm` is false. Audited with a 12-hex fingerprint |
| `PUT /api/license/admin/licences/{tenant}/standing` | `{level: good\|warning\|limited\|suspended, reason (3 to 500), urgent?}` -> `{ok, emailed}`. 409 `own_account`, `already_good`, `warn_first` (limited and suspended need a warning that stood 7 days, or `urgent`). `GET /api/license` then has `standing: {level, reason (owner only), since}` and `quiet`; limited: sending routes answer 403 `account_limited` and the public pages 404; suspended: status `suspended`, read-only (402) |
| `GET /api/license/admin/requests` | newest first: `[{id, org, email, plan, seats, note?, requested_at, status: "pending"\|"issued", offer_expires_at: iso\|null}]` |
| `POST /api/license/admin/issue` | `{request_id, token}`. Token verified as at activation, email == the request's, seats and plan not above the request: else 422 `invalid_license` / `token_mismatch`; 404 `request_not_found`. 200 `{ok, emailed}` |
| `POST /api/license/accept-offer` | owner. Activates the issued token through the same checks as `POST /api/license`; 404 `no_offer` |

`GET /api/me` says `plan_badge: {name, color}` when there is one to show, and counts the parts a custom licence leaves out in `hidden_screens`; `GET /api/settings/features` lists them in `locked`, and a change there is 403 `feature_locked`.

`GET /api/license` says `custom` (the block below, or null) and `expires_at: null` for a licence without an end date. It also returns `offer: {plan, name, seats, expires_at} \| null` (owners only; never the token).

Enforcement (only while enforced and status is `missing`, `expired`, `invalid` or `clock_unverified`): every write through the signed-in API returns `402 {error:{code:"license_required", message}}`, outbound sends and follow-ups included. Reads and `/webhooks/*` (inbound capture) keep working. Writes that stay open: login, logout, signup, password forgot / reset / change, `/api/me/sessions*`, `/api/license*`. `POST /api/users` and reactivating a user return `409 seat_limit` once the licensed seats are all in use.

## Privacy (PDPA), owner only, audited

| Route | Notes |
|---|---|
| `GET /api/settings/privacy` | `{dpo_name, dpo_email, dpo_phone, notice_version, configured}`; `configured` = a name plus an email or phone |
| `POST /api/settings/privacy` | same fields, all optional; email shape checked (422); `notice_version` changes only when sent. The audit event names no value |
| `GET /api/privacy/breaches` | `{incidents, rule_note}` newest first. Each incident: `id, detected_at, summary, data_types, people_affected, significant_harm, commissioner_notified_at, subjects_notified_at, status, notes, created_at` plus `notifiable` (significant harm or over 1,000 people), `commissioner_due` (+72 h), `subjects_due` (+7 days after the Commissioner notice, significant harm only), `commissioner_overdue`, `subjects_overdue`, `hours_left` (next open deadline, negative when late, null when none), `rule_note` |
| `POST /api/privacy/breaches` | `{detected_at (with time zone), summary <=1000, data_types[], people_affected, significant_harm, commissioner_notified_at?, subjects_notified_at?, notes <=2000}`; 201 returns the incident |
| `POST /api/privacy/breaches/{id}` | any of the same fields plus `status: open or closed`; 404 `not_found`; 422 `empty` / `bad_value`. No delete route, and the database refuses DELETE |
| `GET /api/parties/{id}/export` | `{party, enquiries, messages: [{direction, channel, text, transcript, created_at}], quotes: [{number, status, dates, lines: [{description, qty, uom, price, discount_pct}]}], replies, truncated}`; no cost or margin; each list at most 5000 rows |
| `POST /api/parties/{id}/erase` | now also clears email, notes, document extraction and storage key, supplier reply text; returns `{id, messages_erased, replies_erased}` |

Health adds `privacy_dpo_missing` (warn) and `breach_overdue` (critical).

## Tour progress (any signed-in user, own row only)

| Route | Notes |
|---|---|
| `GET /api/me/onboarding` | `{tour: "owner"\|"staff", state: "new"\|"in_progress"\|"done"\|"skipped"\|"later", step, later_count}`. No row yet: `new`, step 0, tour by role class |
| `POST /api/me/onboarding` | `{state: "in_progress"\|"done"\|"skipped"\|"later", step?: 0-50, tour?}` returns the same view. `later` counts; the second one is stored as `skipped`. `done` and `skipped` are final until the client sends `in_progress` (restart from Help, resets `later_count`). Unknown keys 422 |

## Usage, API keys and the price API (see docs/reusable-api.md)

| Route | Notes |
|---|---|
| `GET /api/usage` | owner. `{period: "YYYY-MM" (Kuala Lumpur month), approved_quotes, quotes_sent, api_calls, free_allowance (env USAGE_FREE_QUOTES, default 20), over_allowance, note}`. Planning only, nothing is billed |
| `GET /api/settings/api-keys` | owner. `[{id, name, key_prefix, created_at, last_used_at, revoked}]`, never the key |
| `POST /api/settings/api-keys` | owner, audited. `{name 1-60}` returns 201 `{id, name, key: "lar_...", note}`; the key is shown once, only its SHA-256 and an 8-character prefix are stored |
| `DELETE /api/settings/api-keys/{id}` | owner, audited. Revokes (the row stays); 404 `not_found` |
| `GET/POST /api/settings/ai-commands`, `PUT/DELETE .../{id}` | owner, audited. `{name, description, body}`; at most 20 |
| `GET /api/v1/orders`, `/papers`, `/customers`, `/key` | API key whose `reads` allows it (see reusable-api.md); `GET /api/v1/openapi.json` is public |
| `GET /api/v1/recipes` | API key (`X-API-Key` or Bearer), not a session. `[{recipe_key, description, uom, fixed_rate?}]` |
| `POST /api/v1/quote-price` | API key. `{items: [{recipe_key, qty}] (1-50), customer?}` returns `{lines: [{recipe_key, description, qty, uom, unit_price, line_total}], total, below_margin_floor, needs_review, ai_used: false, currency: "RM"}`. Read-only, no cost or margin. 401 `bad_key`, 413, 422 `unknown_recipe` (`error.unknown`), 429 (60 a minute per key) |

## Customer accept link (simulated e-signature)

Every screen and message says: "Typing your name records that you agree. It is not a certified digital signature." Money and quantities are strings, as elsewhere. Selling prices only.

| Call | Notes |
|---|---|
| `POST /api/documents/{id}/accept-link` | needs `approve_quotes` (403 `permission_required`), quote approved / sent / read (409 `not_linkable`), needs `APP_PUBLIC_URL` (409 `public_url_missing`). Returns `{url: "<APP_PUBLIC_URL>/#/q/<token>", expires_at}`. Expiry is the end of `valid_until` (Asia/Kuala_Lumpur), else 30 days. Older unused links for the quote stop working. Sending the quote (email, WhatsApp, Telegram, or moving it to sent) also makes a link and includes it when `APP_PUBLIC_URL` is set |
| `GET /api/public/quote/{token}` | no login. `{simulated: true, notice, issuer: {name, logo_url}, quote: {doc_no, valid_until, status, currency: "RM", total, note, lines: [{description, qty, uom, unit_price, line_total}]}, can_accept, decided: {decision: "accepted"\|"declined", at, name} \| null}`. First view moves sent to read. Unknown, revoked, expired or closed link: one 404 `not_found`. 429 `rate_limited` (30 a minute per IP) |
| `POST /api/public/quote/{token}/accept` | no login. `{name (2-80 after trim), agree: true}` returns `{status: "accepted", job_created: true, simulated: true}` and creates the job once; the same call again returns the same body. 422 `bad_name` / `must_agree`, 404 `not_found`, 409 `already_decided` (`error.decided`) if it was declined, 429 `rate_limited` (10 decisions an hour per IP and per link) |
| `POST /api/public/quote/{token}/decline` | no login. `{reason?: <= 300}` returns `{status: "rejected", simulated: true}`; same errors. The owner's timeline reads "Accepted by <name> via link (simulated e-signature)" or "Declined by customer via link (simulated)" |

## AI guide (optional, default off; see docs/privacy-and-breach-runbook.md, "AI guide")

| Route | Notes |
|---|---|
| `GET /api/settings/ai` | owner. `{mode: "off"\|"guide"\|"guide_data", provider: "ilmu"\|"custom", custom: {base_url, model, has_key}, consent: {at, by (name), version}, disclosure: {version, text}, available: {ilmu: bool}, legacy_assistant: bool}`. `legacy_assistant` is true while no choice has been saved: the Assistant keeps working as before. The key is never returned |
| `POST /api/settings/ai` | owner, audited. `{mode, provider?, custom?: {base_url, model, api_key?}, accept_disclosure}` returns the same view. 422 `disclosure_required` (turning on, or changing provider or server host while on, without `accept_disclosure: true`; off never needs it), `secret_key_unset`, `custom_incomplete` (address, model and key all needed; key may be omitted to keep the old one), `bad_url` (https only, port 443 or 8443, no user info, every resolved address public). Choosing `ilmu` wipes the stored custom server and key |
| `POST /api/settings/ai/test` | owner. `{ok: bool, message: str}`; sends "Reply with the word OK". The message is a plain sentence, never the provider's error or the key |
| `POST /api/assistant/guide` | any signed-in user. `{question 2-300, lang?: "en"\|"ms", candidates: [{id <=60, label <=80, path <=120, href <=120 and starting "#/"}] (1-8)}` returns `{answer (<= 400, plain text), links: [{label, href}]}`; links are only candidates the model picked, with the supplied label and href. 403 `ai_off` (mode off or no choice saved), 429 (20 a minute per user), 503 `ai_unavailable`. The question is redacted before it leaves and is never stored or logged; only a `usage_events` count (kind `guide`) is kept |
| `POST /api/assistant` | now 403 `ai_off` ("The Assistant is switched off in AI settings.") unless mode is `guide_data`, or no choice has been saved yet. With a custom server the intent pick goes to that server instead of ILMU |

Health adds `ai_not_reviewed` (info) while no choice has been saved.

## Customer privacy requests (made in the chat with /forget; see docs/privacy-and-breach-runbook.md, "Privacy in the chat")

| Route | Notes |
|---|---|
| `GET /api/privacy/requests` | owner. A JSON array, pending first then newest first (at most 500): `[{id, party_id, party_name, kind: "erase"\|"export", status: "pending"\|"done"\|"dismissed", channel: "telegram"\|"whatsapp", requested_at, decided_at}]`. `party_name` is the customer record name (for example `telegram 123456`), not a verified identity |
| `POST /api/privacy/requests/{id}` | owner, audited. `{action: "erase"\|"dismiss"}` returns the updated row (same shape as above). `erase` runs `POST /api/parties/{id}/erase` for that customer, marks it `done`, then tells the customer "Your data has been erased." on the same channel (best effort: a failed send never fails the request). `dismiss` marks it `dismissed` and tells the customer the business could not erase it, with the data protection contact if set. 404 `not_found`, 409 `already_decided`, 409 `not_customer` (from the erase), 422 `bad_action` |

Health adds `privacy_requests_waiting` (warn) when a request has been pending more than 3 days.


## Orders, purchase orders and the order chain

Preparation only: payments are recorded, never taken; nothing is filed or sent. An order is a `jobs` row. Its money and paper (proforma, delivery order, invoice, receipt, payments) are the order chain below; `/api/chain` holds only the customer PO, sales order and supplier PO, each linked to the order by `job_id`. Proforma, delivery order, invoice and receipt are no longer chain documents (the old `convert` targets `pf`, `do`, `inv` and `POST /api/chain/{id}/payment` are gone).

### `/api/chain` (customer PO, sales order, supplier PO)

Write routes need `manage_contacts`; some moves are owner-only (403 for staff).

| Route | What it does |
| --- | --- |
| `POST /api/chain` | Create a customer PO (`cpo`), sales order (`so`) or supplier PO (`spo`). Body: `kind`, `customer_id` (the supplier for `spo`), `lines[{description, qty, uom, unit_price}]`, optional `ref`, `discount_pct`, `sst_rate`, `round5`, `note`, `serves` (spo only: the order it is bought for). A `cpo` or `so` creates its order (a job holding the document total as one lot line); an `spo` with `serves` joins that order; 409 `duplicate_po` for a repeated customer PO number. |
| `POST /api/chain/from-quote/{quote_id}` | Make a `cpo` or `so` from an accepted outgoing quote, joined to the order Accept made (`job_id`). 409 `quote_not_accepted`; 409 `no_order` if the quote has no order row; 409 `already_converted`. |
| `POST /api/chain/{id}/convert` | `{to: "so"}` from a customer PO, same order and deal. 409 `illegal_conversion`. |
| `POST /api/chain/{id}/transition` | `{to, reason?}` along the state machine in `src/chain.py`. 409 `illegal_transition`; 403 `owner_only`; 422 `reason_required`; 409 `has_payments` when cancelling an order that has payments. |
| `GET /api/chain?kind=&status=` | List (`cpo`, `so`, `spo`), each with `job_id`. |
| `GET /api/chain/receivables` | Ageing buckets (current, 1-30, 31-60, 60+) from the live invoices and payments of the order chain, plus `deposits_waiting` (proformas whose deposit is not recorded). Needs `record_payments`. |
| `GET /api/chain/{id}` | The document, its Document Trail (`trail`) and its history. |
| `POST /api/chain/buy/compare`, `POST /api/chain/buy/margin` | Stateless supplier quote ranking and deal margin (`src/buyside.py`). |

### Order chain (`/api/jobs/{id}/...`, `/api/deal-docs/...`, `/api/payments/...`)

| Route | What it does | Gate |
| --- | --- | --- |
| `GET /api/jobs/{id}/chain` | Documents, payments, totals, balance, delivery lines and the stage (`awaiting_deposit`, `in_production`, `delivered`, `awaiting_payment`, `paid`); `job.quote_deposit_pct` and `job.customer`. | `record_payments` |
| `POST /api/jobs/{id}/proforma` | `{deposit_pct?}` (null = the quote's). | `issue_proforma` |
| `POST /api/jobs/{id}/payments` | `{amount, method, reference?, paid_on, purpose, idempotency_key, extraction?, claim_id?}`; `method` is cash, transfer, duitnow, ewallet, cheque, card or other; `claim_id` answers a customer who said they paid; issues the receipt; the same key returns the first result; 409 on overpayment. | `record_payments` |
| `GET /api/payment-claims`, `GET .../{id}/slip`, `POST .../{id}/refuse` | Payments customers say they made (`POST /api/public/order/{token}/paid`, from their own link, with an optional slip) that nobody has checked. A claim changes no balance; `refuse {reason}` is shown to the customer. | `record_payments` |
| `GET /api/shops`, `POST /api/shops {supplier_link}`, `DELETE /api/shops/{id}`, `GET /api/shops/{id}/orders`, `POST /api/shops/{id}/orders/{order_id}/take {delivery_date?, note?}` | LARIS Connect: orders from another shop that uses LARIS. The owner pastes that shop's supplier link once (kept encrypted, never shown again; the shop becomes a customer). `orders` reads their open orders from their LARIS now, each with the order it became here in `taken`. `take` (owner) makes a confirmed customer PO and its job, then confirms it to them with the date; if their LARIS does not accept the answer nothing is made. Codes: 422 `bad_link`, `bad_address`; 409 `own_link`, `link_refused`, `order_closed`, `foreign_order`, `duplicate_po`; 502 `no_answer`. The supplier page (`GET /api/public/supplier/{token}`) now also carries `discount_pct`, `sst_rate`, `round5` and `currency` of each order. |
| `POST /api/payments/propose-from-slip` | Multipart `image`; returns a proposal only. | `record_payments` |
| `POST /api/jobs/{id}/delivery-orders` | `{lines?, override_reason?}`; 409 `deposit_missing`. | `issue_delivery` (override: owner) |
| `POST /api/deal-docs/{id}/send` | Body `{channel?}`: `email`, `telegram` or `whatsapp`; left out = wherever the customer is reached. `{status, detail, channel}`; for `whatsapp` `{status: "open", phone, text}`, a message to send from the shop's own phone. | `record_payments`, or `issue_delivery` for a delivery order |
| `POST /api/deal-docs/{id}/delivery-link` | `{url, expires_at}`, shown once. `?send=1&channel=` also sends it, answer in `sent`. | `issue_delivery` |
| `POST /api/jobs/{id}/invoice` | `{due_on?, override_reason?}`; 409 `not_delivered`. | `issue_invoice` |
| `POST /api/deal-docs/{id}/void`, `POST /api/payments/{id}/reverse` | Void (reason), reversing payment row. | `void_documents` |
| `GET /api/deal-docs/{id}/pdf` | The issued document as PDF in the business's document language. | `record_payments` (delivery order: `issue_delivery`) |
| `GET /api/public/delivery/{token}`, `POST /api/public/delivery/{token}/sign` | The customer's page and `{name, agree, problems?, mark?}`; 404 generic, 409 `already_signed`, 429. No sign-in. | link |

## Revenue and running costs (`src/revenue.py`, `src/api/revenue.py`, `db/revenue.sql`)

Money in and out, untung kasar (gross profit) and untung bersih (net profit) for a period. The arithmetic and its definitions are in the docstring of `src/revenue.py` and are shown to the owner on the Revenue page. Tested against the real database in `tests/test_revenue_api.py` and the pure calculation in `tests/test_revenue.py`.

| Route | Notes |
|---|---|
| `GET /api/revenue?from=YYYY-MM-DD&to=YYYY-MM-DD` | Needs `view_revenue` **and** `view_costs` (403 `permission_required` otherwise; the 403 carries no figures). Returns `sales`, `goods` (cost of goods), `gross` and `gross_pct`, `running` (running costs), `net` and `net_pct`, `money_in`, `money_out`, `left_over`, `to_collect`, `orders_counted`, `orders_without_cost`, `series` (one row per day, week or month: `granularity` is `day` up to 31 days, `week` up to 140, else `month`), `orders` and `expense_rows` (the rows behind the numbers, at most 100 each), `expenses_by_category`, `previous` (the period of the same length just before, with its own totals), `change_pct`, `categories`, `can_record`, `can_void`, `today`. Amounts are strings with two decimals. 422 `end_before_start`, `too_long` (more than 731 days), or a validation error for a missing or malformed date. |
| `POST /api/expenses` | `record_expenses`. `{spent_on, category, amount, note?}`; category is `rent`, `wages`, `utilities`, `transport`, `marketing`, `tax` or `other`; amount above zero with at most two decimals; 422 `future_date` for a day that has not come; unknown fields are refused. Returns 201 with the row. |
| `POST /api/expenses/{id}/void` | Owner only. `{reason}` (3 to 300 characters). The row stays, marked void; a voided cost is not counted. 404 `not_found` (also for another business's row), 409 `already_void`. |

How the numbers are counted: **Sales** is the value of the orders won in the period without SST (a sale counts on the day the quote was accepted, on the business's own clock). **Cost of goods** is the cost-book cost of those same orders (`v_quote_margin`, the basis of the margin report); an order with no cost (a job made by hand) or only some lines costed counts what is known and is counted in `orders_without_cost`. **Untung kasar** = Sales - Cost of goods. **Running costs** are the recorded, un-voided costs dated in the period. **Untung bersih** = Untung kasar - Running costs (income tax is not taken off unless recorded as a `tax` cost). **Money in** = payments received dated in the period, minus reversals. **Money out** = Cost of goods + Running costs. Profit counts what was SOLD, money in counts what was PAID; the difference is `to_collect`. A running cost cannot be edited or deleted (database triggers and revoked privileges); a mistake is voided and re-entered.

## Credit notes and goods received (`src/api/chain.py`, `src/api/deals.py`)

| Route | Notes |
|---|---|
| `POST /api/jobs/{job_id}/credit-notes` | Owner only. `{amount, reason, refund_method?, refund_reference?, refunded_on?}` (amount above zero, two decimals, SST included; reason 3 to 200 characters). Needs a live invoice (409 `no_invoice`). 409 `too_big` when the amount is more than the order, or the whole of an unpaid one (void the invoice instead). Where the customer has then paid more than the order is worth, the difference is money given back: without `refund_method` the answer is 409 `already_paid` naming the amount; with it the refund is recorded against the newest payments (rows with `is_refund` in `payments`) and their receipts stand. 409 `no_refund` when `refund_method` is given and nothing goes back. Lowers `jobs.order_total` by the amount; returns 201 with the document (`kind: credit_note`, number `CN-year-NNNN`). Voiding it (`POST /api/deal-docs/{id}/void`) puts the amount back. `GET /api/jobs/{id}/chain` now also returns `credited` (the live credit notes, already taken off `total`). |
| `POST /api/chain/{spo_id}/receive` | `manage_contacts`. `{lines: [{no, qty}], note?}`, `no` being the supplier PO's line number from 1. The PO must be `sent` or `partially_received` (409 `not_sent`), must be a supplier PO (409 `not_a_supplier_po`), a line must exist and appear once (422 `bad_line`), `qty` above zero (422 `bad_qty`) and not above what is still due (409 `too_many`). Writes a `grn` chain document (`GRN-year-NNNN`, parent = the PO) and moves the PO to `partially_received` or `received`. Returns 201 `{note, status, receiving}`. `GET /api/chain/{id}` on a supplier PO returns `receiving` (per line: ordered, received, left). |
| `POST /api/jobs/{job_id}/proforma` | `deposit_pct` now defaults to the quote's percentage, then to 50 (it no longer fails with `deposit_pct_needed`). |

### Customers and document templates (src/api/customers.py)
| Endpoint | Notes |
|---|---|
| `GET /api/customers/flow` | `{stages: [{stage, count, attention, template: {filename, uploaded_at} \| null}]}` for `purchase_order, sales_order, proforma, delivery_order, invoice, receipt`. `count` is live documents (not void or cancelled); `attention` is how many need the owner. Needs `record_payments`, `manage_contacts` or `issue_delivery`. |
| `GET /api/customers/docs?stage=&limit=` | Rows `{id, doc_no, status, total, made_at, job_id, ref, customer, stage}`, newest first, voided ones included. 422 for an unknown stage. |
| `GET /api/customers/{stage}/{id}/file?format=auto\|pdf` | The document as the owner's `.docx` template filled in (`X-Doc-Source: template`) or the standard PDF (`standard`). 404 when the id is not of that stage. |
| `GET /api/settings/doc-templates` | Owner only. `{stages: [{stage, filename, uploaded_at, size}], fields: [{name, help}]}`. |
| `PUT /api/settings/doc-templates/{stage}` | Owner only. Multipart `file` (.docx, 2 MB). 201 `{stage, filename, size, uploaded_at, placeholders, unknown, repeats_lines, warnings}`; 422 `bad_template` with a plain reason. Replaces any earlier one. |
| `GET /api/settings/doc-templates/{stage}/draft` | Owner only. The version an AI tool suggested, as `.docx`. 404 when none waits. The list has it as `draft {made_by, made_at, added[], left_out[], warnings[]}` or null. |
| `POST /api/settings/doc-templates/{stage}/draft` | Owner only. `{use}`: true takes the suggestion into use, false throws it away. |
| `DELETE /api/settings/doc-templates/{stage}` | Owner only. Back to the standard layout. 404 when none. |
| `GET /api/settings/doc-templates/{stage}/starter` | Owner only. A ready-to-edit `.docx` with the placeholders in place. |

## LARIS 2.0: Malaysian finance additions
Owner-only unless a permission is named. Money is a string with two decimals. Back end only; no web screen yet.

### Receivables (`src/receivables.py`, `src/api/receivables.py`, `db/receivables.sql`)
| Route | Notes |
|---|---|
| `GET /api/receivables/aging` | `record_payments`. `{as_of, buckets, totals {current, 1-30, 31-60, 61-90, 90+}, outstanding, overdue, customers [{customer, total, buckets}], invoices [{invoice_no, customer, due_on, days_overdue, bucket, balance}]}`. An invoice with no due date is `current`; a paid one is left out. |
| `GET /api/receivables/aging.csv` | Same data as CSV (`aging-report.csv`). |
| `POST /api/receivables/reminders/run` | Owner. `{dry_run?: bool}` -> `{dry_run, reminders [{invoice_no, customer, level, days_overdue, balance, status: sent\|failed\|skipped\|would_send, detail}]}`. Fixed wording in the business's document language (en, ms, zh; others English) on the customer's Telegram or WhatsApp. Levels go out 3 days before the due date and 7, 14 and 30 days after; each level once per invoice. |
| `GET /api/jobs/{id}/reminders` | `record_payments`. The reminders sent or tried for one order. |
| `GET` / `PUT /api/settings/payment-reminders` | `PUT {enabled}` is the owner's. Off by default; on lets the scheduler send them (`source: scheduler`, a miss is retried once a day). |

### DuitNow QR (`src/duitnow.py`, `src/api/payment_qr.py`, `db/payments_my.sql`)
| Route | Notes |
|---|---|
| `GET /api/settings/duitnow` | `record_payments`. `{configured, max: 5, codes: [{id, label, merchant, bank, duitnow, fixed, as_is, text, svg}]}`: the business's own payment QRs, oldest first. `duitnow` false = another wallet's QR (its content is in `text`), only ever shown unchanged. `fixed` = the amount cannot be added (sealed by the bank with field 82, or not DuitNow). |
| `POST /api/settings/duitnow` | Owner. Multipart `photo`, optional `label`: adds one. Only the text in the QR is kept. 422 `bad_duitnow_qr` says what is wrong (no QR, a JomPAY or one-payment QR, a damaged one); 409 `too_many`, `duplicate`. |
| `PUT` / `DELETE /api/settings/duitnow/{id}` | Owner. `PUT {label?, as_is?}`: `as_is` true shows the bank's QR unchanged and the customer types the amount. |
| `GET /api/suppliers/{id}/payment` | `record_payments`. `{bank_details, max, codes}`: where this supplier is paid. LARIS sends no money. |
| `PUT /api/suppliers/{id}/payment`, `POST` / `DELETE .../payment/codes[/{codeId}]` | Owner; audited with the old and new details. `PUT {bank_details}`; codes as above. |
| `GET /api/jobs/{id}/pay-qr?amount=&code=` | `record_payments`. `{payload, svg, amount, amount_in_qr, balance, reference, merchant, bank, note}`. `amount` defaults to the balance and may not exceed it, `code` to the first saved QR (422 `too_much`; 409 `nothing_due`, `duitnow_off`). The reference is the invoice or proforma number. LARIS never receives the money; record the payment as usual. The QR is the bank's own with the amount and bill number put in: scan one with a real banking app before showing it to a customer. |

### LHDN MyInvois e-invoice (`src/myinvois.py`, `src/api/einvoice.py`, `db/einvoice.sql`)
| Route | Notes |
|---|---|
| `GET` / `PUT /api/settings/einvoice` | Owner. `{tin, msic, msic_desc?, state (01 to 17), postcode, city, tax_type: 01\|02, production}`. `production` false = LHDN's pre-production sandbox. `GET` also says whether the installation has `MYINVOIS_CLIENT_ID` / `MYINVOIS_CLIENT_SECRET`. |
| `PUT /api/contacts/{id}/einvoice` | `manage_contacts`. `{tin, postcode, city, state_code}` of a customer. |
| `GET /api/deal-docs/{id}/einvoice` | `{ready, problems [plain sentences], document, totals, submission, environment}`. Sends nothing. Invoice or credit note only (409 `not_einvoiceable`). |
| `POST /api/deal-docs/{id}/einvoice/submit` | 422 `einvoice_not_ready` listing the problems; 409 `already_submitted` (one live submission per document); 409 `einvoice_off` without credentials; LHDN errors map to `einvoice_*` codes (502 unreachable, 429 rate limited, 422 refused). A credit note needs its invoice accepted first. |
| `GET /api/einvoice`, `POST /api/einvoice/{id}/refresh`, `POST /api/einvoice/{id}/cancel {reason}` | The log, LHDN's current status (`submitted\|valid\|invalid\|cancelled`, with reasons), and cancel at LHDN. |
| `POST /api/einvoice/consolidated` | `{month: "YYYY-MM", dry_run?}`. One document for a finished month's invoices to customers with no TIN, credit notes taken off, each invoice covered once (409 `nothing_to_consolidate`, 422 `month_not_over`). |
Version 1.0, unsigned; the v1.1 digital signature is not built. Test against LHDN's sandbox before production.

### Accounting export (`src/accounting_export.py`, `src/api/accounting.py`)
| Route | Notes |
|---|---|
| `GET /api/accounting/formats` | `generic`, `xero`, `quickbooks` (file export; no live sync). |
| `GET /api/accounting/export?kind=invoices\|payments&format=&from=&to=&account_code=&tax_label=` | `record_payments`. CSV download. Credit notes and payment reversals are negative. `from..to` at most 731 days. |
| `GET /api/bills?paid=`, `POST /api/bills {po_id? or supplier_id, bill_no, amount, billed_on, due_on?, note?}`, `POST /api/bills/{id}/payments {amount, method, paid_on, reference?, idempotency_key}`, `POST /api/bills/{id}/void {reason}`, `POST /api/bills/{id}/payments/{payment_id}/void {reason}`, `PUT /api/bills/orders/{po_id} {needed}` | See costs to read; Record running costs to enter and pay; the owner takes back | What the shop owes its suppliers: the open bills by due date, the totals (`owed`, `late`, `due_7_days`) and `unbilled`, the supplier orders whose bill has not come. Without `due_on` the supplier's own payment days are used. The same bill number from the same supplier is refused (409), and so is paying more than is owed. Records only: LARIS moves no money. `GET /api/cashflow` counts an order until its bill is entered, then the bill until it is paid |
| `GET/DELETE /api/settings/bukku`, `PUT /api/settings/bukku {subdomain, token, staging?}`, `GET /api/settings/bukku/choices`, `PUT /api/settings/bukku/choices {income, tax?, cash?, transfer?, duitnow?, cheque?, card?, other?, start_on}`, `GET /api/bukku`, `POST /api/bukku/send` | The business's own Bukku company, by its owner's token (tried once, kept encrypted, never shown). Settings: owner; the rest needs `record_payments`. `choices` lists Bukku's accounts and tax codes; the ids chosen are kept. `GET /api/bukku` -> `{waiting: {invoice, payment, credit_note, refund}, left, held, sent, last_at, problems: [{kind, doc_no, note}], drafts: [{doc_no, note}]}`. `send` sends the next 5 and answers `{sent, failed, left, stopped}`; ask again while `sent` and `left` are above 0. Each document keeps its LARIS number and is looked up by it first, so nothing goes twice. An invoice is opened only when the two totals are equal, and never causes an e-invoice. Codes: 409 `bukku_off`, `bukku_choices`, `bukku_myr`; 422 `bad_key`, `bukku_rejected`, `bad_choice`; 429 `bukku_busy`; 502 `bukku_unreachable`. |

### Free plan (`src/license.py`)
Places (`PLAN_SLOTS`, docs/deploy.md): `GET /api/license/plans` adds `slots {left, of}` to a limited plan, `GET /api/license/billing` has `slots {plan: {left, of}}` without the business's own place. A full plan answers 409 `plan_full` to quote, checkout and request; `POST /api/signup` answers 409 `server_full` when every plan is full. A business that signed up while Free was full is read-only; `POST /api/license/free` (owner) takes a Free place once there is one.

`GET /api/ai/usage` has `tools {used, limit}`: lookups by the AI tools a business connects itself (`/api/mcp`), the plan's own number (Free: twice its AI messages; Enterprise: no limit) and counted apart from them. `voice {used, limit, seconds, notes}`: customers' voice notes turned into text this month, in whole minutes, in seconds and how many; a note over 5 minutes is refused.

`FREE_TIER=1` makes an enforced business with no licence a Free plan business (1 seat, 20 quotes sent a month). `GET /api/license` adds `quotes {plan, limit, used, resets_at}`; sending past the limit is 402 `quote_limit`.

## Wave 2 (LARIS 2.0)
- `GET /api/accounting/sst?from&to` (record_payments): `{from, to, months: [{month, taxable, not_taxed, sst, documents}], totals}`, invoice-date basis, credit notes negative.
- `GET /api/insights/staff?days=30` (owner): `{days, people: [{id, name, done, done_with_due, on_time, open, overdue}]}`.
- `GET /api/insights/health` (view_business_report + view_revenue): `{score|null, parts: {collections, on_time, quotes_won, sales_trend}}`.
- `GET /api/insights/outcomes?days=90`, `PUT /api/documents/{id}/outcome-reason {category}` (manage_followups).
- `GET /api/contacts/{id}/profile` (manage_contacts): `{orders, value, first_on, last_on, days_between, days_since_last, payments?}`; `payments` only with record_payments.
- `GET /api/insights/repeat` (manage_contacts): customers due to reorder with `days_between`, `days_since_last`.
- `GET /api/insights/quiet?days=90` (manage_contacts).
- `referred_by` (<=120) accepted by `POST /api/contacts` and `/api/contacts/{id}`, returned by `GET /api/contacts/{id}`.
- `GET /api/insights/leads` (manage_followups): open quotes with `score`, `value`.
- `GET /api/contacts/{id}/upsell` (manage_contacts): `[{item, orders}]`.
- `GET/POST /api/permits {name, number?, expires_on}`, `DELETE /api/permits/{id}` (owner).
- `GET /api/settings/briefing` `{enabled, linked, preview}`, `PUT /api/settings/briefing {enabled}` (owner). Env `BRIEFING_HOUR` (default 8, MYT), uses `LARIS_HELPER_BOT_TOKEN`.
- `GET /api/insights/anomalies?days=90` (view_costs).
- `GET/PUT /api/settings/followup-auto {enabled, daily_max, max_value}` (owner).
- `POST /api/waste {item, qty, uom, reason, cost?, note?, wasted_on?}`, `GET /api/waste?days=30`, `DELETE /api/waste/{id}` (owner).
- `GET/POST /api/jobs/{job_id}/comments {body}` (post needs manage_contacts).
- `POST /api/deal-docs/{id}/proof` multipart `photo` (JPEG/PNG <= 3 MB), `lat?`, `lng?`; `GET /api/jobs/{job_id}/proofs`; `GET /api/delivery-proofs/{id}/photo` (issue_delivery).
- `GET/POST /api/jobs/{job_id}/returns {kind, reason}`, `POST /api/returns/{id}/close {resolution}` (writes need manage_contacts).
- `POST /api/public/delivery/{token}/feedback {rating 1-5, comment?}` (409 `not_signed`; rate limited), `GET /api/feedback` (manage_contacts).
- `GET /api/settings/calendar-feed` -> `{on, made_at, read_at}` (`read_at`: when a calendar last downloaded it), `POST/DELETE` the same path to make a new address or switch it off (owner); `GET /api/public/calendar/{token}.ics` (no login, rate limited).
- `GET/POST /api/webhooks-out {url}`, `DELETE /api/webhooks-out/{id}`, `POST /api/webhooks-out/{id}/test` -> `{ok, why?}` (owner). Events: `enquiry.created` (ref = the channel), `job.created`, `job.done`, `<paper>.issued`, `payment.recorded`, `delivery.signed`. Body `{event, id, ref, at}`, header `X-Laris-Signature: sha256=<hex>`; the secret is returned once.
- `GET /api/system/health` may report, when `BACKUP_DIR` is set, `backup_stale` and `backup_failed` and `restore_drill_failed` (critical), and `backup_offsite_off`, `backup_offsite_old` and `restore_drill_due` (warn); its `services` list has a `backups` row (`ok`, `warn`, `down` or `off`). The public `/status` Backups card is amber for the warn states. Rules: `src/backup_state.py`, files: `docs/backups.md`.
- `GET /status` (public HTML).
- `POST /api/login` takes `code` (of any way that is on, or a recovery code) and `use` (`app`, `totp` or `email`: which way to ask). Without them the strongest way that is on is asked: 401 `app_approval_required`, `totp_required` or `email_code_required`, each with `methods`, the ways this person has on. A wrong code is 401 `bad_code`. `/api/login/google` takes the same two. `GET /api/me/2fa`, `POST /api/me/2fa/setup {password, code?}`, `/enable {code}`, `/disable {password, code?}`, `/api/me/2fa/email/send|disable {password, code?}`, `/email/enable {code}`; `DELETE /api/users/{id}/2fa` (owner, not self).
- The first two-step method switched on answers its `enable` with 8 `recovery_codes` (shown once), a further one with an empty list: the codes stay. Adding or removing a method while one is on needs a sign-in of the last 10 minutes or a `code`. The codes go with the last method.
- Confirm it's you: before a change to account or bank details, a signed-in session gets 403 `confirm_needed` with `methods` (`app`, `totp`, `email`, or only `password` when the account has no address), `recovery` and the masked `to`. Then `POST /api/me/confirm {code}` (or `{password}`), after `POST /api/me/confirm/start {way: app|email}` where one is needed: `email` -> `{to}`, `app` -> `{challenge, number, seconds}`, polled with `POST /api/me/confirm/approval {challenge}` -> `{status: pending|approved}`. It counts for 10 minutes for that sign-in; send the change again. Asked by: `/api/me/password`, `/api/me/email`, a new password in `POST /api/users/{id}`, `DELETE /api/users/{id}/2fa`, `POST /api/settings` when the business name, SSM or SST number, address, bank details or contact change, `/api/settings/duitnow|billplz|stripe` and `POST /api/license/refund`. An API token gets 403 `session_needed`.
- `POST /api/me/email {email, password}` -> `{sent, to}` mails a code to the new address; `POST /api/me/email/confirm {email, code}` -> `{email, licence}` changes it. The licence, its requests and offers of an owner move along (`licence: true`), keys signed for an earlier address of the account keep working, and the old address gets a notice. 409 `email_taken`, `same_email`, `issuer_email`.
- `GET/PUT /api/settings/two-step {required}` (owner) -> `{required, mine, people, without:[names]}`; 409 `own_first`, 409 `team_two_step` (the business that issues LARIS licences cannot switch it off; every start switches it on). While it is on, a person without a method gets 403 `two_step_needed` from everything except the pages that set one up, `GET /api/me` says `two_step_needed: true`, and the last method cannot be switched off (409 `two_step_required`). API and MCP keys and paired phones are not affected. `POST /api/me/2fa/recovery {password, code?}` makes new ones.
- Passkeys (WebAuthn; every byte string is base64url): `GET /api/me/passkeys` -> `{available, rows}`; `POST /api/me/passkeys/options {password, code?}`, then `POST /api/me/passkeys {name, id, client, data, key}` (`key` = the browser's `getPublicKey()`), `POST /api/me/passkeys/{id}/remove {password, code?}`. Signing in: `POST /api/login/passkey/options` -> `{challenge, rp_id}`, then `POST /api/login/passkey {id, client, data, sig}` -> like `/api/login`, with no second step. 401 `bad_passkey` / `unknown_passkey`; 409 `no_passkeys` when `APP_PUBLIC_URL` is an IP address or not https; 409 `too_many` (10), `already_added`.
- Phone approval: `GET /api/me/app`, `POST /api/me/app/pair|enable|disable {password, code?}`, `POST /api/me/app/devices/{id}/remove {password, code?}` (409 `last_phone` while approval is on). With a method on, these and `/recovery` also need a sign-in of the last 10 minutes or a recovery code in `code`: 403 `sign_in_again` / `bad_code`. `POST /api/app/pair` needs both keys; a `User-Agent` of `LARIS-Android (<maker model, Android n>)` there or on `/api/app/challenges` becomes the device's `model` in `GET /api/me/app`; `POST /api/app/challenges` never returns the number.
- `GET/POST /api/admin/two-step-resets {email, password, code?}`, `POST /api/admin/two-step-resets/{id}/stop` (LARIS team; 404 for everyone else): emails the owner, waits 48 hours, then the password alone signs in once within 7 days. `GET/POST /two-step/stop/{token}` is the person's own stop page.
- Only approved devices: `GET /api/settings/devices` -> `{on, main_computer, devices:[{id, status: waiting|approved|refused, device, person, phone, ip, created_at, current}]}`, `PUT {on}`, `POST /api/settings/devices/{id} {approve}`, `DELETE /api/settings/devices/{id}` (owner; 409 `email_first`, `sign_in_first`, `would_lock_you_out`). While it is on, every way of signing in can answer 403 `device_waiting` or `device_refused`. A browser is known by an HttpOnly cookie. A program sends `X-Laris-Device: new` with its sign-in and keeps the `device_key` it gets back (in the answer or in `error`), then sends that. API and MCP keys are not affected. `POST /api/login/device {token, approve?}` is the link in the owner's email.
- `GET/PUT /api/settings/ip-allowlist {addresses}` (owner); signed-in requests and API / MCP key requests from elsewhere get 403 `ip_blocked`.
- `GET/POST /api/public/enquire/{token}` (public HTML form, may be framed; fields name, phone, email, message). `GET/PUT /api/settings/web-form {enabled}` (owner). `GET /api/inbox` (manage_contacts).
- `GET /api/inbox` also returns waiting_minutes, late, people, average_response_minutes_30d; `POST /api/inbox/{id} {assigned_to?, action?: replied|close}`, `POST /api/inbox/{id}/draft` (manage_contacts; 409 `already_quoted`). `late`: not answered after 4 hours, counted in the shop's opening hours when it has set them.
- `POST /api/inbox/{id}/draft` of an enquiry that came from a form with amounts (`many`) uses those amounts and the shop's prices; no model reads the text.
- An enquiry that came from a form has `form` (its title), `form_items: [{label, value}]` and `form_photos: [{id, label}]` (`GET /api/forms/files/{id}`) in `GET /api/inbox`, and so has its quote in `GET /api/documents/{id}` for a role with manage_contacts.
- Talking to a person: a customer who sends `/person` (or asks for a person in words, in four languages) gets no more automatic answers; the row has `with_person: true` and `thread` (the later messages, at most 20). `POST /api/inbox/{id}/reply {text}` (manage_contacts, 1 to 2000 characters, only when `can_reply`) answers in the same WhatsApp or Telegram chat: 409 `window_closed` when WhatsApp's 24 hours are over, 422 `no_chat`, 502 `not_sent`. It ends when the enquiry is closed or marked `replied`, when the customer sends `/start`, or a day after the last message.
- LARIS team's help desk: `GET /api/ticket-desk` (public) also gives `whatsapp`, `telegram` (the LARIS bot's username), `hours`, `reply_days`, `priority_hours`; `POST /api/tickets/{id}/helped {helped}` (the report's own link; false opens it again; 409 `not_answered`). `https://t.me/<LARIS bot>?start=t_<report id without dashes>` makes a Telegram chat follow a report (the first chat that opens it). The team: `PUT /api/admin/tickets/{no}/tags {tags}` (the whole list, at most 10 of 30 characters, kept in small letters, never shown to the sender); `GET /api/admin/tickets?tag=a&tag=b` = reports that carry all of them, and `tags` = every tag in use with its count. `GET/POST /status/notify`: the outage email list, confirmed and left through the same links as the download list.
- `GET/PUT /api/settings/price-rules {minimum_charge, rush_pct, peak_pct, peak_from, peak_to (MM-DD), area:[{key?, name, unit: sqft|m2, rate, cost?, min_area}]}`, `POST /api/price-preview {items:[{key, qty, width?, height?, size_unit?}], rush}` (owner).
- `PUT /api/documents/{id}/options {options:[{kind: tier|addon, name, details, price}]}` (owner, draft only). `GET /api/public/quote/{token}` returns `options`; `POST .../accept` takes `options: [id]` (422 `bad_options`).
- `GET/PUT /api/customers/{id}/prices {tier, prices:{product_key: price}}` (owner); `price-rules` has `loyalty:[{name, discount_pct}]`; `price-preview` takes `customer_id`.
- `GET/PUT /api/settings/discount-limits {limits:{role_id: pct}}` (owner). `GET/POST /api/documents/{id}/discount {pct, reason?}` (manage_contacts, draft; 202 `needs_owner`), `POST .../discount/decide {approve}` (owner).
- `POST /api/documents/quote {customer, lines:[{description, qty, uom, unit_price, discount_pct?, unit_cost?}]}` (owner): a customer quote typed by hand, 201 `{id, doc_no}`, a draft. No model, nothing has to be on the price list.
- `POST /api/documents/{id}/revise {lines:[{id?, description, qty, uom, unit_price, discount_pct?}]}` (owner; 409 `not_revisable`, `already_revised`). `GET /api/documents/{id}/versions` returns versions and diff.
- `GET /api/documents/{id}/price-suggestions` (owner).
- `GET/PUT /api/settings/quote-currency {currency, rate, source?: typed|bnm|link, link?, field?, flip?}`: `bnm` = Bank Negara Malaysia's middle rate, `link` = one number in the JSON behind the business's own https link (stored encrypted; only its host comes back). Both are read on saving (422 `rate_*` when that fails) and about hourly; a reading over 20% away from the last rate is not used (`error: jumped`). `POST /api/settings/quote-currency/read {currency, link?}` lists the numbers behind the link, `POST /api/settings/quote-currency/refresh` reads it now.
- `PUT /api/documents/{id}/currency {currency, rate}` (owner; draft only; rate = business currency per 1 unit).
- `GET /api/print3d/options`, `PUT /api/print3d/rates` (owner), `POST /api/print3d/estimate` multipart `file, unit, spec(JSON)`, `POST /api/print3d/quote` + `customer` (manage_contacts; 409 `sample_rates`, `does_not_fit`). `GET /api/me` also returns `trade`.
- `POST /api/enquiries/read` multipart `file` -> `{text, confidence, unsure}` (manage_contacts; nothing stored). Customer images and documents on chat are read the same way; draft lines are flagged.

## Reorder points

`GET /api/stock`, `POST /api/stock/items`, `PUT /api/stock/items/{id}`, `POST .../count` (manage_contacts); `POST .../reorder {vendor_id, qty, unit_price?}` (owner) makes a draft supplier PO, 409 `already_ordered` while one is open. Supplier prices only with view_costs.

## Stock ledger

`POST /api/stock/locations {name}`; `POST /api/stock/items/{id}/move {action: receive|use|count|transfer, qty, location_id?, to_location_id?, batch?, expires_on?}` (manage_contacts), 409 when a batch has too little; `GET .../moves`. Replaces `.../count`. GRN receive on a reorder PO posts a receive movement.

## Stock reservation

No new route. Database triggers on `documents.status` and `chain_docs.status`. `GET /api/stock` items carry `reserved` and `available` (= on_hand - reserved); reorder suggestions use `available`.

## BOM material deduction

`GET /api/stock/jobs/{job_id}` -> `[{name, uom, qty, state: held|used|released, short}]`. Deduction is a database trigger on `jobs.status`.

## Barcode and QR scanning

`barcode` on `POST /api/stock/items` and `PUT .../{id}` (409 when another item has it). Lookup is on the page. `Permissions-Policy: camera=(self)` is already sent.

## Supplier scorecards

`GET /api/suppliers/scorecards` (view_costs or manage_contracts). `POST /api/chain/{id}/receive` lines take `defective` (<= qty).

## Re-price on supplier cost change

`GET /api/quotes/outdated` (view_costs); `POST /api/documents/{id}/reprice` (owner) -> 201 `{id, doc_no}`, 409 `nothing_to_reprice`. Uses the quote revision rules: the replaced version is cancelled or superseded.

## Supplier portal

Owner: `GET|POST|DELETE /api/suppliers/{sid}/portal-link`; `GET /api/portal-updates` (view_costs), `POST /api/portal-updates/{id}/decide {approve}` (owner). Public: `GET /api/public/supplier/{token}`, `POST .../orders/{po_id}/confirm {delivery_date?, note?}`, `POST .../prices {offer_id, min_packs, price, note?}`. Unknown, revoked, expired or blocked-supplier link: one 404. Page: `/#/s/{token}`.

## Production stages with quality checks

`GET|POST /api/jobs/{job_id}/stages {stages:[{name, needs_qc}]}`; `POST /api/stages/{id}` multipart `action=start|done, qc_result?=pass|fail, note?, photo?` (409 `qc_pending`); `DELETE /api/stages/{id}` (not started only); `GET /api/stages/{id}/photo`. `POST /api/jobs/{id}` status done answers 409 `qc_pending`.

## Capacity scheduling

`GET /api/capacity?start=`; `POST /api/capacity/resources {name, kind: machine|staff, hours_per_day}`, `DELETE .../{id}` (owner); `POST /api/capacity/bookings {resource_id, job_id, day, hours}` (409 `over_capacity`), `DELETE .../{id}`.

## Demand forecast

`GET /api/stock/forecast` (manage_contacts) -> `[{name, uom, weekly[], weeks, per_week, available, weeks_left, lead_days, suggested_point}]`; items with no use in the window are left out.

## Customer order tracking link

`GET|POST|DELETE /api/jobs/{id}/track-link` (manage_contacts; POST returns `{path}` once). `GET /api/public/order/{token}` -> `{business, label, status, due_on, lines[], stages[{name,status}], deliveries[{doc_no,status,issued_on}]}`.

## Customer account page with reorder

`GET|POST|DELETE /api/contacts/{id}/account-link` (manage_contacts). `GET /api/public/account/{token}` -> `{business, name, orders[], invoices[{doc_no,total,issued_on}]}`; `POST .../orders/{job_id}/reorder` (201, or 200 when a draft already waits). `GET /api/reorder-requests` (manage_contacts).

## Appointment booking

`GET /api/booking` (manage_contacts); `PUT /api/settings/booking {enabled}` (owner); `POST /api/booking/slots {starts_at, minutes, weeks?}`, `POST .../{id}/free`, `DELETE .../{id}`. `GET /api/public/book/{slug}` -> free times only; `POST /api/public/book/{slug}/{slot_id} {name, phone?, email?, note?}`.

## Review request after delivery

`GET|PUT /api/settings/review-request {enabled, url}` (owner; url must be https, 422 `url_needed`). The answer adds `sent`, `missed`, `last_at` and `message` (what the customer reads; `{u}` stands for the address).

`GET /api/settings/numbers` (owner) lists every paper `{kind, format, restart, next_number, example, ...}`; `PUT /api/settings/numbers/{kind} {format?, restart?, next_number?}` changes one (`quote`, `proforma`, `delivery_order`, `invoice`, `receipt`, `credit_note`, `cpo`, `so`, `spo`, `grn`). `restart` is `year`, `month` or `never`. 422 `bad_format`, `no_counter`, `needs_year`, `needs_month`, `too_long`. `POST /api/settings` with a changed prefix answers 409 `own_numbers` once that paper has its own format.

## Loyalty points ledger

`GET|PUT /api/settings/loyalty` (owner). `GET /api/contacts/{id}/loyalty` (manage_contacts); `POST .../loyalty/redeem {points, note}` (record_payments; 422 `below_minimum`, 409 `not_enough`, `loyalty_off`); `POST .../loyalty/adjust {points, note}` (owner).

## Public catalog storefront

`GET /api/shop`, `PUT /api/settings/shop {enabled}`, `PUT /api/catalog/items/{id}/shop {shown}` (all owner). `GET /api/public/shop/{slug}` -> `{business, items[{id,description,sizes,category}], enquiry_url}`; `GET .../image/{item_id}`. `GET /api/public/enquire/{token}?about=` pre-fills the message.

## Driver route list

`GET /api/route`, `PUT /api/route {job_ids}` (issue_delivery).

## Customer credit

`GET|PUT /api/contacts/{id}/credit {credit_limit, payment_terms_days}` (record_payments / owner); GET adds `pays: {level: new\|good\|mixed\|late, counted, late, avg_days, open_days}`, fixed rules (finance.py `PAYS`), blocks nothing; `GET /api/customer-standing` (record_payments) `{customer: level}` without the `new` ones; `GET /api/jobs/{id}/credit`; `POST /api/jobs/{id}/credit-release` (owner). 409 `credit_hold`.

## Recurring invoices

`GET /api/recurring` (record_payments); `POST /api/recurring {party_id,title,amount,every_months,next_on}`, `POST .../{id} {auto?,active?}`, `POST .../{id}/run` (owner).

## Bank statement matching

`POST /api/bank/preview` (owner; multipart `file`) -> `[{date,amount,text,key,recorded,maybe_recorded,matches[]}]`. Confirm with `POST /api/jobs/{id}/payments`, `idempotency_key=key`.

## Cash flow forecast

`GET /api/cashflow` (view_revenue and view_costs) -> `{cash_on_hand, cash_as_of, weekly_running_costs, weeks[{from,in,out,closing}]}`.

## Job profitability

`GET /api/profitability` (view_revenue and view_costs). `materials` is what left stock for the job or, when nothing did, the supplier bills for orders that serve it. `materials_missing` is true while the quote had a goods cost and none is recorded; `actual_profit` is then null. `POST /api/expenses` also takes `job_id`.

## Receipt capture

`POST /api/expenses/propose-from-receipt` (record_expenses; multipart `image`) -> `{amount, spent_on, note, category}`; records nothing.

## Approval levels and delegation

`GET /api/approvals/setup`; `PUT /api/settings/approval-levels {levels[{min_total,user_id}]}` (owner); `POST /api/documents/{id}/signoff` (the level's person or delegate); `POST /api/approval-delegations {to_user,starts_on,ends_on,from_user?}`, `DELETE .../{id}`. Approving without them: 403.

## Installable app

No API change. `/manifest.webmanifest`, `/sw.js` (served `no-cache`).

## Scheduled PDF report

`GET|PUT /api/settings/pdf-report {every: weekly|monthly|null}`, `GET /api/reports/owner.pdf?every=` (owner).

## Price list import

`POST /api/import/price-list/preview` (upload_documents; multipart `file`) -> `{rows, more}`; import with `POST /api/documents/manual`.

Onboarding: `GET /api/onboarding/next` (owner) -> `{next, reached}`; `GET /api/admin/funnel` (platform admin, else 404) -> `{businesses, steps[{key, reached}]}`, each figure a number or `"<5"`.

Customer import (manage_contacts, customers only): `POST /api/import/contacts/preview` (multipart `file`: CSV, XLSX or vCard, 5 MB, 5,000 rows) -> `{rows[{n,name,phone,email,address,notes,errors,warnings,dup}], truncated, max_rows, counts}`; records nothing. `POST /api/import/contacts` `{rows, on_duplicate: skip|update|add}` (a row may carry its own `choice`) -> 201 `{id, added, updated, skipped}`, one transaction; every row is checked again on the server. `GET /api/import/contacts` -> last 5 imports with `can_undo`. `POST /api/import/contacts/{batch}/undo` (24 h) -> `{removed, kept, restored}`: customers that already have documents are kept; a changed field is put back only while it still holds the imported value.

## Setup wizard

Web only (`#/setup`); uses `/api/settings` and `/api/contacts`.

## Practice sandbox

No API: web only.

## Chinese tour text

No API change.

## Workflow rules

`GET /api/workflow`; `POST /api/workflow/rules {trigger,threshold,action,note}`, `POST .../{id} {enabled}`, `DELETE .../{id}`; `POST /api/workflow/check`; `POST /api/workflow/runs/{id} {approve}` (all owner).

## White-label branding

`POST /api/settings {white_label}` (owner); `GET /api/me` -> `org.white_label`.

## Branches

`GET /api/branches` (manage_contacts; sales value for the owner only), `POST /api/branches`, `DELETE /api/branches/{id}` (owner), `PUT /api/jobs/{id}/branch {branch_id}` (manage_contacts).
## Phone alerts (web push)
- `GET /api/push/key` -> `{key, devices}`: the public key and how many devices this person has on. 404 `push_off` until the server has the three `VAPID_*` variables.
- `POST /api/push/subscribe` `{endpoint, p256dh, auth}` -> 201. Any signed-in role, for their own device; only https addresses of the Google, Mozilla, Apple and Windows push services are accepted (422 `bad_endpoint`), at most 10 devices per person (409 `too_many_devices`).
- `POST /api/push/unsubscribe` `{endpoint}`; `POST /api/push/test` -> `{devices, sent, removed}` (a device the push service no longer knows is deleted).
- Alerts are sent for a new enquiry, an accepted quote and a payment; the text has no price or phone number. Rules: `src/push.py`, decision D-25.

## Home screen cards

`GET /api/home-layout` (anyone signed in): `mine`, their own arrangement, or null; `layout`, their role's, or null. `PUT /api/me/home-layout {layout}` sets their own (null: back to the role's). `PUT /api/roles/{id}/home-layout {layout: [{id, size: S|M|L|XL, hidden}] | null}` (owner; clears the own arrangement of everybody in that role). Card ids are a fixed list; unknown ids, extra fields, repeats and an all-hidden layout are refused (422). It arranges cards only and grants no access.
## Storefront page builder

`PUT /api/settings/shop-page {slug|null, show_logo, colors|null: {background, text, accent}, blocks: [{type: heading|text, text} | {type: banner} | {type: products, title, category|null}], banner?}` (owner; `banner` a PNG/JPEG/WebP data URL up to 500 KB, left out = keep, null = remove). Unknown fields or block types, colours not `#rrggbb`, text or button colour under 4.5:1 on the background, or a banner block without a picture are refused. `GET /api/shop` adds `slug`, `banner`, `page`, `categories`. `GET /api/public/shop/{token or slug}` adds `colors`, `blocks`, `logo_url`, `banner`; the slug works only while the storefront is on. Same rate limits as before; no price or cost.

Shop page, second edition (2026-12-23). `shop-page` also takes `look {font: modern|classic, corners: square|soft|round, products: grid|list|large, header: left|centre|cover}`, `tagline` (160), `notice` (200) and `search`; each one left out keeps what is saved, so an older app does not wipe it. New blocks: `{type: image, picture, title, text, side: left|right|full}`, `{type: gallery, title, pictures[1..12]}`, `{type: faq, title, items[{q, a}]}`, `{type: button, text, action: enquire|whatsapp|products}` (WhatsApp needs a contact block with a phone), and `products` takes hand-picked `items[]`. `POST /api/shop/pictures` (owner, multipart `file`, PNG/JPEG/WebP up to 6 MB) -> `{id}`: made smaller and written again as WebP, so no location data stays; `GET /api/shop/pictures/{id}` for the editor (`?plain=1`: a smaller PNG or JPEG, for the desktop app); `GET /api/public/shop/{slug}/picture/{id}` only for a picture on the saved page while the shop is open. Pictures no page uses go a day later, at the next save. `GET /api/shop` adds `designs`, `templates`, `contact`, `products`, `business`, `logo_url` and `qr` (SVG).
## LARIS Websites

`src/api/websites.py`, migration 0099, docs/WEBSITES.md. Owner only. `Site` is `{show_logo, colors|null, look, tagline, notice, search, cover|null, description, footer, blocks, pages: [{id, name, address, place: menu|foot|none, description, blocks}]}`.

| Route | |
|---|---|
| `GET /api/website` | `state` + what the editor chooses from: `business, products, categories, forms [{id, title, ready}], designs, templates, websites, contact` |
| `PUT /api/website {draft: Site}` | `state`. Customers see nothing of it |
| `POST /api/website/publish` | `state`; 422 `unfinished` with `problems: [{page, section, code}]` (section -1 = the page itself); 422 `plan_pages` on the Free plan with more than one page |
| `POST /api/website/preview {on}` | `state`; off ends the address of the draft for ever |
| `PUT /api/website/address {slug\|null}` | `state`; 409 `slug_taken`. Counts at once |
| `GET/POST /api/website/versions`, `GET/DELETE /api/website/versions/{number}` | save points, answered like those of a form; the name "" is the front page |

`state` = `{draft, changed, published, updated_at, open, address|null, preview|null, qr|null, most_pages|null, own_site}`.

Public: `GET /shop/{name}/{page}?item=` is the page (404 with the page for a wrong address, the way to `/#/shop/{name}` for a shop that is not there); `GET /api/public/shop/{name}?page=` its data; `/api/public/shop/{name}/picture/{id}` and `/image/{id}` the pictures it uses. `{name}` may be the address of the draft.

AI tools (`/api/mcp`, ticks `website` and `website_publish`): docs/WEBSITES.md. `PUT or POST /api/public/website-upload/{token}` with the file as the body: 201 `{saved, files, look_at_it, please_check}` or `{picture_id}`; 404 when used up, too old, or the connection was ended.

## Own shop website

`src/api/shop_site.py`, migration 0084. Owner only: `GET /api/shop/site` -> `{site: null | {live, shop_open, preview, address, files, bytes, uploaded_at, notes}, pages}` (`pages`: most web pages in one upload on this plan, 1 on Free, null = no limit); `PUT` (multipart `file`, a zip of at most 10 MB; 422 `bad_site`, 422 `plan_pages`, 413 `too_large`, 413 `storage_full`) replaces all files; `POST /api/shop/site/live {live}`; `DELETE`; `GET /api/shop/site/starter` (zip). `notes`: `left_out[]`, `unknown[]`, `outside[]`, `rooted[]`, `not_utf8[]`, `no_enquiry`.

Public: `GET /shop/{name}/{path}` while the website is live and the shop is open, else the website made in LARIS (above); `/shop/{preview}/` always. `laris/shop.json` -> `{shop, products[]}`, no prices. `GET /api/public/shop/{name}` answers `{site}` while it is live, and the page goes there. Every answer carries a sandbox without `allow-same-origin`, `default-src 'none'` and `form-action 'none'`: other businesses' pages share this address.

## Loyalty rules

`GET|PUT /api/settings/loyalty` (owner) adds `points_per_order`, `expiry_months` (null = never), `bonus: [{item_key, points}]`, `levels: [{name, from_points, multiplier 1-10}]`, `rewards: [{name, points}]`; a field left out of the PUT is unchanged; `points_per_rm` may be 0. Rules apply to payments recorded from then on. `POST /api/contacts/{id}/loyalty/redeem` takes `{points, note}` or `{reward, note?}`. `GET /api/contacts/{id}/loyalty` adds `level` and move `expires_at`, kind `expire`. The public account page's `points` adds `level`, `rewards`, `expiry_months` when set.
## Markup and order-size discount

`GET|PUT /api/settings/price-rules` (owner) adds `markup_pct` (null = each product keeps the trade template's markup) and `volume: [{min_subtotal, discount_pct}]` (up to 10). The highest threshold reached by the items before discounts applies per line; it does not add to a loyalty tier discount (the larger applies) and skips a customer's own prices. Workflow reminder and PDF report email subjects carry the business name instead of LARIS while `white_label` is on.

## Opportunity board and financing pack (JS-SEZ 2.0)

Switches: `GET /api/jssez/flags` (public) returns `{chatcheck, verify, cohort, opportunities, finpack}`. A module that is off answers **404** to every route below.

| Route | Who | Notes |
|---|---|---|
| `GET /api/jssez/financing-pack?format=pdf\|json&lang=` | owner | `JSSEZ_FINPACK`. 12 months of sales, receivables, on-time, readiness trend, ESG summary, schemes (information only). Audited |
| `GET /api/public/opportunities/categories` | public | category list |
| `POST /api/public/opportunities` | public | 202. `{company, email, need, category, msic?, quantity?, needed_by, currencies[], location}`. Plain text only (422 on markup or links). 5/h per IP, 3/day per email |
| `POST /api/public/opportunities/verify` | public | `{token}` makes it live, matches businesses, returns `manage_path` once |
| `GET /api/public/opportunities/manage/{token}` | public (private link) | the post, number matched, replies (name, date, `lhdn_verified`) |
| `POST /api/public/opportunities/manage/{token}/end` | public (private link) | `{status: closed\|filled}` |
| `GET\|PUT /api/settings/opportunities` | owner | `{opt_in, tags[]}`; 422 `no_tags` when opting in with none |
| `GET /api/opportunities` | owner | matches with the public fields only; `unseen` count |
| `POST /api/opportunities/{id}/seen`, `POST /api/opportunities/{id}/quote` | owner | quote returns `{enquiry_id}`, idempotent, 409 `post_ended` |
| `GET /api/admin/opportunities`, `POST /api/admin/opportunities/{id}/remove` | platform admin (others get 404) | remove needs `{reason}`; audited |

## Buying from overseas (`JSSEZ_CROSSBORDER_GUIDE`, `JSSEZ_CROSSBORDER_SHIPPING`; 404 when off)
| Route | Who | Notes |
|---|---|---|
| `GET /api/incoterms/{term}`, `GET /api/chain/{id}/pdf` | read | Incoterm card (status TO VERIFY); bilingual PO PDF |
| `PUT /api/chain/{id}/import-file`, `GET /api/chain/{id}/import-guide`, `GET /api/chain/{id}/declaration-pack` | manage_contacts + view_costs | typed rates only; 404 for a local supplier or another business |
| `GET /api/chain/{id}/self-billed`, `POST /api/chain/{id}/self-billed/submit` | read / owner | submit 409 `einvoice_off` until MyInvois is connected |
| `GET /api/crossborder/rules` | read | every rule card with status and source |
| `GET /api/shipping/directory` | manage_contacts | active companies; `stats` is null below 5 shipments from 3 businesses |
| `POST /api/chain/{id}/shipping-requests`, `GET /api/chain/{id}/shipping-requests` | manage_contacts + view_costs | at most 5 companies; 201 `{id, sent, not_sent}` |
| `PUT /api/shipping-requests/{id}/fx` | same | `{currency, rate, on, source}`: MYR per 1 unit, typed by the owner |
| `GET /api/shipping-requests/{id}/recommendation?price=&speed=&reliability=` | same | ranked quotes, "why", all-in landed cost apart; 422 `bad_weights` |
| `POST /api/shipping-requests/{id}/choose` | same | `{quote_id}`; 409 `already_chosen`, 409 `quote_expired`; returns the company's contact |
| `PUT\|GET /api/shipping-requests/{id}/outcome` | same | recorded once (409 `already_recorded`); optional rating and text |
| `GET\|POST /api/public/shipping/quote/{token}` | public (hashed private link, 14 days) | one quote per link (409), no business name shown |
| `GET\|POST /api/public/shipping/reply/{token}` | public (hashed private link, 60 days) | one public reply per review |
| `POST /api/public/shipping/apply` | public | queued for the platform admin |
| `/api/admin/shipping/...` (companies, verify, status, referral, applications, import, demo, reviews, `reviews/{id}/hide`) | platform admin (others get 404) | hiding review text never changes a number |

## Builder forms (`docs/FORMS.md`, `src/api/forms.py`)

- Owner: `POST /api/forms`, `PUT /api/forms/{id}`, `POST /api/forms/{id}/publish`, `POST /api/forms/{id}/open`, `DELETE /api/forms/{id}`, `POST /api/forms/preview`, `GET|POST /api/forms/{id}/versions`, `GET|DELETE /api/forms/{id}/versions/{number}`.
- `manage_contacts`: `GET /api/forms`, `GET /api/forms/{id}`, `GET /api/forms/{id}/answers`, `.../export?format=csv|xlsx|pdf|json`, `DELETE /api/forms/answers/{id}`, `GET /api/forms/files/{id}`.
- Public: `GET /f/{slug}` and `POST /api/public/form/{slug}` (multipart; fields `name`, `phone`, `email`, `q_<question id>`, and `q_<id>_w`, `_h`, `_u` for a size). Both may be framed. Refused answers: 422 with the page again; too many: 429.
- Files: `GET /api/forms/{id}/file?format=json|yaml|xlsx` and `POST /api/forms/import` (owner; 413, 422 `bad_form_file`), `GET /api/public/form-sample?format=` (public).
- Keys: `GET /api/v1/form-answers?form_id&since&limit&cursor` (tick `form_answers`).
- Errors: 422 `asks_secret` / `unfinished` / `too_many`, 409 `not_published` / `live_version`. With `to_enquiry`, the phone and email typed come first in `items`, labelled in the form's language.
- Erasing a customer (`/api/parties/{id}/erase`) deletes their form answers and pictures; the export lists them under `form_answers`.
