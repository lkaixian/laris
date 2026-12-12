-- Parts of LARIS a business has switched off for itself (src/features.py).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS features_off text[] NOT NULL DEFAULT '{}';
