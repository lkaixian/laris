# LARIS desktop (Windows)

A Tauri window onto https://laris.larmkx.com: same data as the web app, and it updates when the server does. Needs internet.
To point it at another server, change `build.frontendDist` in `src-tauri/tauri.conf.json`.

    cd desktop && npx @tauri-apps/cli@2 build

GitHub Actions (`desktop` workflow) builds it on every change here: download `LARIS-windows-installer` from the run. A local build needs Rust and the Microsoft C++ build tools. The installer lands in `src-tauri/target/release/bundle/nsis/`. It is not code-signed, so Windows warns on first run.
