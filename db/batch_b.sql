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

-- What the phone camera or a USB scanner reads off the packet.
ALTER TABLE stock_items ADD COLUMN IF NOT EXISTS barcode text CHECK (length(barcode) BETWEEN 1 AND 100);
CREATE UNIQUE INDEX IF NOT EXISTS stock_items_barcode_uq ON stock_items (tenant_id, barcode) WHERE barcode IS NOT NULL;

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

-- Reservation: approving a quote holds the materials of its bill of materials; cancelling it (or it being refused, expiring or replaced)
-- lets them go. Triggers do it, so every path (screen, customer link, scheduler) behaves the same. Reserving never blocks an approval:
-- when more is reserved than is on hand, "available" goes below zero and the reorder suggestion shows it.
ALTER TABLE stock_items ADD COLUMN IF NOT EXISTS reserved numeric(14,3) NOT NULL DEFAULT 0 CHECK (reserved >= 0);
CREATE TABLE IF NOT EXISTS stock_reservations (
  tenant_id uuid NOT NULL REFERENCES tenants,
  document_id uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
  stock_item_id uuid NOT NULL,
  qty numeric(14,3) NOT NULL CHECK (qty > 0),
  state text NOT NULL DEFAULT 'held' CHECK (state IN ('held','released','used')),
  short numeric(14,3) NOT NULL DEFAULT 0 CHECK (short >= 0),   -- when used: how much was not on the shelf
  PRIMARY KEY (document_id, stock_item_id),
  FOREIGN KEY (tenant_id, stock_item_id) REFERENCES stock_items (tenant_id, id) ON DELETE CASCADE
);

CREATE OR REPLACE FUNCTION stock_release(p_doc uuid) RETURNS void LANGUAGE plpgsql AS $$
DECLARE r stock_reservations;
BEGIN
  FOR r IN SELECT * FROM stock_reservations WHERE document_id = p_doc AND state = 'held' ORDER BY stock_item_id FOR UPDATE LOOP
    UPDATE stock_items SET reserved = reserved - r.qty WHERE id = r.stock_item_id;
    UPDATE stock_reservations SET state = 'released' WHERE document_id = p_doc AND stock_item_id = r.stock_item_id;
  END LOOP;
END $$;

CREATE OR REPLACE FUNCTION stock_on_quote_status() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r record;
BEGIN
  IF NEW.direction <> 'out' OR NEW.status = OLD.status THEN RETURN NULL; END IF;
  IF NEW.status = 'approved' THEN
    FOR r IN SELECT s.id, round(sum(l.qty * b.qty_consumed), 3) AS need
               FROM document_lines l JOIN line_cost_basis b ON b.out_line_id = l.id JOIN cost_items c ON c.id = b.cost_item_id
               JOIN stock_items s ON s.tenant_id = NEW.tenant_id AND s.item_key = c.item_key
              WHERE l.document_id = NEW.id AND NOT l.is_header AND l.qty > 0
              GROUP BY s.id HAVING round(sum(l.qty * b.qty_consumed), 3) > 0 ORDER BY s.id LOOP   -- one order of locking, no deadlock
      INSERT INTO stock_reservations(tenant_id, document_id, stock_item_id, qty) VALUES (NEW.tenant_id, NEW.id, r.id, r.need)
        ON CONFLICT (document_id, stock_item_id) DO NOTHING;
      IF FOUND THEN UPDATE stock_items SET reserved = reserved + r.need WHERE id = r.id; END IF;
    END LOOP;
  ELSIF NEW.status IN ('cancelled','rejected','expired','superseded') THEN
    PERFORM stock_release(NEW.id);
  END IF;
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS documents_stock ON documents;
CREATE TRIGGER documents_stock AFTER UPDATE OF status ON documents FOR EACH ROW EXECUTE FUNCTION stock_on_quote_status();

-- An accepted quote can no longer be cancelled itself: cancelling its last live sales order / customer PO releases the materials.
CREATE OR REPLACE FUNCTION stock_on_order_cancel() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.status = 'cancelled' AND OLD.status <> 'cancelled' AND NEW.kind IN ('so','cpo') AND NEW.job_id IS NOT NULL
     AND NOT EXISTS (SELECT 1 FROM chain_docs WHERE job_id = NEW.job_id AND kind IN ('so','cpo') AND status <> 'cancelled') THEN
    PERFORM stock_release(quote_id) FROM jobs WHERE id = NEW.job_id AND quote_id IS NOT NULL;
  END IF;
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS chain_docs_stock ON chain_docs;
CREATE TRIGGER chain_docs_stock AFTER UPDATE OF status ON chain_docs FOR EACH ROW EXECUTE FUNCTION stock_on_order_cancel();

-- Deduction: when work on an order starts (or it is finished without that step) its bill of materials comes off the shelf, once:
-- first to expire first, expired batches left alone. A shortage never stops the work: what was not there is recorded as `short`.
CREATE OR REPLACE FUNCTION stock_on_job_start() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r record; l record; res stock_reservations; take numeric(14,3); rest numeric(14,3);
        today date := (now() AT TIME ZONE current_setting('TimeZone'))::date;
        actor uuid := (SELECT id FROM users WHERE id::text = current_setting('laris.actor', true));
BEGIN
  IF NEW.status::text NOT IN ('doing','done') OR OLD.status::text IN ('doing','done') OR NEW.quote_id IS NULL THEN RETURN NULL; END IF;
  FOR r IN SELECT s.id, round(sum(d.qty * b.qty_consumed), 3) AS need
             FROM document_lines d JOIN line_cost_basis b ON b.out_line_id = d.id JOIN cost_items c ON c.id = b.cost_item_id
             JOIN stock_items s ON s.tenant_id = NEW.tenant_id AND s.item_key = c.item_key
            WHERE d.document_id = NEW.quote_id AND NOT d.is_header AND d.qty > 0
            GROUP BY s.id HAVING round(sum(d.qty * b.qty_consumed), 3) > 0 ORDER BY s.id LOOP
    PERFORM 1 FROM stock_items WHERE id = r.id FOR UPDATE;
    SELECT * INTO res FROM stock_reservations WHERE document_id = NEW.quote_id AND stock_item_id = r.id FOR UPDATE;
    CONTINUE WHEN res.state = 'used';
    rest := r.need;
    FOR l IN SELECT location_id, batch, qty FROM stock_lots WHERE stock_item_id = r.id AND qty > 0 AND (expires_on IS NULL OR expires_on >= today)
              ORDER BY expires_on NULLS LAST, location_id, batch FOR UPDATE LOOP
      EXIT WHEN rest <= 0;
      take := least(rest, l.qty);
      INSERT INTO stock_moves(tenant_id, stock_item_id, location_id, batch, qty, kind, job_id, created_by)
      VALUES (NEW.tenant_id, r.id, l.location_id, l.batch, -take, 'bom', NEW.id, actor);
      rest := rest - take;
    END LOOP;
    IF res.state = 'held' THEN UPDATE stock_items SET reserved = reserved - res.qty WHERE id = r.id; END IF;
    INSERT INTO stock_reservations(tenant_id, document_id, stock_item_id, qty, state, short) VALUES (NEW.tenant_id, NEW.quote_id, r.id, r.need, 'used', rest)
      ON CONFLICT (document_id, stock_item_id) DO UPDATE SET qty = excluded.qty, state = 'used', short = excluded.short;
  END LOOP;
  RETURN NULL;
END $$;
DROP TRIGGER IF EXISTS jobs_stock ON jobs;
CREATE TRIGGER jobs_stock AFTER UPDATE OF status ON jobs FOR EACH ROW EXECUTE FUNCTION stock_on_job_start();

-- Supplier portal: one secret link per supplier (only its SHA-256 is kept), and the prices they propose, which wait for the owner.
CREATE TABLE IF NOT EXISTS supplier_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  supplier_id uuid NOT NULL REFERENCES parties ON DELETE CASCADE,
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  revoked_at timestamptz,
  last_used_at timestamptz,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS supplier_price_updates (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  offer_id uuid NOT NULL REFERENCES supplier_offers ON DELETE CASCADE,
  min_packs int NOT NULL CHECK (min_packs > 0),
  price numeric(14,4) NOT NULL CHECK (price > 0),
  note text CHECK (length(note) <= 300),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
  decided_by uuid REFERENCES users,
  decided_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS supplier_price_updates_one ON supplier_price_updates (offer_id, min_packs) WHERE status = 'pending';
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS supplier_confirmed_at timestamptz;
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS supplier_date date;      -- the delivery date the supplier promised
ALTER TABLE chain_docs ADD COLUMN IF NOT EXISTS supplier_note text CHECK (length(supplier_note) <= 300);

-- Production: the stages of one order in their order; a quality-check stage holds back everything after it until it passes.
CREATE TABLE IF NOT EXISTS job_stages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  seq int NOT NULL,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  needs_qc boolean NOT NULL DEFAULT false,
  status text NOT NULL DEFAULT 'todo' CHECK (status IN ('todo','doing','done')),
  qc_result text CHECK (qc_result IN ('pass','fail')),
  qc_note text CHECK (length(qc_note) <= 500),
  photo bytea CHECK (length(photo) BETWEEN 1 AND 3000000),
  mime text CHECK (mime IN ('image/jpeg','image/png')),
  done_by uuid REFERENCES users,
  done_at timestamptz,
  UNIQUE (job_id, seq),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id) ON DELETE CASCADE
);

-- Capacity: a machine or a person has so many hours a day; orders book some of them. The API locks the resource row to add a booking.
CREATE TABLE IF NOT EXISTS capacity_resources (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 60),
  kind text NOT NULL CHECK (kind IN ('machine','staff')),
  hours_per_day numeric(4,2) NOT NULL CHECK (hours_per_day > 0 AND hours_per_day <= 24),
  active boolean NOT NULL DEFAULT true,
  UNIQUE (tenant_id, name),
  UNIQUE (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS capacity_bookings (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  resource_id uuid NOT NULL,
  job_id uuid NOT NULL,
  day date NOT NULL,
  hours numeric(4,2) NOT NULL CHECK (hours > 0 AND hours <= 24),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, resource_id) REFERENCES capacity_resources (tenant_id, id),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS capacity_bookings_idx ON capacity_bookings (tenant_id, day);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['stock_items','stock_reorders','stock_locations','stock_lots','stock_moves','stock_reservations','supplier_links','supplier_price_updates','job_stages','capacity_resources','capacity_bookings'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
