# Findings: existing buyer profile (from the read-only map)

- Owner endpoints (src/api/jssez.py:31-70, owner only): GET/POST/DELETE /api/settings/buyer-link, PUT /api/settings/buyer-link/about. Token = secrets.token_urlsafe(24), stored as SHA-256 (auth.token_hash), 180 days, one live link per tenant, audited, never logged in clear.
- Public: GET /api/public/profile/{token} (jssez.py:186-209). 60 calls / 600 s / IP, in-process throttle. Tokens longer than 64 chars never looked up; any bad/expired/revoked token = the same 404. Reads under a short staff tx, then sets the tenant for RLS. Only `last_used_at` is recorded.
- Response is an explicit 16-key list pinned by tests/test_insights.py:180-193.
- DB: db/jssez.sql (idempotent, not a numbered migration): tenants.buyer_about, buyer_links, FORCE RLS; roles.sql grants on all tables.
- Web: public page web/src/BuyerProfile.tsx (47 lines, English only, route #/p/<token>, App.tsx:118/671/703). Owner screen is inside web/src/Readiness.tsx (About + LinkCard from PortalCards.tsx). Desktop client has its own screen (desktop/src/screens.rs:1239).
- Not tested yet: expiry, throttle, long token, last_used_at, audit, the front end.
- Leak risks if a field is added carelessly: readiness.facts() returns ssm_no, TIN, payment terms, fx rate (never return it wholesale); tenant row has logo/chop data URLs; listing_items category names may name a customer; ESG/waste are owner-typed.
