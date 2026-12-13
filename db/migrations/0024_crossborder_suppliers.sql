-- Cross-border buying, phase 1 (src/api/suppliers.py, src/api/deals.py): where a supplier is and what it is paid in, and the currency and
-- Incoterm of a supplier purchase order. Existing suppliers and orders are untouched: country defaults to MY and currency to MYR on the supplier,
-- and a purchase order's currency stays null (the business currency) unless one is given. "Foreign" is derived (country <> 'MY'), never stored.
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS country char(2) NOT NULL DEFAULT 'MY' CHECK (country ~ '^[A-Z]{2}$');
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS currency char(3) NOT NULL DEFAULT 'MYR' CHECK (currency ~ '^[A-Z]{3}$');
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS foreign_tax_id text CHECK (length(foreign_tax_id) <= 40);
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS default_incoterm text CHECK (default_incoterm IN ('EXW','FCA','FOB','CFR','CIF','CPT','CIP','DAP','DPU','DDP'));
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS loading_place text CHECK (length(loading_place) <= 80);
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS languages text[] NOT NULL DEFAULT '{}' CHECK (cardinality(languages) <= 5);
ALTER TABLE supplier_profiles ADD COLUMN IF NOT EXISTS contact_channel text CHECK (contact_channel IN ('email','whatsapp','telegram','wechat','phone'));

ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS currency char(3) CHECK (currency ~ '^[A-Z]{3}$');
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS incoterm text CHECK (incoterm IN ('EXW','FCA','FOB','CFR','CIF','CPT','CIP','DAP','DPU','DDP'));
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS incoterm_place text CHECK (length(incoterm_place) <= 80);
