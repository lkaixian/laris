# JIC video script (3:00, English only)

Record **after** `deploy-checklist.md` is done, on https://laris.larmkx.com, in light mode, with "Load Johor demo" loaded. All data is synthetic. `screens/` shows each screen as it looked on a local build.

Before recording: make the buyer profile link and the SGD accept link, and keep each open in its own tab. Never show a password, key or the link address bar.

| Time | Screen | Do | Say |
|---|---|---|---|
| 0:00-0:10 | Home page (`#/welcome`) | Slow scroll of the hero | "Johor is building data centres, factories and logistics hubs. Singapore firms and multinationals there need local suppliers." |
| 0:10-0:25 | JS-SEZ readiness (`#/readiness`) | Show the check names | "A buyer wants a quote in Singapore dollars, correct tax documents, proof you deliver on time and basic ESG data. A small firm quoting from chat has none of that in one place. This is LARIS." |
| 0:25-0:38 | Readiness | Score, then scroll the checks | "Ten checks against the business's own records. Fixed rules, not AI, decide each one, and each says what to do next." |
| 0:38-0:52 | Phone, Telegram chat with the LARIS bot (`/ready`) | Send `/ready`, tap **Yes** on three questions and **Not sure** on one, skip the district, show the score and three gaps | "Most small firms will never sign up to a web app first. So the same check runs inside Telegram, no account: ten questions, a score, three things to fix first." |
| 0:52-1:05 | Government page (`#/government`) | Show the TIN check (mock) and the SST worksheet | "The tax number is checked with LHDN, not self-declared. Here it is a mock: the real check needs the business's own LHDN sandbox credentials." |
| 1:05-1:15 | Buyer profile tab | Scroll the profile | "The owner sends a buyer one link: registration, currencies, quote speed and on-time delivery, from real jobs." |
| 1:15-1:28 | `DEMO-QT-SGD` quote | Show the preview | "Quoting in Singapore dollars: the owner types the rate, the ringgit amount stays the legal one. AI never sets a price." |
| 1:28-1:36 | `DEMO-QT-MYR` draft | Press **Approve quote** | "Nothing goes out until the owner approves it." |
| 1:36-1:50 | Customer accept tab | Type "Synthetic Buyer", tick, **Accept quotation** | "The customer opens a link, sees the price and the rate, and accepts. This signature is a simulation, and the page says so." |
| 1:50-1:58 | Order page | Show proforma and invoice | "The job runs on to delivery and an invoice carrying both currencies." |
| 1:58-2:08 | Readiness, ESG card | Press **PDF** | "Electricity, materials and waste become a starter ESG report. Carbon figures are marked as estimates." |
| 2:08-2:20 | Government page, financing pack | Press **Download the pack** | "For a bank: twelve months of sales, receivables, on-time delivery and the readiness trend, in one PDF. Funding schemes are listed for information only. We do not say you qualify." |
| 2:20-2:38 | Buyer page (`#/opportunities/new`), then the owner's Opportunities page | Post "Cable trays for a Kulai data centre"; show the owner's list, press **Quote this** | "A buyer posts a need once. Businesses that opted in, in that category, are told. The buyer's email stays hidden until the business sends a quote." |
| 2:38-2:52 | Partner view (`#/partner`), synthetic cohort | Show the group chart | "A programme partner sees group figures only, never prices or customers. Ten Johor SMEs, twelve weeks, one dashboard." |
| 2:52-3:00 | Home, signed in | Hold | "LARIS: ready to quote, ready to deliver, ready for JS-SEZ." |

Notes
- The 90-second demo is 0:25 to 1:58.
- Total is exactly 3:00. If the cut is tight, drop the Order page shot (8 seconds) first.
- "An invoice carrying both currencies": before recording, download the invoice PDF and check the SGD line is there.
- The chat check shot is in English (`/ready`); `/siap` runs the same check in Malay. It needs no ILMU key (fixed rules, no model). Record it on a phone with screen recording, from a Telegram account that is not the owner's, with the bot's privacy notice in the first frame.
- The opportunity board shot needs `JSSEZ_OPPORTUNITIES=1` and a working mail inbox (the buyer confirms by email). On a local demo without email, read the confirm link from the server log or confirm in the database before filming. Say nothing that implies a real buyer.
- The TIN check and every LHDN figure in this video are mock-tested only. Do not describe them as live.
- Deleted from the old script: the pricing page shot and the "forty percent of GDP" line and the "we commit to deploying" line. Add them back only if the team will say them.
