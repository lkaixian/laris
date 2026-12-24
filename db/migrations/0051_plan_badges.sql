-- The look of the plan badge beside the account name, set on the Issue licences page: {"pro": {"color": "red", "name": "Pro"}} (src/license.py badge()).
ALTER TABLE license_config ADD COLUMN IF NOT EXISTS badges jsonb NOT NULL DEFAULT '{}';
