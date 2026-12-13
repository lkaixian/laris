-- Onboarding funnel (src/funnel.py): when a business first saved price rules. Set once by PUT /api/settings/price-rules; older rows are filled from the audit log.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS price_rules_first_at timestamptz;
UPDATE tenants t SET price_rules_first_at = (SELECT min(a.at) FROM audit_log a WHERE a.tenant_id = t.id AND a.entity = 'tenants' AND a.event = 'pricing rules changed')
WHERE price_rules_first_at IS NULL;
