# LARIS Community (draft, 2026-12-31)

The same LARIS as Enterprise, on the customer's own computer, with the plan their account already has. Not built yet; planned for after the first pilot shops. The page is `#/community` (`web/src/Community.tsx`) on the branch `community-draft`; nothing links to it.

How the program could look on Windows: `Community-Preview.cmd` (also with `-Plan free`, `-Plan pro` or `-Setup`). It opens the real Enterprise window in blue with sample data, and adds the page Your plan. It installs and changes nothing.

## Decided by the owner

- Free to use, not open source. Enterprise keeps its name; this is not a new name for it.
- All four website plans, Pro too. The plan's limits hold wherever LARIS runs, and are counted once per account.
- The same software and the same updates for both.
- A web address from us: yes. AI control of the server: yes. Fully offline: no. Company sign-in (OIDC): no.
- Help with LARIS itself follows the plan (Pro first). Help with the computer, Windows, Docker and network comes from the community; with Enterprise, from our team.
- Free is smaller: one page in an uploaded shop website (built, `site_pages` in `src/license.py`) and one encrypted backup copy online.
- A Community shop takes one of the 16/16/4/4 places: it starts with a LARIS Cloud account, and the account holds the place. One account is one place, also when it moves to its own computer or back. `src/slots.py` already counts this way.
- Blue. The look of the Windows program in the preview is approved (2026-12-31), with the full menu as in Enterprise.

## To build, in this order

1. **A key for every account.** Free has none today. The website makes one when the owner asks for it, for one installation, and it is renewed online.
2. **Own servers take website plans.** `_activate` in `src/api/license_routes.py` and `_keys` in `src/api/installer.py` refuse them today.
3. **One count per account.** `src/api/cloud.py` counts AI messages and photo reads per licence number; the website counts per business (`src/ai_quota.py`). Both must read the same sum. Voice notes count as AI messages in the cloud today and need their minutes.
4. **No offline key** for these plans: the licence service stays on, with the same 14 days of grace.
5. **One backup copy for Free** in LARIS Cloud. The new copy must have arrived whole before the old one goes, as `enterprise/backups.py` already does when the room is full.
6. **Moving** from the website to an own server and back, with the records.
7. **A place for the community**: a Telegram group or GitHub Discussions, with rules and someone who looks after it.

## Still open

- Some companies will take Pro here instead of Enterprise. Accepted for now.
- The terms need a part for this edition, and a lawyer's look.
