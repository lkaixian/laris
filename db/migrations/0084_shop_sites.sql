-- A business's own web pages in place of the LARIS shop page (src/api/shop_site.py): the files of one zip, which a new upload replaces as a whole.
-- They sit in the database, so they count as the business's storage and are in its backup like its photos.
CREATE TABLE IF NOT EXISTS shop_sites (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  live boolean NOT NULL DEFAULT false,                          -- customers see it (and the shop is open); otherwise only the preview address does
  preview text NOT NULL UNIQUE CHECK (length(preview) >= 20),   -- unguessable
  notes jsonb NOT NULL DEFAULT '{}',                            -- what the last upload was told to check
  uploaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS shop_site_files (
  tenant_id uuid NOT NULL REFERENCES shop_sites ON DELETE CASCADE,
  path text NOT NULL CHECK (length(path) BETWEEN 1 AND 200),
  content bytea NOT NULL CHECK (octet_length(content) <= 5000000),
  PRIMARY KEY (tenant_id, path)
);
ALTER TABLE shop_sites ENABLE ROW LEVEL SECURITY;
ALTER TABLE shop_sites FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON shop_sites;
CREATE POLICY tenant_scope ON shop_sites USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE shop_site_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE shop_site_files FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON shop_site_files;
CREATE POLICY tenant_scope ON shop_site_files USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
