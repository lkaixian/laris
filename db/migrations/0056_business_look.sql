-- The background and glass everybody in the business starts with (web/src/skin.ts). A person's own choice on their device still wins. NULL = the standard look.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS app_backdrop text CHECK (app_backdrop IN ('ocean','aurora','graphite','sand','sunset','brand'));
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS app_glass text CHECK (app_glass IN ('clear','white','grey','smoke','champagne','ice','rose'));
