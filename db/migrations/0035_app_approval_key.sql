-- A phone has two keys: one for asking what is waiting (no fingerprint, so the app can look every few seconds) and one that only signs an
-- answer and needs a fingerprint or screen lock each time (src/api/app_auth.py). Phones paired before this column existed answer with the first key.
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS approval_key bytea CHECK (approval_key IS NULL OR length(approval_key) BETWEEN 60 AND 200);
