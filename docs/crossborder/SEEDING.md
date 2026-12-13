# Seeding the shipping company directory

The directory starts **empty** on purpose. LARIS does not invent real shipping companies, contacts or licences.

## Who does what
- Only the platform admin (the verified owner whose email is `LICENSE_ISSUER_EMAIL`) can add, verify, pause or remove a company. Everyone else gets 404.
- Switch on with `JSSEZ_CROSSBORDER_SHIPPING=1`.

## Adding real companies
1. Collect the company's details from the company itself or a public register. Do not copy from a competitor's list.
2. Add one by one in **Government > Shipping companies**, or import a CSV (below). Every new company is created **paused and unverified**.
3. Check the licences it claims at the issuing body, then press **Verify**. That sets "verified by LARIS on <date>". Changing the licence list later withdraws the verification.
4. Set it **active** only after step 3. Paused companies are invisible to businesses.
5. If LARIS has a referral arrangement with the company, tick the referral label; it shows "LARIS may receive a fee" and changes no ranking (D-33).

## CSV format
First line is the header. Required: `name`, `country` (ISO 3166-1, e.g. CN, SG, MY). Optional: `legal_entity, reg_no, website (https only), contact_name, contact_email, contact_phone, services, lanes, handles, licences, languages, min_shipment`.
List cells use `;`. Services: `sea_fcl sea_lcl air courier road_sg_jb rail`. At most 200 rows per file; a bad row is reported by line number and skipped.

```
name,country,services,lanes,website,licences
Example Freight Sdn Bhd,MY,sea_fcl;sea_lcl,Shenzhen > Pasir Gudang,https://example.test,Licence name 1;Licence name 2
```

## Demo data
`POST /api/admin/shipping/demo` (the "Add 4 synthetic demo companies" button) adds *SAMPLE Freight A to D (synthetic)*: active, never verified, no contacts. Never run it on a real installation.

## Applications
Companies apply at `#/shipping/apply` (no sign-in). Each application waits in the admin queue; approving it creates a paused, unverified company. Nothing is listed automatically.
