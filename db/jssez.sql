-- JS-SEZ supplier readiness (src/api/jssez.py). Applied by the owner on every start.
-- The buyer-facing profile: what the owner says the business does, and a secret link (only its SHA-256 is kept).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS buyer_about text CHECK (length(buyer_about) <= 1000);
CREATE TABLE IF NOT EXISTS buyer_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  last_used_at timestamptz,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- ESG starter report: electricity and material use the owner types. factor = kg CO2e per unit, also typed by the owner; LARIS ships none.
CREATE TABLE IF NOT EXISTS esg_entries (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  month date NOT NULL CHECK (extract(day from month) = 1),
  kind text NOT NULL CHECK (kind IN ('electricity','material')),
  label text NOT NULL CHECK (length(label) BETWEEN 1 AND 80),
  qty numeric(14,3) NOT NULL CHECK (qty > 0),
  unit text NOT NULL CHECK (length(unit) BETWEEN 1 AND 12),
  factor numeric(14,6) CHECK (factor >= 0),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['buyer_links','esg_entries'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;

-- The day the exchange rate was typed, printed on every document that shows the other currency. Replaces wave3.sql's default-rate trigger.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS fx_on date;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS fx_on date;
CREATE OR REPLACE FUNCTION quote_default_fx() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.direction = 'out' AND NEW.status = 'draft' AND NEW.fx_currency IS NULL AND NEW.parent_id IS NULL THEN
    SELECT fx_currency, fx_rate, fx_on INTO NEW.fx_currency, NEW.fx_rate, NEW.fx_on FROM tenants WHERE id = NEW.tenant_id AND fx_rate IS NOT NULL;
  END IF;
  RETURN NEW;
END $$;
