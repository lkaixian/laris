-- Only devices the owner approved (src/devices.py): each browser, LARIS Desktop and phone has a secret of its own; here is only its SHA-256, or the paired phone it is.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS devices_only boolean NOT NULL DEFAULT false;
CREATE TABLE IF NOT EXISTS known_devices (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid REFERENCES users ON DELETE SET NULL,  -- who asked first; the device is approved for the business, not for one person
  secret_sha256 text CHECK (secret_sha256 ~ '^[0-9a-f]{64}$'),
  app_device_id uuid UNIQUE REFERENCES app_devices ON DELETE CASCADE,
  agent text CHECK (length(agent) <= 200),
  ip text CHECK (length(ip) <= 60),
  status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'approved', 'refused')),
  mail_sha256 text UNIQUE,  -- the link in the owner's email, used once
  decided_by text CHECK (length(decided_by) <= 200),
  decided_at timestamptz,
  last_used_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, secret_sha256),
  CHECK ((secret_sha256 IS NULL) <> (app_device_id IS NULL))
);
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS known_device_id uuid REFERENCES known_devices ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS sessions_known_device ON sessions (known_device_id) WHERE known_device_id IS NOT NULL;
ALTER TABLE known_devices ENABLE ROW LEVEL SECURITY;
ALTER TABLE known_devices FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON known_devices;
CREATE POLICY tenant_scope ON known_devices USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
