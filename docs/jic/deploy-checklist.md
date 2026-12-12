# JIC deploy checklist

Steps only the owner can do, in order. Run them on the server (the Raspberry Pi), in the LARIS folder.

## 1. Update the server
The live site was behind the repository on 12 Dec 2026 (its public pages still had the old dark styles).

```sh
git checkout master && ./scripts/deploy.sh   # takes a database dump, pulls, rebuilds, waits for /ready
git log -1 --oneline                         # must match the newest commit on master
```

Merge `laris-2.0-upgrade` into `master` first (pull request on GitHub).

## 2. Change the demo password
The README published the password of a demo account until 12 Dec 2026, and it stays in git history.
Sign in as that account and change the password, or delete the account. Treat the old password as public everywhere it was used.

## 3. Ask LARIS logged every call as Failed
Cause: the model call failed, so the Assistant answered from keywords. The code does this on purpose; the fix is configuration.

1. In `.env`, set `ILMU_API_KEY` to a working key (and `ILMU_BASE_URL` only if ILMU gave you another address), then `docker compose up -d`.
2. Ask one question, then read the reason: `docker compose logs app | grep -i "model unavailable"`.
   `ILMU_API_KEY is not set` = no key. `ILMU 401` or `403` = wrong or expired key. `ILMU 429` = out of quota. `ILMU request failed` = the server cannot reach ILMU.
3. Settings, AI settings: review and save them.

## 4. Enquiries and channel panels stayed on "Loading..."
Not reproduced on 12 Dec 2026: on a local copy of the same code, `/api/inbox`, `/api/settings/channels` and `/api/settings/telegram` each answered in under 60 ms.
After updating, open `#/inbox` and wait 70 seconds. The page must then show the list or an error with a reference.
If it is still loading, send the output of `docker compose logs app --since 5m` and the browser's Network tab for `/api/inbox`.

## 5. System status warnings
| Warning | Fix |
|---|---|
| No owner email | Add an email to the owner account |
| No data protection contact | Settings, Privacy and data: enter the contact; also set `PRIVACY_EMAIL` in `.env` |
| Helper bot not configured | Needs a second Telegram bot token from BotFather (optional for the video) |
| AI settings not reviewed | Settings, AI settings: read and save |

## 6. Before recording the video
1. `.env` needs `APP_PUBLIC_URL=https://laris.larmkx.com`. Without it the customer accept link cannot be made.
2. In a business whose name starts with "SAMPLE" and ends "(synthetic)", press "Load Johor demo".
3. Walk the path in `docs/jic/screens/` order: readiness, buyer profile link, SGD quote, approval, accept link, accepted, invoice, ESG export.
