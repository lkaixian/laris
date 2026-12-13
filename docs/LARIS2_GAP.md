# LARIS 2.0 JIC: gap list and build plan

Source: `LARIS 2.0 JIC.pdf`, audited against the code on `laris-2.0-upgrade` on 2026-12-11 (static reading, nothing run).
Section numbers are the JIC's. Progress is recorded in `docs/BUILD_LOG.md`; this list is updated as items close.

## Already done
Industry templates (2), RFQ side by side (4), Ask LARIS (8), custom roles (10), audit export (10), dashboards (11), setup checklist (13), free tier (14).
WhatsApp intake is code-complete but needs a Meta account.

## Build queue (no external account needed)

### Wave 1: screens for APIs that already exist
- [x] Overdue reminders and aging page (7)
- [x] DuitNow QR settings and QR on the order (7)
- [x] Accounting export buttons (7)
- [x] MyInvois settings, buyer TIN, submit and status (7)
- [x] Show the review reason behind each flag (8)

### Wave 2: small features
- [x] SST period report (7)
- [x] Staff performance (10); business health score (11)
- [x] Won/lost reason categories and report (3)
- [x] Customer profile: sales value, order frequency, payment behaviour (3)
- [x] Repeat-order reminders, quiet-customer list, lead scoring, upsell suggestions, referral field (3)
- [x] Licence and permit renewal reminders (7)
- [x] Daily briefing on Telegram (8)
- [x] Anomaly list: duplicate invoices, odd margins, unusual discounts (8)
- [x] Follow-up auto-send within owner limits (8)
- [x] Waste log and report (5, 11)
- [x] Task comments per job (10); proof-of-delivery photo and GPS (6); returns and rework (6)
- [x] Feedback request after delivery (9)
- [x] Calendar .ics feed (12); outbound webhooks (12)
- [x] Scheduled database backup (15); public status page (15)
- [x] 2FA and IP allowlist (10)

### Wave 3: medium features
- [x] Web enquiry form and shop QR (1)
- [x] Inbox assignment and response timers (1)
- [x] Customer image to lines (1)
- [x] Width x height pricing, rush/peak/minimum charges (2)
- [x] STL upload screen (2)
- [x] Good/better/best options and add-ons (2)
- [x] Customer price lists (2)
- [x] Discount limits (2)
- [x] Quote revisions (2)
- [x] Win-rate suggestion (2)
- [x] Currency choice (2)
- [x] Reorder points and owner-approved reorder suggestions (4)
- [x] Supplier scorecards from orders, receipts and price history (4)
- [x] Supplier portal: token link, view and confirm POs, price updates the owner approves (4)
- [x] Re-price draft revisions on supplier cost change, on the owner's click (4)
- [x] Stock ledger with places, batches and expiry (5)
- [x] Stock reservation on approval (5)
- [x] BOM material deduction (5)
- [x] Barcode scan (5)
- [x] Production stages with QC checkpoints and photo (5)
- [x] Machine and staff capacity scheduling (5)
- [x] Demand forecast: moving average from the stock ledger, explained (8)
- [x] Customer tracking page (6)
- [x] Customer portal with history and reorder (9)
- [x] Appointment booking (9)
- [x] Review request after delivery (9)
- [x] Loyalty points (9)
- [x] Public catalog storefront (9)
- [x] Driver route list (6)
- [x] Customer credit limits and payment terms with order hold (7)
- [x] Recurring invoices and retainers (7)
- [x] Bank statement CSV import and matching (7)
- [x] Cash flow forecast (7)
- [x] Job profitability, quoted vs actual (7)
- [x] Expense capture by receipt photo (7)
- [x] Multi-level approvals and delegation (10)
- [x] Installable PWA with offline shell (10)
- [x] Scheduled PDF reports to the owner (11)
- [x] Price list import wizard (12)
- [x] 10-minute setup wizard (13)
- [x] Practice sandbox with sample data (13)
- [x] Chinese tour text (13)
- [x] Workflow rules (8)
- [x] White-label branding (12)
- [x] Multi-branch (14)

## Blocked: needs something only the owner can supply (not faked in code)
| Item | Needs |
|---|---|
| WhatsApp live, templates, helpdesk bot | Meta Business account and number |
| Instagram, Messenger, TikTok intake | Meta app review, TikTok partner access |
| Email RFQ intake | Inbound mailbox or mail-provider route |
| MyInvois live | LHDN client id/secret, signing certificate |
| FPX, BNPL, bank feed, per-transaction fee, embedded finance | Payment or bank partner |
| Courier booking | J&T, Pos Laju, Lalamove, Grab, NinjaVan accounts |
| CTOS / Experian | Bureau contract, legal review |
| SQL Account / AutoCount / Bukku live sync | Vendor API access |
| Marketplace sync, template marketplace, group buying, benchmarks | Partner accounts, many tenants, legal consent |
| PDPA lawyer review, ISO 27001, SLA, data residency | Lawyer, auditor, hosting decision |
| Native app, videos, SSO, referral programme payout | Store accounts, recording, identity provider, partner terms |

## Re-check against the owner's feature list (2026-12-12)
The same list was checked again, line by line, against master. Everything in "Already done" and the build queue is in the code. What is still open:

| Item | State |
|---|---|
| Win-back campaigns for quiet customers (3) | Done here: a draft message per quiet customer on the Performance page, to edit and send by hand. LARIS sends nothing |
| Missing-info detection with an automatic request to the customer (8) | Done for the size of products sold by area (banners, signboards): the customer is asked on the same chat, and the answer is read with the first message. Other details are asked for too when a recipe lists them under `ask` (for example `ask: [colour, delivery_date]` in a trade template, or on an owner's area product): the customer is asked for what the enquiry left out, in the same chat. The owner sets it per area product in Settings → Price rules ("Ask the customer for"), and the extraction prompt is told the exact detail names so a detail the customer did give is not asked for again. No shipped template sets `ask` yet |
| Carbon reporting for ESG buyers (11) | Starter version built: monthly electricity and material entries with the owner's own emission factor, shown as an estimate, CSV and PDF export. No default factor is shipped |
| Point-in-time restore (15) | Daily backups exist and `scripts/restore.sh` puts a chosen dump back (saving the current data first); `scripts/deploy.sh` takes a dump before every update. Restoring to any chosen minute is still a hosting job (the provider's point-in-time recovery) |
| Free tier (14) | Built, but off until `FREE_TIER=1` is set on the server |
| SSO, native mobile app, short videos, marketplace, group buying, benchmarks, courier booking, FPX/BNPL, CTOS, live accounting sync, Instagram/Messenger/TikTok, email RFQ | Blocked on accounts, partners or legal, as listed above |

## Johor Innovation Challenge 2026 (PS1, JS-SEZ supplier readiness)
| Item | State |
|---|---|
| Readiness page (nine checks from fixed rules) | Built, tested, walked on a local build |
| Buyer profile link (hashed token, 180 days) | Built, tested, walked on a local build. English only |
| Quote in SGD through to receipt (owner-typed rate, ringgit stays legal) | Built, tested. Not reviewed by an accountant; MyInvois with a foreign-currency buyer not tried |
| ESG starter report | Built, tested. Figures are owner-entered and not audited |
| Synthetic Johor demo data | Built, tested |
| Readiness check inside the Telegram bot, no account (`/ready`, `/siap`, a button on `/start`) | Built, tested with Telegram faked. Ten questions scored by fixed rules, three gaps with a next step, stored anonymously (`chat_readiness_checks`), owner-only summary `GET /api/jssez/chat-checks/summary`. Not tried on the real Telegram API or a phone. English and Malay only. In-progress answers are lost if the server restarts. The summary has no screen yet. The sign-up link carries `?src=chatcheck`, but nothing reads it yet, so the web readiness page cannot compare self-assessed with record-based |
| Readiness history: one snapshot a week per business (`readiness_snapshots`), weekly scheduler step, owner "Save snapshot now", line chart and "Since you started" on the readiness page | Built, tested. Never edited after saving; a same-week save replaces that week's row only |
| Verify the business's TIN + SSM number (and each buyer's) with LHDN MyInvois, on a button, answer kept 24 hours (`tin_checks`) | Built, tested **only against a faked LHDN** (httpx MockTransport). Never run against the real MyInvois sandbox. Needs MyInvois credentials. Owner only (there is no separate e-invoice permission). A buyer needs an SSM number on file |
| Readiness e-invoice check needs LHDN's confirmation | Built, tested. Only a **production** check counts, within 180 days; a sandbox "valid" does not. The synthetic Johor demo is therefore 89, not 100 |
| SST return worksheet (prepare, do not file) from invoices and credit notes, CSV and PDF, 7-day reminder | Built, tested to the cent. JKDM/MySST has no public API: nothing is filed. The form's field layout is marked TO VERIFY. Assumes two-month periods, a due date at the end of the next month, one tax type per business, invoice-date basis; none checked with JKDM |
| One Government page: MyInvois, TIN, SST, DuitNow, PDPA | Built, tested. SSM direct, KWSP, PERKESO and MyDigital ID are listed as not connected (cost or partner approval) |
| Programme cohorts: platform admin makes a cohort, a partner account (no business) reads group figures only, owner joins with a code and a consent screen and can leave any day | Built, tested, including that a partner session reads no business table. No screen for the platform admin: use the API (`docs/user-manual.md` chapter 8) |
| One-page "Cohort impact report" PDF for partners | Built, tested. English, Malay, Chinese; Tamil falls back to English. Figures are the businesses' own records, not audited |
| Synthetic cohort of 10 Johor SMEs with 12 weeks of snapshots (`seed_johor_cohort`, `POST /api/admin/cohorts/demo`) | Built, tested. Invented numbers, labelled synthetic on screen and in the PDF |
| Deploy and live check | Owner: `docs/jic/deploy-checklist.md`. Nothing here has run on the live server |
| WhatsApp | Not connected: needs a Meta Business account and number |
| Opportunity board (`JSSEZ_OPPORTUNITIES`) | Built, tested, off by default. Buyer email release at send time, Telegram alert only for owners who linked the bot, profile link not auto-attached |
| Financing evidence pack (`JSSEZ_FINPACK`) | Built, tested, off by default. Schemes are information only and not checked with the providers |
| ESG readiness check, SEDG list, official grid factor | Built. Factor 0.740 and SEDG codes marked "TO VERIFY" |
| Buying from overseas (`JSSEZ_CROSSBORDER_GUIDE`, `JSSEZ_CROSSBORDER_SHIPPING`) | Built and tested against mocks, off by default. Every rule card TO VERIFY; no shipping company is real; MyInvois self-billed send untried against the real sandbox; see `docs/crossborder/REPORT.md` |
