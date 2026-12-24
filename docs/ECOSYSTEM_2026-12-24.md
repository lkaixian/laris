# One environment: website, desktop app, Android app (2026-12-24)

What a person notices when they move between the three, what was measured, what was changed and what waits. Row numbers are those of `BUILD_LOG.md`.

## Who does what

| | Website | Desktop app (Windows, Linux) | Android app |
|---|---|---|---|
| Job | Everything, any device | Everyday work at a desk, no browser | Your key, and what needs you now |
| Sign in | Password, passkey, two-step | Password, two-step, Windows keeps the session | Through the website once, then fingerprint |
| Approves sign-ins | No | No | Yes |
| Languages | English, Malay, Chinese, Tamil | English, Malay, Chinese | English, Malay |
| Works with your own server (Enterprise) | Yes | Yes | Yes |

The phone does not copy the website. It shows the same short list as Home and opens the page itself in the browser.

## What broke the feeling of one product

| Found | Now | Row |
|---|---|---|
| The phone could not sign in at all, only approve | Signs in to LARIS cloud or an own server | 614, 615 |
| A language picked in one place was unknown in the others | Kept with the person's account, read by all three | 617 |
| The same screen had two names (Stale costs and Cost changes, Contacts and Address book, My account and Account, AI assistant and AI settings) | One name in English, Malay and Chinese | 618 |
| The phone had its own greens and no logo | The desktop app's colours and the LARIS mark | 615 |
| The list of sessions said "Unknown device" for the desktop app | Says LARIS desktop app, or LARIS with the phone's model | 614 |
| Two help pages (Help Center and Support) | One Support page | 607 |
| Server pages (status, downloads) used another typeface than the website | One typeface | 613 |
| Removing a phone in the app left it on the account | Removed on both, and refused when it would lock you out | 614, 615 |

## Speed, measured on one PC with the sample business

These are not numbers from the live server.

| | Before | After | Row |
|---|---|---|---|
| Own details (`/me`), middle of many calls | 30.8 ms | 8.4 ms | 612 |
| Jobs list | 28.2 ms | 8.3 ms | 612 |
| Search | 32.4 ms | 16.5 ms | 612 |
| Customer opens a shop, unpacked | 1303 KB | 557 KB | 613 |
| Sign-in page | 1437 KB | 1070 KB | 613 |
| Home | 1668 KB | 1300 KB | 613 |
| First page | 2485 KB | 1663 KB | 613 |
| Writes for one phone app left open for an hour | about 1200 | 60 | 614 |

## Safety added on the way

- The phone stores no password and no long-lived pass. Each sign-in is signed by a key in the phone's secure hardware store, which needs the fingerprint or screen lock, and each request works once (614).
- The code that connects a phone works for two minutes, once, and only for that phone's own key (614).
- Removing a phone ends its sessions at once. A mail goes out when one is added (614).
- Other apps cannot draw over an approval on Android 12 and newer. The list of recent apps shows no figures on Android 13 and newer (615).
- The Android app's packages are checked for known holes on every change and every Monday, as the server, website and desktop already were (616).
- Reused database connections are wiped between two requests, so nothing of one business can stay for the next (612).

## Waiting

- **Live server:** all of this works there after the next update, with migrations 0042 to 0047.
- **Notifications on the phone** while the app is closed: need the Firebase service account key on the server.
- **Official Android build:** needs the owner's signing key (`mobile/make-key.ps1`).
- **Tamil** on the desktop (its text engine cannot shape it) and Chinese and Tamil on the phone.
- **Light, dark and glass** stay per device on purpose: a phone at night and a shop counter by day want different ones.
- **Phones and sessions** are two lists under Account: a phone is a key that stays, a session ends by itself.
