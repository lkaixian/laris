# API errors and outages (for curl, scripts and the apps)

Every error from `/api/...` has the same JSON body and a `X-Request-Id` header:

```json
{"error": {"code": "db_unavailable", "message": "The database is not reachable. Try again in a moment.",
           "request_id": "9f2c1a7be3d4", "retryable": true, "retry_after": 10}}
```

- `retryable`: `true` when asking again, unchanged, can work (the server or database was busy or down, or you were rate limited). `false` when the request itself must change (bad field, wrong password, no permission).
- `retry_after`: seconds to wait. Also sent as the `Retry-After` header. Only present when `retryable` is true.
- `request_id`: quote it when you report a problem; it is also in the server log.

| Status | `code` | Meaning | What to do |
|---|---|---|---|
| 0 (no answer) | | Not an HTTP answer: no network, server off, wrong address, timeout | Wait and retry with a growing delay (the web and desktop apps try after 5 s, 15 s, then every 30 s) |
| 502, 504 | `http_error` or none | A proxy or load balancer in front of LARIS got no answer from it | Same as above; `Retry-After: 10` |
| 503 | `db_unavailable` | LARIS is running, its database is not reachable. Nothing is lost | Retry after `retry_after` |
| 503 | `ilmu_unavailable`, `telegram_unreachable`, `payment_unavailable`, `not_sent`, ... | LARIS is running; one other service it needs (the AI, Telegram, the payment company) did not answer. LARIS itself never answers 502 or 504 | Show `message`; retry after `retry_after` |
| 503 | none / `http_error` | A proxy's own "unavailable" page | Same as no answer |
| 500 | `internal` | A fault on our side. Not retryable as is | Report with the `request_id` |
| 429 | `too_many_attempts`, `rate_limited` | Too many requests or failed sign-ins | Wait `retry_after` (60 s) |
| 401 | `unauthorized` | Session ended | Sign in again |
| 403 | `permission_required`, `owner_only` | Not allowed | Ask an owner |
| 404 | `not_found` | No such record or path (also JSON for unknown `/api/` paths) | |
| 409 | `conflict` | Clashes with an existing record | |
| 422 | `invalid_request` | A field is wrong; `fields` lists them | Fix the field |

## Checking from a script

```sh
curl -s -o /dev/null -w "%{http_code}\n" https://your-server/health   # 200 = the program answers
curl -s https://your-server/ready                                       # 200 ready, 503 not_ready + reason (db_url_missing, schema_missing, db_unreachable)
```

`/health` needs no sign-in and never touches the database; use it for "is anything there". `/ready` also checks the database; use it for an uptime monitor or a deploy check. `/status` is the public page people can open in a browser.

A retry loop that is polite to a server that is starting up:

```sh
curl --fail-with-body --retry 5 --retry-delay 10 --retry-all-errors -H "Authorization: Bearer $TOKEN" https://your-server/api/me
```

(`curl` already honours `Retry-After` for 429 and 503 when `--retry` is set.) Do not blind-retry a `POST` that creates something after a timeout with no answer: it may have gone through, so look first (the `GET` for that list). A 502, 503 or 504 means the server did not handle it, so those are safe to repeat.

## What each app does with these

- **Web:** a slim banner for a short hiccup; a full-page "Cannot reach LARIS" screen when the first load cannot get through, with a countdown to the next automatic try and a Try again button.
- **Desktop:** the same: a card for one screen, a bar on every screen, a full page when nothing has loaded, retrying by itself on the schedule above.
- **Android app:** a full-page screen when the list cannot be read and nothing is shown yet, a banner after that; it already looks again every 3 seconds, so it recovers by itself.
