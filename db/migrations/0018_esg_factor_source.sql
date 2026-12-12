-- An ESG entry can record that its factor is the official one the owner ticked to use (the owner's own typed factor leaves this empty).
ALTER TABLE esg_entries ADD COLUMN IF NOT EXISTS factor_source text CHECK (factor_source IN ('gef-2024-peninsular'));
