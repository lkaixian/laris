-- Receivables: the log of overdue-payment reminders sent to customers, and the owner's switch for sending them automatically.
-- Applied by the owner on every start (idempotent), after revenue.sql. Row level security FORCE and the audit trigger, like every other table.
-- A reminder level is sent once per invoice: the partial unique index is what stops the scheduler and a manual run from both sending it.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS auto_payment_reminders boolean NOT NULL DEFAULT false;   -- off until the owner turns it on

CREATE TABLE IF NOT EXISTS payment_reminders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  invoice_id uuid NOT NULL,
  level int NOT NULL CHECK (level BETWEEN 1 AND 4),
  channel text CHECK (channel IN ('telegram','whatsapp')),
  status text NOT NULL CHECK (status IN ('sent','failed','skipped')),
  detail text CHECK (length(detail) <= 300),
  source text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','scheduler')),
  sent_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id),
  FOREIGN KEY (tenant_id, invoice_id) REFERENCES deal_docs (tenant_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS payment_reminders_once ON payment_reminders (invoice_id, level) WHERE status = 'sent';
CREATE INDEX IF NOT EXISTS payment_reminders_job_idx ON payment_reminders (tenant_id, job_id);

DROP TRIGGER IF EXISTS payment_reminders_no_mut ON payment_reminders;
CREATE TRIGGER payment_reminders_no_mut BEFORE UPDATE OR DELETE ON payment_reminders FOR EACH ROW EXECUTE FUNCTION chain_immutable();
DROP TRIGGER IF EXISTS payment_reminders_no_trunc ON payment_reminders;
CREATE TRIGGER payment_reminders_no_trunc BEFORE TRUNCATE ON payment_reminders FOR EACH STATEMENT EXECUTE FUNCTION chain_immutable();
REVOKE UPDATE, DELETE, TRUNCATE ON payment_reminders FROM PUBLIC;

ALTER TABLE payment_reminders ENABLE ROW LEVEL SECURITY;
ALTER TABLE payment_reminders FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON payment_reminders;
CREATE POLICY tenant_scope ON payment_reminders USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
