# DECISIONS (3D printing edition)

Each entry: what was decided, why, and what to review. Newest last.

## D-01 Glass overrides DESIGN.md for the whole app
`DESIGN.md` (owner direction, 2026-10-22) says "Not wanted: gradients, glass, glow". Home already broke that rule on the owner's own request (2026-10-30, `Areas.tsx`; `theme.css` says "departs from DESIGN.md"), and the 3DP brief (2026-10-31) asks for a full-screen glass theme with a mesh-gradient background. The newer, more specific instruction wins. The skin is applied to the whole app, not just Home, because glass on one page and flat cards on the others would look broken. `DESIGN.md` is rewritten to match.
**Safeguards kept from the old rules:** WCAG AA stays mandatory and is now tested by computation; amber stays the single warm accent; a "Reduce transparency" switch and `prefers-reduced-transparency` give a solid fallback; motion respects `prefers-reduced-motion`.
**Review:** confirm the owner accepts dropping "no glass". DESIGN.md is updated to say so.

## D-02 Brand green `#00563f` is the anchor of the dark glass theme
The brief gives `#00563f` as brand green and the repo's accent is `#0f5c47`. Dark glass uses the brief's token set. Light glass derives from the same hue. The existing logo (dark green with an amber tag) stays; on dark glass the existing `laris-logo-dark.png` is used.

## D-03 Server owns the money, TypeScript only displays
STL analysis and the pricing engine are Python with `Decimal` in `src/print3d/`, tested with pytest like `src/pricing.py`. The Instant Quote Studio calls the API as sliders change (debounced) and animates the answer. Rejected: duplicating the maths in TypeScript, which would let the page and the invoice disagree. Cost: a network round trip per change; in mock mode a small fixture stands in.
**Review:** the client still parses the STL to draw it and show the bounding box, but sends only the file (or its hash) for pricing; the server re-analyses it.

## D-04 The job stays the order; no `orders` table
`docs/order-chain-plan.md` already decided that the `jobs` row is the order. The brief's "Order Confirmation / Customer PO (SO)" is implemented as a numbered document (`deal_docs` kind `order`) plus customer PO fields on the job. This keeps one source of truth and the existing accept-link logic.

## D-05 Spec roles are seeded custom roles
See AUDIT_3DP.md section 4. Owner stays the only class that can approve. "Manager" is a custom role whose approvals are limited by value thresholds in settings, enforced server-side.
**Review:** the existing rule "approving needs an owner-class user (the database guard)" conflicts with a Manager approving. Proposed fix: a `approval_limits` setting plus a signed approval row the guard accepts. Not built yet.

## D-06 Document numbering keeps the tenant prefix scheme
Existing: prefix per kind plus a yearly sequence. The brief's `QT-3DP-2026-0001` is the prefix `QT-3DP` (prefix pattern allows up to 8 characters of `A-Z0-9-`). No new numbering code. Receipt prefix defaults to `RC`; the 3DP seed sets `RCP`.

## D-07 No new animation or grid libraries
Reason in AUDIT_3DP.md section 5. If a later review wants spring physics on the bento drag, framer-motion can be added behind the same component API.

## D-08 Printer and material data is config, not code
`config/print3d.yaml` holds materials (density, price per kg, waste), printers (build volume, hourly rate, materials), speed constants and rates. Settings can override per tenant later. Rejected: constants inside the engine. Other sectors stay out of scope as instructed, but the engine reads a config file, so they remain possible.

## D-09 Print-time model
Print hours are a documented heuristic: volumetric flow of the nozzle at a layer-height-dependent speed, plus per-layer overhead, plus infill and support factors. Constants live in config. The UI always says "estimate, about plus or minus 20%" and operators can override the hours (the override is logged).

## D-10 Build order and what lands when
Following the brief's execution order, but each stage must pass its tests before the next begins:
1. Audit, decisions, glass tokens and contrast test, bento shell (this stage).
2. STL parser and pricing engine with unit tests (this stage).
3. Instant Quote Studio (viewer, configurator, API, public page).
4. Document chain: finish DO and Invoice (existing plan steps 3 and 4), add SO, CN, SPO, GRN.
5. Production board, scheduler, QC, stock.
6. Living deal link, dashboard tiles, Leakage Radar, languages and QA matrix, docs.
Anything not yet built is marked "Roadmap" in the UI, never a dead control.

## D-11 Database changes are written but unverified here
This machine has no Postgres, so DB tests are skipped (31 of 74 in the baseline). New SQL follows `db/chain.sql` exactly and is listed in `QA_REPORT.md` as unverified until CI or a local Postgres runs it.

## D-12 Two starter tokens from the brief failed the contrast test and were adjusted
The brief's dark-glass tokens are labelled "verify contrast programmatically". `tests/test_glass_contrast.py` stacks every background orb at peak opacity under each panel and checks every text pair against WCAG AA (4.5:1). Result: error text `#FF8A80` fell to 3.6:1 over the brightest backdrop, and muted text on a nested panel also came close. Changes: dark `--surface` opacity 0.62 to 0.70, error text `#FF8A80` to `#FFABA2`, error wash opacity 0.16 to 0.12. Everything else in the brief's token set passes unchanged (ink `#F2FBF7`, muted `#BFDCD0`, accent `#5CF2B0`, brand `#00563f`, deep `#00281d`). Worst measured ratio after the change is above 5:1.
**Review:** the error colour is a touch pinker than the brief's. It is the least invasive fix that passes.

## D-13 One bento shell for all of Home; layouts are per person and repaired on load
Upstream Home had two separate bentos that could not be rearranged. Both sets of tiles now go through `web/src/Bento.tsx`, with the rules in `web/src/bentoLayout.ts` (pure, tested). Presets (Owner, Operator, Accountant, Everything) choose the visible tiles and their order; a person's own edits are saved on this device under their user id and **repaired against today's tiles on every load** (unknown tiles dropped, bad sizes defaulted, tiles added by an update appended and shown), so an update cannot leave Home blank or silently hide a new tile. Staff default to Operator, owners to Owner.
Rejected: `react-grid-layout` (new dependency, HTML5-style drag that fails on touch). Dragging uses window-level pointer listeners; not pointer capture, because React moves the element on reorder and a moved element loses its capture (found and fixed in testing). Every drag has a keyboard and button equivalent.
**Review:** layouts live in browser storage, so they do not follow a person to another device. Saving them on the server needs a small table and is listed as roadmap.

## D-14 What is built in stage 1 and what is roadmap
Built and tested: STL parser and analyser (binary and ASCII, volume, area, bounding box, holes, unit check, fit and turn); five built-in sample shapes; the price engine (all formulas in the brief, itemised lines that sum exactly, tiers, rush, SST, 5-sen rounding, margin floor and approval reasons, operator override, customer view); `config/print3d.yaml`; the glass skin, contrast proof, reduce-transparency and lite switches; the bento shell with presets.
**Roadmap, not built, and not shown anywhere in the UI as if it worked:** the 3D viewer and Instant Quote Studio screen and its API route; public quote page; sales order, delivery order, invoice, credit note, supplier PO and goods received note (the schema for proforma, payments, receipts and delivery signatures already exists upstream); printer fleet, queue, scheduler, QC, stock and waste; living deal link; Leakage Radar and the other 3DP tiles; seeded 3DP demo data; seeded roles (Manager, Print Operator, Designer, Accountant, Viewer) and their new permissions; e-invoice preparation; PDPA page additions; Simple/Detailed toggle; command palette and "New" menu; guided first run; confetti and other smart-art motion; four-language glossary of the 3DP terms; OpenAPI file and webhooks; end-to-end tests; `DEMO_SCRIPT_3DP.md` and `PITCH_OUTLINE_3DP.md`.
**Review:** the order of the roadmap items matters. The next stage should be the Instant Quote Studio (route, viewer, configurator) because everything else in the brief hangs off a quote that has a 3D model and a price.

## D-15 The Tutorial buttons can be turned off in Settings (per device)
Settings, General, new "Help" section: "Show the Tutorial button", on by default. **One switch controls all of the tutorial help buttons:** the "Tutorial" pill beside page titles (`GuideButton`, `ui.tsx`) and the "?" beside each main-menu item (`NavList`, `Shell.tsx`; both the step-by-step guide buttons and the Help Center article links, which look the same). Off hides all of them at once; on brings them all back. Stored on this device like the other appearance choices (`web/src/helpPrefs.ts`); everything updates at once without a reload and follows a change made in another tab. The guides and articles are not removed, only the buttons that open them.
**Correction (same day):** the first version hid only the page pill and its hint claimed guides stay reachable from "Take the tour". That was wrong: "Take the tour" starts a different feature (`Tour.tsx`), and the owner asked for the menu "?" to go too. With the switch off, the way back to the guides is Settings, Help.
Rejected: removing the button for good, or saving the choice to the account. The first leaves new users without their hint; the second needs a server column for a cosmetic choice.
**Review:** per device, so someone who turns it off on a laptop will see it again on their phone.

## D-16 Merge with upstream's parallel glass work (2026-10-31)
While this branch was open, upstream merged pull request #4 and, separately, its own glass redesign in `theme.css` (new `.glass-pane`, `.glass-lite`, `.glass-dialog`, glass `.card`, `.input`, `.btn`, `.toast`, a new dark palette, Trade Orbit, a "Needs you" strip, a hover tooltip on menu items, and its own Light/Dark/Match-my-device switch). Two glass systems now meet in one tree. Decisions:
- **One source of truth for colour:** `glass.css` keeps owning the tokens (`--surface` and friends), because its contrast is proved by test. Upstream's dark palette values are therefore overridden where they overlap.
- **Compatibility layer:** upstream's rules mix `--surface` with transparency, which assumed an opaque surface and would stack to about 55% under the frosted one. `glass.css` now points each of them at the tested surface (floating things use the firmer `--surface-solid`). `tests/test_glass_contrast.py` counts those rules in `theme.css` and fails if a new one appears without an override.
- **Theme switch:** both sides had added a three-way Light/Dark/System switch. Mine (`skin.ts`: also follows the device live, used by the startup code) is kept; upstream's wording "Match my device" and button width are kept; upstream's `pref()` helper and `data-dark` attribute are removed because they only existed to force a re-render.
- **Home:** upstream's "Needs you" strip and Trade Orbit stay above; my bento replaces their two old bentos. Because "Needs you" now covers what my "Needs a person" tile showed, the three default presets no longer include that tile (it stays in "Everything").
- **Menu:** their hover tooltips and my Tutorial switch both apply to the same menu items.
**Review:** the owner should decide whether Home keeps both "Needs you" and the bento's own numbers, and whether upstream's dark palette or the brief's `#00281d` deep green should win; today the brief's wins.

## D-17 Revenue page: money in and out, untung kasar and untung bersih, by any period
New menu item Revenue (under Insight), `GET /api/revenue`, and a way to record running costs. Decisions:
- **Two bases, said plainly.** Profit counts what was SOLD (orders won, without SST, on the day the quote was accepted); money in counts what was PAID. They differ by what customers still owe, which the page shows ("Customers still owe you"). One basis would have been simpler but wrong either way for a shop that takes deposits.
- **Cost of goods comes from the cost book**, the same basis as the existing margin report (`v_quote_margin`), so the two reports agree. Because the view only holds costed lines, sales are taken from the quote lines directly and an order whose cost is missing or only partly known is counted and **flagged** ("their gross profit looks bigger than it really is"), not silently trusted.
- **Money out is not what was paid to suppliers.** The app records no supplier payments, so cost of goods is counted when the order is won, at cost-book prices. The page says so. Supplier purchase orders (`chain_docs kind spo`) exist but record what was ordered, not paid or for which order; they are a possible future source.
- **Untung bersih needs running costs, which the app never had.** New table `expenses` (rent, wages, utilities, transport, marketing, tax, other), append-only with a void (like payments), row-level security, audit trigger. Until some are recorded, net equals gross and the page says that instead of showing a flattering number as final.
- **Permissions:** `view_revenue` plus `view_costs` to read (it shows costs), `record_expenses` to add; voiding is owner-only.
- **Period:** this month, last month, last 3 months, this year, or any two dates up to 731 days; the graph is cut by day, week or month so it stays readable; the choice is remembered on the device.
- **Pictures:** an "every RM1 you sold" bar, a bridge (sales, minus goods, equals untung kasar, minus running costs, equals untung bersih) and a money in versus money out chart with a table alternative. Cost is always striped and money in solid, so colour is never the only signal. Tapping any number opens how it is worked out with the real orders and costs behind it.
**Found by real-database tests, not by reading:** the first version of the table's void constraint was written backwards and rejected every insert. Installing the PGlite packages at the repo root made the 650 database tests runnable here for the first time.
**Review:** (1) whether supplier purchase orders or a supplier-payments table should replace the cost-book estimate for money out; (2) no idempotency key on `POST /api/expenses`, so a double submit makes two rows (voidable); (3) all new text is an unreviewed machine draft (TRANSLATION_REVIEW.md), including the Malay term "untung kasar" shown beside the translated name in other languages.

## D-18 Finishing the chain: credit notes, goods received, a 50% default deposit, and a shorter menu
The flow an owner follows is Quotation, Customer PO / Order Confirmation, Proforma (deposit, can hold production), Production, Delivery Order (part deliveries allowed), Invoice (deposit already credited), Receipt (a record only: LARIS never takes money), with Credit Notes for failed reprints and Supplier PO and Goods Received for filament. Most of it already existed (D-05 to D-09); this adds the missing pieces and removes clutter.
- **Deposit defaults to 50%.** Order of precedence: what the owner types on the screen, then the quote's own deposit percentage, then 50. It used to refuse with `deposit_pct_needed` when a hand-made order had none; the owner still sees and can change the number before issuing. The delivery gate (no delivery before the deposit, owner may override with a reason) is unchanged.
- **Credit note** (`POST /api/jobs/{id}/credit-notes`, owner only) against the order's live invoice, for a failed reprint or any agreed reduction. It **lowers the order total by the amount** (`jobs.order_total`), so the balance, the stage, the overpayment guard, the receivables ageing and the "still to collect" figure all follow without a second calculation. Rules: it needs an invoice; it cannot cancel the whole order (void the invoice instead); it cannot take the order below what has been paid (a refund happens outside LARIS, which never moves money); voiding the credit note puts the amount back. Numbered `CN-year-NNNN`, has a PDF in the four languages, frozen like every other issued document. The amount is the whole figure credited, SST included; no separate SST breakdown (open question 1).
- **Goods received** (`POST /api/chain/{id}/receive`) against a sent supplier PO: a `grn` note per arrival, part deliveries allowed, a line cannot receive more than is still due, and the PO moves to partially received and then received by itself. The two hand-made "partially received / received" buttons are removed from the screen (the server still accepts them, for old data); one way to do it is simpler for an owner than two.
- **Menu groups fold.** Only Work starts open; Suppliers, Insight, Audit log and Admin show a count and open with one tap, so a new owner sees a short list. The group of the page you are on opens by itself, the choice is remembered on the device, folded groups are skipped by the keyboard, and the narrow icon-only sidebar is unchanged.
**Not done, on purpose:** a refund, a supplier invoice and a payment to a supplier (the supplier lane still marks those Roadmap), and credit notes do not reduce the Revenue page's Sales figure yet (open question 2).
**Review:** (1) should a credit note show SST separately for SST-registered businesses; (2) the Revenue page counts Sales from the quote's lines, so a credit note lowers what is owed and money in but not Sales until that is wired (by the credit note's date, ex-SST); (3) whether staff, not only the owner, may issue a credit note (today owner only).

## D-19 Customers replaces Deals: six steps with counts, a file for any document, and the owner's own Word template
The owner asked for one menu entry, **Customers**, holding purchase order, sales order, proforma invoice, delivery order, invoice and receipt, shown as a flow with the count at each step, and for LARIS to generate any of these documents, using the owner's own template when one has been uploaded in Admin.
- **Customers page** (`#/customers/<step>`): a row of six steps, each with how many live documents it holds and how many need the owner (a purchase order not yet an order, an order with no proforma, a deposit unpaid, a delivery not yet signed, an invoice still owed). Picking a step lists its documents; each has Get file and Open order. Purchase and sales orders can be started here; the other four are made on the order page, as before. The old Deals list is gone (`#/deals` now goes to Customers; `#/deals/<id>` and `#/deals/d:<id>` still open an order or a document). Supplier purchase orders and goods received moved to **Supplier orders** under Suppliers.
- **One file route for all six** (`GET /api/customers/{stage}/{id}/file`): the owner's template filled in (`.docx`, header `X-Doc-Source: template`) or LARIS's standard PDF (`standard`); `?format=pdf` always gives the standard PDF. Purchase and sales orders gained standard layouts (`doc_layout` kinds). A stored template that no longer fills falls back to the PDF with `X-Doc-Warning: template-unusable` rather than failing.
- **Templates** (Admin > Document templates, owner only; `/api/settings/doc-templates`): one `.docx` per step per business. No python-docx: a `.docx` is a zip, and `src/doc_template.py` edits the XML directly. `{{placeholders}}` may be split over runs; the table row holding `{{line.*}}` repeats per item; unknown placeholders print as typed and are listed back; a starter file per step is downloadable. Refused: not a real Word file, macros, embedded objects, a remote template link, over 2 MB, XML entity tricks. Values are escaped and cannot add markup. Uploads and removals are audited (hash and name, not the file).
**Not done, on purpose:** converting a filled template to PDF (needs Word or LibreOffice on the server), `.dotx`, and picture/logo placeholders.
**Review:** (1) whether a template should be allowed per business type; (2) whether staff should be able to see Customers without the payments permission (today: payments, contacts or delivery permission); (3) all new text is an unreviewed machine draft (TRANSLATION_REVIEW.md).

## D-20 Dark theme is black; the green stays only as the accent (supersedes D-02 for dark)
Owner decision (2026-10-31): the dark theme is black instead of brand green. Tokens: page `#000000`, sidebar `#050505`, surface `#0b0b0b`, raised `#111111`, text `#edf3f0`, muted `#a3b0aa`, border `#1f1f1f`, UI lines `#6f7c76`, accent `#4fd6a3` (hover `#6fe3b8`, text on it `#04130d`). Dark glass keeps its frosted layers over a near-black base; the moving background orbs stay but at about a fifth of their old strength. Light theme is unchanged and still derives from brand green `#00563f`. Checked by `tests/test_contrast.py` and `tests/test_glass_contrast.py` (every text pair still passes WCAG AA).

## D-21 JS-SEZ 2.0 module switches, the ESG readiness check, and the official emission factor (offered, never applied unasked)
Owner brief (2026-12-12). (1) **Switches** (`src/flags.py`): `JSSEZ_CHATCHECK`, `JSSEZ_VERIFY`, `JSSEZ_COHORT` (already running, so ON unless `=0`) and `JSSEZ_OPPORTUNITIES`, `JSSEZ_FINPACK` (new, OFF unless `=1`, like `FREE_TIER`). A module that is off answers 404; `GET /api/jssez/flags` tells the web app, which hides the screens. (2) **ESG readiness check** (`esg`): ok when at least 3 of the last 12 months have an electricity entry AND the waste log has an entry in 12 months. It overlaps the older `waste` check on purpose (the brief asked for it); readiness is now ten checks. (3) **SEDG**: the ESG report lists four SEDG Basic items (electricity, waste, materials, greenhouse gas estimate) as answered or empty. Item codes are not confirmed and read "TO VERIFY". (4) **Official factor**: the Energy Commission Grid Emission Factor 2022-2024 (provisional), Peninsular 0.740 kg CO2e/kWh (2024), is shown with its source and used only when the owner ticks "use this factor" on a kWh electricity entry; the entry records `factor_source`. "LARIS supplies no factors" stands: the owner decides. The figure comes from the brief and was not checked at the publisher.
**Review:** whether to merge `waste` into `esg`; confirm the factor and the SEDG codes at the publishers.


## D-22 The opportunity board (a buyer posts a need; opted-in businesses are told)
Owner brief (2026-12-12), flag `JSSEZ_OPPORTUNITIES` (off unless `=1`). A buyer posts without an account at `#/opportunities/new`; the posting is invisible until the buyer confirms the email link (48 h). On confirm it goes live, up to 20 opted-in businesses whose chosen categories include the posting are matched (exact MSIC first, then SGD capability, then readiness score, then quote speed) and told by email and, if the owner linked the helper bot, by Telegram. The alert carries no buyer name or contact. **"Quote this" opens a web enquiry (status new) with no AI call.** The buyer's email is released to the business only by an **email** quote that was actually delivered (`send_quote`, SECURITY DEFINER `opportunity_reveal_email`, rolled back with a failed send), so a business that never quotes by email never sees it. Postings run at most 60 days. Free text refuses links, bare domains, email addresses and phone-length digit runs. The buyer's IP is not stored. The buyer gets a private manage link (60 days) showing the businesses that replied (name, date, whether LHDN confirmed the tax number); closing or filling blanks the stored email, and the scheduler blanks it on expiry too. Abuse limits: 5 posts an hour per IP, 3 a day per email, 300 an hour overall, plain text only (no markup, no links), length caps. Platform admin removes a posting with a reason (audited).
**Decided against:** auto-attaching the business's buyer-profile link to the quote (not built, the owner can attach it), a Telegram alert to owners who did not link the bot, a public listing of postings.
**Risks:** "delivered" means the mail provider accepted it, not that the buyer read it. Consent text is not lawyer-reviewed. Matching is by self-chosen categories, so a business can opt into everything.
**Review:** categories list and the 11 Johor locations; whether to add a buyer-side verification beyond email.


## D-30 Cross-border buying: guidance only, behind two switches
Owner brief (2026-12-13). LARIS is a guidance and connection platform. It does not ship goods, is not a freight forwarder or customs agent, submits no customs declaration, does not classify goods and gives no legal or tax advice; the UI and docs say so. Two switches, both OFF unless `=1`: `JSSEZ_CROSSBORDER_GUIDE` (overseas suppliers, POs, import guide) and `JSSEZ_CROSSBORDER_SHIPPING` (directory, quotes, outcomes). No model decides any number, rate, classification, ranking or legal statement. Supplier fields live on `supplier_profiles`; `chain_docs` gains `currency`, `incoterm`, `incoterm_place`.
**Risks:** foreign supplier POs are left out of the cash-flow forecast (they are not ringgit). **Review:** the Incoterm explainer text against the ICC source.

## D-31 Legal and tax statements are rule cards (data), all TO VERIFY until a person checks them
Every statement comes from `config/crossborder_rules.yaml`: authority, official source URL, text (en, ms), status VERIFIED (a person's initials and the date they read the source) or TO VERIFY, and a 180-day staleness note. They were drafted from general knowledge and none has been checked. Constants the code relies on (self-billed type 11, classification 034, generic TIN `EI00000000030`) are in the same file so a correction needs no code change.
**Review:** every card, before anyone relies on it (docs/crossborder/RULES.md).

## D-32 The self-billed e-invoice is built by LARIS and sent only on the owner's press
Preview is free and sends nothing; submit is owner-only, throttled, once per order (unique index), and answers 409 `einvoice_off` while MyInvois is not connected. It uses the supplier's own tax ID, or the generic foreign-supplier TIN only when they gave none; an invalid tax ID blocks rather than being swapped. Proven against mocked MyInvois only.
**Review:** document type and classification codes, and the foreign-currency fields, at the LHDN sandbox.

## D-33 No pay-for-placement in the shipping directory
The directory is platform-wide and edited only by the platform admin. A company cannot pay to be listed or ranked. If LARIS ever earns a referral fee from a company, its card says "LARIS may receive a fee" (`referral_fee`), and that flag is never read by any ranking code. "Verified by LARIS on <date>" is set only by the admin and is withdrawn when the company's licence claims change. Public applications go to an admin queue and never publish themselves; imports and approvals create paused, unverified companies.

## D-34 Neutral ranking and fair reviews
Ranking is fixed arithmetic (price, speed, reliability; min-max; earliest quote wins a tie) and shows its working. A quote with no transit time scores 0 on speed so omitting it never helps. Reliability and every public
figure need 5 finished shipments from at least 3 different businesses, so one business cannot build or bury a record. Same-email-domain owners are excluded, the admin hides text but never a number, a company gets one
public reply, and reviews show no date, business or person. Shipments are typed by owners: "recorded on LARIS" does not mean LARIS verified delivery.
