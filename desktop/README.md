# LARIS desktop (Windows and Linux, beta)

A native client (Rust, egui, no web view) for the LARIS REST API. Windows and Linux, x86_64 only (no ARM). English, Malay and Chinese (simplified); Tamil is on the web app only, because this app's text engine cannot shape it.

## Run

Start `laris-desktop.exe`. The server defaults to `https://laris.larmkx.com` and can be changed on the sign-in screen (https is required except for localhost). It is not code-signed, so Windows warns on first run.

By itself it writes only two files in `%APPDATA%\laris-desktop`: `prefs.txt` (your choices) and, if you stay signed in, `signin.bin` (see below). Exports go where you choose in the save dialog. On start it asks GitHub whether a newer `desktop-v*` release exists and shows a link; it never downloads or runs anything.

## Using it

The first screen asks what you want to do (answer a customer, see quotes, today's jobs, who owes me, customers, stock) and lists what needs attention. The menu on the left holds every other screen in plain words; each screen says in one line what it is for. Settings (bottom of the menu) has language, appearance and accounts. The sign-in screen only asks for your name and password; the server address is under "Advanced".

Shortcuts: `Ctrl+K` find a screen, `Ctrl+Shift+P` commands, `Ctrl+B` show or hide the menu, `F5` refresh, `Ctrl+,` settings. All five can be changed or reset under Settings, this computer, Keyboard. Pop-up messages can sit in any corner, one to seven at a time (Notifications). Zoom stays on `Ctrl` + `+` / `-` / `0`. Themes: Light (default), Dark, High contrast. Theme, zoom, language, server and menu are remembered in `prefs.txt`: `%APPDATA%\laris-desktop` on Windows, `~/.config/laris-desktop` on Linux.

## In plain words

- Reports: **Save as spreadsheet** writes what is on screen as CSV, which Excel opens.
- Assistant: a chat. Nothing is sent until the privacy note is ticked (once per sign-in). Files cannot be attached yet.
- Compare prices: who is cheapest, what you would pay, the other suppliers and why any are left out.
- Online shop: your own address (`/#/shop/your-name`), logo, banner, colours and page blocks.
- Bookmarks: the star beside a page title, or right-click a menu item; up to five sit at the top of the menu.
- Supplier pictures: **Add picture** on a supplier. The picture is cut to a small square before it is sent.
- System status: each service and problem in words, with **Check now**.

## New in 0.3

- **Lock screen**: after 5, 15 (default), 30 minutes or never without the mouse or keyboard, the screen hides until the password is typed again (Settings, General). You stay signed in.
- **Offline**: if the server cannot be reached, the last list stays on screen under a banner saying how old it is, instead of an empty page.
- **Two-step sign-in**: besides an authenticator app, an e-mailed code, or approval on a paired phone (the LARIS app for Android in `mobile/`): the sign-in screen shows a number and you tap the same number on the phone. Manage them under Account.
- **Shipping companies**: the directory, in a Recommended view (licences checked by LARIS, then on-time record) or a Community view (ratings from real shipments). The same companies either way; a fee or paid listing never changes an order.
- **Chinese (simplified)**: Settings, General, or the sign-in screen. About 1,040 texts are translated and have not yet been checked by a native speaker; anything missing shows in English. The letters ship inside the app (Noto Sans SC, SIL Open Font License; see `assets/`).
- **Lighter and safer**: a bounded set of background workers, a limit on cached pictures, and the kept sign-in is now bound to this app as well as to your Windows user. Releases come with `SHA256SUMS.txt`; compare it with the file you downloaded.

## Staying signed in

With "Keep me signed in" ticked, the next start goes straight in. Only the session token is kept, never the password, in `signin.bin` beside `prefs.txt` (encrypted for your Windows user; on Linux readable only by you). The server ends a session 12 hours after sign-in (`SESSION_HOURS`), after which the password is asked again. Signing out or uninstalling removes it.

## Install and uninstall (Windows)

Run `LARIS-Setup.exe` (or any copy of the program with "setup" in its name): it installs for the current user only, without an administrator password, into `%LOCALAPPDATA%\Programs\LARIS`, with a Start menu shortcut and, if wanted, a desktop one. Uninstall from Windows Settings, Apps, or from Settings, this computer, Advanced inside the app. `laris-desktop.exe` still runs without installing.

## Linux

Download `laris-desktop-linux-x86_64.tar.gz` from the workflow run or the pre-release, unpack it and run `./laris-desktop`. It needs a desktop with X11 or Wayland, GTK 3 (for the open and save dialogs) and OpenSSL 3 (on Debian and Ubuntu: `sudo apt install libgtk-3-0 libssl3`). Chinese is built in. To show Tamil customer names, install a Noto Tamil font (`fonts-noto-core`).

## Build and release

    cd desktop
    cargo test
    cargo build --release      # target/release/laris-desktop.exe

On Windows it needs Rust and the Microsoft C++ build tools; run cargo from PowerShell, because in Git Bash Git's `link.exe` hides the MSVC one. On Linux, install `pkg-config libssl-dev libgtk-3-dev libxkbcommon-dev libwayland-dev` first.

The `desktop` GitHub Actions workflow tests and builds on every change and uploads the Windows exe and zip and the Linux tar.gz. Pushing a tag `desktop-v<version in Cargo.toml>` also publishes them as a GitHub pre-release.

## How it is put together

`src/screens.rs` describes every screen (endpoint, columns, form fields, actions); `src/view.rs` draws them; `src/main.rs` holds sign-in, the document view, the jobs board and the home page. To add an area, add a `Screen`. Tests fail if a path in a description is not a route in `src/api/*.py`.

## Not covered: use the web app

- Customer and supplier pages: quote acceptance, delivery signing, order tracking, customer account, shop, booking page, supplier portal, public enquiry form
- Sign-up, password reset, accepting an invitation, plans and licence checkout, issuing licences
- Live camera use (barcode scanning, photographing inside the app, masking photos). Choosing an existing picture file works for logo, chop, letterhead, delivery photos, payment slips, catalog photos, price requests and supplier documents
- Viewing photos, QR images (the DuitNow payload is shown as text)
- Document layout editor, price rules and customer price list editing (shown read only), catalog price tiers, approval amount levels, revising quote lines and quote options
- Creating supplier contracts, the supplier buy-compare helper, price list import, setup wizard, tour, in-app help
- Chinese and Tamil

## Look at the screens

`cargo test shots -- --ignored` draws the main screens with made-up data to `target/shots/*.png` (or the folder in `LARIS_SHOTS`).
