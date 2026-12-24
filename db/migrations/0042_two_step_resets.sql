-- An account whose owner lost the phone AND the recovery codes (src/two_step_reset.py). The LARIS team starts it, the person is told by email and can
-- stop it, and nothing changes before ready_at. The link's token is stored as a hash only.
CREATE TABLE IF NOT EXISTS two_step_resets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  stop_sha256 text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  ready_at timestamptz NOT NULL,
  expires_at timestamptz NOT NULL,
  stopped_at timestamptz,
  done_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS two_step_resets_open ON two_step_resets (user_id) WHERE stopped_at IS NULL AND done_at IS NULL;
CREATE INDEX IF NOT EXISTS two_step_resets_stop ON two_step_resets (stop_sha256);
ALTER TABLE two_step_resets ENABLE ROW LEVEL SECURITY;
ALTER TABLE two_step_resets FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON two_step_resets;
CREATE POLICY tenant_scope ON two_step_resets USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
