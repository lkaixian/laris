# LARIS desktop and mobile: research and roadmap (2026-12-22)

How this was made: I read the desktop source (`desktop/src`, 8,594 lines, v0.2.1), its README, `DESIGN.md`, the web app (`web/src`, 191 files), the PWA files and the build log. Comparisons with other products come from what I know of them, not from pages fetched today. Where a number is a guess it says "measure". Nothing here has been built.

## 0. Where the desktop stands

| Fact | Evidence |
|---|---|
| Rust + egui, no web view, 11.9 MB exe, Windows and Linux | `Cargo.toml`, `dist/` |
| About 90 screens already described as data (`Screen` entries) and drawn by one generic view | `screens.rs`, `view.rs` |
| One OS thread per request, results returned through a channel, no cache, no retry | `api.rs` `Load::start` |
| Every response is a `serde_json::Value` held in the screen until it is replaced | `view.rs` |
| Sign-in token kept with DPAPI on Windows, `0o600` file on Linux | `remember.rs` |
| TLS through the OS certificate store, https enforced except localhost | `api.rs` |
| Update check asks GitHub and only shows a link | README |
| Not covered (README): public pages, sign-up, licence checkout, camera, photo and QR viewing, layout editor, price rule editing, quote revision, supplier contract creation, Chinese and Tamil | README "Not covered" |

The desktop is closer to the web than the task suggests. The gap is the 12 items above, not 100 screens.

## 1. Features from the web that the desktop lacks

Ordered by what a shop owner would miss on a normal day.

| # | Missing | Why it matters | How | Size |
|---|---|---|---|---|
| F1 | Revise quote lines and quote options | The core job: change a quote after the customer calls | New form kind in `Screen` for line items (add, remove, qty, price), reuse the web endpoint | M |
| F2 | Price rules and customer price list editing | Today read-only, so owners go back to the browser to change a price | Editable table type with row-level validation | M |
| F3 | View photos and QR images | Delivery photos, payment slips and DuitNow QR are shown as text or not at all | Decode in the existing `photo.rs` path, show in a viewer window; render the DuitNow payload as a QR with the `qrcode` crate | S |
| F4 | Document layout editor | Letterhead and chop placement | Last, a canvas editor is the costliest item. Offer a "preview with these settings" first | L |
| F5 | Create supplier contracts, buy-compare helper, price list import | Procurement users | Import first: file dialog already works, send as multipart | M |
| F6 | Setup wizard, tour, in-app help | First-run loss. Desktop users usually arrive after the web, so lower priority | Link out to the web guide until the wizard exists | S |
| F7 | Chinese and Tamil | Real Malaysian users; web has them | Needs font bundling. Subset Noto CJK and Tamil to the glyphs in `strings`, about 1 to 3 MB, instead of relying on system fonts as now | M |
| F8 | Live camera (barcode, photographing, masking) | Warehouse use | Defer to mobile (section 6). A desktop webcam adds a dependency for little use | skip |
| F9 | Sign-up, reset, invitation, checkout | One-time flows | Open the web page in the default browser from a button. Do not rebuild | S |

Rule to keep: any flow that happens once or needs a camera opens in the browser; any flow done daily is native.

## 2. Security

Current posture is already better than most small-business desktop clients (token only, DPAPI, OS trust store, https enforced). Findings, worst first:

| # | Finding | Fix |
|---|---|---|
| S1 | The update check shows a link but nothing proves the release is genuine. The exe is unsigned, so Windows SmartScreen warns, and users learn to click through. | Authenticode-sign the exe and installer (a standard code-signing certificate; open-source signing programs exist). Publish a SHA-256 file in the release and show the hash next to the link. This is the highest-value item. |
| S2 | DPAPI is called without optional entropy, so any program running as the same Windows user can decrypt `signin.bin`. | Pass an app-specific entropy blob and, if the user wants it, a "ask password after 12 h" default that already exists. Accept the residual risk and say so in the README. |
| S3 | On Linux the token sits in a `0o600` file, not in a keyring. | Use the Secret Service (`keyring` crate) when present, keep the file as fallback. |
| S4 | A session token that lasts 12 hours and is never revoked from the client when the window closes. | Call the server's sign-out on "Sign out" and on uninstall (confirm it does), and offer "sign me out when I close". |
| S5 | No certificate pinning. | Not recommended. Pinning breaks on certificate rotation and on corporate proxies. The OS store is the right choice. Revisit only if LARIS ever ships to regulated customers. |
| S6 | Request log (`DEV_LOG`) can hold URLs and bodies in memory. | Confirm it is off by default and strips the `Authorization` header and any body; clear on sign-out. |
| S7 | `panic = "abort"` plus `strip = true` means a crash leaves nothing to diagnose and nothing to leak. | Fine. Add an opt-in "save crash note" that writes only the panic message and version. |
| S8 | Supply chain: `cargo audit` and `cargo deny` are not in the desktop workflow. | Add both to the existing `desktop` GitHub Action. The repo already uses CycloneDX for Python, so an SBOM for the exe is a small step. |
| S9 | Idle lock. A shop PC is shared. | Lock after N minutes idle and ask for the password again (not the token). Xero and banking apps do this. Setting: 5 / 15 / 30 / off. |
| S10 | Local data at rest: exports (CSV) land wherever the user chooses, unencrypted. | Warn once on exporting a customer list, with a "don't show again" tick. No more is needed. |

## 3. Memory and performance

I did not run a profiler. Treat the first three as hypotheses and measure before changing anything. Method: launch, sign in, open Customers with 5,000 rows, then Reports, then 20 screens in a row; record private working set with Task Manager or `Get-Process` and a frame time from egui's own `--features puffin` profiler.

| # | Likely cost | Evidence | Fix |
|---|---|---|---|
| P1 | The renderer. egui_kittest in dev-dependencies uses `wgpu`, and `eframe` with default features pulls wgpu on Windows. wgpu keeps a GPU context, pipelines and staging buffers; it commonly sits well above a glow (OpenGL) build for an app this plain. | `Cargo.toml` | Build once with `default-features = false, features = ["glow", ...]` and compare. If glow is smaller and the screens look the same, switch. Keep wgpu as a build feature for the kittest screenshots. |
| P2 | Whole responses kept as `Value` trees. A `Value` row is a map of boxed strings; 5,000 customers can cost several MB each time a screen is loaded, and old ones are freed only when replaced. | `view.rs` uses `Value` throughout | Page on the server (`?limit=&offset=`; check which endpoints already support it) and draw with `TableBuilder::rows` so only visible rows are laid out. Drop a screen's data when navigating away after 60 s. |
| P3 | One thread per request with no limit. Fast clicking spawns many threads, each with its own stack. | `Load::start` | A small worker pool (4 threads) and cancel the previous request for the same screen. `ureq` agents are already shared. |
| P4 | Repaint. `request_repaint` is only called when a request finishes and for toasts, which is correct (egui is reactive). Keep it that way. Make sure the animated glass-style effects are not ported from the web: continuous animation keeps the GPU awake and costs battery. | `toast.rs`, `api.rs` | Add a test that an idle app asks for no repaint within 1 s. |
| P5 | Textures: supplier photos are decoded to RGBA and kept in egui's temp storage keyed by data URL. A grid of 200 suppliers is about 200 small textures, fine, but the key is the whole data URL string. | `photo.rs:46` | Key by a hash of the string, cap the cache at 64 textures with least recently used removal. |
| P6 | Start-up: the home page makes the first call after sign-in. | `main.rs` | Fetch home and `/api/me` together, draw the shell before the data arrives (skeleton rows only after 0.4 s, same rule as the web). |
| P7 | Network chattiness: no `ETag`/`If-None-Match`, no cache. | `api.rs` | Add conditional GET for the slow-changing lists (catalog, customers, suppliers). Needs server support: check first. |
| P8 | Offline: any request failure shows an error. | | Keep the last good response per screen in memory only, show it greyed with "as of 10:42, can't reach the server". No disk copy, to keep the "no business data on the device" promise the PWA also makes. |

Budget to hold after the work (to be confirmed by the measurement, not promised): idle working set under 150 MB, a 5,000 row table scrolling without dropped frames, cold start to the home page under 2 s on a 4 GB laptop.

## 4. UI and UX, with what to copy

What each reference does well and what LARIS should take. None of these is to be cloned (`DESIGN.md`, R-30): take the behaviour, not the look.

| Reference | Take | Where in LARIS desktop |
|---|---|---|
| Linear, Raycast | A command palette that runs actions, not just opens screens: "New quote for Ahmad", "Mark INV-0042 paid" | `Ctrl+Shift+P` exists. Add verbs with arguments and recent items |
| Xero, QuickBooks | "Needs attention" as the home page, each item one click from the fix. Bank-style reconcile list with keyboard accept | The home already lists what needs attention. Add `J`/`K` and `Enter` to move through a list and act without the mouse |
| Stripe Dashboard | Every table has saved filters, a count, and a "copy ID". Detail pages open in a side panel, so you keep your place in the list | Today a row opens a detail view. Add a right-hand panel (egui `SidePanel`) with Esc to close |
| Notion, Gmail | Multi-select rows then act on the group | Needed for "send reminder to these 12 overdue customers" |
| Odoo, Zoho Books | Document chain on one screen: quote, order, delivery order, invoice, payment, with a status strip | The documents screen can show the chain as a row of five steps with the current one filled |
| Autocount, SQL Account, Bukku (Malaysian) | Keyboard-first entry, F-keys, a fixed grid for invoice lines. Users coming from these expect to tab through cells | The line-item editor in F1 should be a grid: Tab moves across, Enter adds a row |
| Slack, Windows 11 | Notifications grouped, with "do not disturb" | Toasts exist in four kinds and seven positions. Add a bell list so a missed toast is not lost |
| VS Code | Tabs: keep two or three documents open side by side | Quote comparison and "answer a customer while checking stock" both need it. Tabs are the single biggest daily-use gain after the editor |

Concrete UX defects to check (I have not clicked through the app; verify each):

1. Empty, loading and error states on every generic screen (`DESIGN.md` and R-27 require all three). The generic view makes this a one-place fix.
2. Focus ring visible on every control and Tab order that follows the picture (R-32). egui's accesskit support exists; run Narrator once over home and Customers.
3. High contrast theme exists; check Light at 125 % and 150 % Windows scaling.
4. Dense tables: column resize that persists per screen, sticky header, right-aligned money with the same decimals.
5. Undo for destructive row actions: a 6 s "Deleted. Undo" toast instead of a confirmation box for everything reversible.
6. Right-click row menu with the same actions as the buttons (the bookmark menu already proves the pattern).
7. Drag a file onto the window to attach it (egui reports dropped files). It removes the "Files cannot be attached yet" line in the Assistant.
8. Print and PDF: a document view with "Print" and "Save PDF" that uses the server PDF. Check that it exists; owners print daily.

## 5. Suggested order

1. Measure (P1 to P3): half a day, decides everything in section 3.
2. S1 signing and hashes, S8 audits, S9 idle lock.
3. F3 photo and QR viewer, drag-and-drop, side panel and keyboard list movement.
4. F1 quote revision grid, then F2 price editing.
5. Tabs and multi-select.
6. F7 Chinese and Tamil.
7. F4, F5, F6 as asked for.

## 6. Mobile app: a sketch (not a design)

State today: the web app installs as a PWA (`manifest.webmanifest`, `sw.js`), with an offline shell only and no business data cached. There is no native mobile app. This is the proposal for one, to be tested against what owners actually do on a phone.

Principle: the desktop is for desk work (documents, reports, setup). The phone is for the three moments away from the desk: **answer a customer, capture, approve**.

Recommended build: one Flutter or React Native app against the same REST API, not a second web wrapper. Reason: camera, barcode, push notifications and biometric lock are the features the PWA cannot do well on iPhone. If the team stays small, the lower-cost alternative is to keep the PWA and add Web Push and a camera page; decide after interviewing five owners.

Five tabs, bottom bar:

```
+------------------------------+
| LARIS            [shop logo] |
|------------------------------|
| Needs you (4)                |
| +--------------------------+ |
| | Ahmad Hardware    14 min | |
| | "Can you do 200 pcs?"    | |
| | [ Draft quote ]  [ Reply]| |
| +--------------------------+ |
| | INV-0042 overdue 12 days | |
| | RM 3,480       [ Remind ]| |
| +--------------------------+ |
| | Approve discount  8%     | |
| | Quote QT-0061 [Yes] [No] | |
| +--------------------------+ |
|                              |
| Today: 3 deliveries  2 jobs  |
|------------------------------|
| Home  Chats  Scan  Jobs  More|
+------------------------------+
```

```
Chats                         Scan
+--------------------+        +--------------------+
| Search             |        |    [ camera view ] |
| Ahmad   14 min  *  |        |                    |
| Lim Sdn  2 h       |        |   Barcode / photo  |
| Siti     yesterday |        |  / delivery proof  |
|--------------------|        |--------------------|
| thread, draft      |        | Stock in | Stock out|
| quote card inline  |        | Photo a slip       |
| [Send] [Edit]      |        | Customer signature |
+--------------------+        +--------------------+
```

```
Jobs / deliveries             Approve
+--------------------+        +--------------------+
| Route: 6 stops     |        | QT-0061  RM 12,400 |
| 1 Ahmad  09:30  >  |        | Discount 8%, margin|
| 2 Lim    10:15     |        | stays 21 %         |
| [Navigate] [Done]  |        | [ Approve ] [ No ] |
| Signature + photo  |        | Face / fingerprint |
+--------------------+        +--------------------+
```

What the app must have, in order: push for new enquiry and overdue, one-tap reply and draft quote, camera capture (delivery photo, slip, barcode, mask a photo), driver route with signature, approve by fingerprint, offline queue for photos and signatures only (never customer lists on the device), Malay first, then English, Chinese, Tamil.

What it must not have: reports, settings, layout editor, price rules. They stay on the desktop and web ("More" opens the browser).

Security on the phone: biometric or PIN lock, token in Keychain or Keystore, remote sign-out from the web, screenshots blocked on finance screens, no export of customer lists.

## 7. Further ideas for the platform

1. **WhatsApp as the front door.** Malaysian SMEs live there. The Telegram bot exists; a WhatsApp Business channel into Enquiries is likely the largest adoption lever. Needs a Meta-approved provider and costs per conversation: check pricing before promising.
2. **Customer portal as a link, not an app.** Quote accept, delivery sign, pay with DuitNow already exist as pages; make each one shareable from a chat in one tap.
3. **Morning briefing on every surface** (already emailed): show the same card on desktop home and the phone's first screen so it reads the same everywhere.
4. **Weekly "what changed" email to the accountant** (SST worksheet and e-invoice status exist). It makes the accountant a user.
5. **Desktop kiosk mode for counters**: big buttons, no menu, one screen (answer a customer, take payment). Cheap with the `Screen` model.
6. **Sync status that is honest**: one small indicator in the title bar on desktop and phone: connected, slow, offline, last updated.

## 8. Open questions for the owner

1. Does anyone use the desktop all day, or is it for one counter? That sets how much to invest in tabs and keyboard speed.
2. Do you have a code-signing certificate budget (S1)? Without it every user sees the Windows warning.
3. Native mobile app or stay with the PWA plus Web Push? A five-owner interview decides it.
4. Are Chinese and Tamil needed on the desktop for the pilot customers?
