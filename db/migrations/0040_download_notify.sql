-- "Tell me when the Mac version is ready" on /download (src/download_notify.py). One email once a Mac build is published, then the row is deleted.
-- The id is the secret in the confirm and remove link. Belongs to no business, so only system work sees it.
CREATE TABLE IF NOT EXISTS download_notify (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text NOT NULL UNIQUE CHECK (length(email) <= 254 AND email = lower(email)),
  created_at timestamptz NOT NULL DEFAULT now(),
  confirmed_at timestamptz
);
ALTER TABLE download_notify ENABLE ROW LEVEL SECURITY;
ALTER TABLE download_notify FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS system_only ON download_notify;
CREATE POLICY system_only ON download_notify USING (laris_system_only()) WITH CHECK (laris_system_only());
