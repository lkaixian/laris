-- Malaysian payment collection: the business's DuitNow ID, used to draw a pay-by-QR code on an order. Applied by the owner on every start (idempotent).
-- The ID is the business's own public receiving ID (a phone, NRIC, passport or SSM number the customer would otherwise type into their banking app);
-- it is not a secret, but only the owner can change it and every change is audited by the tenants audit trigger of transitions.sql where present.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_proxy_type text CHECK (duitnow_proxy_type IN ('mobile','nric','passport','brn'));
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_proxy_value text CHECK (length(duitnow_proxy_value) <= 30);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_merchant_city text CHECK (length(duitnow_merchant_city) <= 15);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_mcc text CHECK (duitnow_mcc ~ '^[0-9]{4}$');
