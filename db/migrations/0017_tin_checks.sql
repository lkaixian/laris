-- Government compliance hub. tin_checks is the record of every "is this TIN registered to this SSM number?" answer LHDN MyInvois gave
-- (GET /api/v1.0/taxpayer/validate), for the business itself (party_id null) or one customer. Rows are never edited by the app (db/roles.sql); only erasing the customer deletes theirs.
-- The SST columns on tenants: which two-month taxable period the owner files on, when the worksheet was last prepared, and the filing
-- deadline the owner was last reminded about.
CREATE TABLE IF NOT EXISTS tin_checks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  party_id uuid REFERENCES parties ON DELETE CASCADE,          -- null = the business's own TIN
  tin text NOT NULL CHECK (tin ~ '^[A-Z0-9]{6,20}$'),
  id_type text NOT NULL CHECK (id_type IN ('BRN','NRIC','PASSPORT','ARMY')),
  id_value text NOT NULL CHECK (length(id_value) BETWEEN 3 AND 40),
  result text NOT NULL CHECK (result IN ('valid','not_found','invalid_input')),   -- 200, 404, 400: only answers LHDN gave are stored
  environment text NOT NULL CHECK (environment IN ('sandbox','production')),
  checked_at timestamptz NOT NULL DEFAULT now(),
  checked_by uuid REFERENCES users
);
CREATE INDEX IF NOT EXISTS tin_checks_lookup ON tin_checks (tenant_id, party_id, checked_at DESC);
ALTER TABLE tin_checks ENABLE ROW LEVEL SECURITY;
ALTER TABLE tin_checks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON tin_checks;
CREATE POLICY tenant_scope ON tin_checks USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

ALTER TABLE tenants ADD COLUMN IF NOT EXISTS sst_period_parity smallint CHECK (sst_period_parity IN (1, 2));  -- 1: Jan-Feb, Mar-Apr ...; 2: Feb-Mar, Apr-May ...; null = not chosen
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS sst_worksheet_at timestamptz;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS sst_reminded_for date;
