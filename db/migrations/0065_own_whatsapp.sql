-- A business's own WhatsApp Business account (src/api/whatsapp_account.py). token_enc, secret_enc and verify_enc are ciphertext (src/tgbots.py); hook_key is the
-- unguessable part of the web address Meta calls; heard_at is the last time it did.
CREATE TABLE IF NOT EXISTS tenant_whatsapp (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  phone_number_id text NOT NULL UNIQUE,
  number text NOT NULL,
  name text,
  hook_key text NOT NULL UNIQUE,
  token_enc text NOT NULL,
  secret_enc text NOT NULL,
  verify_enc text NOT NULL,
  heard_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  connected_by uuid REFERENCES users ON DELETE SET NULL
);
ALTER TABLE tenant_whatsapp ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_whatsapp FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON tenant_whatsapp;
CREATE POLICY tenant_scope ON tenant_whatsapp USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
