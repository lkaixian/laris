# LARIS desktop (Windows and Linux, beta)

A native client (Rust, egui, no web view) for the LARIS REST API. Windows and Linux, x86_64 only (no ARM). English and Malay.

## Run

Start `laris-desktop.exe`. The server defaults to `https://laris.larmkx.com` and can be changed on the sign-in screen (https is required except for localhost). It is not code-signed, so Windows warns on first run.

The sign-in token is kept in memory only: closing the app signs you out of it. The only file it writes by itself is `%APPDATA%\laris-desktop\prefs.txt` (language and server address). Exports go where you choose in the save dialog. On start it asks GitHub whether a newer `desktop-v*` release exists and shows a link; it never downloads or runs anything.

## Using it

The first screen asks what you want to do (answer a customer, see quotes, today's jobs, who owes me, customers, stock) and lists what needs attention. The menu on the left holds every other screen in plain words; each screen says in one line what it is for. Settings (bottom of the menu) has language, appearance and accounts. The sign-in screen only asks for your name and password; the server address is under "Advanced".

Shortcuts: `Ctrl+K` find a screen, `Ctrl+Shift+P` commands, `Ctrl+B` show or hide the menu, `F5` refresh, `Ctrl+,` settings. All five can be changed or reset under Settings, this computer, Keyboard. Pop-up messages can sit in any corner, one to seven at a time (Notifications). Zoom stays on `Ctrl` + `+` / `-` / `0`. Themes: Light (default), Dark, High contrast. Theme, zoom, language, server and menu are remembered in `prefs.txt`: `%APPDATA%\laris-desktop` on Windows, `~/.config/laris-desktop` on Linux.

## Install and uninstall (Windows)

Run `LARIS-Setup.exe` (or any copy of the program with "setup" in its name): it installs for the current user only, without an administrator password, into `%LOCALAPPDATA%\Programs\LARIS`, with a Start menu shortcut and, if wanted, a desktop one. Uninstall from Windows Settings, Apps, or from Settings, this computer, Advanced inside the app. `laris-desktop.exe` still runs without installing.

## Linux

Download `laris-desktop-linux-x86_64.tar.gz` from the workflow run or the pre-release, unpack it and run `./laris-desktop`. It needs a desktop with X11 or Wayland, GTK 3 (for the open and save dialogs) and OpenSSL 3 (on Debian and Ubuntu: `sudo apt install libgtk-3-0 libssl3`). To show Chinese and Tamil customer names, install Noto fonts (`fonts-noto-cjk`).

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
