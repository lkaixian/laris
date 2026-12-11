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

-- Multi-level approval of quotations: levels the owner sets (by amount), each signed by its person or their delegate before the owner can approve.
-- The owner's own approval and its database guard are unchanged; this only adds steps in front of it.
CREATE TABLE IF NOT EXISTS approval_levels (
  tenant_id uuid NOT NULL REFERENCES tenants,
  level int NOT NULL CHECK (level BETWEEN 1 AND 3),
  min_total numeric(14,2) NOT NULL CHECK (min_total >= 0),
  user_id uuid NOT NULL REFERENCES users,
  PRIMARY KEY (tenant_id, level)
);
CREATE TABLE IF NOT EXISTS approval_delegations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  from_user uuid NOT NULL REFERENCES users,
  to_user uuid NOT NULL REFERENCES users,
  starts_on date NOT NULL,
  ends_on date NOT NULL CHECK (ends_on >= starts_on),
  CHECK (from_user <> to_user)
);
CREATE TABLE IF NOT EXISTS document_signoffs (
  document_id uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
  tenant_id uuid NOT NULL REFERENCES tenants,
  level int NOT NULL,
  user_id uuid NOT NULL REFERENCES users,
  for_user uuid NOT NULL REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (document_id, level)
);
CREATE OR REPLACE FUNCTION quote_total(doc uuid) RETURNS numeric LANGUAGE sql STABLE AS $$
  SELECT coalesce(sum(round(qty * unit_price * (1 - coalesce(discount_pct, 0) / 100), 2)), 0) FROM document_lines WHERE document_id = doc AND NOT is_header $$;
CREATE OR REPLACE FUNCTION signoffs_required() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE missing int;
BEGIN
  SELECT min(a.level) INTO missing FROM approval_levels a
   WHERE a.tenant_id = NEW.tenant_id AND a.min_total <= quote_total(NEW.id)
     AND NOT EXISTS (SELECT 1 FROM document_signoffs s WHERE s.document_id = NEW.id AND s.level = a.level);
  IF missing IS NOT NULL THEN RAISE EXCEPTION 'approval needs the level % sign-off first', missing; END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS documents_signoffs ON documents;
CREATE TRIGGER documents_signoffs BEFORE UPDATE OF status ON documents FOR EACH ROW
  WHEN (NEW.status = 'approved' AND OLD.status <> 'approved' AND NEW.direction = 'out' AND NEW.kind = 'quotation') EXECUTE FUNCTION signoffs_required();
-- A changed line is a different quote: its sign-offs are taken again.
CREATE OR REPLACE FUNCTION signoffs_reset() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  DELETE FROM document_signoffs WHERE document_id = coalesce(NEW.document_id, OLD.document_id);
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS document_lines_signoffs ON document_lines;
CREATE TRIGGER document_lines_signoffs AFTER INSERT OR DELETE OR UPDATE OF qty, unit_price, discount_pct, description ON document_lines
  FOR EACH ROW EXECUTE FUNCTION signoffs_reset();

-- Scheduled PDF report to the owner by email: off until the owner picks weekly or monthly.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS report_pdf_every text CHECK (report_pdf_every IN ('weekly','monthly'));
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS report_pdf_sent_for date;   -- last day of the period already sent

-- Workflow rules: if X then Y, after the owner approves each one. A rule does nothing until the owner switches it on.
CREATE TABLE IF NOT EXISTS workflow_rules (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  trigger text NOT NULL CHECK (trigger IN ('invoice_overdue','order_done','large_order')),
  threshold numeric(14,2) NOT NULL DEFAULT 0 CHECK (threshold >= 0),   -- days overdue, or RM for a large order
  action text NOT NULL CHECK (action IN ('raise_priority','add_note','email_owner')),
  note text CHECK (length(note) <= 200),
  enabled_at timestamptz,                                              -- null = off
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS workflow_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  rule_id uuid NOT NULL REFERENCES workflow_rules ON DELETE CASCADE,
  job_id uuid NOT NULL REFERENCES jobs ON DELETE CASCADE,
  status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','done','dismissed')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (rule_id, job_id)
);

-- White label: the signed-in app shows the business's own name and logo instead of the LARIS mark. Off by default.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS white_label boolean NOT NULL DEFAULT false;

-- Multi-branch: branches are a label inside one business, for sorting orders and adding up sales. Tenant isolation is unchanged (one tenant, same
-- row level security); the composite key stops an order pointing at another business's branch. Not an access boundary between branches.
CREATE TABLE IF NOT EXISTS branches (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  UNIQUE (tenant_id, name),
  UNIQUE (tenant_id, id)
);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS branch_id uuid;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'jobs_branch_fk') THEN
    ALTER TABLE jobs ADD CONSTRAINT jobs_branch_fk FOREIGN KEY (tenant_id, branch_id) REFERENCES branches (tenant_id, id);
  END IF;
END $$;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['recurring_invoices','approval_levels','approval_delegations','document_signoffs','workflow_rules','workflow_runs','branches'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
