# JS-SEZ Supplier Passport: plan

Branch `supplier-passport`, one commit per step, no push, no new dependencies. Inputs: `notes-buyer-profile.md` (the buyer profile today) and the readiness, permits, ESG, QR and PDF survey (summarised in section 1).

## 1. What exists and is reused

| Need | Reuse | Where |
|---|---|---|
| Link: hashed token, 180-day expiry, revoke, throttle, one 404, explicit field list | keep as is | `src/api/jssez.py` (`buyer_links`, `/settings/buyer-link`, `/public/profile/{token}`) |
| Facts for measured lines | `readiness.facts()` (never returned whole: it holds TIN, terms, FX rate) | `src/readiness.py` |
| LHDN TIN check (the only third-party verification) | `tin_checks.verified_on` | `src/tin_checks.py` |
| QR | `duitnow.svg(url)` for screens; the same reportlab `QrCodeWidget` as a `Drawing` for the PDF | `src/duitnow.py`, commit 73c95e4 |
| One-page A4 PDF with letterhead | `finpack.pdf` pattern: `quote_pdf._fonts/_base/_logo` | `src/finpack.py`, `src/quote_pdf.py` |
| Permits, expiry mail | `permits` table, `permit_rows`, `remind_permits` | `src/api/ops.py`, `src/scheduler.py` |
| Settings card slot | business tab card list (`App.tsx` next to `PermitsCard`) | `web/src/App.tsx` |
| Migrations | numbered file after `0019`, RLS pattern of `0015` | `db/migrations/` |

## 2. Honest labels (fixed rules, no AI)

Computed in one pure module, `src/passport.py`. The page, the owner preview and the PDF all take their lines from it, so they cannot disagree.

| Label | Rule | Evidence shown |
|---|---|---|
| VERIFIED | A third party confirmed it and LARIS holds the check. Today only: TIN + SSM number pair confirmed by LHDN MyInvois (valid production check in the last 180 days). | by whom (LHDN MyInvois), when |
| MEASURED | Counted or calculated by LARIS from the business's own records, over a stated period, and at least `MIN_RECORDS` (5) records. | the count and the period ("37 jobs, 6 Sep to 5 Dec 2026") |
| SELF-DECLARED | The owner typed or ticked it (name, SSM number, district, MSIC, SST status, SGD rate, documents they list, pack answers). | "stated by the supplier", date when stored |
| Not enough records yet | A measured line with fewer than `MIN_RECORDS` records. Never a number, never a percentage. | the count so far |

`MIN_RECORDS = 5` is a judgement, not sourced: written as a named constant, shown in the plan and in "not proven yet".
ESG shows counts only (months with electricity records, waste entries). Quantities and factors are owner-typed and unaudited, so they never leave.

## 3. What the passport never shows

Prices, costs, margins, customer or supplier names, quote or order numbers, TIN, email, phone, rates, payment terms, files. The old page showed the owner's email and phone: removed (personal data). The owner sends the link; the buyer reads, never writes.
Residual risk: `categories` come from the owner's confirmed catalog and could carry a customer name. Capped (30 items, 60 chars), labelled SELF-DECLARED, attacked by the reviewer.

## 4. Steps

**Step 1: the Passport page** (no new data).
- `src/passport.py`: `build(c, tenant_id, today)` returns `{generated_at, business, groups:[{key, items:[{key, label, value, evidence}]}]}`. Evidence is structured data (counts, dates, who), worded by the client and the PDF in en and ms.
- Public: `GET /api/public/passport/{token}` (old `/public/profile/{token}` is an alias), `.../pdf?lang=en|ms`. Same throttle, same 404.
- Owner: `GET /api/settings/passport/preview` (same builder, so exactly what a buyer sees), link routes unchanged, `POST` also returns a QR SVG (the token is shown once, so the QR is too). The PDF carries a QR of the link the buyer opened.
- Web: `BuyerProfile.tsx` becomes `Passport.tsx` (en/ms toggle, label chips with icon and text, print CSS for A4, Download PDF); owner card in `Readiness.tsx` (preview, QR, link). Routes `#/p/<token>` kept; `#/passport/<token>` added.
- Rename in UI and docs (list in the notes file). Table `buyer_links` and column `buyer_about` stay.
- Chips use existing tokens, never colour alone: VERIFIED solid with a check icon, MEASURED outlined with a gauge icon, SELF-DECLARED dashed with a pencil icon. Any new colour goes in the `web/src/glass.css` token blocks and is proved by `tests/test_glass_contrast.py`.

**Step 2: sector packs.**
- `config/sector_packs.yaml` + `src/sector_packs.py` (loader refuses a check without a filled source). Check kinds: `readiness` (an existing key), `document` (a document type on file and not expired), `declared` (owner answers yes/no).
- Shipped: `data_centre`, `advanced_manufacturing`, `logistics`, using `readiness` checks only, each sourced to `docs/jic/submission.md` ("our reading of buyer needs, not an interview", retrieved 2026-12-12). Everything sector-specific sits in a commented TODO block "needs a real source: buyer interview or published vendor-registration page". No certification, licence grade or standard is invented. `document` and `declared` kinds are built and tested with a fixture pack but no shipped check uses them yet.
- Migration `0023_supplier_passport.sql`: `tenants.target_sectors text[]` (max 3), `permits.doc_type` + optional file columns, `permits.expires_on` nullable (a bank letter does not expire), table `pack_answers` (RLS forced, tenant policy).
- Settings, business tab: "Target sectors" card (max 3). Readiness shows "Ready for <sector>: X of Y" per chosen pack with the same Fix it pattern. Self-declared answers keep a timestamp and show SELF-DECLARED.
- Documents: type list (SSM certificate, SST registration, bank confirmation letter, insurance, ISO certificate, safety certificate, other); file PDF/PNG/JPEG up to 2 MB, magic bytes checked, owner download only, never served by the passport. Expiry mails reuse `remind_permits`.
- Tests: pack loader, evaluation, doc upload limits, and an adversarial cross-tenant test (tenant B cannot read, write or answer tenant A's rows, file, answers or target sectors; RLS forced).

**Step 3: demo and docs.** `db/johor_demo.sql`: synthetic SME targets `data_centre`, 2 documents on file, enough jobs for measured figures, all labelled synthetic. Docs: user manual, API contract, LARIS2 gap, build log, `DECISIONS.md` D-23, JIC submission (Solution leads with the Passport; "not proven yet" lists unsourced checks), `docs/jic/video-script-passport.md` (2:55, English only).

## 5. Gate after every step
`python -m pytest -q`, `node tests/schema_check.mjs`, `db_check.mjs`, `roles_check.mjs`, `cd web && npm test && npm run build`. Before the last commit a fresh reviewer subagent (diff plus this spec only) attacks the public page for leaks and token abuse.

## 6. Open risks
- `MIN_RECORDS` is our judgement. The shipped pack checks are our reading of buyer needs; no JS-SEZ buyer has been interviewed.
- The throttle is in memory per process: a multi-process deploy lets an attacker try more tokens (tokens are 192-bit, so guessing is still infeasible).
- Document files in Postgres rows (bytea): fine at 2 MB and a handful per business; move to object storage if volume grows.
