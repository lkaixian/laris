-- LARIS 2.0 batch D. Applied by the owner on every start (idempotent), after batch_c.sql. Row level security FORCE at the end, like every table.

-- Customer credit: a limit and payment terms per customer; an order over the limit (or with something overdue) is held until the owner releases it.
ALTER TABLE parties ADD COLUMN IF NOT EXISTS credit_limit numeric(14,2) CHECK (credit_limit >= 0);
ALTER TABLE parties ADD COLUMN IF NOT EXISTS payment_terms_days int CHECK (payment_terms_days BETWEEN 0 AND 365);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS credit_released_at timestamptz;

-- Recurring invoices and retainers. `auto` (off by default) lets the scheduler issue the invoice on its day; nothing is sent to the customer.
CREATE TABLE IF NOT EXISTS recurring_invoices (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  party_id uuid NOT NULL REFERENCES parties,
  title text NOT NULL CHECK (length(title) BETWEEN 1 AND 160),
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  every_months int NOT NULL CHECK (every_months BETWEEN 1 AND 12),
  day int NOT NULL CHECK (day BETWEEN 1 AND 31),     -- the day of the month it started on, so a short month does not move it for good
  next_on date NOT NULL,
  auto boolean NOT NULL DEFAULT false,
  active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS recurring_id uuid REFERENCES recurring_invoices ON DELETE SET NULL;
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS recurring_on date;
CREATE UNIQUE INDEX IF NOT EXISTS jobs_recurring_once ON jobs (recurring_id, recurring_on) WHERE recurring_id IS NOT NULL;

-- A running cost may belong to one order, so quoted can be compared with actual.
ALTER TABLE expenses ADD COLUMN IF NOT EXISTS job_id uuid REFERENCES jobs;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['recurring_invoices'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
