-- LARIS Connect (src/api/connect.py): another shop that buys from this one and also uses LARIS. The link is the supplier link that shop made;
-- it opens only what their supplier page shows, and it is kept encrypted because it is a secret.
CREATE TABLE IF NOT EXISTS shop_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  party_id uuid NOT NULL REFERENCES parties ON DELETE CASCADE,   -- the shop, as this business's customer
  url_enc text NOT NULL,
  host text NOT NULL CHECK (length(host) <= 260),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, party_id)
);
ALTER TABLE shop_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE shop_links FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON shop_links;
CREATE POLICY tenant_scope ON shop_links USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
