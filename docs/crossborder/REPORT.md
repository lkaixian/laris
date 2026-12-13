# Cross-border buying: build report

> **Status: not fully confirmed.** Everything here is built and tested against mocks only. The rule cards are still TO VERIFY, the shipping companies are demo data, and the legal wording, the e-invoice send and the customs-agent check of the declaration worksheet (a future improvement) have not been confirmed by a person with official access.

Branch `cross-border` (6 commits on master `ddf5abc`; no push, no deploy, `.env` and the Pi untouched). LARIS is a guidance and connection platform. It does not ship goods, is not a freight forwarder or customs agent, does not submit customs declarations, does not classify goods and does not give legal or tax advice.
Switches: `JSSEZ_CROSSBORDER_GUIDE` (phases 1, 2, 6), `JSSEZ_CROSSBORDER_SHIPPING` (phases 3 to 5). Both are off unless set to `1`.

## Phases
| Phase | Commit | What | Gate |
|---|---|---|---|
| Plan | `c1ecf38` | PLAN.md, THREATS.md | n/a |
| 1 Foreign suppliers | `8261716` | country, currency, foreign tax ID, Incoterm card, overseas PO terms, bilingual PO PDF (migration 0024) | green apart from the flake |
| 2 Import guide | `256d19c` | six-step guide from 12 rule cards, landed-cost estimate (Decimal, typed rates), declaration worksheet CSV, self-billed e-invoice preview and owner-only send, reminders (0025); reviewer run | green apart from the flake |
| 3 Directory | `5db43bd` | platform-wide shipping directory, admin curation, public application form, synthetic demo companies (0025) | green apart from the flake |
| 4 Quotes and recommendation | `80b2e19` | up to 5 emailed private links, one quote each, dated FX, deterministic ranking with "why", all-in landed cost apart, choose records a shipment (0026); reviewer run | 1738 passed, 2 skipped, 1 flake |
| 5 Outcomes and reviews | `23b0102` | recorded-once outcome, optional rating and text, exclusions, admin hide, one company reply (0027); reviewer run | 1743 passed, 2 skipped, 2 failed (flake and a test fixed afterwards) |
| 6 Demo, docs, report | this commit | synthetic overseas demo, user manual chapter 12, API contract, roles, gap list, build log, D-34, help article, RULES.md, this report | final run below |

Final gate (this commit): full pytest **1745 passed, 2 skipped, 1 failed**; `schema_check`, `db_check`, `roles_check` exit 0; web `tsc` clean, 37 tests pass, build succeeds.
The one failure is `tests/test_system_health.py::test_scheduler_failing_and_failed_check_is_skipped`. It passes alone and fails in full runs because sandbox-refused `api.telegram.org` calls pollute the scheduler error counter. I did not prove that cause or compare with a clean master.
Test count: about 1696 collected before the branch, 1748 after (52 new test functions in 8 files).

## Reviewer findings (fresh read-only reviewer after phases 2, 4 and 5) and what was done
- **Phase 2:** goods base is subtotal minus discount; an invalid supplier tax ID blocks the e-invoice instead of using the generic TIN; 1 sen per line tolerance; reminder filters and date marks; composite foreign keys; softened wording. All fixed.
- **Phase 4:** a quote without transit time could win by omitting it (now scores 0 on speed and is flagged); the same omission hid late shipments (now counted as not on time); failed email reported as sent (now reported, `mailed_at` cleared); half-even rounding (now half-up); expired quote could be chosen (now 409); quote added to the customs value on CIF/DAP-type terms (no longer); wording "A business in Johor". All fixed. Left open: tokens appear in URL paths and so in server logs; the throttle is per worker; no cross-business mail cap per company; a quote can race with `choose`.
- **Phase 5:** one business could fake a company's record (floor is now 5 shipments from at least 3 businesses, also for ranking reliability); review month removed; two concurrent outcome writes (now race-safe); the owner's own extra-charges tick counts; subdomain match for the email-domain exclusion; rating average and extra-charge share need 5 answers; labels say the dates are owner-reported. Fixed. Left open: review text can still name a person (only the admin hide route catches it); free-mail domains are never treated as a match; a failed reply-link email is lost silently.

## What was proven only against mocks
Everything. MyInvois (self-billed type 11) was exercised only against the repo's mock; no real LHDN sandbox call. Email goes to a stub. No real shipping company exists in the system: the demo companies are labelled synthetic and the directory ships empty. The web screens were type-checked, unit-tested and built but not opened in a browser. Nothing was deployed or run on the Pi.

## Every rule card is still TO VERIFY
All 12 cards, the Incoterm cards and the constants (document type 11, classification 034, generic TIN, HS digit counts) were written from general knowledge and have **not** been read against an official source. See `RULES.md`.

## Demo data
`seed_crossborder_demo` (in `db/johor_demo.sql`, called by `POST /api/suppliers-demo?set=johor` only with the switches on): a Shenzhen supplier (CNY, FOB Shenzhen), a Singapore supplier (SGD, DAP Johor Bahru), one foreign PO each, four invented shipping companies with quotes (one with no transit time, one in CNY with a labelled synthetic rate), and six recorded shipments for one company. Those six are all in one business, so the directory correctly shows "Not enough history" (it needs three businesses). The import file is left empty: no duty or tax rate is invented.

## Needs a human
1. Verify each rule card and constant at the official source (Royal Malaysian Customs, LHDN, Singapore Customs) and enter initials and date.
2. Collect and verify real shipping companies (licences, contacts); the directory is empty on purpose (`SEEDING.md`).
3. Legal review of the positioning text, the directory terms, the review and reply rules, and the privacy treatment of review text.
4. Confirmation from a licensed customs agent that the declaration worksheet holds what an agent needs.
5. Try the self-billed e-invoice against the real LHDN sandbox before anyone presses send.
6. Done: migrations were renumbered to 0024 to 0028 and `laris-2.0-upgrade` was merged in (its supplier-passport migration is 0023).

## Decision after review: what stays demo, what waits
Items 1 to 3 and 5 stay as they are: rule cards TO VERIFY, synthetic shipping companies, unreviewed legal text and the mock e-invoice, all labelled demo on screen. They need a person with official access and cannot be done from this environment.
Item 4 (a licensed customs agent confirming the declaration worksheet) is on hold and is a **future improvement**: the worksheet says on its first line that it is a worksheet for the person's own agent to check.

## Non-goals (next steps)
Booking or paying shipments; live freight APIs; shipment tracking; submitting K1 or Singapore permits; HS classification; duty drawback; free-trade-zone or licensed-warehouse rules; export from Malaysia; insurance sales.
