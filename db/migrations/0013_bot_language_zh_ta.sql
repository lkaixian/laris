-- The customer bot can now answer in Chinese and Tamil: let the owner pick either as the fixed language.
ALTER TABLE tenant_bot_settings DROP CONSTRAINT IF EXISTS tenant_bot_settings_language_check;
ALTER TABLE tenant_bot_settings ADD CONSTRAINT tenant_bot_settings_language_check CHECK (language IN ('auto','en','ms','zh','ta'));
