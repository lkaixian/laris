-- Missing-detail questions by default (src/pricing.py with_rules, config/templates/*.yaml `ask_default`).
-- Existing businesses keep false so their quotes behave as before; db.create_tenant sets true for new ones.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS ask_defaults boolean NOT NULL DEFAULT false;
