-- Malaysian payment collection: the text inside the DuitNow QR the business's bank gave it (src/duitnow.py). Applied by the owner on every start (idempotent).
-- It is what the business prints for customers, so it is not a secret, but only the owner can change it and every change is audited.
-- Older installations also have duitnow_proxy_type, _proxy_value, _merchant_city and _mcc: not used since 2026-12-23, a code cannot be made from a phone or SSM number.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_qr text CHECK (length(duitnow_qr) <= 1000);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS duitnow_as_is boolean NOT NULL DEFAULT false;
