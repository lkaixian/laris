-- LARIS Websites (src/api/websites.py, docs/WEBSITES.md): what the owner is working on, apart from what customers see (tenants.shop_page),
-- an address to show it to somebody before publishing, and the save points to go back to.
CREATE TABLE IF NOT EXISTS websites (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  draft jsonb,                                                   -- null: nothing was changed since customers see it
  preview text UNIQUE CHECK (length(preview) >= 20),             -- unguessable; null: the draft is not shared
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS website_versions (
  tenant_id uuid NOT NULL REFERENCES tenants,
  number int NOT NULL,
  name text NOT NULL DEFAULT '' CHECK (length(name) <= 80),      -- '': made by itself
  draft jsonb NOT NULL,
  published_at timestamptz,
  made_by uuid,
  at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, number)
);
-- One file from an AI tool (src/api/ai_site.py): the address it may be sent to, once and for a few minutes
CREATE TABLE IF NOT EXISTS website_uploads (
  token_hash text PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants,
  key_id uuid NOT NULL REFERENCES api_keys ON DELETE CASCADE,
  what text NOT NULL CHECK (what IN ('website_zip','picture')),
  expires_at timestamptz NOT NULL
);
ALTER TABLE websites ENABLE ROW LEVEL SECURITY;
ALTER TABLE websites FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON websites;
CREATE POLICY tenant_scope ON websites USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE website_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE website_versions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON website_versions;
CREATE POLICY tenant_scope ON website_versions USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE website_uploads ENABLE ROW LEVEL SECURITY;
ALTER TABLE website_uploads FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON website_uploads;
CREATE POLICY tenant_scope ON website_uploads USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
