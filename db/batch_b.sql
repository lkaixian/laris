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

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['stock_items','stock_reorders'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
