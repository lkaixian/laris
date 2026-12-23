-- Malaysian payment collection: the text inside each payment QR a business saved (src/duitnow.py), at most 5 of its own (party_id null) and 5 for each supplier it pays,
-- and a supplier's bank details as typed. Applied by the owner on every start (idempotent). A QR is what its holder prints for payers, so it is not a secret, but changing
-- where money goes is the classic invoice fraud: only the owner may, and every change is audited.
-- Older installations also have tenants.duitnow_* columns: not used since 2026-12-23, a code cannot be made from a phone or SSM number.
CREATE TABLE IF NOT EXISTS pay_codes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  party_id uuid REFERENCES parties ON DELETE CASCADE,
  label text CHECK (length(label) <= 40),
  qr text NOT NULL CHECK (length(qr) <= 1000),
  as_is boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE UNIQUE INDEX IF NOT EXISTS pay_codes_once ON pay_codes (tenant_id, coalesce(party_id, tenant_id), md5(qr));
ALTER TABLE pay_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE pay_codes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON pay_codes;
CREATE POLICY tenant_scope ON pay_codes USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

ALTER TABLE parties ADD COLUMN IF NOT EXISTS bank_details text CHECK (length(bank_details) <= 400);
