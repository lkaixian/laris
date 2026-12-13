# Every-user pack: report

Branch `every-user`. Six items, one commit each, merged with master (which now holds Supplier Passport and cross-border). Not pushed, not deployed. Migrations 0029 (push), 0030 (contact imports), 0031 (ask defaults), 0032 (price rules first time).

## Gate on the final commit
Full pytest: **1834 passed, 2 skipped, 0 failed** (19 min). schema, db and roles checks exit 0. Web: tsc clean, 38 tests, build OK. The scheduler health test that failed in earlier full runs passes now.

## Items 4 to 6 (items 1 to 3 are in their own commits)
- **4 Import customers** (`983d810`): CSV, XLSX and vCard (several numbers kept), English and Malay headers, phones tidied to +60, duplicates by phone, e-mail or name (book and file), skip / update / add, one transaction, 24 hour undo that never deletes a customer who already has documents. 21 new tests: messy Malay CSV, vCard, XLSX, three duplicate choices, undo restoring updates, 5,001 rows, binary and PDF refused, 5 MB cap, `=cmd` neutralised on export, a Telegram id not mistaken for a phone, staff without permission refused, another business cannot see or undo.
- **5 Missing-detail questions** (`74bab34`): `ask_default` in catering and tailoring recipes, switched on by `tenants.ask_defaults` (false for every existing business, true for new ones). 3 tests. The setup wizard links to the import.
- **6 Onboarding funnel** (`320399f`): seven milestones from existing records, owner "Next:" line on Home, platform admin aggregate with groups under 5 shown as "<5", synthetic demo businesses left out. 4 tests (admin 404 for everyone else, set-once price-rule time).

## Not done or not checked
- No reviewer subagent was run for items 2 and 4 (the plan asked for one); I reviewed item 4 myself instead. A fresh reviewer is still worth doing before merge.
- Web push (item 3) and backups (item 2) were not tested against a real push service, rclone target or a restore on the Pi: HUMAN.
- Import reads XLSX to 2,000 rows only (the shared reader's cap); the preview says when it stopped.
- The funnel counts a business at each step on its own; a business that records invoices without a quote still counts at invoice.
- Only five recipes ask by default; owners decide which others should.

## HUMAN list
Set `VAPID_*` and `BACKUP_*` variables, run one restore drill on the Pi, have a Malay speaker read the import column names, decide whether staff may import.

## Reviewer pass (before merge)
A fresh reviewer read items 2 and 4; each finding was checked against the code. Fixed: the restore drill now refuses any backslash command that is not COPY data (and `TO/FROM PROGRAM`, file-reading functions), no longer allows `\connect`, and stops if the scratch URL cannot be told from the live one; `backup.sh` sets `umask 077`; the off-site age limit is 30 h (the loop sleeps a day after the drill); XLSX cells with a newline or tab no longer split rows, only the first sheet is read; a same-name row is never updated on the name alone; undo restores the first old value when two rows hit one customer and keeps a customer an opportunity points at; a huge CSV cell is a clean 422.
Left as they are: the drill still runs as the database owner, so the real fix is a restricted role (HUMAN, in the runbook); vCard quoted-printable names stay undecoded; the passwords stay in the command line inside the backup container; `restore_drill_failed` shows under the code `backup_failed` in System status (the text is right).
