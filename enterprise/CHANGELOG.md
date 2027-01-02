# LARIS Enterprise: what changed

## 2026.0.11.ALPHA

### New

- LARIS Builder: make your own forms and share the link. Every answer arrives as an enquiry, and you choose how long answers are kept
- Connect your own n8n, with three ready-made workflows to start from
- Codex and OpenClaw can be connected as AI tools too, and Support has a guide for each
- No limit on people, or on lookups by your own AI tools

### Your customers

- Customers waiting for a first answer show on Home and in the menu
- Two customers with the same phone number or email are pointed out. Join them, keep them apart, or separate them again
- The enquiry form speaks the customer's language, and the page after an online payment says what really happened
- A customer can ask for a person. The automatic answers stop in that chat, and you answer from Enquiries, in WhatsApp or Telegram
- Set your own opening hours for each day, with breaks, nights past midnight and holidays with a message of their own. Or be open 24 hours
- Asking for a review shows the message first, and nobody is asked after a delivery that had a problem

### Your papers

- Quotes a colleague prepared show on Home and under Approvals for the person who approves them
- An order can finish without a signature, with the reason
- Sending a quote asks for a missing phone number or email there and then
- Number quotes, invoices and other papers your own way, and carry on from your last number
- An AI tool may suggest a new look for your papers, if you allow it. Nothing changes before you press Use it

### Your shop page

- Use your own website as the shop page: upload one zip, and LARIS fills in your products. A starter website is there to begin with
- A shop link without its name now says what is wrong

### People and safety

- Erasing a customer clears every personal detail
- With Docker, the database has no way to the internet
- Give one owner power, such as approving quotes or issuing invoices, to a role without making the person an owner. All are off until you turn them on
- Your business has its own time zone, for due dates, reminders and reports
- Tabs of the same browser share one sign-in
- The activity log says what was changed by name

### Mended

- Revenue, performance and long lists stay quick with years of records, and old unfinished work no longer drops off a list
- Backups to Cloudflare R2 finish, and a backup made while LARIS is starting tries again
- When only Telegram, WhatsApp or the AI is down, LARIS says which one and goes on working
- Pages fit phones and tablets, and Tamil has no gaps in the app
- One recurring invoice with a problem no longer holds back the others
- LARIS comes back by itself after Windows restarts, also on a server that was updated from an older version
- Stop says that LARIS stays off after a restart too
- Dates on papers made before 8 in the morning could be a day early, and a quote could end at 8 in the morning of its last day
- Allowing an AI tool to see orders was refused while connecting it
- Opening Settings no longer changes the theme you chose
- When the AI messages of the month ran out, a customer who was promised a person was not kept in Enquiries

## 2026.0.10.ALPHA

### Updates when it suits you

- Choose the time new versions install themselves. It is the time on your own server, in your own time zone, and the page shows that clock
- On Linux: laris update --auto 03:30
- With Docker, backup times follow the clock of your own server too. They followed Malaysian time

### AI control

- New page. An AI tool on your computer, such as Claude Code, can look after this server: read the health check and the log, make and test backups, set limits, restart, install an update
- It is off until you turn it on. Every AI tool gets its own key, and for each of 21 things you choose no, ask me each time, or yes
- Stopping LARIS, repairing it, installing an update and rolling back always wait for your yes. One yes is for that one thing, once, within 15 minutes
- Give an AI tool an end date, a number of changes an hour, or a pause. One tick stops all of them at once, and a list shows what each one did
- Email addresses, phone and card numbers, names, addresses and folders are hidden before the AI tool reads anything, and so are words of your own. Passwords and keys are always hidden
- No AI tool can put a backup back, remove LARIS, or change passwords, the licence, devices or addresses
- No port is opened. On Linux: laris aitools. LARIS on Windows with Docker does not have it yet
- The page also leads to where you open your records to an AI tool, for each business

### Mended

- Two questions left out the name: before setting a new password, and before removing a setting

## 2026.0.9.ALPHA

### Licence

- A server without internet no longer pauses after 7 days because it cannot reach a time server. Setting its clock back still pauses changes
- Only a LARIS Enterprise key goes into your own server. A key bought for the website is refused, with the reason
- The licence check still gets its answer when our address moves
- A release that carries our public key uses that one, whatever the settings say

### Backups

- Putting a backup back no longer stops when something is still connected to the database

## 2026.0.8.ALPHA

### Limits and alerts

- The Usage page is now Usage and limits: say how many processor cores, how much memory and how much storage LARIS may use, so your other programs keep their room
- Windows or Docker keeps LARIS and its database within the cores and the memory. The page shows what they use now
- LARIS writes to you when it comes near a limit, when the disk is nearly full, when a backup fails, when an AI service stops working and before your licence ends
- On Telegram, on WhatsApp, by email, or in a channel of Slack, Discord, Google Chat or Mattermost. Choose one or all, and send a test
- One message when something begins and one when it is over
- In a command window: laris limits

### QR codes and two-step sign-in

- Sign in by scanning a QR code with the LARIS app, once your server has an https address
- One QR code under Account opens your server in the app, so nobody types its address
- A supplier link comes with a QR code: the other shop scans it and links yours in LARIS Connect
- Two-step sign-in works with any authenticator app, also on a server without internet
- Several ways of two-step sign-in can be on at once: authenticator app, the LARIS app, a code by email. Choose one when you sign in
- An owner can ask everybody for two-step sign-in, under Settings, Advanced

### Only devices you approved

- Switch it on in LARIS under Settings, Advanced: a new computer, browser or phone then waits for your yes, even with the right password
- You approve or refuse it in LARIS, in LARIS Desktop, from the email you get, or on the server itself
- Lost every approved device? Settings, Approved devices in this window, or laris devices in a command window
- With LARIS for Windows without Docker, the server's own computer can always sign in at http://127.0.0.1

## 2026.0.7.ALPHA

### Sign in instead of copying keys

- Setting up starts with Sign in or register: your browser opens our website, you press Allow, and your licence, name and business are filled in here
- Your password stays in the browser. The window and the page show the same code, so you know it is your own setup
- No licence yet? It says so, and you ask us for one on the same page. LARIS can be installed all the same
- On a server without a screen: type laris signin, and open the page on your phone
- Pasting a key still works, also without internet

### Starts by itself, mends itself

- On Windows you choose: when you sign in, or with the computer before anybody signs in. Then LARIS also keeps running when you sign out
- When LARIS runs but does not answer for two minutes, it is started again. So is a database that hangs
- When the whole of LARIS is gone, it is back within five minutes. Stop keeps it off until you press Start
- Overview shows what was started again in the last 7 days, when, and why
- On Linux: laris startup shows it, and sudo laris startup on makes sure LARIS starts with the computer

### Your own AI services

- A new page, AI services: LARIS Cloud, ILMU, OpenAI, OpenRouter, or AI on your own computer such as Ollama. Anything that works like OpenAI will do
- As many as you like, in your order. When one fails or has reached your limit, the next one is asked
- Say which one reads messages, photos and voice notes, how many calls a month at most, and when to warn you
- A new service is tried before it is saved. The list shows how often each was asked and what went wrong
- With only an ILMU key, photos are now read too
- In a command window: laris ai

### Your own Telegram bot and WhatsApp number

- A new page, Telegram, WhatsApp: connect your own bot and your own WhatsApp Business account
- Telegram now works without a web address and without opening a port
- One bot is enough: customers write to it, and your people link their own Telegram to it
- WhatsApp is checked with Meta before it is saved, and the page gives you what Meta asks for
- Tokens are kept encrypted. In a command window: laris chats

## 2026.0.6.ALPHA

### Whose LARIS is this

- Your business's name stands beside every page of the window, in its title and in the question before an update
- A new page, Licence and owner: who owns this LARIS, which address the licence was issued to, and the end of the key
- Another licence or another account: paste the new key there, or type laris licence. Your records, people and settings stay

### Backups in more than one place

- Copies can go to as many places as you like: another disk, a USB disk, a network folder, storage you own online
- LARIS Cloud is one of them: 1 GB free, opened by your licence key. Copies are encrypted on your computer with a key only you have, so we cannot read them. It works once we have switched it on
- Every place has its own days and times, its own contents (photos and files, settings, your home page) and its own number of days to keep
- You choose the order. One place that fails does not stop the others: it says why, and is tried again an hour later
- Copies outside this computer are always encrypted, and each place is tested once a month by putting a copy back beside the real data
- Fetch the newest copy back from any place with one button, or type laris places

### Usage

- A new page, Usage: what LARIS takes on this computer (program, database, backups, logs), what is in the database (photos and files, records, messages, activity log), and what is free
- Every backup place with its size, its last copy, the next one, and why a copy failed. Database and storage in LARIS shows the places too

## 2026.0.5.ALPHA

### Linux

- One setup file. It checks itself for damage, asks a few questions and does the rest; the same file also updates
- Setup checks Docker: is it there, does it run, is it new enough. On Ubuntu and Debian it offers to install it from Docker's own address, and never without a yes
- Type laris alone for a menu: status, health check, log, backups, versions, settings, repair
- The log can show only warnings and errors
- laris update gets the newest version over the internet and checks our signature before it installs anything. A nightly look tells you about a new version; it installs by itself only if you switch that on
- Move LARIS to another folder with one command. It backs up first and goes back by itself if it does not start there
- Setting up never writes over other files, and goes on where it stopped

## 2026.0.4.ALPHA

### Yours, not our website

- An own server opens with its sign-in page and your business's name and logo. Our prices and plans are gone from it
- Your own home page in front of it: start from a simple one, or use your own files in HTML, CSS, JavaScript, XML or PHP
- Reach it from anywhere: an address of ours that leads straight to your computer, with no domain and no router settings. It works once we have switched the addresses on
- No licence yet? Setting up now shows how to reach us

### The window

- Overview shows your licence, people, version, disk space, backups, and the last warnings and errors
- Repair and Uninstall are apart. Repair finds damaged program files and replaces only those
- Updates come over the internet: with one button, or by themselves at night if you want. Rollback to Previous Version undoes one
- The server log shows everything, or only the levels you choose

### Setting up

- Choose the folder LARIS goes into, for example on a bigger drive
- laris can be a command in every command window, and laris help says what each one does

## 2026.0.3.ALPHA

- Custom licences: a key with its own name, seats, limits and parts of LARIS, also without an end date
- Your plan is shown beside your name

## 2026.0.2.ALPHA

- The taskbar shows the LARIS icon for the LARIS Enterprise window: grey while setting up, green afterwards. It showed the one of Windows PowerShell

## 2026.0.1.ALPHA

### The window

- Console: every command the window ran and what it said, a box to type commands yourself, and the server log live
- Copy or save what the console shows, or open a Windows command window that is ready for the same commands
- Setting up lists each step as it happens, and says which one stopped
- Report a problem is at the bottom left of every page, also while you set LARIS up
- The setup file has a grey LARIS icon, so it is not taken for LARIS itself

### Commands

- help and help <command> work, and a typing mistake names the command you probably meant
- logs --follow shows new lines as they are written
- reset-owner and offsite ask for what they need when you type them, and hide passwords

## 2026.0.0.ALPHA

The first LARIS Enterprise.

### Three ways to run it

- Windows: one file with everything inside, with no administrator rights and nothing to install first
- Windows with Docker: the same window, for a computer that already runs Docker Desktop
- Linux: one tool with plain commands, for a server that is always on
- A backup made in one can be put back in another

### Setting up

- The window checks the computer, asks for the licence, the business and the web address, and does the rest
- The owner gets a password on the screen, so no email has to work first
- HTTPS on your own web address
- Strangers cannot make an account: people join when the owner invites them
- A first backup is made right after setup

### Looking after it

- Health check says what is wrong and how to fix it
- Files for support hold no passwords and no customer records
- The Windows program starts when you sign in, and starts LARIS again if it crashes
- A backup every day, and encrypted copies in storage you own
- A new password for an owner who forgot theirs

### Updates

- A file that is damaged or not from us is refused
- Your data is backed up first, and the old version comes back by itself if the new one does not start
- Go back one version, with today's data or with the data from before the update

### Licence

- Works without contact with us if you choose so when installing
- With the licence check on, LARIS keeps working for 14 days without an answer. After that you can still read everything, and changes wait until it gets one

### New in LARIS itself

- Online shop: seven ready-made looks, starter pages, new sections, picture uploads, your page beside you while you change it, and a QR code
- Two-step sign-in with an e-mailed code or a tap on a paired Android phone, beside an authenticator app
- Sign in with Google, if you connect your own Firebase project
- Shipping companies: checked licences, on-time record and ratings from real shipments
- A Support page with guides for the website and every app
- A clear page when LARIS cannot be reached, which tries again by itself
- The LARIS desktop app can use your server: type its address under Advanced on the sign-in screen

### Good to know

- This is an alpha build: try it out before you rely on it for daily work
- The Windows programs are not code-signed yet, so Windows may warn before the first start. Compare the SHA-256 we send you
- The LARIS Enterprise window is in English. LARIS itself is in English, Malay, Chinese and Tamil
