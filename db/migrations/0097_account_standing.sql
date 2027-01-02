-- Standing of a business's LARIS account (src/license.py, set by hand on the licence desk). Every step is a row that stays; the newest one counts, and no row = good.
-- A person decides and writes the reason the owner reads: LARIS works out no score.
CREATE TABLE IF NOT EXISTS account_standing (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  level text NOT NULL CHECK (level IN ('good', 'warning', 'limited', 'suspended')),
  reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
  urgent boolean NOT NULL DEFAULT false,         -- no warning of 7 days came before it: danger to people, or the law requires it (/terms)
  set_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS account_standing_newest ON account_standing (tenant_id, id DESC);
ALTER TABLE account_standing ENABLE ROW LEVEL SECURITY;
ALTER TABLE account_standing FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON account_standing;
CREATE POLICY tenant_scope ON account_standing USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
