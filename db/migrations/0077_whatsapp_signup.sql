-- WhatsApp connected through LARIS's own app at Meta (Embedded Signup, src/api/whatsapp_account.py): waba_id is the business's WhatsApp Business account there.
-- Such a row has no webhook address, app secret or verify token of its own: Meta calls our shared /webhooks/whatsapp, signed with our app secret.
ALTER TABLE tenant_whatsapp ADD COLUMN IF NOT EXISTS waba_id text;
ALTER TABLE tenant_whatsapp ALTER COLUMN hook_key DROP NOT NULL;
ALTER TABLE tenant_whatsapp ALTER COLUMN secret_enc DROP NOT NULL;
ALTER TABLE tenant_whatsapp ALTER COLUMN verify_enc DROP NOT NULL;
CREATE INDEX IF NOT EXISTS tenant_whatsapp_waba ON tenant_whatsapp (waba_id) WHERE waba_id IS NOT NULL;
