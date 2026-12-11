-- LARIS 2.0 wave 3. Applied by the owner on every start (idempotent), after wave2.sql. New tables get row level security FORCE like every other table.

-- Public web enquiry form: the token is part of the address printed on the shop's QR, so it is not a secret. Null = the form is off.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS web_form_token text;
CREATE UNIQUE INDEX IF NOT EXISTS tenants_web_form_uq ON tenants (web_form_token) WHERE web_form_token IS NOT NULL;

-- Inbox: who is looking after an enquiry, and when someone first answered it outside LARIS (a call, a visit).
ALTER TABLE enquiries ADD COLUMN IF NOT EXISTS assigned_to uuid REFERENCES users;
ALTER TABLE enquiries ADD COLUMN IF NOT EXISTS responded_at timestamptz;

-- The owner's own pricing rules for the rules engine (src/pricing.py): area products, rush and peak-season percentages, minimum charge.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS price_rules jsonb;

-- Optional extras the customer may pick on the accept link: [{id, kind: tier|addon, name, details, price}], set by the owner on a draft quote.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS options jsonb;

-- This customer's own prices {item_key: price} and loyalty tier name (the tiers and their discounts are in tenants.price_rules).
ALTER TABLE parties ADD COLUMN IF NOT EXISTS price_list jsonb;
ALTER TABLE parties ADD COLUMN IF NOT EXISTS price_tier text CHECK (length(price_tier) <= 40);

-- Discounts: the most each staff role may give on a draft quote by itself, and a bigger one waiting for the owner {pct, reason, by, name, at}.
ALTER TABLE roles ADD COLUMN IF NOT EXISTS max_discount_pct numeric(5,2) NOT NULL DEFAULT 0 CHECK (max_discount_pct BETWEEN 0 AND 90);
ALTER TABLE documents ADD COLUMN IF NOT EXISTS discount_request jsonb;

-- Showing a quote to the customer in another currency at a rate the business types (no live FX). fx_rate = MYR (business currency) per 1 unit.
-- The books stay in the business currency: lines, costs, invoices and payments are not converted. New draft quotes take the business default.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_currency text CHECK (fx_currency ~ '^[A-Z]{3}$');
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_rate numeric(14,6) CHECK (fx_rate > 0);
ALTER TABLE documents ADD COLUMN IF NOT EXISTS fx_currency text CHECK (fx_currency ~ '^[A-Z]{3}$');
ALTER TABLE documents ADD COLUMN IF NOT EXISTS fx_rate numeric(14,6) CHECK (fx_rate > 0);
CREATE OR REPLACE FUNCTION quote_default_fx() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.direction = 'out' AND NEW.status = 'draft' AND NEW.fx_currency IS NULL AND NEW.parent_id IS NULL THEN
    SELECT fx_currency, fx_rate INTO NEW.fx_currency, NEW.fx_rate FROM tenants WHERE id = NEW.tenant_id AND fx_rate IS NOT NULL;
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS documents_default_fx ON documents;
CREATE TRIGGER documents_default_fx BEFORE INSERT ON documents FOR EACH ROW EXECUTE FUNCTION quote_default_fx();

-- The business's own 3D-printing rates, laid over the sample ones in config/print3d.yaml.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS print_rates jsonb;
