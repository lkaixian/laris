# Licensing

A signed key per organisation. Off unless a public key is configured; then it is enforced. A deterrent for honest customers, not DRM.

## Flow

Normal use is the web issuer page (below); the CLI (`scripts/issue_license.py`) stays for automation. The private key never reaches the server either way.

```
operator's browser (web page)          customer's LARIS server                      customer owner
-----------------------------          -----------------------                      --------------
private key (kept in the browser,
  signs with WebCrypto)
public key -> POST /license/admin/public-key -> license_config row (or env LICENSE_PUBLIC_KEY; env wins over the row)
                                                                                  <- POST /api/license/request {plan, seats}
GET /license/admin/requests <------------ license_requests row + email to LICENSE_ISSUER_EMAIL
sign payload in the browser
POST /license/admin/issue {request_id, token} -> verified, stored on the request, emailed to the requester
  (CLI instead: keygen / requests / issue --email --plan --seats --days [--send]; token sent by hand)
                                                                                  GET /api/license -> offer; POST /api/license/accept-offer
                                                                                  (or paste the key: POST /api/license {key})
                                         verify signature, email == owner's verified email,
                                         not expired by trusted time, licence id unused elsewhere,
                                         seats >= active users -> stored on the tenant, audited
                                         every request: status (cached 60 s) = missing | active | expiring |
                                         expired | invalid | clock_unverified; writes 402 unless active/expiring
```

Token: `LARIS1.<b64url(payload json)>.<b64url(ed25519 signature over the payload bytes)>`; payload `{v:1, lid, email, org, plan, seats, issued_at, expires_at}`. Verification is strict (exact field set, types, ranges, signature). One licence id belongs to one tenant (unique index).

## Issuing from the web page

Platform admin = a signed-in owner whose verified email equals env `LICENSE_ISSUER_EMAIL` (case-insensitive). Everyone else gets 404 from `/api/license/admin/*`. The server only ever holds the PUBLIC key: from env / `src/license_public.key` (source `environment`, cannot be changed from the page) or the one row of `license_config` (source `dashboard`, set by `POST /api/license/admin/public-key`; replacing a key that would stop verifying stored licences needs `confirm:true`). Changing the key also resets the 60 s status cache. A key set from the page is read again within 60 s by other server processes.

`POST /api/license/admin/issue {request_id, token}` verifies the token exactly as activation does, then requires: payload email == the request's email, seats <= requested, plan not above the requested plan (order starter < standard < pro < enterprise; custom only for a request opened as custom), else 422 `token_mismatch`. It stores the token on the request, emails it to the requester and answers `{ok, emailed}`. The customer's `GET /api/license` then carries `offer:{plan, seats, expires_at}` and `POST /api/license/accept-offer` activates it through the same code as `POST /api/license`.

Payload field formats (the signer must match byte for byte; the server checks the same rules as `src/license.py` `_valid`):

| field | type | rule |
|---|---|---|
| `v` | integer | exactly `1` |
| `lid` | string | a lowercase UUID version 4, canonical form `xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx`, new for every licence |
| `email` | string | lowercase, contains `@`, at most 254 characters; must equal the request's email |
| `org` | string | at most 200 characters (may be empty) |
| `plan` | string | `[a-z0-9_-]{1,30}`, normally `starter`, `standard` or `pro` |
| `seats` | integer | 1..10000, JSON number without decimals |
| `issued_at` | integer | Unix seconds (UTC), 0..4102444800 |
| `expires_at` | integer | Unix seconds, greater than `issued_at`, at most 4102444800 (`issued_at + days*86400` in the CLI) |

Exactly these 8 fields; any extra or missing field is refused. `expires_at` = 4102444800 means the licence has no end date.

One exception: `plan` = `custom` also carries `custom`, with exactly these: `name` (1 to 40 characters), `color` (of `COLORS` in `src/license.py`), `ai_month`, `photos_month`, `quotes_month`, `storage_mb` (integer, 0 = not included, null = no limit), `off` (keys of `src/features.py` the licence leaves out: their screens are hidden and changes there refused, reading stays open so nothing already saved is lost) and `own_server` (true: a key for the customer's own LARIS Enterprise, not offered on this website). A part added to LARIS later is included unless a new key lists it. LARIS Enterprise before 2026.0.3 does not know custom keys and refuses them. Integers must be JSON integers (not strings, not `1.0`, not booleans).

Browser signing recipe:

1. Build the payload object with exactly the 8 fields above.
2. Serialise it as JSON with the keys sorted alphabetically (`email, expires_at, issued_at, lid, org, plan, seats, v`), no spaces anywhere (separators `,` and `:`), integers without decimals, UTF-8. Non-ASCII text in `org` may be written either way (`\uXXXX` or raw UTF-8): the server signs nothing and verifies the exact bytes you send, so only use what you sign.
3. Encode that string to UTF-8 bytes. These bytes are what you sign: `signature = Ed25519.sign(privateKey, bytes)` (WebCrypto algorithm `Ed25519`; 64 bytes).
4. `token = "LARIS1." + b64url(bytes) + "." + b64url(signature)`, where b64url is URL-safe base64 (`+` becomes `-`, `/` becomes `_`) with the `=` padding removed.
5. Send `{request_id, token}` to `POST /api/license/admin/issue`.

Example payload bytes (also asserted in `tests/test_license_admin.py`, which signs it with a key made by `scripts/issue_license.py keygen`):

```
{"email":"owner@shop.test","expires_at":1831536000,"issued_at":1800000000,"lid":"0b0f6f06-8d0b-4a39-9d0e-5d4e2a8a7c11","org":"Shop","plan":"pro","seats":25,"v":1}
```

The public key shown on the page is the base64 (standard alphabet, with padding) of the raw 32-byte Ed25519 public key (WebCrypto `exportKey("raw")`).

## Trusted time

`src/license_public.key`, present in every release we make (`scripts/release.py`), wins over the env and the row. LARIS-Enterprise.exe goes further: `enterprise/windows/build.ps1` writes our key into `BUILT_IN` in `src/license.py` and compiles all of `src/` with Cython (Python 3.14, the runtime it ships), so the key cannot be swapped by editing a file and the check cannot be edited out. Machine code can still be patched: a deterrent, the contract is the protection. The Linux file and LARIS-Enterprise-Docker.exe ship `src/` compiled too: `scripts/release.py compile` makes it inside the Python image the Dockerfile names, once on x86_64 and once on arm64 (CI job `compiled`), and `linux`/`pack`/`make --compiled <file> --publish` put it in place of `src/*.py` and refuse files without the release's key inside.

Which key goes where: an own server (`SIGNUP_OFF=1` and no `LICENSE_ISSUER_EMAIL`) takes only an Enterprise key or a custom key with `own_server`. There is no Free plan on an own server, and LARIS Cloud AI serves only own-server keys.

`src/clock.py` asks NTP (`pool.ntp.org`, then `time.google.com`, 2 s each, in a background thread; a request waits at most 2 s; an answer is reused 6 h, a failure is retried after 5 min). The table `license_clock` holds one row: the highest trusted time ever seen (the watermark). A trigger stops the watermark moving back and the row being deleted by the app. Trusted now = NTP time, else the system clock, and never below the watermark. If the system clock is more than 5 minutes behind the watermark with no NTP, `rollback` is set and the status is `clock_unverified` until real time passes the watermark or NTP returns. No NTP for more than `LICENSE_OFFLINE_GRACE_DAYS` (default 7) also gives `clock_unverified`.

Clock write rules: the request only READS the watermark (no row lock, so a slow request in one tenant cannot block the licence check of another). The watermark and `last_ntp_ok` are written in a short separate transaction, only when the trusted time has moved on by 60 s or more, or a rollback is seen for the first time; a failed write is logged and retried on a later call. An NTP answer more than 2 days from the system clock is ignored with one warning (treated as NTP unavailable), so a forged reply cannot ratchet every licence into expiry; the cost is that a system clock that is genuinely more than 2 days wrong can no longer be corrected by NTP. Activating a valid key works while `clock_unverified` is only due to blocked NTP (UDP/123) as long as the system clock is not behind the watermark: the key's expiry is judged against max(system clock, watermark), so this cannot extend a key. The status stays `clock_unverified` (read-only) until NTP answers. With the system clock behind the watermark, activation is still refused with 409 `clock_unverified`.

## Threat model

1. Forging a key needs the private key, which only the issuer holds. The app has no signing code path, EXCEPT online payment (`src/api/billing.py`, and the paused Stripe webhook in `src/api/license_pay.py`): it signs only when env `LICENSE_PRIVATE_KEY` is set, which you do on the vendor deployment only. Anyone who can read that Secret or edit that code can mint keys, so never set it on a customer's install.
2. Editing the stored key or its columns: the token is re-verified on every status read; a changed token is `invalid`.
3. Sharing one key between organisations: refused (unique licence id), and the key is bound to the activating owner's verified email, or one the same account had proven before (`users.past_emails`): a change of address moves `tenants.license_email` and the open requests, and the signed key stays as it is.
4. Using more seats than paid: new users and reactivations stop at the seat limit; activation needs seats >= active users.
5. Setting the clock back to dodge expiry: see below.
6. Blocking NTP: on our service, writes pause after the grace period (`clock_unverified`); data capture does not. An own server may have no internet, so there only a clock set back pauses it.
7. Not covered: anyone who can edit the code or use the database owner role (remove the check, rewrite `license_clock`), run a copy with no key set, or hand a leaked key to a second licensed email.
8. Customers are never locked out of their data: reads, inbound webhooks and sign-in keep working; only writes and outbound sends pause.
9. A public key set on an existing deployment stops writes (402) until each owner activates a key: issue keys first.
10. If the system clock was ever far in the future with no NTP, the watermark followed it (it only moves forward); the issuer has to repair that row by hand as the schema owner.

## What clock rollback protection does and does not stop

Does: stop a licence outliving its expiry by setting the system clock back (time cannot go below the watermark, and writes pause while the clock is behind it); stop "unplug the network forever" past the grace period (our service; an own server has the licence service's 14 days instead); ignore an NTP answer older than the watermark.

Does not: stop someone who restores an old database backup (the watermark goes back with it), resets the row as the schema owner, starts on a fresh empty database, or feeds a forged NTP answer that is later than real time (that only shortens their own licence). NTP over UDP is unauthenticated; the echoed originate timestamp only blocks off-path forgers.

## Licence desk (step 3 of the web page)

`GET /api/license/admin/licences` lists every business with status `none | active | expiring | expired | invalid | revoked`. Change or renew: `POST .../{id}/request {plan, seats}` then the normal sign-and-issue; a custom licence is made here too, and a business that holds one is not offered the online plans, because paying for one would replace it. `POST .../{id}/revoke {reason}` withdraws every licence the business holds or has waiting (table `license_revocations`); the business becomes read-only on this server. `POST .../{id}/restore` undoes it. Revocation is only known to this server: a self-hosted copy that checks keys offline stops at the key's expiry. Refunds are made by hand; LARIS has no button that moves money.

## Plans paid online

A business that pays through Billplz has a row in `plan_subscriptions` and one per bill in `plan_bills`. States: `active`, `expiring` (the next bill is out), `overdue` (unpaid after the end; everything works for `GRACE_DAYS` = 7 more days, `halts_at` says until when), then `expired` (read-only). Paying signs a fresh key and activates it in the same step. A cancelled plan has no overdue days. A key pasted by hand still works the same way and has no bills. Set-up: docs/deploy.md.

## LARIS cloud (self-hosted copies)

On the LARIS server set `LARIS_CLOUD=1` (needs `ILMU_API_KEY`; photo reading also `RUNPOD_VISION_URL` and `RUNPOD_API_KEY`). A self-hosted copy sets, in its own `.env`:

```
LARIS_CLOUD_URL=https://larisniaga.com            # daily-style check for withdrawn licences (run by its scheduler)
ILMU_BASE_URL=https://larisniaga.com/api/cloud/v1
ILMU_API_KEY=<its LARIS1. licence key>
RUNPOD_VISION_URL=https://larisniaga.com/api/cloud/v1
RUNPOD_API_KEY=<the same licence key>
```

Calls count against the plan's monthly AI and photo numbers, per licence id, and only an own-server key (Enterprise, or custom with `own_server`) may make them. No answer from LARIS changes nothing: a key works offline until it expires. Customer text passes through the LARIS server (masked by the sending copy, not stored), so say so in that business's privacy notice.

## Enterprise: the licence service link and its 14 days

`plan: "enterprise"` is a normal key for a customer who runs their own server (docs/ENTERPRISE.md). With `LARIS_CLOUD_URL` set (https only) the scheduler asks our licence service every 15 minutes whether the key was withdrawn (`GET /api/cloud/license`, `src/cloud.py`); the last answer is kept in `license_link`. If no answer comes for `LINK_GRACE_DAYS` (14) the status becomes `check_required` and changes pause (read-only) until one does. A banner warns for the last 7 days; the owner can press Check now (`POST /api/license/check`). A withdrawn key is `invalid` at once. Without `LARIS_CLOUD_URL` an Enterprise key is fully offline and only its own expiry applies, like every other plan. Only Enterprise keys wait for the service; no other plan does.

## LARIS Cloud backups (on our own server)

Off until these are in `.env`: `CLOUD_BACKUP_ENDPOINT` (for example `https://<account>.r2.cloudflarestorage.com`), `CLOUD_BACKUP_BUCKET`, `CLOUD_BACKUP_KEY_ID`, `CLOUD_BACKUP_SECRET`; `CLOUD_BACKUP_GB` (1) is what one customer may keep, `CLOUD_BACKUP_REGION` is `auto` for Cloudflare R2.

1. Make a private bucket used for nothing else, and an access key that may read and write only that bucket.
2. Give the bucket a rule that deletes files after 400 days, so the copies of customers who left do not stay.
3. Name the storage company in the privacy notice before switching it on.

Files never pass through our server: `src/bucket.py` signs a link for one file of one size, good for 15 minutes. The folder is a hash of the first email address the licence's owner had with us (a later change of address keeps the folder), and every copy is encrypted by the customer's server with a key we never get.
