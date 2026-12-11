# LARIS desktop (Windows, beta)

A native client (Rust, egui, no web view) for the LARIS REST API. Windows x86_64 only. English and Malay.

## Run

Start `laris-desktop.exe`. The server defaults to `https://laris.larmkx.com` and can be changed on the sign-in screen (https is required except for localhost). It is not code-signed, so Windows warns on first run.

The sign-in token is kept in memory only: closing the app signs you out of it. The only file it writes by itself is `%APPDATA%\laris-desktop\prefs.txt` (language and server address). Exports go where you choose in the save dialog. On start it asks GitHub whether a newer `desktop-v*` release exists and shows a link; it never downloads or runs anything.

## Build and release

    cd desktop
    cargo test
    cargo build --release      # target/release/laris-desktop.exe

Needs Rust and the Microsoft C++ build tools. Run cargo from PowerShell: in Git Bash, Git's `link.exe` hides the MSVC one.

The `desktop` GitHub Actions workflow tests and builds on every change and uploads the exe and zip. Pushing a tag `desktop-v<version in Cargo.toml>` also publishes them as a GitHub pre-release.

## How it is put together

`src/screens.rs` describes every screen (endpoint, columns, form fields, actions); `src/view.rs` draws them; `src/main.rs` holds sign-in, the document view, the jobs board and the home page. To add an area, add a `Screen`. Tests fail if a path in a description is not a route in `src/api/*.py`.

## Not covered: use the web app

- Customer and supplier pages: quote acceptance, delivery signing, order tracking, customer account, shop, booking page, supplier portal, public enquiry form
- Sign-up, password reset, accepting an invitation, plans and licence checkout, issuing licences
- Camera features (photographing items and documents, marking or masking photos, barcode scanning, delivery proof photos). Choosing an existing image file does work for catalog photos, price requests and supplier documents
- Viewing photos (catalog, price requests, stage and delivery photos), QR images (the DuitNow payload is shown as text)
- 3D print (STL) quoting, document layout editor, price rules and customer price list editing (shown read only), discount limits, catalog price tiers
- Creating supplier contracts, the supplier buy-compare helper, revising quote lines and quote options, bank statement import, reading payment slips and receipts, price list import, setup wizard, tour, in-app help
- Whatever was added to the web app after this version
- Chinese and Tamil
