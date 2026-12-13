# Every-user reliability and reach pack: plan

Branch `every-user` (from master ddf5abc). One commit per item, no push, no deploy. Findings below come from two read-only reads of the code; nothing here is guessed from memory.

## Facts that shape the work
- Backups: `scripts/backup.sh` (dump, `.part`, rename, 90-day delete hardcoded). Scheduled by the `backup` compose service (`postgres:16` image, once a day, hourly retry), writing to `./backups` on the same disk. The app mounts `./backups` read-only. No rclone, aws, age or shellcheck in any image. That container only has `DATABASE_URL`.
- `/status` already has a "Backups" row. It reads the folder (`health.backup_stale`, newest `*.sql.gz` older than 36 h), not a table. The owner "System status" list has no backups row.
- Scheduler keeps one global `last_run` and `started_at`. Both leak between tests (Item 1).
- Notifications today are polling only (briefing to Telegram, reminders by email). There is no event hook for enquiry, quote accepted or payment. Counts only, never costs.
- `sw.js` is an offline shell with a strict "no business data" rule guarded by `sw.test.ts`. No push code exists. `cryptography` is installed. No `pywebpush`.
- Contacts are the `parties` table (unique tenant, role, name; `phone`, `email`). There is no shared phone normaliser. Export uses `safe()`. XLSX is read by `src/tabular.py`. The price-list preview does column matching in the browser and returns the first 201 rows.
- Recipes' `ask` mechanism works end to end (`pipeline.missing_info`, one question, 24 h merge). No shipped template sets `ask`. Templates are read live from YAML for every business.
- Next free migration on master is 0023. The Supplier Passport (separate branch) also takes 0023, so this pack uses 0024 and up to avoid a clash.

## Item 1: health test (root cause)
Cause (to confirm by running): `scheduler.last_run["ok"]` and `scheduler.started_at` are process-wide and earlier tests (`run_once`, `lifespan`) leave them set, so `scheduler_failing` fires when the test expects it absent. Fix the leak at the source: a fixture that resets `last_run` and `started_at` around every test (autouse, in conftest/support), plus the test sets both explicitly. No product code change unless the run proves otherwise. Report it as test isolation.

## Item 2: off-site encrypted backups and restore proof
- `backup.sh`: keep temp-then-rename. After the dump: encrypt (age, then gpg, then `openssl enc -aes-256-cbc -pbkdf2` with `BACKUP_KEY_FILE`; refuse to run with none of them when `BACKUP_REMOTE` is set; key never echoed). Upload with rclone or aws CLI when `BACKUP_REMOTE` is set; say plainly which is missing. Retention split: `BACKUP_KEEP_LOCAL_DAYS` (default 90) and `BACKUP_KEEP_REMOTE_DAYS`, always keep the newest 7. Stale `.part` files are cleaned separately.
- Record each run as `backups/.last-run.json` (local, encrypted, remote ok; size; seconds; time; error text without secrets). Written with temp-then-rename.
- Container: the stock `postgres:16` image has none of the upload tools. Add a tiny `scripts/backup.Dockerfile` (postgres:16 plus rclone and age from apt) and point the compose `backup` service at it, passing the new env vars. No new Python dependency.
- Status: new `health.backup_state()` reads the JSON and returns ok / amber / red: remote not set up -> amber "Backups stay on this machine only"; last remote copy older than 26 h -> amber; last run failed -> red. `/status` Backups row and owner System status both use it, with fix steps. Falls back to today's folder check when no JSON exists yet.
- `scripts/restore_drill.sh` monthly: fetch newest remote copy, decrypt, restore into a scratch database, compare table count and a few row counts, drop it, write `backups/.last-drill.json`. The status page shows the age of the last drill (amber after 40 days).
- Tests: every state of `backup_state` (pure function over a dict and a clock); `bash -n` on the scripts, shellcheck when present; a retention test that runs the script's prune on a temp folder (newest 7 are never deleted). Docs: `docs/backups.md` runbook, IMPROVEMENTS ticked.
- Reviewer subagent (security and data loss) before the commit.

## Item 3: web push
- `src/webpush.py` with `cryptography` only: VAPID ES256 JWT, RFC 8291 aes128gcm payload encryption, send over httpx. Unit test against the RFC 8291 section 5 vectors. `scripts/gen_vapid.py` prints the keys.
- Migration `0024_push.sql`: `push_subscriptions` (tenant_id, user_id, endpoint unique, p256dh, auth, user_agent label, created_at, last_ok_at), RLS forced.
- API: `GET /api/push/key`, `POST /api/push/subscribe`, `DELETE /api/push/subscribe`, `POST /api/push/test`. Off (404 on subscribe, UI hidden) when the VAPID env is unset.
- Sender `push.notify(conn, tenant, event, ...)` called from the same moments the owner cares about: new enquiry (`webhooks._handle`, `inbox._store`), quote accepted/declined (`accept`), payment (`chain`), deposit (`deposits`). Text has no price, no phone number. Role rule: only owners and users with the relevant permission; payment events say "Payment received" with no amount for anyone without `view_revenue`. Quiet hours do not exist, so I add `users`-level none; instead respect the existing 8:00 to 22:00 floor used by `send_owner_report` for non-urgent events and always send enquiries during 8:00 to 22:00 only (decision D-number).
- Failures never break the request: sends run after commit in a try/except that logs a masked endpoint. 404 or 410 deletes the row.
- `sw.js`: add `push` and `notificationclick` only. `sw.test.ts` extended to prove no caching was added. Settings: a card in the `channels` tab (enable on this device, Send test, iPhone hint when iOS and not standalone). Shared strings in all four languages.

## Item 4: import customers
- `src/contact_import.py`: parse CSV/XLSX (via `tabular`), vCard (stdlib text parser, several TEL lines kept). Phone normaliser to `+60...` (strip spaces, dashes, brackets; leading 0 to +60; 60 to +60; leave non-Malaysian numbers with their own `+`). Header matching for English and Malay ("Nama", "No. Telefon", "Emel", "Alamat", "Syarikat").
- `POST /api/import/contacts/preview`: 5 MB, 5,000 rows, rejects binary garbage; returns mapped rows, per-row problems, duplicate groups (phone or email against existing parties and inside the file). `POST /api/import/contacts`: one transaction, owner's choice per duplicate (skip / update / add), writes a batch record, audits, returns counts. `POST /api/import/contacts/{batch}/undo` within 24 h deletes only rows that batch created (updates are restored from the stored before-values).
- Migration `0025_contact_imports.sql`: `contact_imports` (tenant_id, id, created_by, created_at, counts, created_ids uuid[], updated_before jsonb), RLS forced.
- Web: a screen modelled on the price-list import (column select, duplicate choices, result, Undo button). Export keeps `safe()`; a test imports `=cmd|...` and checks the export neutralises it.
- Tests: messy Malay CSV, vCard with several numbers, duplicates (three choices), undo, 5,001 rows, binary file, staff permission, cross-tenant adversarial test (import in A is invisible and un-undoable from B).
- Reviewer subagent before the commit.

## Item 5: missing-details questions by default
Add short `ask` lists to the templates where the price truly depends on a detail (quantity, size, delivery date, material). No migration: templates are read live, so this would also change existing businesses. To keep "existing businesses unchanged" a flag is needed: `ask` entries get `default_on: true` and are honoured only when `tenants.ask_defaults` is true. New tenants get it true at creation (`db.create_tenant`); existing rows keep false (column default false in migration `0026_ask_defaults.sql`). The setup checklist gets one line. Tests: missing quantity triggers one question, present quantity none, existing tenant unchanged.

## Item 6: onboarding funnel
- Milestones derived from existing tables (user created, first price rule via a new `price_rules_set_at`, first enquiry, quote, approval, invoice, payment). Only the price-rule time and signup time need new columns/table (`0026`): `onboarding_milestones` is avoided; use `tenants.price_rules_first_at` set in the existing price-rules write path. Invoice table to be confirmed in the code before building.
- Platform admin screen reusing the `_admin` check (`LICENSE_ISSUER_EMAIL` owner), aggregates only, groups under 5 shown as "<5", no names. Owner Home gets one line "Next: ..." from the same derivation.
- Tests: derivation from seeded data, small-group suppression, non-admin gets 404.

## Order and gates
1 -> 6 in order. Each commit: full pytest (one run at a time), `cd web && npm test && npm run build`, `node tests/schema_check.mjs`, `db_check.mjs`, `roles_check.mjs`. Items 2 and 4 get a fresh reviewer subagent first. New decisions go in DECISIONS.md as new D-numbers. Final report lists per item what was built, test counts before and after, reviewer findings, and the HUMAN list.

## Open choices I am making (tell me if wrong)
- Migrations start at 0024 because 0023 belongs to the Supplier Passport.
- Quiet hours: none exist, so I reuse the 8:00 to 22:00 window rather than add a setting.
- `ask` lists are gated by a per-business flag (needed to leave existing businesses unchanged).
