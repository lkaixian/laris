# LARIS Enterprise: your own server

LARIS Enterprise is the same LARIS, run on a machine you control: your server, your web page on your own address, your own database and your own backups. Only the licence check talks to us, and that can be switched off.

There are three ways to run it. All hold the same LARIS, and a backup made in one can be put back in another.

| | Best for | You also need | With a window | With commands |
|---|---|---|---|---|
| **Windows** | One Windows computer in the office | Nothing | LARIS Enterprise | `laris.cmd` |
| **Windows with Docker** | A Windows computer that already runs Docker | Docker Desktop | LARIS Enterprise (Docker) | `laris.ps1` |
| **Linux with Docker** | A server that is always on | Docker | No window | `laris.sh` |

## Windows

**What you need:** Windows 10 (version 1809 or later) or Windows 11, 64-bit; 4 GB of memory and 3 GB of free disk; your LARIS account (you can make one during setup). No administrator rights, and nothing to install first.

**Install.** Get the file from https://larisniaga.com/download/enterprise and double-click `LARIS-Enterprise-<version>.exe`. It asks which folder to use and unpacks itself, then a window checks the computer, lets you sign in, asks for the business and the address, sets LARIS up and shows the owner's password once. If something stops it, press **Try again**: what is done is kept.

**Signing in.** Press **Sign in or register**. Your browser opens our website and shows the same code as the window. Sign in there, or make an account, and press **Allow**: the window then fills in your name, your business and your licence by itself. Your password stays in the browser. If it says "No licence key found", ask us for one on that page; you can install LARIS all the same, and it opens for reading only until the licence is there. Then use **Licence and owner**, **Sign in with a LARIS account**.

Do you have a key already, or is this computer offline? Open **I have a licence key, or this computer is offline** and paste the licence key (and the public key, if it asks for it) from our email.

The program is not code-signed yet, so Windows may say "Windows protected your PC". Compare the file's SHA-256 with the one we sent (`Get-FileHash LARIS-Enterprise-<version>.exe` in PowerShell) before choosing **More info**, **Run anyway**.

**The folder.** Setup fills in `%LOCALAPPDATA%\LARIS Enterprise`. Choose another one if another drive in the computer has more room, for example `D:\LARIS Enterprise`. The program, the database and the backups are kept together there. It must be an empty or new folder on an NTFS drive inside the computer, not on a network drive or USB stick and not in OneDrive or the like; Setup checks this, and closes the folder to other people who use the computer. *Program Files* works too, for example `C:\Program Files\LARIS Enterprise`: Windows asks an administrator once, during setup, and the folder then belongs to your Windows account, so updates need no administrator. Updates and a later installation find the folder by themselves.

To move a LARIS that is set up already: uninstall it without keeping the data (it saves a last backup in your user folder first), set it up again in the new folder, and put `laris.sql.gz` back under **Backups**.

**Afterwards** double-click the same file, or open **LARIS Enterprise** from the Start menu:

| Page | What it does |
|---|---|
| Overview | Licence, version, disk, database, backups, how long LARIS has run and its last warnings; open, start, stop, restart |
| Health check | Says what is wrong and how to fix it; makes the files for support; shows the log |
| Updates | Installs a new version from our site or from a file, by itself at night if you want; Rollback to Previous Version |
| Backups | Backs up now, puts a backup back, turns on encrypted copies in storage you own |
| AI services | Which AI answers, in your order: LARIS Cloud, ILMU, OpenAI or another like it, or one on your own computer; limits and warnings |
| Settings | Starting by itself, web address, home page, forgotten passwords, approved devices; under **Advanced settings** the update channel and any other setting |
| What's new | What each version brought |
| Repair and Uninstall | Repairs a damaged installation; or uninstalls, keeping the data or not |

**Starting by itself.** LARIS runs in the background, also when the window is closed. You choose under **Settings**, or with `startup`, when it starts:

| Choice | What happens | Good for |
|---|---|---|
| When I sign in to Windows (`startup signin`) | Starts when you sign in, ends when you sign out | A computer one person uses. This is how it is set up |
| With the computer (`startup boot`) | Starts before anybody signs in, and keeps running when you sign out. Windows asks an administrator once | A computer that serves the whole shop |
| Not by itself (`startup off`) | Starts when you press Start | Trying it out |

With "With the computer", a backup place on another computer in the network may not open before you sign in: run a backup and look at **Backups**. Stop the computer from going to sleep (Windows Settings, System, Power).

**It looks after itself.** A part that ends is started again within seconds. When LARIS runs but does not answer for two minutes, it is started again, and so is a database that hangs. If the whole of LARIS is gone, Windows brings it back within five minutes. **Overview** shows how often that happened in the last 7 days, when, and why. **Stop** keeps it off until you press **Start**.

**Update.** Three ways, all under **Updates** unless said otherwise. *Over the internet*: LARIS looks once a day whether there is a newer version (not in an offline installation), and **Download and install** fetches it; a download that breaks off goes on where it stopped. Tick the box to have new versions installed by themselves, at the time you choose. The time is the one on that computer, in its own time zone; the page shows its clock. *From a file*: choose the `.exe` we sent, with its `.exe.sig` beside it. Or double-click the new file, which asks before it changes anything. The first two check our signature and refuse anything else. Your data is backed up first, and if the new version does not start, the old one comes back by itself. Security fixes for the parts LARIS brings along (PostgreSQL, Python, Caddy, Tesseract, rclone) come as a new version.

**Repair** when LARIS does not start or behaves oddly. It checks every program file, replaces the damaged ones with fresh copies (downloaded, or from the setup file of the same version), puts folders, permissions, the Start menu entry and the database's indexes right, and starts LARIS. Your data and settings stay, and are backed up on the way. If the window itself no longer opens, open `LARIS-Enterprise-<version>.exe` again: missing main files are unpacked anew.

**Uninstall** under **Repair and Uninstall**, or in Windows Settings, Apps, Installed apps. It asks whether to keep the data. Settings and backups are never deleted by it.

**Console** in the window shows what every button did, takes the commands below typed, and follows the server log live. **Open a command window** there opens a Windows one that is ready for them.

**With commands.** Setup asks whether to add the `laris` command to your PATH (also under Settings, or `laris.cmd path on`). Then `laris status`, `laris backup` and the rest work in every new command window, and `laris help` says what each one does. Without it: `"%LOCALAPPDATA%\LARIS Enterprise\laris.cmd" help` (or the folder you chose). The names are those of the Linux tool below; `help <command>` says more about one, and `logs app --follow` shows the log live. Your data is in the same folder: `pgdata` (the database), `backups`, `backup-config`, `logs` and `.env` (settings).

## Windows with Docker

The same window, for a computer that already runs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (larger companies need a paid Docker plan: read its terms). Run `LARIS-Enterprise-Docker-<version>.exe`; setup takes about 10 minutes, most of it downloading. It has its own folder and Start menu entry, **LARIS Enterprise (Docker)**. Both editions use port 5000, so only one can run at a time.

- Turn on "Start Docker Desktop when you sign in" (Docker Desktop, Settings, General): LARIS runs only while Docker Desktop runs.
- Updates are the `laris-<version>.tar.gz` and `.sig` files, as on Linux. **Install security update** refreshes the system parts: do it about once a month.
- With commands: `powershell -ExecutionPolicy Bypass -File enterprise\laris.ps1 help` in `%LOCALAPPDATA%\LARIS Enterprise (Docker)`. Options are written the PowerShell way (`-Domain` for `--domain`).

**Moving between the two Windows editions, or to Linux:** back up, copy the newest `laris-*.sql.gz` from the `backups` folder, set the other one up, and put that file back there. Then remove the first one.

## Linux

### What you need

- Ubuntu 22.04, 24.04 or 26.04, or Debian 12 or 13, on a 64-bit PC or ARM computer, with 2 GB of memory or more and 5 GB of free disk. LARIS runs in **Docker** (24 or newer, with Compose 2.20 or newer). Setup checks it, and if it is missing or too old, offers to install it from Docker's own address. Other Linux systems work too when Docker is already there.
- A **licence key** bound to the owner's email. It comes from us.
- For HTTPS on your own address: a name (for example `laris.yourcompany.com`) that points at the machine, and ports 80 and 443 open to it. Without a name LARIS answers on `http://127.0.0.1:5000` only, which suits a trial or your own reverse proxy.

### Install (about 10 minutes, most of it the first build)

```sh
sudo bash LARIS-Enterprise-<version>-linux.run
```

One file, about 10 MB. It checks itself for damage, asks for the folder (`/opt/laris`), the web address, the business and the owner, and does the rest. The same file updates a LARIS that is already there. To answer everything at once:

```sh
sudo bash LARIS-Enterprise-<version>-linux.run --domain laris.yourcompany.com \
  --business "Your Business" --owner-name "Your Name" --owner-email you@yourcompany.com
```

`--help` lists the choices, `--check` only checks the file, `--unpack <folder>` only unpacks it, to look inside before you run it. Our public licence key is built in: it can check a licence and an update, never make one.

Leave an option out and it asks. The tool checks Docker, disk and memory first and says what is missing. It makes every secret itself (the database password, the app's restricted database login, the security key), saves them in `.env` readable by the administrator only, **closes public sign-up** (people join by invitation from the owner), builds and starts everything, creates the first owner and prints the address and a one-time password.

Then:

1. Sign in, open **Licence**, and activate the key we sent (it only works for the email you gave).
2. `laris ai cloud` to keep every AI feature (chat, voice notes, photo reading) through LARIS Cloud under your plan's monthly numbers, or services of your own: see AI services below.
3. A second backup place: `laris places add folder "Shop USB" --path /media/usb`, or `laris offsite` for storage you own online. Copy `backup-config/backup.key` somewhere safe outside the machine.
4. `laris doctor`.

### AI services

LARIS asks the first service in your list. The next one is asked when one fails or has reached the limit you set. Any service that speaks the OpenAI way will do.

```
laris ai                                   the list, this month's calls, warnings
laris ai cloud                             LARIS Cloud first (counted in your plan)
laris ai own KEY                           ILMU first, with your own key
laris ai models http://localhost:11434/v1  which models a service has
laris ai add "Office AI" --url http://localhost:11434/v1 --text qwen3:8b --limit 3000 --warn 2500
laris ai change "Office AI" --move up      also --name, --url, --key, --text, --photo, --voice, --limit, --warn, --off, --on
laris ai test                              asks each one something small
laris ai remove "Office AI"
```

With `laris.ps1` (Windows with Docker) the options are written `-Url`, `-Text`, `-Limit` and so on. A key is asked for and never shown again. An address with `http://` is accepted only on your own computer or network.

In Docker, `localhost` means the container, so LARIS reaches the computer as `host.docker.internal`. Ollama listens to its own computer only: on Linux set `OLLAMA_HOST=0.0.0.0` for it and keep port 11434 closed to others in your firewall. Docker Desktop on Windows needs no change.

**Move it.** `laris move /the/new/folder` backs up, takes LARIS with its settings and backups to another folder, and goes back by itself if it does not start there. The database is in Docker and stays where it is. The old folder is left for you to delete.

### AI control

An AI tool (Claude Code, Claude Desktop, Antigravity, or any other that takes MCP servers) can look after the server. Page **AI control** in the window, or `laris aitools` on Linux. `enterprise/aitools.py` holds all of it.

- **How it is reached**: the AI tool starts `laris mcp` and talks to it through a pipe (MCP over stdio). No port is opened. On Linux the AI tool is usually on another computer: it gets an SSH key whose line in `authorized_keys` starts with `restrict,command="..."`, so that key opens AI control and nothing else. `laris aitools add NAME` prints the ready lines.
- **Off at first**. `laris aitools on` and `off` count for all connections at once, also for one that is already running: the choice is read again at every call.
- **What it may do** is a fixed list of 21 tools, 9 for looking and 12 for changing. For each one: off, ask, on. Three starting points: `--may look`, `care`, `full`. The AI tool can only send values that were checked; it can never give a command, a file name or a setting of its own.
- **Always asks**: stop, repair, install_update, roll_back. The answer to the AI tool is a number; you allow it in the window or with `laris aitools yes NUMBER`. One yes holds for the same tool with the same values, once, for 15 minutes.
- **Never offered**: restore, uninstall, reset-owner, devices, licence, signin, domain, anywhere, site, chats, offsite, config set, and aitools itself.
- **Hidden from it**: contacts, names, network addresses and folders (each can be switched off), and your own words (`--words "Projek A; Siti"`). The AI tool reads `[EMAIL_1]`; the same thing keeps the same word while it runs. Passwords and keys are always hidden.
- **Also**: an end date (`--until`), the most changes an hour (`--per-hour`, 10 at first), a pause, a new key (`--new-key`), and a log of every call (`laris aitools log`): when, who, what, and how it ended, never what was read.
- **Where it is kept**: `backup-config/ai-tools`, readable by you and the administrators only. Of a key only its hash.

**What it cannot protect against**: an AI tool that may also type commands on the server computer, as the same user or as administrator, can do what that person can do. Do not give it a terminal there as well.

**Records** (quotes, customers, prices, orders) are not part of this. They are opened inside LARIS, for each business: Settings, Connect to external platforms, with its own limits and masking. Reading of records by the assistant is under AI settings, and works with an AI on your own computer too.

LARIS on Windows with Docker does not have AI control yet. On Linux it needs Python 3.10 or newer on the server itself.

### Telegram and WhatsApp

Customers write to your own Telegram bot or your own WhatsApp Business number, and LARIS answers from it. In the window: **Telegram, WhatsApp**. In LARIS: Settings, Channels. Or:

```
laris chats                                what is connected
laris chats telegram new                   the LARIS bot makes one: open the link it shows, confirm in Telegram
laris chats telegram                       asks for the token @BotFather gave you
laris chats whatsapp --number ID           asks for the access token and the app secret
laris chats telegram off                   with several bots: --bot NAME
laris chats whatsapp off
```

(`laris.cmd chats` on Windows. With Docker on Windows: `-Number ID`, `-Bot NAME`.) With several businesses on one server, add `--business NAME`.

- **Telegram** works at once, also on a computer without a web address: LARIS asks Telegram for new messages itself, so nothing outside has to reach your computer. What is sent while it is off is answered later, up to a day. Your people link their own Telegram to the same bot (Account, Link my Telegram). Use a bot that no other program reads.
- **Two ways to a bot.** The LARIS bot in Telegram (@LarisNiagaBot) makes one for you: press the button, press Start, confirm the name. It needs an active licence key and the licence service. Or make it with @BotFather and paste the token. Bots of either kind talk to this server directly: customers' messages never pass through LARIS. For a bot it made, our service notes its name, your licence number, the business name and who made it. Telegram also lets the LARIS bot ask for that bot's token and replace it; we hand the token to your server once and do not keep it. If you do not want that, use @BotFather.
- **Up to 10 bots** for one account, for example one for each branch. All of them answer for the same business. Each can have its own welcome message, help message and language (Settings, Channels, More bots); opening hours are the business's. LARIS answers a customer through the bot that customer last wrote to. The first bot also reaches your own people. When you disconnect the first one, the next oldest takes its place and uses the business's words.
- Send **/mybots** to the LARIS bot, or open its page, to see how many bots you have and change the name and texts Telegram shows for each.
- **WhatsApp** needs an app at [Meta for developers](https://developers.facebook.com/apps) with WhatsApp added. Take the phone number ID and a permanent access token (a system user token; the one Meta shows first stops after a day) from there, and the app secret from App settings, Basic. LARIS checks all three with Meta before it saves them.
- LARIS can then send on WhatsApp. To receive, it needs a public web address with HTTPS, because Meta delivers messages nowhere else: use **Reach it from anywhere** or your own address. Then enter the Callback URL and the Verify token that LARIS shows at Meta, WhatsApp, Configuration, and subscribe to **messages**. After changing the web address, enter the new Callback URL at Meta; nothing else changes.
- Tokens are kept encrypted with this server's `SECRET_KEY`. After moving to another computer without the old settings, connect both again.

### Limits and alerts

Keep room on the computer for other programs, and be told before something goes wrong. In the window: **Usage and limits**. Or:

```
laris limits                                     what LARIS uses, your limits, whom it tells
laris limits --cores 2 --memory 4 --disk 50      memory and storage in GB; 0 takes a limit away
laris limits --at 80                             tell me from 80 percent of a limit
laris limits tell telegram
laris limits tell whatsapp --number 60123456789
laris limits tell email --to you@example.com
laris limits tell hook                           asks for the address of a chat channel
laris limits tell telegram off
laris limits test                                sends a message to all of them now
```

(`laris.cmd limits` on Windows. With Docker on Windows: `-Cores 2 -Memory 4 -Disk 50 -At 80`, `-Number`, `-To`.)

- **Processor cores and memory** are kept by Windows or by Docker, for LARIS and its database together. LARIS starts again when you change them. With Docker the memory is shared out: half for LARIS, a quarter for the database, the rest for backups and the web address.
- When LARIS needs more memory than you allow, it stops and is started again. Start with 2 GB or more, and look at the measured use after a busy day.
- **Storage** counts the database and the backups on this computer. Past the limit, photos and files that people add are refused. Everything else goes on, also photos that customers send in a chat, so make room soon.
- **Alerts** come when LARIS is near a limit, the disk is nearly full, a backup failed or is late, an AI service stopped working, or the licence ends soon. One message when it begins and one when it is over, not one every minute.
- **Telegram** goes through your own bot to every owner who linked their Telegram (Account, Link my Telegram). **WhatsApp** lets a business write first only within 24 hours after you wrote to that number, or with an approved template, so choose a second place too. **Email** needs email set up on this server. **A chat channel** is an incoming webhook of Slack, Discord, Google Chat or Mattermost; whoever has its address can write there, so it is kept encrypted.
- The alerts come from LARIS itself. When the whole computer is off, nothing can be sent.

## Looking after it

Type `laris` alone for a menu with everything below, or give the command: `laris status`.

| I want to | Command |
|---|---|
| See that it is running | `status` |
| Find out what is wrong, and how to fix it | `doctor` (plain words, one fix per problem) |
| Get a file for support | `doctor --bundle` (two files; no passwords, keys or customer data), then send them at https://larisniaga.com/#/report?app=enterprise |
| See what takes the space, and how every backup place is doing | `usage` |
| Set how much of the computer LARIS may use, and be told on Telegram, WhatsApp, email or a chat channel | `limits` (above: Limits and alerts) |
| Read the log | `logs [app\|db\|backup\|caddy\|anywhere\|all]`, only some lines with `--level WARNING,ERROR` |
| Stop, start, restart | `stop`, `start`, `restart` |
| See whether LARIS starts with the computer and what was started again; turn that on (with sudo) | `startup`, `startup on` |
| Fetch your licence by signing in with your LARIS account in a browser, on this or any other device | `signin` |
| See whose LARIS this is, or put in another licence key | `licence`, `licence KEY` (below: Whose LARIS is this) |
| Change a setting | `config set NAME value` (`config list` hides secrets) |
| Change the web address | `domain new.address.example` (or `domain --none`) |
| Let people reach it from anywhere, without a domain or router settings | `anywhere kedai-ali` (or `anywhere off`) |
| Open LARIS with a home page of our own | `site on`, `site off`, `site php on` |
| Forgot the owner's password, or lost the phone and the recovery codes | `reset-owner` (it also switches two-step sign-in off for that person) |
| No approved device is left (below: Only devices you approved) | `devices`, `devices approve CODE`, `devices off` |
| Back up now / put a backup back | `backup`, `restore backups/<file>.sql.gz` |
| Choose where copies go, when, and what is in them | `places` (below: Backup places) |

Backups run every day by themselves into `./backups`. That does not survive a broken disk, so add a second place.

### Backup places

Any number of places (three folders at most with Docker), each with its own times, contents and turn. In the window: **Backups**. As commands, the same on every system (with `laris.ps1` write `-At` instead of `--at`, and so on):

| I want to | Command |
|---|---|
| See the places and how the last copies went | `places` |
| Add another disk, a USB disk or a network folder | `places add folder "Shop USB" --path E:\laris` |
| Add storage we own online (Cloudflare R2, Backblaze B2, AWS S3, MinIO) | `places add s3 "My bucket"`, or `offsite`: it asks for the address and the keys |
| Use LARIS Cloud, 1 GB free | `places add cloud`: your licence key opens it, there is nothing else to fill in |
| Choose the times and days | `places change "Shop USB" --at 03:00,15:30 --days mon,fri` (`--at daily`: once a day at any time) |
| Choose what is in it, beside the records | `places change "Shop USB" --what files,settings,site` (`--what records`: nothing else) |
| Choose the order, and how long copies stay | `--move up`, `--keep 30` (the newest seven always stay) |
| Pause or stop | `places change "Shop USB" --off`, `places remove "Shop USB"` (the copies there stay) |
| Prove that a copy works | `places test "Shop USB"`: puts it back beside the real data and compares. Runs by itself once a month for each place |
| Get a copy back | `places get "Shop USB"`, then `restore` the file it names |

All places get the same moment: LARIS copies the database once and sends it in your order. A place that fails does not hold up the others, says why, and is tried again after an hour. A copy that was missed because the computer was off is made when it is on again. Everything that leaves this computer is encrypted with `backup-config/backup.key` first; without that file nobody can open the copies, us included. A folder you add gets a small file named `.laris-backups`: it tells LARIS that the disk is really there. A copy without photos and files restores with an empty dot in place of every picture.

**LARIS Cloud.** The copy is encrypted on your computer with `backup.key`, which never leaves it, and goes straight to our online storage. We see a file name with a date and a size, nothing else. When the 1 GB is full the oldest copies make room, but the newest whole one always stays until the next has arrived; a copy too big for that is refused with the reason, and leaving photos and files out usually makes it fit. After a broken computer: set LARIS up again, put your old `backup.key` into `backup-config`, then `places add cloud` and `places get "LARIS Cloud"`. The copies belong to the email address of your licence, so a renewed key finds them too, and an ended licence can still fetch and delete them.

## Updating

What each version brings is in [enterprise/CHANGELOG.md](../enterprise/CHANGELOG.md), and in the window under **What's new**.

**Codebase update.** `laris update` looks for a newer version on our site, asks, and installs it. `laris update --check` only looks.

A server that is not set up as offline looks once a night and tells the owner in `laris status` and in the menu. It installs nothing by itself unless you say `laris update --auto on`; or with a time, `laris update --auto 03:30`; then it does so at that time (02:00 unless you say otherwise), by the clock and time zone of that server, and a version that failed is not tried again. An offline server contacts nobody by itself.

With a file you have, and its `.sig` beside it:

```sh
laris update LARIS-Enterprise-<version>-linux.run
```

It checks the signature against the key your server already trusts (a damaged, changed or foreign file is refused and nothing is touched), takes a backup, keeps the old version, replaces the code, rebuilds, and **goes back by itself if the new version does not start**. It will not install the same or an older version unless you add `--force`. Your data, settings and backups are never replaced.

**Release or Nightly.** Every server starts on **Release**. **Nightly** gets the same signed versions earlier, as soon as we have them, with faults nobody has seen yet: use it on a second computer. Choose under **Settings**, **Advanced settings**, or with `laris channel nightly` and `laris channel release`. Choosing installs nothing by itself. A server that leaves Nightly keeps its version until a release is newer.

On Windows it can also go back at once: **Go back to the release now**, or `laris.cmd channel release --now`. LARIS backs up, makes a new database in the form the release knows, copies every table and column both know, and compares the two. It names what the release has no place for; that stays in the backup. If a row does not fit, or the release does not start, everything is as it was. `rollback --with-data` returns to the Nightly version with all its data. On Linux, wait for the release to catch up. The Docker edition for Windows updates from files, so it has no channels.

**Security update.** `laris security` rebuilds with fresh base images (operating-system layers of LARIS, the database and HTTPS), same code, with the same backup-first and automatic go-back. `doctor` warns when the image is over 90 days old. Updating the host's own operating system (apt, dnf) stays your job.

**Rollback to Previous Version.** `laris rollback` puts back the version from before the last update. If the new version changed the data in a way the old one cannot read, `rollback --with-data` also puts back the backup taken just before the update.

**Repair.** `laris repair` builds LARIS again from scratch, makes its containers new and refreshes the database's indexes. Your data and settings are kept.

## Removing it

`laris uninstall` stops LARIS, removes its images and its database, after saving a last backup in a new folder in your home folder (`laris-final-backup-<date>`: the database dump, the settings and the backup key). It holds secrets, keep it private. The database is started for this if it was stopped, and if the backup cannot be made nothing is removed. You must type the word `uninstall`.

- `--keep-data` leaves the database, backups and settings; `laris start` brings LARIS back.
- `--purge` also deletes the install folder.

## Reach it from anywhere

`anywhere kedai-ali` (in the window: Settings, Reach it from anywhere) gives this server an address of ours. LARIS and its data stay on your computer; only the way in is new.

- You need: an activated licence key, the licence service switched on, and the computer on and online. No domain, no certificate, no open ports: the server opens the connection itself, with Cloudflare's program `cloudflared`.
- People's traffic goes from their device through Cloudflare to your computer. It does not pass through our servers. Cloudflare handles the HTTPS, so it could technically see the traffic. If you do not want that, use your own address (`domain`).
- If the internet is down, LARIS still works at `http://127.0.0.1:5000` on the server itself.
- One licence has one address. A new computer with the same licence takes the same name again: do the same command there, and turn the old one off.
- `anywhere off` closes the way in and gives the address back. Somebody else can then take it. The address also ends when the licence is withdrawn.
- Your own domain and an address of ours cannot be used at the same time.

## Your own home page

An own server opens with its sign-in page. `site on` (in the window: Settings, Your own home page) puts a page of your own in front of it, at `/site/`; people who are signed in go straight to LARIS as before. The first time you get a simple page to start from. Change the words in `info.xml` (name, opening hours, address), or replace everything.

| | |
|---|---|
| Where the files are | the `site` folder inside LARIS's folder. On Windows also any other folder: `site on D:\my-page` |
| The first page | `index.html`, `index.htm` or, with PHP on, `index.php` |
| What it may be made of | HTML, CSS, JavaScript, XML and JSON as data, pictures, fonts, PDF, video (mp4, webm), text and csv, and PHP. Other files are not shown |
| The way to LARIS | a link to `/#/login` |
| A change | shows as soon as you save the file |

**PHP** is off until you turn it on. Windows: get PHP from https://windows.php.net/download (any x64 zip), unpack it, and choose its `php-cgi.exe` (`site php C:\php`); keeping that PHP up to date is up to you. Docker and Linux: `site php on` builds it in, and `security` keeps it up to date.

What to know:

- Everything in the folder can be opened by anyone. Keep nothing private in it.
- The pages are sealed off from LARIS in the browser, because they share its address: their scripts cannot read a LARIS sign-in, its records, or use `localStorage` and cookies.
- PHP pages reach only the files in this folder, start no other programs, take no uploads, send no mail and stop after 15 seconds. It is a fence, not a wall: use only PHP you trust.
- The daily backup does not include the folder: keep a copy.

## Whose LARIS is this

The business stands beside every page of the Windows window. **Licence and owner** (or the command `licence`) also shows the owner, the address the licence was issued to and the end of the key.

To change it, sign in there with the other LARIS account (`signin`), or put in another key: `licence KEY`. Records, people and settings stay. A key works for the owner whose address it was issued to. When nobody here has that address, `licence KEY --owner "Owner's name"` gives it to that owner, who signs in with it from then on; whoever sits at the server may do that, as with `reset-owner`. An address from `anywhere` belongs to one key: turn it off first, and on again afterwards.

## Two-step sign-in and QR codes

Each person switches it on for themselves: Account, Two-step sign-in. One way or more, and at sign-in they choose which to use:

| Way | Needs |
|---|---|
| Any authenticator app: Google Authenticator, Microsoft Authenticator, Aegis and others | Nothing: works without internet and without a web address. The server's clock must be right |
| Approve on the phone with the LARIS app | An https address for your server (Reach it from anywhere, or your own domain) |
| A code by email | Email set up on your server |

An owner can ask everybody for it: Settings, Advanced, Two-step sign-in for everybody (switch on your own first). Whoever has none then sets it up before LARIS opens for them.

With an https address people can also sign in by scanning the QR code on the sign-in screen, and Account, LARIS on your phone shows a QR code that opens your server in the app. Somebody lost the phone and the recovery codes: `reset-owner` for the owner; the owner does it for the others.

## Only devices you approved

An owner switches it on in LARIS: Settings, Advanced, Approved devices. From then on the right password is not enough: a new computer, browser or phone waits until an owner approves it. The device it is switched on from and the owner's own paired phones are approved at once; everybody else is signed out and asks again.

Approve or refuse in LARIS, in LARIS Desktop, from the link in the owner's email (when email is set up), or on the server: `devices` lists them with a short code, then `devices approve CODE`, `devices refuse CODE`, `devices remove CODE`. `devices off` lets any device in again. In the window: Settings, Approved devices.

| Good to know | |
|---|---|
| The server's own computer | With LARIS for Windows without Docker it can always sign in at http://127.0.0.1:5000. With Docker, use `devices` |
| One browser is one device | Clearing its cookies, or a private window, makes it a new one |
| Why not a list of MAC addresses | A website never sees a MAC address, it does not cross a router, and anybody can copy one. LARIS gives each device its own secret instead |
| API keys and AI tools | Not affected: they have their own on and off |

## The licence and the 14 days

An Enterprise key is checked offline against the public key; seats and expiry come from the key. Your server takes only a LARIS Enterprise key: a key for a plan on our website is refused.

With the licence service on (the default; `--offline` at install turns it off), the server asks `LARIS_CLOUD_URL` every 15 minutes whether the key was withdrawn. **If it cannot get an answer for 14 days, changes pause** (the app turns read-only; nothing is lost) until it can: the owner sees a banner for the last 7 days and a **Check now** button once paused. A withdrawn key stops working at once. With `--offline` there is no check at all and only the key's own expiry applies (ask us for such a key).

## What leaves your server

- The licence check (if on): the licence key, every 15 minutes, to `LARIS_CLOUD_URL`. The key holds the owner's email address, the name of the business, the plan and the seats; nothing else is sent.
- With AI services in your list: the text, audio or photo of a request that uses AI, to the first one that works (details in text are masked first; audio and photos are not). One on your own computer or network: nothing leaves. An empty list: nothing, and the AI features are off.
- With `anywhere`: what people do in LARIS from outside, through Cloudflare. Without it: nothing.
- Time checks (UDP 123 to a public time service), used so the licence cannot be cheated with the clock. A server that cannot reach one keeps working; setting its clock back pauses changes.
- Email, WhatsApp and Telegram only if you set them up. Alerts (which limit, how much is used; nothing about your customers): only to the places you chose.
- Docker image downloads when you install or update.

## Your own proxy or certificate

LARIS listens on `127.0.0.1:5000` and trusts the forwarded address header only because nothing else can reach that port. Point your own proxy at it, install with `--no-tls`, then `config set APP_PUBLIC_URL https://your.address`. Keep the proxy the only way in.

## When something is wrong

Run `laris doctor`. It checks the host (Docker, services, disk, certificate, image age) and LARIS itself (settings, database, business separation, every licence and its link, time, backups, email) and prints a fix for each problem. Common ones:

- **"Cannot reach the licence service"**: the server's internet or DNS is down; fix it and press Check now in the app.
- **HTTPS does not come up**: the address does not point here, or 80 and 443 are blocked: `logs caddy`.
- **Backups stale**: `logs backup`; check the bucket keys.
- **Disk nearly full**: free space; the database stops when the disk fills.

## For us (the vendor)

- A version is three numbers, with `.ALPHA`, `.BETA` or `.RC` behind them until it is final: 2026.0.0.ALPHA, then 2026.0.0.BETA, 2026.0.0.RC, 2026.0.0, 2026.0.1.ALPHA. An update only goes up in that order, and never installs the same version again.
- Before a release: raise `VERSION` and write its part in `enterprise/CHANGELOG.md` (a test fails without it). Changes to the website or server alone do not start the `enterprise` run, so start it by hand for the release commit.
- Make a release from a clean commit: `python scripts/release.py make --key ~/.laris/license_private.pem`. It signs the version and file hash; the customer's server verifies with the public key it already has (the same key that signs licences, so protect it). Use the key whose public half is `LICENSE_PUBLIC_KEY` on larisniaga.com: a release or licence signed with any other key (an older `~/.laris/license_private.pem`, say) is refused by the customer's copy.
- Issue an Enterprise key: `python scripts/issue_license.py issue --email owner@theircompany --plan enterprise --seats 50 --days 365` (or from the licence desk page). Plan `enterprise` is requestable from the Pricing page like any other plan.
- The Windows programs: open the `enterprise` run for the release commit in GitHub Actions (start one by hand with **Run workflow** when it did not run) and download **LARIS-Enterprise** (nothing else needed) or **LARIS-Enterprise-Docker**. The run's log shows the SHA-256 to send along. For updates, sign the standalone one: `python scripts/release.py sign LARIS-Enterprise-<version>.exe`, and send the `.exe` and `.exe.sig`. To put them on the website, copy both `.exe` files, the `.exe.sig` (without it, servers cannot update over the internet) and then a `latest.json` (`{"version", "files": [{"name", "size", "sha256"}]}`) to `downloads/enterprise/` on the server; `/download/enterprise` shows them at once. For the Nightly channel, copy the files and write the list to `nightly.json` instead: only servers on Nightly see it. When that version has held up, copy `nightly.json` over `latest.json`: the same files, no new build and no new signature. Set the repository variable `LARIS_LICENSE_PUBLIC_KEY` once and customers do not have to paste the key.
- The standalone program carries its own PostgreSQL, Python, Caddy, Tesseract, cloudflared and rclone, so their security fixes reach customers only when we raise the versions in `enterprise/windows/build.ps1` and release. Look at them once a month.
- The licence service is this same server run with `LARIS_CLOUD=1` and the licence private key held only there (`src/api/cloud.py`). It keeps backup copies of own servers once the four `CLOUD_BACKUP_` settings are there (docs/licensing.md). It hands out addresses once `STORE_DOMAIN` and the three `CLOUDFLARE_` settings are there (docs/STORES.md); until then `anywhere` says so.
- `.github/workflows/enterprise.yml` tests all three ways on every change to this kit: install, activation, health check, backup and restore, update, a refused update, going back and removal. The standalone program is also tested with a crash, an update that does not start, HTTPS and off-site copies to a test storage server.
