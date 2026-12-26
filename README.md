<p align="center"><img src="docs/banner.svg" alt="LARIS: quote from the chat you already use. Price it by rules, not guesses." width="100%"></p>

<p align="center">
<a href="https://github.com/lkaixian/laris/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/lkaixian/laris/actions/workflows/ci.yml/badge.svg"></a>
<a href="https://github.com/lkaixian/laris/actions/workflows/desktop.yml"><img alt="Desktop build" src="https://github.com/lkaixian/laris/actions/workflows/desktop.yml/badge.svg"></a>
<img alt="Tests" src="https://img.shields.io/badge/tests-1800%2B-2e9e5b">
<img alt="License" src="https://img.shields.io/badge/license-Apache--2.0-blue">
<img alt="Python" src="https://img.shields.io/badge/python-3.13-3776ab?logo=python&logoColor=white">
<img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white">
<img alt="React" src="https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=black">
<img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white">
<img alt="Rust" src="https://img.shields.io/badge/desktop-Rust-b7410e?logo=rust&logoColor=white">
<img alt="Docker" src="https://img.shields.io/badge/Docker-ready-2496ed?logo=docker&logoColor=white">
<img alt="SDG 8" src="https://img.shields.io/badge/UN%20SDG-8-a21942">
</p>

# LARIS: Quotation Tracker for Malaysian SMEs

**Who it is for:** Johor SMEs getting ready to sell to JS-SEZ and Singapore buyers. It gives them quotes in ringgit and SGD, e-invoice-ready SST documents, an on-time delivery record, basic ESG data and a readiness page that says what is still missing. Entry for the Johor Innovation Challenge 2026: [`docs/jic/`](docs/jic/submission.md).

LARIS lets a small made-to-order business quote from the chat apps it already uses. A customer asks on **WhatsApp or Telegram**, by text or voice note. AI reads the request, **rules set the price** (never the AI), and the owner approves before anything is sent. Then LARIS tracks the job, the delivery, the invoice and the payment, and chases quotes nobody answered.

**Live:** https://laris.larmkx.com · [Status](https://laris.larmkx.com/status) · [Privacy](https://laris.larmkx.com/privacy) · [Terms](https://laris.larmkx.com/terms)

## What is in it

| Area | What it does |
|---|---|
| **Quote from chat** | WhatsApp and Telegram enquiries, voice notes and photos become a draft quote. Items are pulled out as a list; the owner edits and approves. |
| **Rules pricing** | Cost book, supplier price tiers and a margin floor set every price. Thin margins are flagged. Price changes are caught before you quote. |
| **Approvals** | Quote value levels with a named approver, delegates while someone is away, and an activity log of every sensitive action. |
| **Order chain** | Accepted quote, job board, schedule and delays, delivery with signed proof and photos, returns, and customer feedback. |
| **Money** | Invoices, deposits, receivables and reminders, recurring bills, DuitNow QR and online deposits (Billplz), Malaysian e-invoice fields, SST. |
| **Stock and suppliers** | Stock and costs, waste, supplier directory, price comparison, contracts and purchase orders. |
| **Your business, your rules** | Per-business home screen, public storefront page, custom loyalty rules and documents templates. No single ruleset. |
| **Reach** | English, Bahasa Malaysia, Chinese and Tamil screens. Owner reports by email or chat. Calendar feed. API access for your other systems. |
| **Safe by design** | Each business isolated inside the database (row-level security), roles and permissions, two-step sign-in, signed webhooks, PDPA tools: consent, export and erase, breach register. |
| **Buy overseas (guide only)** | Foreign supplier records, an import guide, landed-cost estimate, customs declaration worksheet, self-billed e-invoice (pressed by the user), a shipping directory with quote requests and neutral ranking. Off by default behind two flags. It is guidance, not a freight forwarder or customs agent, and every rule card is marked "not fully confirmed". See [`docs/crossborder/`](docs/crossborder/REPORT.md). |
| **Every-user pack** | Encrypted off-site backups with a monthly restore drill, web push alerts, customer import from CSV, XLSX or vCard (with undo), ask-by-default pricing for new businesses, and an owner-only onboarding funnel. See [`docs/everyuser/`](docs/everyuser/REPORT.md). |
| **Run it anywhere** | Docker Compose with daily backups (encrypted off-site copy and monthly restore drill, [`docs/backups.md`](docs/backups.md)) and a Cloudflare tunnel, a public [status page](https://laris.larmkx.com/status) with 90-day history, and a native desktop client. |

## Desktop app (beta)

A native Rust client (not a browser wrapper) for Windows and Linux, in English, Bahasa Malaysia and Chinese, 64-bit x86 only. Built by [`desktop.yml`](.github/workflows/desktop.yml) on every change; download the build from the workflow run's artifacts. See [`desktop/README.md`](desktop/README.md).

## Tests

About **2,300 automated tests** (2,186 for the server, 82 for the desktop app, 53 for the website, 14 for the Android app) run in GitHub Actions: the server tests against a real PostgreSQL database in parallel groups, a row-level-security and roles check, the website tests and type check, and the desktop and Android builds. One box per part of LARIS, one square per test:

![Automated tests per part of LARIS: one box per part, sized by test count, one square per test](docs/tests.svg)

Regenerate with `python scripts/tests_map.py`.

## Feature progress

![How far each feature got: one box per part of LARIS sized by feature count, one coloured cell per feature](docs/features.svg)

Regenerate with `python scripts/features_map.py` (statuses are kept by hand in that file).

## Demo

Try it with the live app and the Telegram bot. All data is synthetic.

| What | Where |
|---|---|
| Web app | https://laris.larmkx.com |
| Telegram bot | [@Gyser3DPrintBot](https://t.me/Gyser3DPrintBot) |
| Sign-in | Create your own business account on the web app. No shared login is published. Use synthetic data only. |

**Customer flow (Telegram)**
1. Open the bot and press **Start**. It replies with a short guide.
2. Ask: `is there any eSUN filament available` (or a Malay version such as `ada filament esun tak?`). The bot answers from the confirmed catalog.
3. Reply: `quote 50 kg` (typed, or as a voice note). LARIS drafts a quote request and tells the customer the owner will confirm the price.

**Staff flow (Telegram, linked staff account)**
1. Send a photo of labelled products with the caption `/catalog`. LARIS reads it, and the products appear as items to review.
2. Forward a supplier PDF or photo to record its prices.

**Owner flow (web app)**
1. Open **Catalog photos**, check each product, fill in prices and confirm.
2. Open the new draft quote, adjust, approve and send it. Export it as PDF, XLSX or CSV.
3. Open the tracker to see the quote's timeline and follow-up reminders.

The first catalog photo after the GPU has been idle can take a few minutes while the model loads. A recording script for the signage sample data is in [`docs/demo-script.md`](docs/demo-script.md). A step-by-step user manual for owners and staff is in [`docs/user-manual.md`](docs/user-manual.md).

## Overview

### Problem

Malaysia has about 1.07 million MSMEs, which produce 39.7% of GDP and employ 48.7% of workers (DOSM). Made-to-order trades such as signage, printing and 3D printing run quotations through chats, PDFs, photos and spreadsheets. Replies are slow, quotes are priced on remembered costs, and unanswered quotes are never chased. Average business payment delay is 61 days (Experian 2025), so lost margin and lost jobs hurt small firms most. Sources and confidence notes are in `knowledge/03-stats/`.

### Solution

A customer sends a text or a Manglish voice note. ILMU transcribes it and extracts the items as JSON. A rules engine, never the AI, prices the quote from the supplier cost book and applies the owner's margin floor. The owner approves, LARIS sends and tracks the quote, and reminders chase unanswered ones. Staff can also photograph a shelf or price board: a vision model on a RunPod GPU turns it into catalog items for review, and customers can then ask whether something is available or request a quote for it.

### Key Features

- **Chat enquiries**: text and voice notes on Telegram, extracted to structured items. Each business can connect its own Telegram bot from the Channels page (paste a BotFather token, or the one-tap managed-bot flow). WhatsApp Cloud API code is in place but untested against Meta.
- **Rule-based pricing**: cost book, margin guard, discount guard, stale-cost alerts, supplier price tiers and minimum order quantities. No AI output sets a price.
- **Catalog photos**: one photo of labelled products becomes reviewable catalog items (Qwen2.5-VL on RunPod, Tesseract cross-check of every price and SKU).
- **Availability and quote requests**: customers ask "is there eSUN filament?" and get an answer from confirmed catalog items only; "quote 50 kg" creates a draft for the owner, priced by the rules engine from the item's per-size prices and quantity tiers. Replies say "in stock" only when the owner has set a stock count.
- **Supplier work**: price lists by PDF, photo, XLSX, DOCX and CSV; "Ask suppliers" with a marked-up photo over WhatsApp or Telegram and a price comparison of the replies.
- **Quotes and tracking**: quote PDF, XLSX and CSV export; tracker with stage and overdue rules and age colours (fresh, waiting, late, stale by days waiting, with a filter), follow-ups sorted by longest wait, job board with jobs from accepted quotes or made by hand, "speed to quote" on Home.
- **Customer accept link**: the customer opens a link, types a name and accepts or declines. This is a simulated e-signature, labelled so in the app, and creates the job.
- **Order chain**: after a customer accepts, the order runs through proforma with a deposit, payments the owner records (append-only, a mistake is a reversing entry, a bank slip photo is read by AI into a proposal the owner confirms), a delivery order the customer signs by tapping a link, invoice (deposit deducted) and receipt. Each document has its own layout and uses one document language per business (English, Malay, Chinese or Tamil). Customer PO, sales order and supplier PO sit beside it. Built and tested on PGlite and CI Postgres; the screens have only been driven on mock data, not on a phone or the deployed app. Layout editor, letterhead upload, one link for the whole deal and a QR code are not built yet (plan: docs/order-chain-plan.md).
- **Look and Home**: brand-green dark mode, glass skin with Reduce transparency and Lite visuals, reorderable Home, and a 3D-printing price engine (STL analysis, not yet wired into quotes).
- **Owner control**: approval step, custom roles and permissions, activity log with filters (dates, person, module, action, words) and a CSV or PDF download of only the chosen entries, multi-business isolation with row-level security, sign-in with sessions and email invites, signed software licence.
- **Privacy tools (PDPA)**: consent notice on first chat contact, bot commands `/privacy`, `/mydata` and `/forget`, per-person export and erase, breach register with deadline clocks, DPO contact, retention purge. Not reviewed by a lawyer.
- **Help**: guided tour, Ctrl+K command palette, 18 help articles. An optional in-app AI guide is off by default and the owner opts in; it sees only a redacted question. A floating **Ask** button opens the Assistant on every page: it looks things up, and can move a job or skip a follow-up only after the person confirms (it never prices, approves, sends or deletes).
- **API access**: API keys (hash stored) for a read-only recipe list and a price check priced by the same rules engine, without costs or margins.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS (language switch: English, Bahasa Melayu, Chinese, Tamil) |
| Backend | Python, FastAPI, uvicorn, APScheduler |
| Database | PostgreSQL (row-level security); PGlite for tests |
| AI / Compute | RunPod GPU (vLLM, Qwen2.5-VL-7B-Instruct); ILMU API (`ilmu-mini-v3.3`, `ilmu-asr-v4.2`); Tesseract OCR (PaddleOCR optional) |
| Channels | Telegram Bot API (demo bot live), WhatsApp Business Cloud API (built, not connected) |
| Email | Mailtrap API (verification, reset, invites, quotes, licences; sandbox inbox while testing) |
| Documents | reportlab + uharfbuzz (quote and report PDFs, Tamil shaping), openpyxl (XLSX), pypdf, Pillow |
| Licence | Ed25519-signed keys (`cryptography`), verified in the app; signing in the browser (WebCrypto) |
| Payments | Billplz: LARIS plans (own billing engine: bills, reminders, overdue, read-only, reopened on payment) and customer deposits through each business's own Billplz account. Stripe is paused behind `STRIPE_ENABLED=1` |
| Hosting | Docker Compose on a Raspberry Pi; Replit configuration is also kept |

The full model and library list with licences is in `submission/SDC2026_SparkSurge_TechDeclaration.pdf` and `docs/tech-and-tools-declaration.md`.

## Project Structure

```
.
├── src/                  # FastAPI app, pricing, pipeline, ILMU, vision, channels
├── web/                  # React + Vite frontend
├── db/                   # Schema, 32 numbered migrations, roles, synthetic seed
├── config/templates/     # Trade templates (YAML)
├── config/crossborder_rules.yaml  # Import rule cards (12, all marked to verify)
├── desktop/              # Native Rust desktop client
├── .github/workflows/    # CI and desktop build
├── scripts/              # Channel setup, licence tools, checks
├── tests/                # pytest suite and PGlite schema/role checks
├── docs/                 # PRD, user manual, deployment, API contract, roles, licensing, privacy runbook, backups, cross-border and every-user plans and reports, build log
├── knowledge/            # Research notes, sources, decisions
├── submission/           # Submission PDFs (Preliminary, Final report, Final tech declaration, Replit and RunPod proof of use)
├── .replit, replit.nix, run.sh   # Replit run and deploy configuration
├── .env.example          # Environment variable names (no values)
├── requirements.txt
├── LICENSE
└── README.md
```

## Architecture

```
Customer / staff (Telegram or WhatsApp)
        │  text · voice note · photo · document
        ▼
Replit  FastAPI webhooks ──► ILMU (speech-to-text, item extraction)
        │                └─► RunPod vLLM (catalog photos) + Tesseract
        ▼
Rules engine + PostgreSQL cost book  ──► draft quote
        ▼
Owner approves in the web app ──► quote sent to chat, tracked, exported
```

Core rule: AI output never sets a price. `src/pricing.py` rejects price-like keys from extraction.

Every tenant table has row-level security. It holds only when the app connects as the `laris_app` role; the app refuses to start on a Replit deployment otherwise unless `ALLOW_RLS_BYPASS=1`.

## How to Run

### Option 1: Run on Replit

1. Import this repository into Replit.
2. Open **Secrets** and add the variables from `.env.example`. The minimum is `DATABASE_URL`, `BOOTSTRAP_OWNER_USERNAME` and `BOOTSTRAP_OWNER_PASSWORD`. For Telegram add `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` and `TELEGRAM_TENANT_ID`, or set `SECRET_KEY`, `APP_PUBLIC_URL` and the helper bot variables to connect bots from the Channels page. For email add the `MAILTRAP_*` variables. For catalog photos add `RUNPOD_API_KEY` and `RUNPOD_VISION_URL`.
3. Click **Run**. `.replit` starts `run.sh`, which installs dependencies, builds the web app, prepares the database and starts the server on port 5000.

Full Replit, webhook and licence setup: `docs/deploy.md`.

### Option 2: Run locally

```bash
git clone https://github.com/lkaixian/laris.git && cd laris
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
export DATABASE_URL=postgresql://localhost/laris        # a PostgreSQL 16 database
cd web && npm ci && npm run build && cd ..
uvicorn src.app:app --port 8000
```

The app reads environment variables directly and does not load `.env`. Leave API keys unset for offline work.

### Optional settings

| Setting | Effect |
|---|---|
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | Turn on web push alerts. |
| `BACKUP_REMOTE` and `BACKUP_AGE_RECIPIENT` (or a GPG or key-file option) | Send an encrypted copy of each backup off the machine. Steps are in [`docs/backups.md`](docs/backups.md). |
| `JSSEZ_CROSSBORDER_GUIDE=1`, `JSSEZ_CROSSBORDER_SHIPPING=1` | Show the cross-border guide and the shipping directory. Both are off by default. |

All names are in `.env.example`. Secrets come only from environment variables.

### Update or restore a Docker Compose install (for example the Raspberry Pi)

```bash
./scripts/deploy.sh                          # back up, git pull, docker compose up -d --build, wait for /ready
./scripts/restore.sh --list                  # saved dumps
./scripts/restore.sh backups/laris-<time>.sql.gz   # replace the data with a dump (saves the current data first, asks you to type "restore")
```

Details and what to do if the app does not come up are in [docs/deploy.md](docs/deploy.md).

### Run Tests

```bash
python -m pytest -q
npm ci && node tests/schema_check.mjs && node tests/db_check.mjs && node tests/roles_check.mjs
```

The backend suite has about 1,800 tests (1,834 passed, 2 skipped at the last full run; 38 web unit tests run by `npm test`). GitHub Actions runs them on every push as parallel jobs: the backend tests in four file groups (a-c, d-l, m-r, s-z) on PGlite, the same four groups again against a real Postgres 16 service (`backend-pg`), a `checks` job (schema, db and roles checks, pip-audit) and the web build. Each group has its own runner, so no single process holds every test (one run of all of them was killed for memory). The web job runs on Node 24 (it runs the TypeScript unit tests); the backend jobs stay on Node 20. The last full run was green apart from a GitGuardian scan that flags public RFC 8291 test vectors in the web push tests (false positive).

## Challenges & Learnings

- A vLLM template sized for a 48 GB GPU ran out of memory on a 24 GB card; lowering the context length or moving to a larger GPU fixed it.
- The vision model only reports a price when OCR also finds the same digits, so many catalog items arrive without prices and need an owner to fill them in.
- Telegram, licence and database settings differ between the Replit workspace and the deployment, which cost time to debug.
- Honest limits:
  - Stock is a count the owner keys in; sales and jobs do not lower it, so it is only as fresh as the last edit. Items without a count still say "listed", not "in stock". Catalog quotes are priced by tier but still wait for the owner to confirm; quantity tiers do not convert units (a tier "from 10" means 10 of whatever unit the customer asks in).
  - WhatsApp is untested against Meta.
  - Telegram bot connection from the dashboard, one-tap bot creation, reactions and typing indicators have only been tested against fakes, not the real Telegram API.
  - ILMU speech and extraction are not validated on real Manglish audio; the accuracy tools exist (`docs/eval-manglish.md`) but have not been run live. Accuracy: [REAL DATA needed].
  - Raw-material enquiries (for example "skru m4") are matched to the template's item list and priced as cost plus the template's resale markup (`resale_markup_pct`, a sample number), but only when that material has a current supplier cost; otherwise the customer is told to wait. Tested with a fake model, not live ILMU, and the aliases come from the trade template, not the owner's own cost book.
  - OCR accuracy on real receipts is unmeasured. Minutes saved per quote and margin protected: [REAL DATA needed], nobody has timed a manual quote yet.
  - All data is synthetic. Single-process deployment with no failover; some rate limits and the 15-minute catalog memory are per process.
  - Row-level security and the database roles have not been tried on Replit's own Postgres, only on PGlite.
  - Emails, the command palette, the guided tour and the customer accept page have not been checked in real mail clients, browsers or phones. Malay, Chinese and Tamil text is not reviewed by native speakers.
  - Every page, the help articles, the palette and the sign-in flows are in English, Malay, Chinese and Tamil (row 192). Server messages, AI answers, customer data and the customer quote preview stay English.
  - The AI guide has not been checked against a live model, and neither have the Assistant's proposed actions (move a job, skip a follow-up); they were tested with a mocked model and keyword fallback only.
  - Age colour bands are fixed (0 to 1, 2 to 3, 4 to 7, 8 or more days) and not set per business. The floating Ask panel, the activity log download and the New job form have been checked in mock mode at 1440px and 360px, not with a screen reader or on a real phone.
  - PDPA: the tools above exist, but the legal wording is not reviewed by a lawyer, the 72 hour and 7 day deadlines come from law-firm summaries and are not verified at pdp.gov.my, and no data protection officer is named. Do not use real customer data until `docs/privacy-and-breach-runbook.md` is completed.
  - The e-signature is simulated, not a legally binding signature. The licence is a deterrent, not copy protection.

## Future Improvements

- [ ] Connect WhatsApp through Meta and verify the webhook
- [x] Per-size prices and quantity tiers on catalog items (row 150)
- [ ] Time real owners on manual versus LARIS quotes to measure minutes saved
- [x] Stock levels so availability replies can say "in stock" (row 150)
- [x] Match raw-material enquiries (row 208)
- [ ] Run the Manglish accuracy tools with a live ILMU key
- [ ] Lawyer review of the privacy wording and DPO appointment
- [ ] Customs-agent confirmation of the cross-border rule cards, then turn the flags on
- [ ] Set `VAPID_*` and `BACKUP_*` on the deployment and run one restore drill there

Owners, prerequisites and done-when for each item are in `docs/teammate-handoff.md`, Section 7.

## Team

| Name | Role | GitHub |
|---|---|---|
| Larm Kai Xian | Team Leader, Full-stack developer | [@lkaixian](https://github.com/lkaixian) |
| Kevinraj Gaunder a/l Selvaraju | Researcher / Tester | - |
| Teoh Yeong Boon | Store and quotation dataset synthesizer | - |
| Muhammad Aqil bin Abdul Malik | Deck designer / Tester | - |
| Kishen Naidu | Team member | - |

## History

LARIS began as team SPARK SURGE's entry to SDC 2026 (Domain 2, SDG 8 target 8.3, Universiti Tun Hussein Onn Malaysia). It was first hosted on Replit, with catalog photos read on a RunPod GPU (`Qwen/Qwen2.5-VL-7B-Instruct` with vLLM).

- [Slide deck (PDF)](submission/SDC2026_SparkSurge_SlideDeck.pdf) · [PPTX](submission/SDC2026_SparkSurge_SlideDeck.pptx) · [Final report](submission/SDC2026_SparkSurge_Final.pdf) · [Tech declaration](submission/SDC2026_SparkSurge_Final_TechDeclaration.pdf)
- [Demo video](https://youtu.be/JVA05hTM_HU) · [backup](https://youtu.be/gE6c4qGsy24)
- [Replit proof of use](submission/SDC2026_SparkSurge_REPLIT_PROOF_OF_USE.pdf) · [RunPod proof of use](submission/SDC2026_SparkSurge_RUNPOD_PROOF_OF_USE.pdf)

## License

This project is licensed under the Apache License 2.0. See [LICENSE](LICENSE).
