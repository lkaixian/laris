# Threats on the public surfaces (STRIDE, short)

| Surface | Spoofing | Tampering | Disclosure | Denial of service | Elevation | Test |
|---|---|---|---|---|---|---|
| `POST /public/opportunities` | Anyone can type any email: nothing is public until the owner of the address clicks the link; the mail echoes nothing the buyer typed | Plain text only; markup, links and control characters give 422; length caps | Same 202 answer whatever the address | 5/h per IP, 3/day per email hash, 300/h overall | Cannot reach any tenant data | `test_opportunities` abuse payloads, rate limits |
| `verify` | Token is 256-bit, stored hashed, expires in 48 h, single use | n/a | Returns the manage link once | Throttled per IP | n/a | `test_nothing_is_public_until...` |
| `manage/{token}` | Hashed token, 60-day expiry, ends with the posting | `end` only closes or fills | Shows business name, date, LHDN flag; never prices or the SME's other customers | Throttled | Link cannot list other postings | `test_manage_link_is_private_and_expires` |
| Business `GET /opportunities` | Owner role only | n/a | `opportunity_for_me()` (SECURITY DEFINER) returns public fields only for a match of the caller's tenant; no email | n/a | Staff get 403, flag off 404 | `test_matching_ranks_alerts...` |
| Buyer email release | n/a | n/a | `opportunity_reveal_email()` only for the caller's own match, only inside `send_quote`; blanked on close, fill, expiry, removal | n/a | n/a | same |
| Cohort and partner (existing) | Partner login separate from business sign-in | Partner has read-only routes | Group figures only, minimum group of 3; no prices, customers, quotes | Throttled | `tests/test_cohorts.py` adversarial partner test | `test_cohorts` |
| Financing pack | Owner only | Read-only | Own tenant only (RLS) | Owner-only, audited; not throttled (accepted: self-inflicted load) | Staff 403, flag off 404 | `test_finpack` |
Open: no CAPTCHA on the buyer form (rate limits and email confirmation only); the reviewer noted no `Cache-Control: no-store` on the pack.
