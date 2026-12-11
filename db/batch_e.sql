-- LARIS 2.0 batch E (per-business customisation). Applied by the owner on every start (idempotent), after batch_d.sql.
-- Settings are data only: nothing here holds HTML, CSS or script.

-- The business's own home screen for each role: [{id, size, hidden}], checked by the API (src/api/roles.py). NULL = the built-in layout.
ALTER TABLE roles ADD COLUMN IF NOT EXISTS home_layout jsonb;

-- Storefront page builder: a chosen address, a banner picture and {show_logo, colors, blocks}, all checked by the API (src/api/customer.py).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_slug text CHECK (shop_slug ~ '^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$');
CREATE UNIQUE INDEX IF NOT EXISTS tenants_shop_slug_uq ON tenants (shop_slug) WHERE shop_slug IS NOT NULL;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_banner text;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_page jsonb;
