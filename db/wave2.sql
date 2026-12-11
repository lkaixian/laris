-- LARIS 2.0 wave 2 tables. Applied by the owner on every start (idempotent), after einvoice.sql. Row level security FORCE like every other table.

-- Why a quote was won or lost: one editable row per quote, kept beside documents so a decided quote itself is never touched.
CREATE TABLE IF NOT EXISTS quote_outcomes (
  tenant_id uuid NOT NULL REFERENCES tenants,
  document_id uuid PRIMARY KEY REFERENCES documents ON DELETE CASCADE,
  category text NOT NULL CHECK (category IN ('price','timing','competitor','product','relationship','no_reply','other')),
  set_by uuid REFERENCES users,
  set_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE quote_outcomes ENABLE ROW LEVEL SECURITY;
ALTER TABLE quote_outcomes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON quote_outcomes;
CREATE POLICY tenant_scope ON quote_outcomes USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Who sent this customer to the business (free text typed by the owner or staff). Cleared when the person is erased.
ALTER TABLE parties ADD COLUMN IF NOT EXISTS referred_by text CHECK (length(referred_by) <= 120);
