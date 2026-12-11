-- LARIS 2.0 batch B (stock, supplier portal, production). Applied by the owner on every start (idempotent), after suppliers_seed.sql.
-- New tables get row level security FORCE like every other table.

-- Stock held per cost-book item key, in one unit (the cost book's, when it has one).
CREATE TABLE IF NOT EXISTS stock_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  item_key text NOT NULL CHECK (item_key ~ '^[a-z][a-z0-9_]{0,60}$'),
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
  uom text NOT NULL CHECK (length(uom) BETWEEN 1 AND 20),
  on_hand numeric(14,3) NOT NULL DEFAULT 0 CHECK (on_hand >= 0),
  reorder_point numeric(14,3) CHECK (reorder_point >= 0),
  reorder_qty numeric(14,3) CHECK (reorder_qty > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, item_key),
  UNIQUE (tenant_id, id)
);
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS expected_on date;   -- supplier PO: when the goods are due (offer lead time or the supplier's own answer)

-- A supplier PO made from a reorder suggestion: which stock item a PO line is for, and how many stock units one unit of that line holds.
CREATE TABLE IF NOT EXISTS stock_reorders (
  chain_doc_id uuid NOT NULL REFERENCES chain_docs ON DELETE CASCADE,
  line_no int NOT NULL,
  tenant_id uuid NOT NULL REFERENCES tenants,
  stock_item_id uuid NOT NULL,
  units_per numeric(14,4) NOT NULL CHECK (units_per > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (chain_doc_id, line_no),
  FOREIGN KEY (tenant_id, stock_item_id) REFERENCES stock_items (tenant_id, id) ON DELETE CASCADE
);

-- The ledger: places, batches with their expiry, and an append-only list of every movement. on_hand and the batch balances are kept
-- by the trigger below and by nothing else; its row lock on the item serialises concurrent movements, and a batch can never go below zero.
CREATE TABLE IF NOT EXISTS stock_locations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, name),
  UNIQUE (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS stock_lots (
  tenant_id uuid NOT NULL REFERENCES tenants,
  stock_item_id uuid NOT NULL,
  location_id uuid NOT NULL,
  batch text NOT NULL DEFAULT '' CHECK (length(batch) <= 60),
  expires_on date,
  qty numeric(14,3) NOT NULL CHECK (qty >= 0),
  PRIMARY KEY (stock_item_id, location_id, batch),
  FOREIGN KEY (tenant_id, stock_item_id) REFERENCES stock_items (tenant_id, id) ON DELETE CASCADE,
  FOREIGN KEY (tenant_id, location_id) REFERENCES stock_locations (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS stock_moves (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  stock_item_id uuid NOT NULL,
  location_id uuid NOT NULL,
  batch text NOT NULL DEFAULT '' CHECK (length(batch) <= 60),
  expires_on date,
  qty numeric(14,3) NOT NULL CHECK (qty <> 0),
  kind text NOT NULL CHECK (kind IN ('receive','use','count','transfer','bom')),
  note text CHECK (length(note) <= 200),
  job_id uuid,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, stock_item_id) REFERENCES stock_items (tenant_id, id),
  FOREIGN KEY (tenant_id, location_id) REFERENCES stock_locations (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS stock_moves_idx ON stock_moves (tenant_id, stock_item_id, created_at DESC);

CREATE OR REPLACE FUNCTION stock_apply_move() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  PERFORM 1 FROM stock_items WHERE id = NEW.stock_item_id AND tenant_id = NEW.tenant_id FOR UPDATE;
  IF NEW.qty > 0 THEN
    INSERT INTO stock_lots(tenant_id, stock_item_id, location_id, batch, expires_on, qty)
    VALUES (NEW.tenant_id, NEW.stock_item_id, NEW.location_id, NEW.batch, NEW.expires_on, NEW.qty)
    ON CONFLICT (stock_item_id, location_id, batch) DO UPDATE SET qty = stock_lots.qty + excluded.qty, expires_on = coalesce(excluded.expires_on, stock_lots.expires_on);
  ELSE
    UPDATE stock_lots SET qty = qty + NEW.qty
     WHERE stock_item_id = NEW.stock_item_id AND location_id = NEW.location_id AND batch = NEW.batch AND tenant_id = NEW.tenant_id AND qty + NEW.qty >= 0;
    IF NOT FOUND THEN RAISE EXCEPTION 'stock: not enough in that place and batch'; END IF;
  END IF;
  UPDATE stock_items SET on_hand = on_hand + NEW.qty WHERE id = NEW.stock_item_id;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS stock_moves_apply ON stock_moves;
CREATE TRIGGER stock_moves_apply BEFORE INSERT ON stock_moves FOR EACH ROW EXECUTE FUNCTION stock_apply_move();
DROP TRIGGER IF EXISTS stock_moves_no_mut ON stock_moves;
CREATE TRIGGER stock_moves_no_mut BEFORE UPDATE OR DELETE ON stock_moves FOR EACH ROW EXECUTE FUNCTION chain_immutable();
REVOKE UPDATE, DELETE, TRUNCATE ON stock_moves FROM PUBLIC;

-- The business's first place, made when first needed.
CREATE OR REPLACE FUNCTION stock_default_location(p_tenant uuid) RETURNS uuid LANGUAGE plpgsql AS $$
DECLARE l uuid;
BEGIN
  SELECT id INTO l FROM stock_locations WHERE tenant_id = p_tenant ORDER BY created_at, name LIMIT 1;
  IF l IS NULL THEN
    INSERT INTO stock_locations(tenant_id, name) VALUES (p_tenant, 'Main store') ON CONFLICT (tenant_id, name) DO UPDATE SET name = excluded.name RETURNING id INTO l;
  END IF;
  RETURN l;
END $$;
-- Figures typed before the ledger existed become an opening balance.
INSERT INTO stock_lots(tenant_id, stock_item_id, location_id, qty)
  SELECT s.tenant_id, s.id, stock_default_location(s.tenant_id), s.on_hand FROM stock_items s
   WHERE s.on_hand > 0 AND NOT EXISTS (SELECT 1 FROM stock_lots l WHERE l.stock_item_id = s.id);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['stock_items','stock_reorders','stock_locations','stock_lots','stock_moves'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
