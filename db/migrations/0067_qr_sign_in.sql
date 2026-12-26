-- Signing in with a QR code (src/api/app_auth.py): the computer shows a code before anybody has said who they are, and the phone that scans it says so.
-- Until then the request belongs to nobody, so only the server's own look across all businesses can see it (laris_tenant_ok(NULL) is false for a business).
ALTER TABLE app_challenges ADD COLUMN IF NOT EXISTS code_hash text;
ALTER TABLE app_challenges ALTER COLUMN user_id DROP NOT NULL, ALTER COLUMN tenant_id DROP NOT NULL, ALTER COLUMN number DROP NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS app_challenges_code_idx ON app_challenges (code_hash) WHERE code_hash IS NOT NULL;
ALTER TABLE app_challenges DROP CONSTRAINT IF EXISTS app_challenges_whose;
ALTER TABLE app_challenges ADD CONSTRAINT app_challenges_whose CHECK (
  (user_id IS NULL) = (tenant_id IS NULL)
  AND (user_id IS NOT NULL OR (code_hash IS NOT NULL AND status IN ('pending', 'denied')))
  AND (number IS NOT NULL OR code_hash IS NOT NULL));
