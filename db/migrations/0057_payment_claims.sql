-- Money that arrives outside LARIS: Touch 'n Go and other e-wallets as a way to pay, and what a customer says they paid (src/api/payment_claims.py).
-- A claim is not money. Only a person of the business, who looked at the account or counted the cash, turns it into a payment and a receipt.
ALTER TABLE payments DROP CONSTRAINT IF EXISTS payments_method_check;
ALTER TABLE payments ADD CONSTRAINT payments_method_check CHECK (method IN ('cash','transfer','duitnow','ewallet','cheque','card','other'));
CREATE TABLE IF NOT EXISTS payment_claims (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  what text NOT NULL CHECK (what IN ('deposit','balance')),
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  method text NOT NULL CHECK (method IN ('cash','transfer','duitnow','ewallet','cheque')),
  reference text CHECK (length(reference) <= 100),
  paid_on date NOT NULL,
  slip bytea CHECK (length(slip) BETWEEN 1 AND 3000000),
  mime text CHECK (mime IN ('image/jpeg','image/png')),
  status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting','accepted','refused')),
  reason text CHECK (length(reason) <= 300),          -- why it was refused; the customer reads it
  payment_id uuid,
  decided_by uuid REFERENCES users,
  decided_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id),
  FOREIGN KEY (tenant_id, payment_id) REFERENCES payments (tenant_id, id),
  CHECK ((slip IS NULL) = (mime IS NULL)),
  CHECK ((status = 'accepted') = (payment_id IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS payment_claims_one_waiting ON payment_claims (job_id) WHERE status = 'waiting';  -- two taps make one
CREATE INDEX IF NOT EXISTS payment_claims_idx ON payment_claims (tenant_id, status, created_at);
ALTER TABLE payment_claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE payment_claims FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON payment_claims;
CREATE POLICY tenant_scope ON payment_claims USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
