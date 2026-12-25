-- LARIS 2.0 batch E (per-business customisation). Applied by the owner on every start (idempotent), after batch_d.sql.
-- Settings are data only: nothing here holds HTML, CSS or script.

-- The business's own home screen for each role: [{id, size, hidden}], checked by the API (src/api/roles.py). NULL = the built-in layout.
ALTER TABLE roles ADD COLUMN IF NOT EXISTS home_layout jsonb;

-- Storefront page builder: a chosen address, a banner picture and {show_logo, colors, blocks}, all checked by the API (src/api/customer.py).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_slug text CHECK (shop_slug ~ '^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$');
CREATE UNIQUE INDEX IF NOT EXISTS tenants_shop_slug_uq ON tenants (shop_slug) WHERE shop_slug IS NOT NULL;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_banner text;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS shop_page jsonb;

-- Loyalty rules: points per order and for chosen items, levels that multiply what is earned from then on, expiry, a rewards list.
-- Points already earned are never rewritten: the ledger stays append-only, each earning carries the expiry in force when it was made,
-- and expiry is its own negative row ('expire', written by src/api/customer.py before a balance is read or spent).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_points_per_order int NOT NULL DEFAULT 0 CHECK (loyalty_points_per_order >= 0);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_expiry_months int CHECK (loyalty_expiry_months BETWEEN 1 AND 120);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_bonus jsonb NOT NULL DEFAULT '[]';    -- [{item_key, points}]
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_levels jsonb NOT NULL DEFAULT '[]';   -- [{name, from_points, multiplier}]
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS loyalty_rewards jsonb NOT NULL DEFAULT '[]';  -- [{name, points}]
ALTER TABLE tenants DROP CONSTRAINT IF EXISTS tenants_loyalty_points_per_rm_check;
ALTER TABLE tenants ADD CONSTRAINT tenants_loyalty_points_per_rm_check CHECK (loyalty_points_per_rm >= 0);  -- 0 = earn per order only

ALTER TABLE loyalty_moves ADD COLUMN IF NOT EXISTS expires_at timestamptz;
ALTER TABLE loyalty_moves ADD COLUMN IF NOT EXISTS job_id uuid;
ALTER TABLE loyalty_moves ADD COLUMN IF NOT EXISTS once_points int NOT NULL DEFAULT 0;  -- the per-order and item part, given once per order
ALTER TABLE loyalty_moves ADD COLUMN IF NOT EXISTS lot_id uuid REFERENCES loyalty_moves;  -- on an 'expire' row: the earning it closes
CREATE UNIQUE INDEX IF NOT EXISTS loyalty_moves_lot_uq ON loyalty_moves (lot_id) WHERE lot_id IS NOT NULL;
ALTER TABLE loyalty_moves DROP CONSTRAINT IF EXISTS loyalty_moves_kind_check;
ALTER TABLE loyalty_moves ADD CONSTRAINT loyalty_moves_kind_check CHECK (kind IN ('earn','reverse','redeem','adjust','expire'));

-- What the customer has earned all along (reversed payments left out): decides the level.
CREATE OR REPLACE FUNCTION loyalty_lifetime(tid uuid, pid uuid) RETURNS bigint LANGUAGE sql STABLE AS $$
  SELECT coalesce(sum(m.points), 0)::bigint FROM loyalty_moves m
   WHERE m.tenant_id = tid AND m.party_id = pid
     AND (m.kind = 'earn' AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.reverses_payment_id = m.payment_id AND p.tenant_id = tid AND NOT p.is_refund)
          OR m.kind = 'reverse' AND EXISTS (SELECT 1 FROM payments p WHERE p.id = m.payment_id AND p.tenant_id = tid AND p.is_refund))
$$;

-- Replaces the batch C version (batch_c.sql creates the trigger).
CREATE OR REPLACE FUNCTION loyalty_on_payment() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE who uuid; quote uuid; t tenants%ROWTYPE; once int := 0; mult numeric := 1; pts bigint;
BEGIN
  IF NEW.is_refund THEN   -- takes back the refunded share of what that payment earned, never more than is left of it
    INSERT INTO loyalty_moves(tenant_id, party_id, points, kind, payment_id, job_id, expires_at)
    SELECT m.tenant_id, m.party_id, -x.n, 'reverse', NEW.id, m.job_id, m.expires_at
      FROM loyalty_moves m JOIN payments o ON o.id = m.payment_id
      CROSS JOIN LATERAL (SELECT least(ceil(m.points * NEW.amount / o.amount)::bigint, m.points
               + coalesce((SELECT sum(e.points) FROM loyalty_moves e WHERE e.lot_id = m.id), 0)
               + coalesce((SELECT sum(r.points) FROM loyalty_moves r JOIN payments p ON p.id = r.payment_id WHERE p.reverses_payment_id = o.id), 0)) AS n) x
     WHERE m.payment_id = NEW.reverses_payment_id AND m.tenant_id = NEW.tenant_id AND x.n > 0;
    RETURN NULL;
  END IF;
  IF NEW.reverses_payment_id IS NOT NULL THEN   -- takes back what that payment earned and has not already expired
    INSERT INTO loyalty_moves(tenant_id, party_id, points, kind, payment_id, job_id, once_points, expires_at)
    SELECT m.tenant_id, m.party_id, -(m.points + x.gone), 'reverse', NEW.id, m.job_id, -m.once_points, m.expires_at
      FROM loyalty_moves m CROSS JOIN LATERAL (SELECT coalesce(sum(e.points), 0) AS gone FROM loyalty_moves e WHERE e.lot_id = m.id) x
     WHERE m.payment_id = NEW.reverses_payment_id AND m.tenant_id = NEW.tenant_id AND m.points + x.gone <> 0;
    RETURN NULL;
  END IF;
  SELECT * INTO t FROM tenants WHERE id = NEW.tenant_id AND loyalty_on;
  IF NOT FOUND THEN RETURN NULL; END IF;
  PERFORM 1 FROM jobs WHERE id = NEW.job_id FOR NO KEY UPDATE;  -- two payments at once cannot both take the per-order points
  SELECT p.id, q.id INTO who, quote FROM jobs j LEFT JOIN documents q ON q.id = j.quote_id
    JOIN parties p ON p.id = coalesce(q.party_id, j.party_id) AND p.role = 'customer'
   WHERE j.id = NEW.job_id AND j.tenant_id = NEW.tenant_id;
  IF who IS NULL THEN RETURN NULL; END IF;
  IF (SELECT coalesce(sum(once_points), 0) FROM loyalty_moves WHERE tenant_id = NEW.tenant_id AND job_id = NEW.job_id) = 0 THEN
    SELECT t.loyalty_points_per_order + coalesce(sum((b->>'points')::int), 0) INTO once FROM jsonb_array_elements(t.loyalty_bonus) b
     WHERE EXISTS (SELECT 1 FROM document_lines l WHERE l.document_id = quote AND lower(l.item_key) = lower(b->>'item_key'));
  END IF;
  SELECT coalesce((SELECT (v->>'multiplier')::numeric FROM jsonb_array_elements(t.loyalty_levels) v
                    WHERE (v->>'from_points')::bigint <= loyalty_lifetime(NEW.tenant_id, who)
                    ORDER BY (v->>'from_points')::bigint DESC LIMIT 1), 1) INTO mult;
  pts := floor((NEW.amount * t.loyalty_points_per_rm + once) * mult);
  IF pts > 0 THEN
    INSERT INTO loyalty_moves(tenant_id, party_id, points, kind, payment_id, job_id, once_points, expires_at)
    VALUES (NEW.tenant_id, who, pts, 'earn', NEW.id, NEW.job_id, once, now() + make_interval(months => t.loyalty_expiry_months));
  END IF;  -- make_interval(months => NULL) is NULL: no expiry
  RETURN NULL;
END $$;
