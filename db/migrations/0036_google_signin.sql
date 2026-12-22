-- Sign in with Google through Firebase (src/api/google_auth.py). The server checks Firebase's signed ID token itself; nothing from Google
-- is trusted without that. An account is linked by its signed-in owner (with the password); a Google sign-in never creates or finds an
-- account by e-mail alone.
CREATE TABLE IF NOT EXISTS google_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  google_sub text NOT NULL CHECK (length(google_sub) BETWEEN 1 AND 128),
  email text CHECK (length(email) <= 254),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id)
);
CREATE INDEX IF NOT EXISTS google_links_sub_idx ON google_links (google_sub);

-- The desktop app cannot show Google's window itself: it opens the browser with a short code, the browser signs in and approves the code,
-- and the desktop (holding `secret`, of which only the hash is kept) collects the result once. Not tied to a business until approved.
CREATE TABLE IF NOT EXISTS google_device_logins (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code_hash text NOT NULL UNIQUE,
  secret_hash text NOT NULL,
  user_id uuid REFERENCES users ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'used')),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);

DO $$
BEGIN
  ALTER TABLE google_links ENABLE ROW LEVEL SECURITY;
  ALTER TABLE google_links FORCE ROW LEVEL SECURITY;
  DROP POLICY IF EXISTS tenant_scope ON google_links;
  CREATE POLICY tenant_scope ON google_links USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
  ALTER TABLE google_device_logins ENABLE ROW LEVEL SECURITY;
  ALTER TABLE google_device_logins FORCE ROW LEVEL SECURITY;
  DROP POLICY IF EXISTS system_only ON google_device_logins;
  CREATE POLICY system_only ON google_device_logins USING (laris_system_only()) WITH CHECK (laris_system_only());
END $$;
