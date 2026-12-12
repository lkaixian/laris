# LARIS: Johor Innovation Challenge 2026

**Problem statement 1:** SME readiness for JS-SEZ industries (economic participation, digital and ESG integration).

> Before sending: fill every `[TEAM]` gap, and read "What is not proven yet".

## Who it is for
Johor SMEs that quote per job (fabrication, signage, printing, contracting, services) and want to sell to Singapore-headquartered firms and multinationals in Johor: data centres, advanced manufacturing, logistics, aerospace MRO.

## Problem
Those buyers expect quotes in SGD and MYR, fast and consistent replies, correct SST documents ready for e-invoicing, a delivery record and basic ESG data. A small firm that quotes from chats, spreadsheets and memory has none of these in one place.

Root causes:
1. Prices live in the owner's head or old files, so each quote is slow and inconsistent.
2. Orders, delivery proof and invoices are separate, so there is no on-time record to show.
3. Electricity, materials and waste are not written down, so there is nothing to answer an ESG question with.
4. E-invoicing is unfamiliar ground for many.

These are our reading of the problem. We have not yet interviewed a JS-SEZ buyer.

## Size and evidence
National figures only; we hold **no Johor or JS-SEZ figure** yet.

| Figure | Source (retrieved 22 Oct 2026) |
|---|---|
| MSMEs produced 39.7% of GDP in 2025 | [DOSM, MSME Performance 2025](https://www.dosm.gov.my/portal-main/release-content/micro-small--medium-enterprises-msmes-performance-2025) |
| Almost 1.3 million MSMEs, 96% of businesses, more than 77% micro | [Minister's remarks, Malay Mail, 31 Jul 2026](https://www.malaymail.com/news/malaysia/2026/07/31/govt-shifts-focus-to-scaling-up-msmes-after-resilient-2025-says-minister/229726) (rounded, medium confidence) |
| About 3 in 10 SMEs fully understood e-invoicing; 19% had not begun | [Xero survey of 500 SMEs, 2025](https://www.businesstoday.com.my/2025/05/26/malaysian-smes-face-readiness-gap-ahead-of-e-invoicing-mandate-xero-whitepaper-reveals/) (vendor-sponsored) |
| Average business payment delay 61 days | [Experian 2025, via RinggitPlus](https://ringgitplus.com/en/blog/tag/state-of-credit-2025-report/) (primary report not read) |
| 67% of SMEs name rising costs as a key pressure | [The Star, 1 Oct 2026](https://www.thestar.com.my/business/business-news/2026/10/01/rising-costs-top-concern-for-malaysian-smes-as-growth-remains-priority) |

The e-invoicing exemption threshold rose to RM3 million on 1 September 2026 (`knowledge/04-regulation/e-invoice-myinvois.md`), so many small firms are exempt today. A large buyer can still ask for e-invoices.

## Solution
LARIS is a working web app for quoting and order tracking. For JS-SEZ readiness it adds:

| Need | What LARIS does |
|---|---|
| Know what is missing | Readiness page: ten checks against the business's own records, by fixed rules |
| Checked with LHDN, not self-declared | The business's tax number and SSM number (and each buyer's) are verified with LHDN MyInvois; readiness counts the e-invoice item only after LHDN confirms. An SST return worksheet is prepared from invoices for the owner to file on MySST |
| Show a buyer who you are | A profile link: registration, currencies, quote turnaround, on-time delivery. Expires and can be revoked |
| Quote in SGD | Owner types the rate; quote, accept page, proforma, invoice and receipt show SGD beside the legal ringgit amount |
| Correct documents | SST fields, quote to delivery order to invoice to receipt, e-invoice details |
| Delivery record | Tap-to-sign delivery orders; on-time share calculated from jobs |
| Basic ESG data | Monthly electricity and material entries, waste log, CSV and PDF; carbon only as a labelled estimate. The official Peninsular grid factor is offered on tick (marked "provisional, to verify") and the SEDG items are listed with codes still to confirm |
| Get financing evidence | One PDF of 12 months of sales, receivables, on-time delivery and the readiness trend, with letterhead and chop; funding schemes listed for information only, no eligibility claim (challenge: access to finance) |
| Find buyers | Opportunity board: a buyer posts a need, opted-in businesses in that category are told, "Quote this" opens an enquiry; the buyer's email is released only when the business sends a quote (challenge: market access) |
| Run it as a programme | Cohort and partner dashboard: group figures only, minimum group of 3, each owner opts in and can leave (challenge: scaling through partners) |

## Technology
- React 19 and TypeScript web app, FastAPI, PostgreSQL with row-level security so one business cannot read another's data.
- AI reads enquiries and drafts. **AI never sets a price**: a rules engine (`src/pricing.py`) is the only source of prices. Readiness and ESG figures come from fixed rules and owner-entered values, not a model.
- Public links use hashed tokens, expiry and rate limits.
- Automated tests in GitHub Actions on every push.

## What is not proven yet
- The JS-SEZ features run and are tested on a local build (screenshots in `screens/`). They are **not yet checked on the live server**.
- No real SME has used them. No time or money saving has been measured.
- MyInvois is not connected (needs the business's LHDN credentials). WhatsApp is not connected (needs a Meta Business account).
- The accept signature is simulated, not a legal e-signature.
- SGD wording has not been reviewed by an accountant. Privacy wording has not been reviewed by a lawyer.
- Everything involving LHDN (TIN and SSM check, validate rate limit) is tested against a mock only. It needs the business's MyInvois sandbox credentials.
- The opportunity board and the financing pack are switched off by default (`JSSEZ_OPPORTUNITIES`, `JSSEZ_FINPACK`). They have run only on a local build with synthetic data.
- The grid factor (0.740 kg CO2e/kWh) and the SEDG codes are from memory and marked "to verify" until checked at the publishers. The funding scheme lines are for information and were not checked with the providers.
- No real partner organisation has run a cohort. The Telegram check has not been tried against the real Telegram API in this build.
- Consent texts (cohort, opportunity board) have not been reviewed by a lawyer.
- All data shown is synthetic.

## Stakeholders to approach
None has been contacted or has agreed yet. `[TEAM]` mark any that have.

| Stakeholder | Ask |
|---|---|
| Invest Johor | Which supplier requirements incoming investors actually state |
| SME Corp Johor | Recruit pilot SMEs; fit with existing SME programmes |
| IRDA | Feedback on the readiness checks against JS-SEZ priorities |
| Johor chambers of commerce | Recruit members; run onboarding sessions |
| JS-SEZ investors and data-centre operators | Review the buyer profile: what is missing for vendor registration |
| Programme partner (the **partner** account: SME Corp Johor, IRDA or a chamber runs the cohort) | Recruit the cohort with a join code; read the group dashboard and the one-page "Cohort impact report" each month; no access to any business's prices, customers or quotes |

## Pilot: 10 Johor SMEs, 3 months, run as a cohort
Seed money pays team salaries and tools only, released against these milestones. The pilot runs as one **cohort** with one programme partner: the partner gets a join code, each SME owner joins on their own after reading exactly what the partner will see, and any owner can leave on any day.

| Stage | When | Milestone |
|---|---|---|
| 1. Set up | Month 1 | The partner's cohort is created and 10 SMEs join with written consent; each loads its prices; the join day saves a baseline readiness snapshot; lawyer review of consent wording booked |
| 2. Use | Month 2 | Each sends real quotes through LARIS; a snapshot is saved every week; at least one buyer conversation per SME using the profile link; fixes shipped weekly |
| 3. Measure | Month 3 | The partner downloads the **Cohort impact report** (one page): number of SMEs, average and median readiness by week, share passing each check, top three gaps, and the cohort average from join date to now. Turnaround and on-time delivery come from the same snapshots. Buyer feedback; go or no-go on paid use |

Targets are set after the baseline, not before it. The report's figures come from each business's own LARIS records and are not audited. A group of fewer than 3 shows only its head count, and the partner sees names only for owners who ticked "show my name". The demo cohort of 10 Johor SMEs in the app is **synthetic**: invented businesses and numbers, labelled so on screen and in the PDF.

## Business model
One price per business. Prices are those on the app's pricing page; limits are those in `src/license.py`.

| Plan | RM a month | Seats | Quotes sent |
|---|---|---|---|
| Free | 0 | 1 | 20 a month |
| LARIS Lite | 59 | 3 | no limit |
| Standard | 189 | 10 | no limit |
| Pro | 499 | 25 | no limit |

Yearly billing is ten months' price. The free plan applies only where the server turns it on (`FREE_TIER=1`).

## Risks
| Risk | Response |
|---|---|
| Buyers ask for things we do not track | Interview buyers in month 1; checks are plain rules and quick to change |
| Owners do not keep records up | Figures come from work they already do (quotes, jobs, delivery); only ESG needs typing |
| Self-reported figures are not trusted | The profile says they are unaudited and shows how many jobs they rest on |
| Single small server | Daily backups and restore script exist; move to managed hosting before paid use |
| Personal data (PDPA) | Consent, export, erase and breach register are built; lawyer review before real data |
| AI service down or out of quota | The app falls back to keyword lookup; quoting and pricing do not depend on AI |

## Team
From the project README. `[TEAM]` confirm this is the team entering, and add who does what during the pilot and a signed commitment to deploy.

| Name | Role |
|---|---|
| Harrish Govind a/l Sethulingam | Team Leader |
| Larm Kai Xian | Full-stack developer |
| Kevinraj Gaunder a/l Selvaraju | Researcher / Tester |
| Teoh Yeong Boon | Store and quotation dataset synthesizer |
| Muhammad Aqil bin Abdul Malik | Deck designer / Tester |

## AI and tools declaration
Full list with licences: [`docs/tech-and-tools-declaration.md`](../tech-and-tools-declaration.md) (dated 22 Oct 2026).

| Tool | Use |
|---|---|
| ILMU `ilmu-mini-v3.3`, `ilmu-asr-v4.2` (YTL AI Labs) | Read enquiries and supplier quotes; voice to text |
| Qwen2.5-VL-7B-Instruct on a RunPod GPU | Read catalog photos |
| Tesseract, PaddleOCR (optional) | OCR |
| Claude Code (Anthropic) | Writing code, tests and documents, including this one |
| `[TEAM]` | Add every other AI tool used (chat assistants, image, video or voice tools) |

Also used: FastAPI, PostgreSQL, React, Vite, Tailwind, reportlab, openpyxl; Telegram Bot API, Mailtrap, Stripe. The live app runs with Docker Compose on a Raspberry Pi, not on Replit as the older declaration says.
