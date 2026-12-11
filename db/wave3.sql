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
