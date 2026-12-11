-- LARIS 2.0 batch C (customer-facing). Applied by the owner on every start (idempotent), after batch_b.sql.
-- New tables get row level security FORCE like every other table.

-- A customer's secret link: to one order (tracking) or to their account (history and reorder). Only its SHA-256 is kept.
CREATE TABLE IF NOT EXISTS customer_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid,
  party_id uuid REFERENCES parties ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  last_used_at timestamptz,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id) ON DELETE CASCADE,
  CHECK ((job_id IS NULL) <> (party_id IS NULL))
);

-- A draft quote a customer asked for from their account page: which accepted quote it copies. The owner approves and sends it, as any draft.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS reorder_of uuid REFERENCES documents;

-- Appointments: the owner opens times; anyone with the booking address takes a free one. Off until the owner switches it on.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS booking_token text;
CREATE UNIQUE INDEX IF NOT EXISTS tenants_booking_uq ON tenants (booking_token) WHERE booking_token IS NOT NULL;
CREATE TABLE IF NOT EXISTS booking_slots (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  starts_at timestamptz NOT NULL,
  minutes int NOT NULL CHECK (minutes BETWEEN 5 AND 480),
  name text CHECK (length(name) <= 80),
  phone text CHECK (length(phone) <= 20),
  email text CHECK (length(email) <= 254),
  note text CHECK (length(note) <= 500),
  booked_at timestamptz,
  UNIQUE (tenant_id, starts_at)
);

-- Review request after delivery: the owner's switch (off by default), the page to send the customer to, and one row per order asked.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS review_url text CHECK (length(review_url) <= 300);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS review_since timestamptz;   -- null = off; deliveries signed before it are never asked
CREATE TABLE IF NOT EXISTS review_requests (
  job_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants,
  channel text,
  status text NOT NULL CHECK (status IN ('sent','failed','skipped')),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id) ON DELETE CASCADE
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['customer_links','review_requests','booking_slots'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
