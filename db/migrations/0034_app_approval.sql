-- Sign-in approved on a paired phone (src/api/app_auth.py, the LARIS Android app).
-- A device is a public key made on the phone; the private key never leaves it. Pairing uses a one-time code shown to a signed-in person.
-- A challenge is one sign-in waiting for approval: the screen asking holds `secret` (only its hash is kept), the phone shows the number
-- among others and the person taps the one on the sign-in screen.
ALTER TABLE users ADD COLUMN IF NOT EXISTS app_2fa boolean NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS app_devices (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
  public_key bytea NOT NULL CHECK (length(public_key) BETWEEN 60 AND 200),  -- X.509 SubjectPublicKeyInfo of a P-256 key
  created_at timestamptz NOT NULL DEFAULT now(),
  last_seen_at timestamptz
);
CREATE INDEX IF NOT EXISTS app_devices_user_idx ON app_devices (user_id);

CREATE TABLE IF NOT EXISTS app_pairings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  code_hash text NOT NULL,
  expires_at timestamptz NOT NULL,
  used_at timestamptz,
  UNIQUE (code_hash)
);

CREATE TABLE IF NOT EXISTS app_challenges (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  secret_hash text NOT NULL,
  number int NOT NULL CHECK (number BETWEEN 10 AND 99),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'denied', 'used')),
  ip text CHECK (length(ip) <= 60),
  agent text CHECK (length(agent) <= 200),
  decided_by uuid REFERENCES app_devices ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS app_challenges_user_idx ON app_challenges (user_id, status, expires_at);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['app_devices', 'app_pairings', 'app_challenges'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
