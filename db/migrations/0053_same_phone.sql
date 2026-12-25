-- Which physical phone a pairing is on: SHA-256 of Android's per-app phone ID, which outlives uninstalling (the keys do not). Pairing again from the same
-- phone replaces that person's earlier pairing. The phone's own word: it can only ever remove a pairing of the person who has just proved who they are.
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS phone_sha256 text CHECK (phone_sha256 ~ '^[0-9a-f]{64}$');
