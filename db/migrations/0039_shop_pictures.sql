-- Pictures an owner puts on the storefront page (src/api/customer.py): re-encoded by the server, so no location data and nothing but an image.
-- The page (tenants.shop_page) names them by id; pictures no page uses are removed when the page is saved.
CREATE TABLE IF NOT EXISTS shop_pictures (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  data bytea NOT NULL CHECK (length(data) BETWEEN 1 AND 1000000),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS shop_pictures_tenant_idx ON shop_pictures (tenant_id);
ALTER TABLE shop_pictures ENABLE ROW LEVEL SECURITY;
ALTER TABLE shop_pictures FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON shop_pictures;
CREATE POLICY tenant_scope ON shop_pictures USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
