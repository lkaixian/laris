# JS-SEZ 2.0 plan (Phase 0 reality check, branch jssez-2 from laris-2.0-upgrade @ 1b5d14d)

Master (eafd4e6) does NOT hold the work below; `laris-2.0-upgrade` does. Grep shows what already exists, so these are EXTEND, not build:

| Mission item | State on laris-2.0-upgrade | Left to do |
|---|---|---|
| P1 validate_tin, tin_checks, verify endpoints, 24h cache, masking | Built (migration 0017, src/api/gov.py). Mock-tested only | Result names (spec: ok/not_found/invalid/error; built: valid/not_found/invalid_input): keep built names, error = raised 4xx/5xx, never stored |
| P1 readiness_snapshots, weekly job, Save now, history chart, "since you started" | Built (0015, src/snapshots.py) | Add chain_pct column; none else |
| P1 readiness: e-invoice needs LHDN, 180 days | Built | none |
| P1 "esg" readiness check (>=3 of 12 months electricity AND waste log) | Missing | Build (changes score maths: 9 to 10 checks, tests/demo score move) |
| P2 chat check /ready /siap | Built (0014, src/api/chat_check.py), 10 questions, summary w/ suppression at <5? (check) | Add district question + <5 suppression if absent; "documents buyers ask for" wording |
| P4 partner, cohorts, consent, aggregates, PDF | Built (0016, src/api/cohorts.py, partner.py, cohort_pdf.py) | Verify suppression is <3, named/anonymous, adversarial partner test list |
| P3 SEDG mapping, GEF suggestion (D-number), financing pack PDF, funding schemes card | Missing | Build |
| P5 opportunity board | Missing | Build (biggest: public form, email verify, matching, alerts, quote draft, manage link, moderation) |
| Feature flags JSSEZ_* (404 when off) | Missing for all modules | Add for all five |
| Demo data: 10 SMEs, 12 weeks, chat checks, cohort, 2 opportunities | Partly (synthetic Johor cohort) | Extend |

## Order of real work
A. Flags + ESG check + SEDG + GEF suggestion (P3a, P1 esg) -> gate
B. Financing pack + schemes card (P3b) -> gate
C. Opportunity board (P5) -> gate
D. Gap-fill/audit of P1/P2/P4 (items above) -> gate

## Conflicts needing the owner (see chat)
1. "Never push" vs standing "always push to laris 2.0".
2. Branch `jssez-2` vs standing "use laris 2.0 branch".
3. Mandatory reviewer subagent after every phase (cost).

## Outcome (final)
Built: A (switches, ESG check, SEDG, factor), B (financing pack), C (opportunity board). Phases 1, 2 and 4 already existed (chat check, TIN verify, cohort). Stopped on purpose: extra demo-data seeding for opportunities (the video posts one live), a Telegram alert for owners who did not link the bot, a buyer-profile auto-attach, CAPTCHA.
