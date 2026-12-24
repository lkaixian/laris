# LARIS mobile for Android and iPhone: research and plan

2026-12-24, asked by the owner. Nothing here is built yet unless it says so. Replaces section 6 of `DESKTOP_RESEARCH_2026-12-22.md`.

## 1. What the app is for

The web and desktop apps are for desk work. The phone app gets only what a phone does better: **prove it is you, tell you something needs you, capture what is in front of you.** Everything else opens in the browser.

| | Phone app | Web | Desktop |
|---|---|---|---|
| Approve a sign-in | **main place** | shows the number | shows the number |
| Passkey sign-in | yes | yes | through the browser |
| Alert that somebody waits | **main place** | browser push | while open |
| Answer a customer | short replies, approve a draft | full | full |
| Photo of a slip, delivery proof, signature | **main place** | upload | upload |
| Quotes, invoices, reports, prices, settings, storefront | no, opens the browser | yes | yes |

## 2. Sign in: LARIS cloud or your own server

First screen: **LARIS cloud** or **My company's server** (type the address or scan a code shown on the server's Account page). The app checks the address, shows its name, and remembers it. One phone can hold several accounts, each with its own keys.

**The app never asks for the password itself. It opens the server's own sign-in page in the phone's secure browser sheet and gets back a one-time code** (OAuth with PKCE, the method RFC 8252 prescribes for native apps [1]). Reasons:

- **It is the only way passkeys work on a customer's own domain on iPhone.** Apple requires a native app that uses passkeys to list the domain in its signed entitlements [2][3]. We cannot know customers' addresses when we build the app. The browser sheet has no such list of ours to maintain.
- Every method the website has (password, authenticator app, passkey, later Google) works in the app at once, with one set of code.
- The password never passes through our app.

After that the session belongs to a key in the phone's secure hardware, not to a long-lived token that could be copied.

**A company server needs a name and HTTPS** (`--domain`, already in the Enterprise kit). A server that only answers on `127.0.0.1` cannot be reached by a phone, and passkeys belong to a domain name. The app must say this in plain words.

*To prove first on real phones: a passkey inside the browser sheet on an iPhone, for a domain that is not ours. Apple's page on that sheet does not state it; several projects report that it works [4][5]. If it fails, the full Safari app is the fallback.*

## 3. Two-step sign-in

Today a person can have one method at a time. Change to **any mix, and always recovery codes**:

| Method | Works on | Resists fake sign-in pages | Note |
|---|---|---|---|
| **Passkey** | Android, iPhone, computers | **yes** | recommended first; replaces password and second step together |
| **LARIS mobile** | Android now, iPhone new | no | recommended second |
| **Any authenticator app** | everything | no | exists; the fallback without internet |
| E-mailed code | everything | no | keep only for people with nothing else |
| Recovery codes | everything | no | for every method, not only the authenticator app |

The US standard NIST SP 800-63B-4 (2025) backs three changes [6]:

- Offer at least one method that resists phishing. Only passkeys do; an approval on a phone does not count.
- **Showing several numbers to pick from is not enough. The person must type into the phone the number the computer shows.** Our app shows three buttons today, so this changes.
- E-mail should not be a second step.

A phone cannot usefully approve its own sign-in, so on the phone itself the passkey or the phone's own key is used instead.

**Passkeys need no phone app.** Built on the server and website first, they work in the browser on Android, iPhone and computers. Server library: `webauthn` (Python, BSD licence).

## 4. Chat

| Kind | Advice |
|---|---|
| **Customers** | **Yes, as the first thing after sign-in.** The Enquiries inbox exists on the server: who waits, how long, assigned to whom, and an AI draft to approve. The phone adds the alert and the quick answer. |
| **Between staff** | **No general chat.** People already have WhatsApp for that. Extend the comments on an order (they exist) with "mention a colleague" and an alert, so the talk stays with the order. |
| **With the LARIS team** | Exists: Report a problem. Link to it from the app. |

WhatsApp costs matter here. Since 1 October 2026 Meta charges for replies sent through its API beyond 1,000 a month per number, and running the API beside the normal WhatsApp Business app needs an approved Meta partner [7]. Replies typed in the WhatsApp Business app stay free. So the cheap first version is a **Reply in WhatsApp** button that opens the chat with LARIS's draft filled in; Telegram can be answered inside the app because its bot is already connected.

Chat between users also brings store duties: Apple requires filtering, reporting, blocking and contact details for user content [8]. Another reason not to start with staff chat.

*Evidence is thin here: the Malaysian WhatsApp figures found are from vendors' own customers, not surveys. Ask five owners before building past the inbox.*

## 5. Alerts on company servers

Only the publisher of an app may send it push messages, so a customer's server cannot do it, and our key must never be handed out. Nextcloud solves this with a relay it runs itself, passing encrypted content [9]. Same plan:

company server → LARIS cloud relay → Google or Apple → phone

- The message only says "something needs you". No names, amounts, customer text or sign-in number, in line with our rule that LARIS does not read a business's content.
- The relay does learn which server, which phone and when. The privacy page must say so, and the owner of a server can switch it off. The app then checks while it is open.
- It uses the licence link Enterprise already has with LARIS cloud.

Google is replacing the push addresses our Android app uses today (registration tokens) with installation ids [10]. Build the relay on the new ones.

## 6. iPhone: what it takes

| Item | Fact |
|---|---|
| Account | Apple Developer Program, USD 99 a year. As a company: a registered legal entity, a D-U-N-S number and a company website [11] |
| A Mac | Xcode runs only on a Mac. GitHub's macOS machines can build it: free while the repository is public, USD 0.062 a minute once private [12][13]. A real iPhone is still needed for testing |
| TestFlight | 100 team members, 10,000 outside testers after a first review; each build lasts 90 days [14][15] |
| Code | The approval method carries over: the same kind of key exists in the iPhone's Secure Enclave. Needs a Swift part for the keys, and Apple's push key |

Apple rules that shape the design [8]:

- **No prices, no upgrade button and no link to buy.** Digital plans sold in the app must use Apple's payment. The exception for free companion apps names calls, storage, email and hosting tools, not ours. The one for software sold directly to organisations fits partly. **This is the biggest risk of refusal**: describe the app as for existing business accounts.
- No account creation in the app. With it, deleting the account inside the app becomes compulsory (Google has the same rule [16]). Keep a link to Delete my data anyway.
- If Google sign-in is offered, a private alternative such as Sign in with Apple may be required. Hide Google on the page the iPhone app opens.
- It must be more than a wrapped website. Sign-in approval, alerts and camera are.
- Reviewers need a demo account.

Android: Google Play allows 100 internal testers. A personal account opened after 13 November 2023 must first run 12 testers for 14 days [17]. The direct download stays possible; from 2027 it needs a registered developer (`mobile/README.md`).

Android is ahead in Malaysia but iPhone is large: between 34% and 46% of phones in StatCounter's 2026 monthly figures [18]. Android first; the iPhone app waits for a Mac, an iPhone and the company (section 8). One code base either way.

## 7. Order of work

Each step is useful on its own.

1. **Sign-in groundwork (server and web).** Recovery codes for every method, several methods at once, typed number instead of three buttons, stricter pairing and removal of phones.
2. **Passkeys on the website**, Android, iPhone and computers. No app needed.
3. **Android app 2:** choose cloud or company server, sign in through the browser sheet, several accounts, approvals by typed number, scan to pair.
4. **Alerts:** LARIS cloud first, then the relay for company servers.
5. **iPhone app** with the same functions, on TestFlight. **On hold** (section 8). Steps 1 to 3 are the minimum asked for, on Android.
6. **Needs you:** customer inbox with alerts, approve a draft, Reply in WhatsApp.
7. **Camera:** payment slip, delivery photo and signature, kept on the phone until there is a connection.

Left out until owners ask: general staff chat, reports, settings, editing quotes, stock counting, tablets, working fully offline.

**Structure:** keep Flutter and the present code. Add `flutter_web_auth_2` (browser sheet, MIT, Android and iPhone) and `flutter_secure_storage`; later a camera package. No state library.

## 8. Decided by the owner (2026-12-24)

1. No registered company yet; it is under way. The name stays **Spark Surge**. Until then: a personal or limited account, or the direct download.
2. No iPhone or Mac on the team, so **Android only for now**. Step 5 waits. The sign-in and passkey work on the server and website serves iPhones in the browser anyway.
3. The app id is **`my.laris.app`** (changed the same day, before anything was published).
4. Open: do Enterprise customers accept a relay run by LARIS for alerts?

## Sources

Read on 2026-12-24. 4, 5 and 18 are third-party; the rest are the publishers' own pages.

1. https://datatracker.ietf.org/doc/html/rfc8252
2. https://developer.apple.com/documentation/authenticationservices/supporting-passkeys
3. https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.associated-domains
4. https://github.com/dexxfm/dexxicon-reader/issues/867
5. https://github.com/OneUptime/oneuptime/pull/9968
6. https://pages.nist.gov/800-63-4/sp800-63b.html (sections 2 and 3.1.3)
7. https://developers.facebook.com/docs/whatsapp/pricing and https://developers.facebook.com/docs/whatsapp/embedded-signup/custom-flows/onboarding-business-app-users (no Malaysian price read)
8. https://developer.apple.com/app-store/review/guidelines/ (1.2, 2.1, 3.1.1, 3.1.3, 4.2, 4.8, 5.1.1)
9. https://github.com/nextcloud/notifications/blob/master/docs/push-v2.md
10. https://firebase.google.com/docs/cloud-messaging/manage-tokens
11. https://developer.apple.com/programs/enroll/
12. https://docs.github.com/en/billing/concepts/product-billing/github-actions
13. https://docs.github.com/en/billing/reference/actions-runner-pricing
14. https://developer.apple.com/testflight/
15. https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/
16. https://support.google.com/googleplay/android-developer/answer/13327111
17. https://support.google.com/googleplay/android-developer/answer/14151465
18. https://gs.statcounter.com/os-market-share/mobile/malaysia
