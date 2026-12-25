# One LARIS, a database for every business

Three ways to run LARIS. The code is the same in all of them.

| | Where it runs | How people reach it |
|---|---|---|
| **LARIS Cloud** | our servers, up to 32 (at most 128) businesses in one running LARIS | the front page, then the business's own address |
| **Own server** | a computer at the business (LARIS Enterprise) | in the office directly, or through the same front page |
| **All local** | a computer at the business | in the office only; we check the licence and nothing else |

This page is about the first one. It is off until `STORE_DOMAIN` is set.

## What is shared and what is not

```
                       laris.example  (front page, licences, tickets)  --->  main database
                      /
one running LARIS  --+-- kedai-ali.laris.example  ------------------------->  store_4f2a...  (own login, own password)
                      \
                       mei-printing.laris.example  ----------------------->  store_91bc...  (own login, own password)
```

- **Shared:** the program, memory, processor, the PostgreSQL server.
- **Separate:** the database. Each store is a complete LARIS database with one business in it. It has two logins of its own (one for daily work, one for updates), and neither may enter another database. A mistake in one query cannot reach a neighbour, because the neighbour is not in the database it is talking to.
- The rules on every row (`db/rls.sql`) stay switched on inside each store as well.
- The web address decides which database a request uses (`stores.Door`, before anything else runs). A sign-in from one address is worth nothing at another.

## The key

Every store has a random 32-byte key. The passwords of its two database logins are made from it. **The key is not written down anywhere on the server.** What is kept are copies, each sealed with something only a person has:

| Sealed with | Made when | Gone when |
|---|---|---|
| a person's password | they sign in, or set a password | they leave, or change it |
| a signed-in browser or desktop app | once a day while in use | they sign out, or after 40 days unused |
| the recovery code | the store is made; the owner sees it once | the owner makes a new one |
| the server | only if the owner asks for it (`PUT /api/store/keep-open`) | the owner switches it off |

A store is **shut** after a restart. The first person who signs in, or whose browser is still signed in, opens it for everybody. From then on the key is in the memory of the running program.

While a store is shut:

- its customer links and incoming messages answer 503 with `store_locked`; WhatsApp and Telegram try again later by themselves,
- its reminders and other timed jobs wait,
- Google, passkey and phone sign-in cannot open it: they prove who somebody is, but they do not carry a key.

An owner who would rather have messages answered at night can let the server keep a copy. Then the lock no longer protects against somebody who has the whole server.

**If everybody forgets their password and the recovery code is lost, nobody can open the store through LARIS.** The person who runs the database server can still reach the files.

## Who holds the master login

PostgreSQL has one login that may enter every database. The app does not have it. A small program beside it does, the **maker** (`src/maker.py`). It can do two things for the app: make a store's database, and remove one. It gets the hashes of a store's passwords, never the key, and has no way to read a store.

- Signing in and daily work do not use the maker. If it is down, only making and removing stores waits; a new sign-up then stays in the main database.
- It removes at most three stores in 24 hours, so that nobody can wipe them all through the app. The rest are tried again later.
- It brings the main database up to date when it starts, and the app waits for that. A store is brought up to date when it is opened, with its own login.
- With `STORES_HELPER` set the app refuses to start if it can still see the master login, and without a maker no store is ever made.

LARIS Enterprise has one business in one database and does not use this.

## What this protects against, and what it does not

It protects against a fault in LARIS that mixes up businesses, and against somebody who gets hold of the daily database login, the main database, or a store's address. Somebody who takes over the app itself can read the stores that are open at that moment, and those whose owner lets the server keep a key, but not the ones that are shut.

It does not protect against somebody who controls the server itself. They can read the memory of the running program, or the database files on the disk. For a business that wants nobody else to be able to, the answer is its own server.

## One store cannot use up what all share

| Limit for each store | |
|---|---|
| Requests worked on at the same time | 10. More wait in the store's own line, and after 20 seconds get 503 `store_busy` |
| Connections to the database | 20 for each of its two logins |
| One question to the database | 60 seconds, and 1 GB of temporary files |
| A change left open | ended after 5 minutes |

PostgreSQL cannot share out processor time, memory or disk speed between databases. A store that needs its own share of those belongs on a server of its own.

## Settings

| Name | Meaning |
|---|---|
| `STORE_DOMAIN` | `laris.example`: stores live at `<name>.laris.example`. Needs a DNS record and a certificate for `*.laris.example`. Unset: everything as before |
| `STORES_MAX` | how many stores this LARIS takes: 32, at most 128 |
| `COMPOSE_FILE` | `docker-compose.yml:docker-compose.stores.yml`: starts the maker, and takes the master login away from the app |
| `STORES_HELPER_KEY` | the secret between the app and the maker, 32 characters or more (`openssl rand -hex 32`) |
| `LARIS_APP_PASSWORD` | the app's own database login; letters and digits only |
| `SECRET_KEY` | must be set and must not change: the sealed copies are found with it |

New sign-ups get a store as soon as their email is confirmed. Businesses that were there before stay in the main database until they are moved.

PostgreSQL needs room for the connections: one LARIS keeps a few idle ones and opens more under load, whichever store they are for. The default of 100 is enough for one LARIS.

## Own servers behind the same front door

A business with its own server can have an address here too: `<name>.laris.example` then leads to its computer through a Cloudflare Tunnel, and the front door page sends its people there. Its data, keys and traffic never come to this server; we hold only the name, the licence number and the tunnel's number (`stores` with `place = 'away'`, `src/tunnels.py`).

| Name | Meaning |
|---|---|
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_ZONE_ID` | the Cloudflare account and the zone of `STORE_DOMAIN` |
| `CLOUDFLARE_API_TOKEN` | a token with only Account: Cloudflare Tunnel: Edit, and Zone: DNS: Edit for that one zone |

All three and `STORE_DOMAIN` are needed; otherwise no address is given out. Each own server uses one DNS record and one tunnel. Cloudflare allows 200 DNS records in a new free zone and 1,000 tunnels in an account.

## Backups

`scripts/backup.sh` writes the main database and one file per store, and sends each one off the machine encrypted when that is set up. The main database's file holds the sealed keys: a store's file is of little use for a running LARIS without it.

To put one store back (`ID` is the 12 characters after `store_`):

```bash
psql "$MAIN" -c "drop database store_ID with (force)" -c "create database store_ID owner store_ID_owner template template0"
psql "$MAIN" -c "revoke connect, temporary on database store_ID from public" -c "grant connect, temporary on database store_ID to store_ID"
gunzip -c store_ID-<time>.sql.gz | PGOPTIONS="-c role=store_ID_owner" psql -v ON_ERROR_STOP=1 "$STORE"
psql "$MAIN" -c "set laris.tenant = '*'" -c "update stores set rev = '' where id = 'ID'"
```

Then restart LARIS. The empty `rev` makes it give out the rights inside the store again when it is next opened.

## Not done yet

- Moving a business that is already in the main database into a store.
- A licence request from inside a store reaches us by email only, not on the Issue licences page.
