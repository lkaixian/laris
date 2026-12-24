-- LARIS's own plans, paid per month or year through LARIS's Billplz account (src/api/billing.py). Billplz has no subscriptions, so LARIS makes the bills.
CREATE TABLE IF NOT EXISTS plan_subscriptions (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  plan text NOT NULL,
  period text NOT NULL CHECK (period IN ('month', 'year')),
  addons jsonb NOT NULL DEFAULT '{}',            -- {"seats": 2, "storage": 1, "ai": 1}, in the units of src/license.py ADDONS
  value_sen bigint NOT NULL CHECK (value_sen >= 0),  -- the full price of the current period, what unused days are worth when the plan changes
  paid_until timestamptz NOT NULL,
  renew boolean NOT NULL DEFAULT true,           -- false: cancelled, no more bills, changes pause at paid_until
  next jsonb,                                    -- {plan, period, addons} to use from the next bill (a smaller plan starts when the paid time ends)
  reminded text,                                 -- the last reminder sent for this paid_until
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS plan_bills (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  seq bigint GENERATED ALWAYS AS IDENTITY,       -- the bill number: LARIS-<year>-<seq>
  tenant_id uuid NOT NULL REFERENCES tenants,
  kind text NOT NULL CHECK (kind IN ('start', 'change', 'renew')),
  plan text NOT NULL,
  period text NOT NULL CHECK (period IN ('month', 'year')),
  addons jsonb NOT NULL DEFAULT '{}',
  value_sen bigint NOT NULL,
  amount_sen bigint NOT NULL CHECK (amount_sen > 0),
  covers_from timestamptz NOT NULL,
  covers_to timestamptz NOT NULL,
  due_at timestamptz NOT NULL,
  bill_id text NOT NULL UNIQUE,                  -- at Billplz
  url text NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'paid', 'void')),
  created_at timestamptz NOT NULL DEFAULT now(),
  paid_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS plan_bills_one_open ON plan_bills (tenant_id) WHERE status = 'open';
CREATE INDEX IF NOT EXISTS plan_bills_tenant ON plan_bills (tenant_id, created_at DESC);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['plan_subscriptions', 'plan_bills'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
