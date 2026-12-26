-- What this business owes its suppliers (src/api/bills.py): their bills, and the payments against them. Records only; LARIS moves no money.
CREATE TABLE IF NOT EXISTS supplier_bills (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  party_id uuid NOT NULL REFERENCES parties,
  po_id uuid REFERENCES chain_docs,                       -- the supplier order it is for, if any
  bill_no text NOT NULL CHECK (length(bill_no) BETWEEN 1 AND 60),   -- the supplier's own number
  billed_on date NOT NULL,
  due_on date NOT NULL CHECK (due_on >= billed_on),
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  note text CHECK (length(note) <= 300),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  void_reason text CHECK (length(void_reason) <= 300),
  UNIQUE (tenant_id, id),
  CHECK ((voided_at IS NULL) = (void_reason IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS supplier_bills_once ON supplier_bills (tenant_id, party_id, lower(bill_no)) WHERE voided_at IS NULL;   -- the same bill entered twice would be paid twice
CREATE TABLE IF NOT EXISTS supplier_payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  bill_id uuid NOT NULL,
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  method text NOT NULL CHECK (method IN ('cash','transfer','duitnow','cheque','card','other')),
  reference text CHECK (length(reference) <= 100),
  paid_on date NOT NULL,
  idempotency_key text NOT NULL CHECK (length(idempotency_key) BETWEEN 8 AND 100),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  voided_at timestamptz,
  void_reason text CHECK (length(void_reason) <= 300),
  UNIQUE (tenant_id, idempotency_key),
  FOREIGN KEY (tenant_id, bill_id) REFERENCES supplier_bills (tenant_id, id),
  CHECK ((voided_at IS NULL) = (void_reason IS NULL))
);
CREATE INDEX IF NOT EXISTS supplier_payments_bill ON supplier_payments (bill_id);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['supplier_bills','supplier_payments'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
-- An order that needs no bill here (paid on the spot, or settled before LARIS kept bills). Orders whose goods came before today count as settled, as the forecast took them until now.
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS no_bill boolean NOT NULL DEFAULT false;
UPDATE chain_docs s SET no_bill = true WHERE s.kind = 'spo' AND EXISTS (SELECT 1 FROM chain_docs g WHERE g.parent_id = s.id AND g.kind = 'grn' AND g.status <> 'cancelled');
