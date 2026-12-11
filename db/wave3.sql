-- LARIS 2.0 wave 3. Applied by the owner on every start (idempotent), after wave2.sql. New tables get row level security FORCE like every other table.

-- Public web enquiry form: the token is part of the address printed on the shop's QR, so it is not a secret. Null = the form is off.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS web_form_token text;
CREATE UNIQUE INDEX IF NOT EXISTS tenants_web_form_uq ON tenants (web_form_token) WHERE web_form_token IS NOT NULL;
