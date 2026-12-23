# LARIS Enterprise: your own server

LARIS Enterprise is the same LARIS, run on a machine you control: your server, your web page on your own address, your own database and your own backups. Only the licence check talks to us, and that can be switched off.

On **Windows** everything is done in a window: see [Windows](#windows) below. On **Linux** (or macOS) it is one command-line tool, `./enterprise/laris.sh` (run `./enterprise/laris.sh help`). Both do the same things to the same LARIS.

## Windows

**What you need:** Windows 10 (version 1809 or later) or Windows 11, 64-bit; [Docker Desktop](https://www.docker.com/products/docker-desktop/) (larger companies need a paid Docker plan: read its terms); about 4 GB of memory to spare and 5 GB of free disk; your licence public key and licence key. Docker Desktop does not support Windows Server: use Linux for a server without a signed-in user.

**Install.** Run `LARIS-Enterprise-Setup-<version>.exe`. It needs no administrator rights. The setup window then checks the computer, asks for the licence, the business and the address, installs LARIS (about 10 minutes, most of it downloading) and shows the owner's password once. If something stops it, such as a lost connection, press **Try again**: what is done is kept.

The installer is not code-signed yet, so Windows may say "Windows protected your PC". Compare the file's SHA-256 with the one we sent (`Get-FileHash LARIS-Enterprise-Setup-<version>.exe` in PowerShell) before choosing **More info**, **Run anyway**.

**Afterwards** open **LARIS Enterprise** from the Start menu:

| Page | What it does |
|---|---|
| Overview | Open, start, stop and restart LARIS |
| Health check | Says what is wrong and how to fix it; makes the files for support; shows the log |
| Updates | Installs a signed update, the security update, goes back one version |
| Backups | Backs up now, puts a backup back, turns on encrypted copies in storage you own |
| Settings | Web address, AI, a forgotten password, any other setting |
| Remove LARIS | Removes it, keeping the data or not |

**Turn on "Start Docker Desktop when you sign in"** (Docker Desktop, Settings, General). LARIS runs only while Docker Desktop runs, so after a restart it comes back when someone signs in. Also stop the computer from going to sleep (Windows Settings, System, Power).

**Uninstall** in Windows Settings, Apps, Installed apps. It asks whether to keep the data. Settings and backups are never deleted by it.

**For scripts**, the same tool without the window: `powershell -ExecutionPolicy Bypass -File enterprise\laris.ps1 help` in the LARIS folder (`%LOCALAPPDATA%\LARIS Enterprise`). The commands below are the same there, with options written the PowerShell way (`-Domain` for `--domain`, `domain none` for `domain --none`).

## Linux

### What you need

- A Linux (or macOS) machine with **Docker Engine and the Docker Compose plugin**, 2 GB of memory or more and 5 GB of free disk.
- Your **licence public key** (text, 44 characters) and a **licence key** bound to the owner's email: both come from us.
- For HTTPS on your own address: a name (for example `laris.yourcompany.com`) that points at the machine, and ports 80 and 443 open to it. Without a name LARIS answers on `http://127.0.0.1:5000` only, which suits a trial or your own reverse proxy.

### Install (about 10 minutes, most of it the first build)

```sh
tar xzf laris-<version>.tar.gz && cd laris-<version>
./enterprise/laris.sh install --domain laris.yourcompany.com \
  --public-key <the public key> --business "Your Business" --owner-name "Your Name" --owner-email you@yourcompany.com
```

Leave an option out and it asks. The tool checks Docker, disk and memory first and says what is missing. It makes every secret itself (the database password, the app's restricted database login, the security key), saves them in `.env` readable by you only, **closes public sign-up** (people join by invitation from the owner), builds and starts everything, creates the first owner and prints the address and a one-time password.

Then:

1. Sign in, open **Licence**, and activate the key we sent (it only works for the email you gave).
2. `./enterprise/laris.sh ai cloud` to keep every AI feature (chat, voice notes, photo reading) through the LARIS cloud under your plan's monthly numbers, or `./enterprise/laris.sh ai own <key>` to use your own AI key.
3. `./enterprise/laris.sh offsite` for encrypted backups to a bucket you own. Copy `backup-config/backup.key` somewhere safe outside the machine.
4. `./enterprise/laris.sh doctor`.

## Looking after it

| I want to | Command |
|---|---|
| See that it is running | `status` |
| Find out what is wrong, and how to fix it | `doctor` (plain words, one fix per problem) |
| Get a file for support | `doctor --bundle` (two files; no passwords, keys or customer data) |
| Read the log | `logs [app\|db\|backup\|caddy]` |
| Stop, start, restart | `stop`, `start`, `restart` |
| Change a setting | `config set NAME value` (`config list` hides secrets) |
| Change the web address | `domain new.address.example` (or `domain --none`) |
| Forgot the owner's password | `reset-owner` |
| Back up now / put a backup back | `backup`, `restore backups/<file>.sql.gz` |

Backups run every day by themselves into `./backups` (and to your bucket after `offsite`), and once a month the tool proves the newest off-site copy can be restored (docs/backups.md).

## Updating

**Codebase update.** We send a release: `laris-<version>.tar.gz` and `laris-<version>.tar.gz.sig`.

```sh
./enterprise/laris.sh update laris-2.1.0.tar.gz
```

It checks the signature against the key your server already trusts (a damaged, changed or foreign file is refused and nothing is touched), takes a backup, keeps the old version, replaces the code, rebuilds, and **goes back by itself if the new version does not start**. It will not install the same or an older version unless you add `--force`. Your data, settings and backups are never replaced.

**Security update.** `./enterprise/laris.sh security` rebuilds with fresh base images (operating-system layers of LARIS, the database and HTTPS), same code, with the same backup-first and automatic go-back. `doctor` warns when the image is over 90 days old. Updating the host's own operating system (apt, dnf) stays your job.

**Undo.** `./enterprise/laris.sh rollback` goes back one version. If the new version changed the data in a way the old one cannot read, `rollback --with-data` also puts back the backup taken just before the update.

## Removing it

`./enterprise/laris.sh uninstall` stops LARIS, removes its images and its database, after saving a last backup in a new folder in your home folder (`laris-final-backup-<date>`: the database dump, the settings and the backup key). It holds secrets, keep it private. The database is started for this if it was stopped, and if the backup cannot be made nothing is removed. You must type the word `uninstall`.

- `--keep-data` leaves the database, backups and settings; `./enterprise/laris.sh start` brings LARIS back.
- `--purge` also deletes the install folder.

## The licence and the 14 days

An Enterprise key is checked offline against the public key; seats and expiry come from the key.

With the licence service on (the default; `--offline` at install turns it off), the server asks `LARIS_CLOUD_URL` every 15 minutes whether the key was withdrawn. **If it cannot get an answer for 14 days, changes pause** (the app turns read-only; nothing is lost) until it can: the owner sees a banner for the last 7 days and a **Check now** button once paused. A withdrawn key stops working at once. With `--offline` there is no check at all and only the key's own expiry applies (ask us for such a key).

## What leaves your server

- The licence check (if on): the key's id, every 15 minutes, to `LARIS_CLOUD_URL`. Nothing else.
- With `ai cloud`: the text, audio or photo of a request that uses AI, to the LARIS cloud (customer text is masked first). With `ai own`: the same to the AI provider you chose. With neither: nothing, and the AI features are off.
- Time checks (UDP 123 to a public time service), used so the licence cannot be cheated with the clock.
- Email, WhatsApp and Telegram only if you set them up.
- Docker image downloads when you install or update.

## Your own proxy or certificate

LARIS listens on `127.0.0.1:5000` and trusts the forwarded address header only because nothing else can reach that port. Point your own proxy at it, install with `--no-tls`, then `config set APP_PUBLIC_URL https://your.address`. Keep the proxy the only way in.

## When something is wrong

Run `./enterprise/laris.sh doctor`. It checks the host (Docker, services, disk, certificate, image age) and LARIS itself (settings, database, business separation, every licence and its link, time, backups, email) and prints a fix for each problem. Common ones:

- **"Cannot reach the licence service"**: the server's internet or DNS is down; fix it and press Check now in the app.
- **HTTPS does not come up**: the address does not point here, or 80 and 443 are blocked: `logs caddy`.
- **Backups stale**: `logs backup`; check the bucket keys.
- **Disk nearly full**: free space; the database stops when the disk fills.

## For us (the vendor)

- Make a release from a clean commit: `python scripts/release.py make --key ~/.laris/license_private.pem`. It signs the version and file hash; the customer's server verifies with the public key it already has (the same key that signs licences, so protect it).
- Issue an Enterprise key: `python scripts/issue_license.py issue --email owner@theircompany --plan enterprise --seats 50 --days 365` (or from the licence desk page). Plan `enterprise` is requestable from the Pricing page like any other plan.
- The Windows installer: open the `enterprise` run for the release commit in GitHub Actions and download **LARIS-Enterprise-Setup**; the run's log shows its SHA-256 to send along. Set the repository variable `LARIS_LICENSE_PUBLIC_KEY` once and the installer carries the public key, so customers do not paste it. A release that Windows customers can update to must contain `enterprise/laris.ps1` (every release from now on does).
- The licence service is this same server run with `LARIS_CLOUD=1` and the licence private key held only there (`src/api/cloud.py`).
- `.github/workflows/enterprise.yml` runs install, activation, doctor, update, tampered-release refusal, rollback, security update and both uninstalls on a real Docker host on every change to this kit, through both tools, and builds, installs and removes the Windows installer.
