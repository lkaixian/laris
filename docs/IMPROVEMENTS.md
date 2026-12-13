# Improvement backlog (security, reliability, UX)

From three read-only audits on 2026-12-11. Static reading only; verify each item before fixing. No critical finding, no cross-tenant read or auth bypass found.

## Security and auth
- [x] HIGH: `TRUST_PROXY` must be set behind the tunnel (set in the Pi `.env`); port 5000 bound to localhost
- [x] `*.pem`/`*.key` kept out of the image
- [x] Cap concurrent scrypt runs (`src/auth.py`) so parallel logins cannot exhaust memory
- [x] Webhook delivery: stream, check status only, never read the body (`src/outbound.py`)
- [x] `SIGNUP_DEV_ECHO` must be ignored when `APP_PUBLIC_URL` is set (`src/api/signup.py`)
- [x] `SIGNUP_OFF=1` switch for public signup
- [x] Mask calendar feed tokens in the access log (`src/logsetup.py`)
- [x] Re-check login throttle after hashing; key the lock on username plus IP with an account ceiling
- [x] Apply the IP allowlist to API and MCP keys
- [x] Staff without "See costs" can read unit prices on inbound documents under review (`src/api/routes.py`)
- [x] Only the owner can unblock a blocked supplier (`src/api/suppliers.py`)
- [x] Formula guard on quotation CSV/XLSX exports (`src/quote_doc.py`) Not a defect: `_sheet` already passes every text cell through `safe()` (tests/test_quotes.py)
- [x] Container hardening: `cap_drop`, `no-new-privileges`, pin `cloudflared`

## Reliability and performance
- [x] Backup: write under a temporary name, then rename
- [x] Backup: delete old dumps (local and remote, newest 7 always kept) and copy off the Pi, encrypted (built: docs/backups.md; the owner still creates the bucket and key)
- [x] Monthly restore drill from the off-site copy, shown on `/status` (`scripts/restore_drill.sh`; the first drill is the owner's step)
- [x] Working restore instructions, rehearsed once (scratch database on the Pi, 76 tables)
- [x] Log rotation, app healthcheck, `init` for the backup loop
- [x] Memory limits (check the Pi has the memory cgroup) Limits set; still to check on the Pi that `docker info` shows no "No memory limit support" warning
- [x] Scheduler failure or hang must show on `/status`
- [x] OCR concurrency limit; `lock_timeout` and `statement_timeout`
- [x] No SPA fallback for `assets/`; cache headers
- [x] CI on Python 3.13 / Node 24; drop the duplicate PGlite matrix
- [x] Indexes on `messages` and `followups`
- [ ] External uptime monitor on `/ready` (needs an account: owner)

## UX, UI and accessibility
- [x] Lazy-load route views, Help and Guide
- [x] Confirm before removing permits, quick replies, price tiers; replace `window.confirm`
- [x] zh and ta for the first-run card and tour; translate English-only aria-labels
- [x] Plain nav labels (Schedule/Tracker, Contacts/Customers, jargon)
- [ ] 44 px touch targets; first-run card height on phones
- [ ] Click-through of every new screen in a browser
