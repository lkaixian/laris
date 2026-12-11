# Batch E: per-business customisation (after batch D)

Requested 2026-12-11: no single fixed ruleset. Each business sets its own home screen, storefront and rules.
Assumption to confirm: "10 teams" means about 10 separate businesses (tenants), not teams inside one business.

Rule for all of it: settings and building blocks stored as data. No custom HTML, CSS or scripts on the shared domain (one business could attack another's visitors).

## In order
- [x] Home screen: choose and order cards, per role
- [x] Storefront page builder: logo, colours, banner, text and product blocks, ordering, own slug; images size-checked, text escaped, contrast checked
- [ ] Loyalty rules: earn per RM / per order / bonus items, tiers, expiry, rewards catalogue
- [ ] Review what batch D's workflow rules and white-label already cover, and fill the gaps in pricing and discount settings

## Later
- Custom domain per business (needs DNS and tunnel setup for each one)
- Teams inside one business with their own settings, if that is what was meant
