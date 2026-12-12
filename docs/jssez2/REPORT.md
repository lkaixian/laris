# JS-SEZ Readiness 2.0: report

## Phases
| Phase | State | Evidence |
|---|---|---|
| 0 Reality check | Done | `PLAN.md`: chat check (1), TIN verify (2) and cohort/partner (4) already existed |
| A Switches, ESG check, SEDG, official factor | Done | `tests/test_jssez_flags.py`, `test_insights.py` |
| B Financing evidence pack | Done, reviewed | `tests/test_finpack.py` (11) |
| C Opportunity board | Done, reviewed | `tests/test_opportunities.py` (29) |
| D Gap-fill of 1, 2, 4 | Partly | Chat check summary hides groups under 5 (new test). Not done: a new adversarial partner-vs-every-table test (the existing `test_cohorts` one stands), snapshot formula over every state combination |
| Extra demo seeding (chat checks per district, opportunities) | Stopped | The cohort demo (10 SMEs, 12 weeks) already exists; the video posts one need live |

## Tests (before → after)
1623 passed / 1 failed / 2 skipped → 1672 passed / 1 failed (same pre-existing scheduler test) / 2 skipped. Details in `GATES.md`.

## Reviewer findings
Financing pack (1 finding): ESG window was 365 days instead of the 12 calendar months: **fixed**. Observations: `Cache-Control: no-store` **added**; fonts re-registered per request and no throttle: **accepted** (owner-only, self-inflicted load).

Opportunity board (10 findings):
1. Buyer email released before a send succeeded, on any channel: **fixed** (email channel only, rolled back with a failed send).
2. Phone numbers, short links, emails and bidi characters got through: **fixed** (refused, tests added).
3. Manage link (60 d) shorter than a posting (365 d): **fixed** (postings at most 60 days).
4. Expired post could go live: **fixed**.
5. Whitespace text gave 409: **fixed** (422).
6. Party-name race gave 500: **fixed** (`on conflict`).
7. Two date sources: **fixed** (Malaysian date everywhere).
8. Unsalted IP hash kept forever: **fixed** (not stored at all).
9. Alerts sent inside the transaction: **fixed** (sent after commit). Suspended tenants are not filtered: **accepted** (no such column).
10. Flaky ranking test: **fixed**.
Not tested at the HTTP level: finding 1 (a WhatsApp send not revealing the email). It holds by code reading.

## Proven only against mocks
LHDN TIN and SSM validation, its rate limit (50/min in the client; the 60 RPM limit is from memory), MyInvois. Telegram alerts and the chat check (the Telegram API is faked in tests). All email (Mailtrap is faked).

## Needs a human
- MyInvois sandbox credentials of a real business.
- A real partner organisation to run a cohort.
- One real Telegram run of `/ready` and an opportunity alert.
- Lawyer review of the cohort and opportunity board consent texts.
- SEDG codes and the 0.740 grid factor confirmed at the publishers. The funding scheme lines checked with the providers.

## Decisions and risks
- `esg` and `waste` overlap on purpose. The Johor demo score is now 90 (9 of 10).
- CHATCHECK, VERIFY and COHORT are on by default. OPPORTUNITIES and FINPACK are off.
- The buyer's email is released when the mail provider accepts the quote, not when the buyer reads it.
- The SME's buyer-profile link is not auto-attached to a board quote.
- Telegram alerts go only to owners who linked the helper bot.

## Pitch (synthetic numbers)
1. ASSESS: ten checks, the Johor demo business scores 90.
2. VERIFY: the tax number is checked with LHDN, not typed in (mock in this build).
3. IMPROVE: ESG starter report with the official factor on one tick.
4. PROVE: a 12-month financing pack in one PDF in under 0.1 s.
5. SCALE: a partner follows 10 SMEs over 12 weeks without seeing a price.
6. CONNECT: one buyer need reaches up to 20 matched SMEs, and the buyer's email stays hidden until a quote is sent.

## Demo
```
export DATABASE_URL=postgresql://localhost/laris JSSEZ_OPPORTUNITIES=1 JSSEZ_FINPACK=1 APP_PUBLIC_URL=http://localhost:8000
cd web && npm ci && npm run build && cd ..
uvicorn src.app:app --port 8000
```
Then Settings → Load Johor demo; `#/government` (TIN, SST, financing pack); `#/opportunities/new` as a buyer; `#/opportunities` as the owner; platform admin → load demo cohort → `#/partner`.
