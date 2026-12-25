-- One database per business (docs/STORES.md). These two tables live in the front door's own database: which address leads to which database,
-- and copies of each store's key, every one sealed with something only its holder has (a password, a sign-in token, the recovery code).
-- The key itself is never written anywhere.
CREATE TABLE IF NOT EXISTS stores (
  id         text PRIMARY KEY CHECK (id ~ '^[0-9a-f]{12}$'),
  slug       text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]([a-z0-9-]{1,38}[a-z0-9])$'),
  name       text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 200),
  place      text NOT NULL DEFAULT 'here' CHECK (place IN ('here', 'away')),   -- away: on the business's own server
  rev        text NOT NULL DEFAULT '',                                         -- which database files were applied last
  licence_id uuid,                                                             -- away: the licence that owns this address
  tunnel_id  text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS store_keys (
  store_id text NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
  lookup   text NOT NULL CHECK (lookup ~ '^[0-9a-f]{64}$'),
  kind     text NOT NULL CHECK (kind IN ('password', 'token', 'recovery', 'server')),
  salt     bytea NOT NULL,
  sealed   bytea NOT NULL,
  seen_on  date NOT NULL DEFAULT current_date,
  PRIMARY KEY (store_id, lookup)
);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['stores', 'store_keys'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS door_only ON %I', t);
    EXECUTE format('CREATE POLICY door_only ON %I USING (current_setting(''laris.tenant'', true) = ''*'') WITH CHECK (current_setting(''laris.tenant'', true) = ''*'')', t);
  END LOOP;
END $$;
