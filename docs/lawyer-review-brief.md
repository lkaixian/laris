# LARIS: brief for a Malaysian lawyer (PDPA review)

Prepared 2026-10-30 and updated 2026-12-23 by a student team. This is our own research for you to confirm or correct, not legal advice. Every legal point is marked **[P]** (read in an official document) or **[S]** (secondary source only). Where we could not check, we say so and do not guess. All data in the demo is synthetic; no real customer data is held.

## 1. What LARIS is

A quotation tracker for small made-to-order businesses (SMEs). The SME's customers message a Telegram bot (WhatsApp is built but not connected to Meta). Text and voice notes are transcribed and read by AI into draft quotes. Prices come from rules, never from AI, and the owner approves every quote. The owner can also upload supplier price lists and catalog photos.

Facts that change the answer:
- **Our role (our view, please confirm):** processor for each SME's customer and supplier data; controller for its own owner and staff accounts.
- **Size:** far below 20,000 data subjects today. Multi-tenant, one database, row-level security per business.
- **Data held:** names, phone numbers, chat text, voice-note transcripts, product photos, quote history. We do not deliberately collect sensitive or biometric data.
- **Voice notes:** the audio is read into memory, sent to ILMU for transcription and not stored by LARIS (`src/api/webhooks.py:269-276`). Only the transcript is kept. Photos are used for OCR and product matching.
- **AI:** off by default for the optional guide. The owner opts in and the consent version is recorded. Question text is masked for emails, phone numbers and ID numbers before it leaves (`src/api/ai_guide.py:27-41`). The AI notice already says processing may be outside Malaysia and that the owner must tell customers.
- **Breach process:** register, 72-hour and 7-day clocks, in `docs/privacy-and-breach-runbook.md`.

## 2. What we verified (official documents)

| Point | Result | Source |
|---|---|---|
| Start dates | 1 Apr 2025 (definitions, penalties, s.129); 1 Jun 2025 (DPO s.12A, breach s.12B, portability s.43A) **[P]** | Gazette P.U.(B) 522 |
| Breach: tell Commissioner | 72 hours; significant harm **or** more than 1,000 people **[P]** | Circular 2/2025 para 4; Breach Guideline 5-6 |
| Breach: tell people | 7 days after the Commissioner notice; the 1,000 test does not apply **[P]** | Circular 5(2); Guideline 8.2, 9.1 |
| Breach register | 2 years **[P]**, start date inconsistent (see Q6) | Circular 4(7); Guideline 14.1 |
| DPO | Duty covers controllers and processors. Guideline thresholds: more than 20,000 people, or more than 10,000 with sensitive or financial data, or regular and systematic monitoring. Below those, record reasons for not appointing. Register on daftar.pdp.gov.my within 21 days of appointment **[P]** | A1727 s.6; DPO Guideline 4.2-4.5 |
| Processor duty | Processors comply with the Security Principle directly (s.5(1A)); s.12B breach duty is the controller's **[P]** | A1727; Breach Guideline 12.1 |
| Penalties | Principles: RM1,000,000 or 3 years or both. Failing to notify the Commissioner: RM250,000 or 2 years or both. Officer liability s.133 **[P]** | A1727 s.5(2), s.12B(3) |
| Rights | Access and correction 21 days (+14); portability s.43A, completion period not prescribed anywhere we found; no standalone erasure right, only s.10 destruction duty **[P]** | Act 709; A1727 |
| Notice | s.7: 8 content items, Malay and English, separate recorded consent per JPDP Notice Guide **[P]** | Act 709 s.7; JPDP Notice Guide |
| Cross-border | Whitelist removed; s.129 now needs substantially similar law, adequate protection, or an exception (consent, contract, due diligence) **[P]** | A1727; CBPDT Guideline (29 Apr 2025) |

Official English Guidelines (v1.0, 25 Feb 2025): https://www.pdp.gov.my/wp-content/uploads/2025/08/GP_DBN_ENG.pdf and https://www.pdp.gov.my/wp-content/uploads/2025/08/GP_DPO_ENG.pdf. A1727: https://www.pdp.gov.my/wp-content/uploads/2024/11/Act-A1727.pdf. The Circulars are Malay only; the research notes quote the Malay with our English translation.

## 3. Questions we narrowed to

Each has the conservative default we now follow in the repo (changed 2026-10-30) until you say otherwise.

| # | Question | Why it is open | Our default |
|---|---|---|---|
| 1 | Is the 72-hour clock from occurrence or from awareness? | Guideline 6.1 says "selepas berlakunya" (after occurrence); the 6.2 examples run it from being told or confirming. Circular 4(4) says "daripada pelanggaran" | Built: the register counts from the earlier of when it happened and when we detected it |
| 2 | Are the Commissioner's thresholds legally binding, given s.12A is unconditional? | Guideline is issued under s.48(g); neither it nor the Circular says binding or best practice | Treat as binding; record reasons for not appointing a DPO; name a contact anyway |
| 3 | Does a multi-tenant processor count data subjects across all customers? | No aggregation rule in any text | Count across all customers; re-check as users grow |
| 4 | Is a transcribed-and-discarded voice note, or a photo used for OCR, "biometric data"? | No source says either way | Audio is not stored; transcript only; avoid face photos |
| 5 | Is "by continuing to message us you accept this" valid consent for ordinary data? Does s.6(2)(b) cover a customer's own quote request? | JPDP says notice is not a consent vehicle; no chat guidance; Regulations 2013 not readable as text | Built: the notice is shown once, in both languages, and no longer says continuing means agreement; an owner switch holds the first enquiry until the customer replies YES or YA, and records it (off by default) |
| 6 | Register retention: 2 years from the breach (Circular 4(7)) or from the Commissioner notice (Guideline 14.1)? | Texts conflict | Keep from the later of the two |
| 7 | Which s.129 basis covers each overseas vendor (consent after notice naming the recipient class, contract clauses, other)? | See section 4: most vendors process outside Malaysia | Consent in the notice plus vendor DPAs |
| 8 | Which Malaysian record-keeping law lets us keep quotes after a customer says `/forget`, and for how long? | Wording changed from "financial records" to "business records"; no law is cited yet | Keep, and say so plainly |
| 9 | Who answers access, correction, withdrawal and s.43A portability: LARIS or the SME? Is a chat command acceptable as "written notice by electronic means"? | Role and format open | The SME owner decides; our JSON export is relabelled an access answer, not portability |
| 10 | Does Circular 1/2026 (registration of data controllers) apply to LARIS or its SME customers? | Scanned image, not read | None |
| 11 | Penalty for failing to appoint or register a DPO? | No offence subsection found in s.12A | None |

## 4. Where the data goes (vendor facts, each from the vendor's own page; re-check the URL before relying)

The research tool summarised these pages, so treat quotes as pointers. Full table with URLs: `research_notes/Malaysia PDPA lawyer review package/vendor_data_flows.md`.

| Vendor | Gets | Where | Retention and training | Contract |
|---|---|---|---|---|
| ILMU | Voice audio, extraction text, AI questions | Malaysia (its docs say processed and stored in Malaysia) | Nothing stored after the request; not used for training (docs.ilmu.ai) | No DPA, API terms or subprocessor list found |
| Our own server (a Raspberry Pi we run in Malaysia; Replit is no longer used) | Whole app, Postgres and the daily backups | Malaysia | Backups kept 90 days, on that machine only until off-site storage is set up | None needed; who holds the access: [REAL DATA] |
| Cloudflare (tunnel in front of the server) | All web traffic passes through it, IP addresses | Worldwide network; not checked by us | Not checked by us | Not checked by us |
| Billplz (LARIS plans, and deposits to a business that connects its own account; not live yet) | Name, email or phone, amount, what the bill is for; bank or card details typed at Billplz or the bank | Not checked by us | Not checked by us | Not checked by us |
| Stripe (paused; only payment links made earlier) | Card details typed at Stripe, name, amount | Not checked by us | Not checked by us | Not checked by us |
| An AI provider the business chooses itself | The question asked, with emails, phone and ID numbers masked | Depends on the provider | Depends on the provider | Between the business and that provider |
| RunPod (not in use since 2026-12-26: ILMU reads photos now) | Catalog photos (vision) | "throughout the world, including the United States"; we choose data centres | Job results kept 1 to 30 minutes; terms allow aggregated, anonymised use | DPA with SCCs |
| Mailtrap | Emails (invites, notices) | US (AWS, Google) | Email body retention not found | DPA, EU-US DPF |
| Telegram | Chat messages | Not stated for Malaysian users | Telegram calls bots "independent from us" and is controller of its users' data | No DPA for bot developers |
| Meta WhatsApp | Chat (not live) | Country not stated | Up to 30 days | Business Data Processing Terms |

Our own docs are out of date against this: they say ILMU residency and no-training terms are unconfirmed, list Telegram as a processor, omit Mailtrap from the declaration, and say "audio discarded" without noting RunPod's 1 to 30 minute result window. These docs were corrected on 2026-10-30.

## 5. Repo text for you to read

1. Customer notice: `src/api/bot_text.py` (`notice_text`: Malay and English together on every channel, with collection, voluntary supply, 180-day retention, overseas processing, contact and choices).
2. Runbook: `docs/privacy-and-breach-runbook.md` (breach steps, retention 180 and 90 days, erase versus keep).
3. Breach register and clocks: `src/api/privacy.py` (`_view`: 72 hours from the earlier of `occurred_at` and `detected_at`; harm factors from the Guideline); owner screens `web/src/Privacy.tsx`.
4. AI notices (v1 and v2): `src/api/ai_guide.py:27-41`.
5. Retention and erase wording: `web/src/Privacy.tsx` (erase dialogs), `docs/privacy-and-breach-runbook.md`.

## 6. What we do not know

- No consolidated, official, post-amendment English text of Act 709. pdp.gov.my lists an "Act 709 (Reprint) 2026" (published 2026-10-16) but both PDF links return the homepage. We applied A1727 to the 2022 reprint by hand. Please check against the official text.
- The Circulars' effective-date sections are page images we could not read.
- The AI and personal data consultation paper (1/2026) and the 2026 ADM, DPIA and data-protection-by-design papers are drafts; we do not know if any is final.
- The Personal Data Protection Regulations 2013 (consent recording) and the fees regulations could not be read as text.
- Vendor retention and region details are from vendor pages only.

Anything you confirm, please date it: these instruments are still moving.

## 7. Public pages rewritten (2026-12-13)

`/privacy`, `/terms` and `/data-deletion` now come in English and Malay (`?lang=ms`) and were corrected against the code. New for review: the processing terms (we are processor; 48-hour breach notice to the business), no DPO below the thresholds, 90-day backup deletion, the liability cap, and the Malay wording (not checked by a native legal drafter).

New on 2026-12-23: `docs/trial-agreement.md`, one page for the first shops, English and Malay. Please check above all: who can sign while Solventure Technologies is not registered (a team member personally?), clause 5 (roles), clause 10 (RM100 cap for a free service), and whether clause 6 is enough: we can technically open a shop's records, and say so. Also new: LARIS shows a shop's own DuitNow or wallet QR with the order's amount filled in, and a supplier's bank details and QR to the shop. LARIS never receives or moves the money. Does that need anything from Bank Negara Malaysia or PayNet?

New on 2026-12-27, all drafts by the project team: `/terms` rewritten (25 sections, the full text in Malay too), `/terms/enterprise` and `/terms/desktop` (`src/programterms.py`). Sources read as official text: Act 599 reprint [P] https://www.kpdn.gov.my/images/2024/awam/akta/ttpm/Act%20599.pdf and P.U.(A) 449/2024 [P] https://repositori.kpdn.gov.my/bitstream/123456789/5299/1/PERATURAN%20URUSNIAGA%20PERDAGANGAN%20DALAM%20ELEKTRONIK%202024.pdf . Please check above all:

1. Refund rules (terms, section 7): first plan payment and unused bought photo reads within 7 days; a yearly plan less the monthly price of every month begun; paid within 14 days. Do they stand beside s.17 (future services contracts) and Part IIIA (unfair terms) of Act 599? We read "consumer" in s.3 as depending on the kind of service, so a small shop may or may not be one.
2. Limits of liability (terms, sections 18 to 20): 12 months' fees or RM100, with refunds, fraud, death and injury, and what the law forbids left out. Is that enough under s.24D?
3. Must the terms be in the national language, as the Schedule of P.U.(A) 449/2024 says? The press reported on 2025-06-23 that this was paused [S] https://www.malaymail.com/news/malaysia/2025/06/23/e-commerce-malay-language-rule-paused-ministry-to-gather-feedback-from-sellers/181337 . We publish both and say that the version better for the customer applies. No legal translator has checked the Malay.
4. "Solventure Technologies, a project team" is not a registered body. Who is the party to these agreements until it is?
5. LARIS Enterprise: one server for one business, the pause after 14 days without an answer, withdrawing a key, and the promise of a key that works without us if we stop. LARIS Desktop: its source was published under Apache 2.0; the agreement leaves those rights alone.
6. The source code is under Apache 2.0 with several contributors. What must they sign before new versions can be closed?

Still open before charging money: SSM registration; a business phone number and address for the e-commerce disclosure rules (P.U.(A) 449/2024); whether Part IIIA of the Consumer Protection Act reaches these terms; vendor agreements with ILMU and Telegram.
