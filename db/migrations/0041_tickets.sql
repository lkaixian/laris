-- LARIS support tickets (src/api/tickets.py): what people send to the LARIS team from any app, signed in or not. They belong to no business, so only system work
-- sees them. The id is the secret in the sender's link; the team uses the number. Closed tickets are deleted after 12 months (src/scheduler.py).
CREATE TABLE IF NOT EXISTS tickets (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  no bigint GENERATED ALWAYS AS IDENTITY (START WITH 1001) UNIQUE,
  app text NOT NULL CHECK (app IN ('web', 'desktop', 'android', 'enterprise', 'other')),
  version text CHECK (length(version) <= 60),
  kind text NOT NULL CHECK (kind IN ('problem', 'question', 'idea')),
  title text NOT NULL CHECK (length(title) BETWEEN 1 AND 140),
  email text CHECK (length(email) <= 254 AND email = lower(email)),
  reference text CHECK (length(reference) <= 80),  -- the request id an error showed
  lang text NOT NULL DEFAULT 'en' CHECK (lang IN ('en', 'ms', 'zh', 'ta')),
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'waiting', 'closed')),  -- open: our turn; waiting: the sender's turn
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS tickets_status ON tickets(status, updated_at DESC);
CREATE TABLE IF NOT EXISTS ticket_messages (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  author text NOT NULL CHECK (author IN ('sender', 'team', 'note')),  -- note: for the team only, never shown to the sender
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 5000),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ticket_messages_ticket ON ticket_messages(ticket_id, id);
CREATE TABLE IF NOT EXISTS ticket_files (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  ticket_id uuid NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  picture boolean NOT NULL,
  data bytea NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ticket_files_ticket ON ticket_files(ticket_id, created_at);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['tickets', 'ticket_messages', 'ticket_files'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
