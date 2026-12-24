-- The default quote rate can keep itself up to date (src/fx.py): from Bank Negara Malaysia, or from a link the business gives.
-- The link can carry the business's own key, so it is stored encrypted (SECRET_KEY) and never sent back.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_source text NOT NULL DEFAULT 'typed' CHECK (fx_source IN ('typed', 'bnm', 'link'));
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_link_enc text;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_field text CHECK (length(fx_field) <= 200);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_flip boolean NOT NULL DEFAULT false;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_checked_at timestamptz;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_error text CHECK (length(fx_error) <= 40);
