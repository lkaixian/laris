-- LARIS for Android can sign in by itself (src/api/app_auth.py): only a phone connected from the website's own page, never one paired with the
-- 9-digit code. The one-time code of that page works for one phone's key, and removing the phone ends the sessions it made.
ALTER TABLE app_pairings ADD COLUMN IF NOT EXISTS key_sha256 text CHECK (key_sha256 ~ '^[0-9a-f]{64}$');
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS signs_in boolean NOT NULL DEFAULT false;
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS last_sign_in_ts bigint;  -- each signed request to sign in is used once
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS device_id uuid REFERENCES app_devices ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS sessions_device_idx ON sessions (device_id) WHERE device_id IS NOT NULL;
