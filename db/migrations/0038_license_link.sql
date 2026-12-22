-- LARIS Enterprise: a self-hosted copy asks the LARIS licence service whether its key is still good (src/cloud.py). The last good answer is kept here, so the
-- licence can stay usable for 14 days without one (src/license.py LINK_GRACE_DAYS) and then pauses changes until the service answers again.
CREATE TABLE IF NOT EXISTS license_link (
  tenant_id uuid PRIMARY KEY REFERENCES tenants ON DELETE CASCADE,
  last_ok_at timestamptz NOT NULL DEFAULT now(),  -- the last answer, or the first failed try when there has never been one (the grace starts there)
  last_try_at timestamptz NOT NULL DEFAULT now(),
  last_error text CHECK (length(last_error) <= 80)  -- an error type only, never a message
);
DO $$
BEGIN
  ALTER TABLE license_link ENABLE ROW LEVEL SECURITY;
  ALTER TABLE license_link FORCE ROW LEVEL SECURITY;
  DROP POLICY IF EXISTS tenant_scope ON license_link;
  CREATE POLICY tenant_scope ON license_link USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
END $$;
