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
ALTER TABLE customer_links ADD COLUMN IF NOT EXISTS with_documents boolean NOT NULL DEFAULT false;  -- the tracking link also shows prices and PDFs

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

-- Loyalty points: the owner's rules, and an append-only ledger. Recording a customer's payment earns points; reversing it takes them back.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_on boolean NOT NULL DEFAULT false;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_points_per_rm numeric(8,2) NOT NULL DEFAULT 1 CHECK (loyalty_points_per_rm > 0);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_rm_per_point numeric(8,4) NOT NULL DEFAULT 0.01 CHECK (loyalty_rm_per_point > 0);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_min_redeem int NOT NULL DEFAULT 100 CHECK (loyalty_min_redeem > 0);
CREATE TABLE IF NOT EXISTS loyalty_moves (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  party_id uuid NOT NULL REFERENCES parties,
  points bigint NOT NULL CHECK (points <> 0),
  kind text NOT NULL CHECK (kind IN ('earn','reverse','redeem','adjust')),
  payment_id uuid UNIQUE REFERENCES payments,
  note text CHECK (length(note) <= 200),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS loyalty_moves_idx ON loyalty_moves (tenant_id, party_id, created_at DESC);
DROP TRIGGER IF EXISTS loyalty_moves_no_mut ON loyalty_moves;
CREATE TRIGGER loyalty_moves_no_mut BEFORE UPDATE OR DELETE ON loyalty_moves FOR EACH ROW EXECUTE FUNCTION chain_immutable();
REVOKE UPDATE, DELETE, TRUNCATE ON loyalty_moves FROM PUBLIC;

CREATE OR REPLACE FUNCTION loyalty_on_payment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE who uuid; pts bigint;
BEGIN
  IF NEW.reverses_payment_id IS NOT NULL THEN   -- takes back exactly what that payment earned, even if the rules or the switch changed since
    INSERT INTO loyalty_moves(tenant_id, party_id, points, kind, payment_id)
    SELECT tenant_id, party_id, -points, 'reverse', NEW.id FROM loyalty_moves WHERE payment_id = NEW.reverses_payment_id AND tenant_id = NEW.tenant_id;
    RETURN NULL;
  END IF;
  SELECT p.id, floor(NEW.amount * t.loyalty_points_per_rm) INTO who, pts
    FROM jobs j JOIN tenants t ON t.id = j.tenant_id AND t.loyalty_on LEFT JOIN documents q ON q.id = j.quote_id
    JOIN parties p ON p.id = coalesce(q.party_id, j.party_id) AND p.role = 'customer'
   WHERE j.id = NEW.job_id AND j.tenant_id = NEW.tenant_id;
  IF pts > 0 THEN INSERT INTO loyalty_moves(tenant_id, party_id, points, kind, payment_id) VALUES (NEW.tenant_id, who, pts, 'earn', NEW.id); END IF;
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS payments_loyalty ON payments;
CREATE TRIGGER payments_loyalty AFTER INSERT ON payments FOR EACH ROW EXECUTE FUNCTION loyalty_on_payment();

-- Public storefront: off until the owner switches it on, and each product is opted in on its own.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_token text;
CREATE UNIQUE INDEX IF NOT EXISTS tenants_shop_uq ON tenants (shop_token) WHERE shop_token IS NOT NULL;
ALTER TABLE listing_items ADD COLUMN IF NOT EXISTS in_shop boolean NOT NULL DEFAULT false;

-- In-house driver's route: the order the stops are driven in, set by hand.
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS route_pos int;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['customer_links','loyalty_moves','review_requests','booking_slots'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
