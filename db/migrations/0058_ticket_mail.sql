-- The help desk by email (src/ticket_mail.py): an answer goes out with a key in its subject, and a reply that carries the key lands on the report.
-- uuid v4 text: the first 12 hex digits are random
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS mail_key text NOT NULL DEFAULT substr(replace(gen_random_uuid()::text, '-', ''), 1, 12);
ALTER TABLE ticket_messages ADD COLUMN IF NOT EXISTS by_mail boolean NOT NULL DEFAULT false;
-- emails already read, so none is taken twice; emptied after 60 days
CREATE TABLE IF NOT EXISTS mail_in (
  id text PRIMARY KEY CHECK (length(id) <= 200),
  seen_at timestamptz NOT NULL DEFAULT now()
);
-- answers the team uses often
CREATE TABLE IF NOT EXISTS ticket_answers (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE CHECK (length(name) BETWEEN 1 AND 80),
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 5000),
  updated_at timestamptz NOT NULL DEFAULT now()
);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['mail_in', 'ticket_answers'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
