# Roles and permissions

Every person holds one role. A role has a **class**, `owner` or `staff`, and `users.role` stays that class: the database guards (approving a quote, accepting a supplier document, promoting it to the cost book) read `laris.role` = owner or staff and cannot be widened from the app. Roles live in the tenant-scoped table `roles` (forced row level security); `users.role_id` points at one, in the same tenant (composite foreign key), and a trigger keeps `users.role` equal to the role's class.

- **Owner** (system, class owner): holds every permission, cannot be changed or deleted.
- **Staff** (system, class staff): its permissions are editable, it cannot be deleted or renamed. It stores no list, which means the defaults marked below, so existing staff behave exactly as before until an owner edits it.
- **Custom roles**: always class staff (a database CHECK refuses an owner-class custom role). Create, rename, set permissions and delete under `/api/roles` (owner only, audited). Deleting is refused while anyone holds the role. Changing a person's role signs them out; changing a role's permissions applies at once (permissions are read on every request).

A role saved before a permission was split keeps what it could do (migration 0009 rewrote the stored lists: `export_data` became the three export permissions, and a role with `upload_documents` also got `manage_catalog`).

Code: the catalog is one dict, `src/perms.py` (`CATALOG`, `NON_ASSIGNABLE`, `DEFAULT_STAFF`). Routes call `require_perm(ctx, key)`; the cost scrubbing keys on `view_costs`, not on the role.

## Assignable permissions

| Key | Group | Default staff | Meaning |
|---|---|---|---|
| `view_costs` | Costs and prices | no | Supplier prices, cost items, margins, stale alerts, supplier chat text. Without it every response is scrubbed of them |
| `view_reports` | Costs and prices | no | Margin report (cost and margin figures in it also need `view_costs`) |
| `view_revenue` | Costs and prices | no | The Revenue page: money in and out, untung kasar and untung bersih (also needs `view_costs`: it shows costs) |
| `record_expenses` | Costs and prices | no | Add rent, wages and bills (running costs) to the Revenue page; voiding one is the owner's |
| `edit_supplier_contacts` | Contacts | no | Change a supplier's name or number |
| `manage_contacts` | Contacts | yes | Create and edit contacts |
| `upload_documents` | Documents | yes | Ingest a supplier file or text, key a document in |
| `ask_suppliers` | Suppliers | yes | Send a photographed item to suppliers |
| `view_replies_prices` | Suppliers | no | Words and prices in suppliers' replies |
| `manage_followups` | Quotes | no | Send or skip a follow-up |
| `export_contacts` | Data | no | Contact book CSV |
| `export_audit` | Data | no | Activity log as CSV or PDF (reading it needs `view_audit`) |
| `export_documents` | Data | no | Internal quote file, BOM and PO exports (they carry cost, so they also need `view_costs`) |
| `manage_catalog` | Catalog | yes | Read catalog photos, edit and confirm their products, keep the catalog's categories (add, rename, delete, move) |
| `view_business_report` | Reports | no | The Business report (it shows costs, profit and what customers owe, so it also needs `view_costs` and `view_revenue`) |
| `set_report_targets` | Reports | no | Change the targets and the cash on hand the Business report compares against (reading needs `view_business_report`) |
| `view_audit` | Activity | yes | The activity feed (cost entries in it also need `view_costs`) |
| `record_payments` | Orders | no | Record a deposit or balance payment, read a payment slip, see an order's payments, receipts and balance |
| `issue_delivery` | Orders | no | Create a delivery order, get its customer sign link, read its PDF (prices stay off unless the owner switched them on). Not the order's money: that needs `record_payments` |

## Owner powers, one switch each

Group `Owner powers` in the catalogue. Off for every role, Staff included, until an owner switches one on for a role. The owner always holds all of them.

| Key | What it opens | Checked by |
|---|---|---|
| `approve_quotes` | approve, accept, reject, cancel and send a customer's quote; its customer link and WhatsApp message (`/api/documents/{id}/transition`, `/send`, `/whatsapp`, `/accept-link`) | route and database guard |
| `promote_to_cost_book` | accept, reject and promote a supplier document, or accept an ask-supplier reply (`/api/rfq/.../accept`) | route and database guard |
| `issue_proforma`, `issue_invoice` | `POST /api/jobs/{id}/proforma`, `POST /api/jobs/{id}/invoice`; needs `record_payments` too, to open the order's money | route |
| `void_documents` | `POST /api/deal-docs/{id}/void`, `POST /api/payments/{id}/reverse`; each needs a reason and is audited | route |
| `erase_party` | erase a customer's personal data | route |
| `decide_field_proposals` | read and decide proposed fields | route |

The database guard (`documents_transition_guard`, migration 0082) reads the person's own role row through `laris_may(user, tenant, power)`, so the app cannot claim a
power the owner did not give. `approved_by` must be an owner or a person whose role holds `approve_quotes`.

## Always the owner, not assignable

Refused with 422 `not_assignable`: whoever holds one of these could make themselves an owner, or change where customers pay.

| Action | Where |
|---|---|
| manage team | `/api/users` |
| manage roles | `/api/roles` |
| manage settings and branding | `/api/settings` and everything under it |

Some smaller actions have no switch and stay with the owner: typing a final price on a quote line, discounts over the limit, revisions, credit notes, delivery before the
deposit, e-invoices, and deciding a customer's privacy request in the queue.

Branding (display name, colour, logo) is readable by every signed-in role in `GET /api/me` `org`, writable by the owner only.

## Partner accounts (cohorts)

A **partner** is a separate account type for a programme organisation (for example SME Corp Johor, IRDA, a chamber). It is not a role in a business: it belongs to no tenant and has its own sign-in, token and routes under `/api/partner`. A business token opens none of them, and a partner token opens no business route.

| Who | Can do |
|---|---|
| Platform admin (an owner whose verified email is `LICENSE_ISSUER_EMAIL`; other callers get 404) | Create a cohort and its join code, replace the code, invite a partner by email, load the synthetic demo cohort (`/api/admin/cohorts...`) |
| Business owner | See, join (with a code and the consent screen), change "show my name", and leave (`/api/settings/cohort`). Owner only, not assignable |
| Partner | Read the group figures of its own organisation's cohorts and download the PDF. Nothing else |

What a partner reads is enforced in the database, not in the app: partner sessions run with no tenant, so row-level security hides every business table, and the figures come from `SECURITY DEFINER` functions that return counts, averages, medians and per-check pass counts. A group of fewer than 3 shows only the head count. Rows are "SME 1", "SME 2" unless the owner ticked "show my name"; then business name and district show. Prices, costs, customers, quotes and personal data are never returned. `tests/test_cohorts.py` proves a partner session reads no table and writes nothing.

## Every write route and its gate (step 105)

A custom role with **no** permissions is read-only. `tests/test_permissions.py` walks every `POST/PUT/PATCH/DELETE` route under `/api`, calls it as such a role and demands 403, except the explicit `OPEN` set below; a new write route without a gate fails that test.

| Route | Gate |
|---|---|
| `POST /api/documents/ingest`, `POST /api/documents/manual` | `upload_documents` |
| `POST /api/documents/{id}/lines/{lid}` | `upload_documents`; sending `unit_price` or `uom` (the unit the price is per) also needs `view_costs` |
| `POST /api/documents/{id}/transition` | owner-class moves: `approve_quotes` for a customer's quote, `promote_to_cost_book` for a supplier's (checked again by the database guard); any other move needs `upload_documents` |
| `POST /api/listings`, `PATCH /api/listings/{id}/items/{iid}`, the cut-out routes, `POST /api/catalog/...` (categories, move, accept suggestions) | `manage_catalog` (a `price` in the patch also needs `view_costs`) |
| `GET /api/reports`, `GET /api/reports/targets` | `view_business_report`, `view_costs` and `view_revenue` |
| `PUT /api/reports/targets` | the three above and `set_report_targets` |
| `POST /api/listings/{id}/items/{iid}/ask`, `POST /api/rfq` | `ask_suppliers` |
| `POST /api/rfq/{id}/replies/{rid}/accept` | `promote_to_cost_book` |
| `POST /api/enquiries/simulate` | `manage_contacts` |
| `POST /api/jobs` | `manage_contacts` (a job made by hand) |
| `POST /api/jobs/{id}` | `manage_contacts` (status, due date, assignee, priority, notes) |
| `GET /api/audit/search`, `GET /api/audit/facets` | `view_audit` |
| `GET /api/audit/export` | `view_audit` and `export_audit` |
| `GET /api/jobs`, `GET /api/jobs/agenda` | any role (selling totals only) |
| `POST /api/followups/{id}` (and `GET /api/followups`) | `manage_followups` |
| `POST /api/jobs/{id}/payments`, `POST /api/payments/propose-from-slip`, `GET /api/jobs/{id}/chain`, `GET /api/chain/receivables` | `record_payments` |
| `GET /api/deal-docs/{id}/pdf` | `record_payments` (a delivery order also `issue_delivery`) |
| `POST /api/jobs/{id}/delivery-orders`, `POST /api/deal-docs/{id}/delivery-link` | `issue_delivery` (an `override_reason` on the first is owner only) |
| `POST /api/jobs/{id}/proforma`, `POST /api/jobs/{id}/invoice` | `issue_proforma`, `issue_invoice` |
| `POST /api/deal-docs/{id}/void`, `POST /api/payments/{id}/reverse` | `void_documents` |
| `PUT/GET /api/settings/doc-layout/{kind}`, `GET /api/settings/numbers`, `PUT /api/settings/numbers/{kind}`, `GET/POST/DELETE /api/settings/calendar-feed` | owner |
| `POST /api/chain`, `POST /api/chain/from-quote/{id}`, `POST /api/chain/{id}/convert`, `POST /api/chain/{id}/transition`, `POST /api/chain/buy/*` | `manage_contacts` (customer PO, sales order, supplier PO only). Moves to `so:cancelled`, `cpo:confirmed` and `spo:sent` are owner only; cancelling an order that has payments is refused (409). These routes never touch money or delivery: proforma, delivery order, invoice, receipt and payments exist only on the routes above, so `record_payments` and `issue_delivery` cannot be bypassed through `/api/chain` |
| `GET /api/revenue` | `view_revenue` and `view_costs` (403 `permission_required` without both) |
| `POST /api/expenses` | `record_expenses` |
| `POST /api/expenses/{id}/void` | owner |
| `POST /api/contacts` | `manage_contacts`; `role: supplier` also `edit_supplier_contacts` |
| `POST /api/contacts/{id}` | `manage_contacts`; a supplier's name or number also `edit_supplier_contacts` (403 `owner_only`) |
| `POST /api/settings`, `POST /api/settings/channels`, `POST /api/settings/whatsapp/connect`, `/signup` and `/disconnect` | owner |
| `POST /api/field-proposals/{id}/decide`, `POST /api/parties/{id}/erase` | `decide_field_proposals`, `erase_party` |
| `POST /api/documents/{id}/send` | `approve_quotes` |
| `GET /api/documents/{id}/export?variant=internal` | `export_documents` and `view_costs` (the customer variant and `/preview` need only read access and are scrubbed like `/pdf`) |
| `POST /api/users`, `POST /api/users/{id}`, `POST/PATCH/DELETE /api/roles...`, `POST /api/invites`, `POST /api/invites/{id}/resend`, `DELETE /api/invites/{id}` | owner |
| `POST /api/license`, `POST /api/license/request` | owner |

`OPEN` (no permission needed): the customer's own links (`POST /api/public/quote/{token}/accept|decline`, `POST /api/public/delivery/{token}/sign`), own account and public pages (`login`, `logout`, `signup`, `signup/verify`, `signup/resend`, `password/forgot`, `password/reset`, `invites/preview`, `invites/accept`, `me/password`, `me/confirm`, `me/confirm/start`, `me/confirm/approval`, `me/email`, `me/email/confirm`, `me/sessions/revoke-others`, `me/sessions/{sid}`) and `POST /api/assistant`, which only answers questions with the caller's own scrubbed read access (its follow-up answer needs `manage_followups`, its cost and margin answers `view_costs`).

Reads: without `view_costs` every response is scrubbed (tracker, documents, contacts, dashboard, search, margin report, RFQ replies); `GET /api/followups` needs `manage_followups`.

`GET /api/system/scheduler` (read only): owner only (403 `owner_only`), asserted in `tests/test_permissions.py`.

On-track tracker (read only, so no row in the write table): `GET /api/documents/{id}/timeline` needs `view_audit`, and shows supplier chat text only with `view_costs`. `GET /api/track` is open to every role but scrubs: a supplier document's total needs `view_costs`, an ask-supplier price needs `view_replies_prices` (without it only waiting / answered is visible), a catalog item's price needs `view_costs`; its `stats` block needs `view_audit`. `dashboard.track` holds counts only.

## Accepted risk: catalog photos and crops

`GET /api/listings/{id}/image` and `GET /api/listings/{id}/items/{item_id}/crop` serve the original photo and each product's crop to every signed-in role, including one without `view_costs`. A photographed supplier price list could therefore be read from the picture itself. This is accepted: staff reviewing a catalog need the crop. The structured `price` and `currency` are withheld without `view_costs`. If this stops being acceptable, gate both routes on `view_costs` or on `upload_documents`.

## Audit log and personal data

Audit events name entities by id, never by email. Invitations log `invitation sent (role)` / `invitation resent`. Known remaining personal data: `contact changed` events store the old and new chat number of a contact (kept on purpose, it traces where a supplier's chat is routed).

## Opportunity board and financing pack
| Who | Can |
|---|---|
| Buyer (no account) | Post a need, confirm by email, read replies and close or fill it with the private link |
| Business owner | Opt in with categories, read matches, "Quote this", download the financing pack. Owner only, not assignable |
| Staff and partner | Nothing here. A partner account never reads a posting or a pack |
| Platform admin | List and remove postings (404 for everyone else) |

## Buying from overseas and shipping
| Who | Can |
|---|---|
| Owner, and staff with manage_contacts and view_costs | Overseas supplier details, import guide, declaration worksheet, find shipping, recommendation, choose, record the outcome |
| Owner only | Send the self-billed e-invoice to LHDN |
| Staff without both permissions | Nothing here: 403 |
| Shipping company (no account) | Its own quote request and review reply through a private link; never the business name |
| Platform admin | Directory, verification, referral label, review hiding (404 for everyone else) |
