-- Public status page history. Platform-wide, no business data, so no tenant column.
CREATE TABLE IF NOT EXISTS status_days (
  service text NOT NULL,
  day date NOT NULL,
  ok int NOT NULL DEFAULT 0,   -- minutes seen working
  bad int NOT NULL DEFAULT 0,  -- minutes seen failing, or not running
  PRIMARY KEY (service, day)
);
CREATE TABLE IF NOT EXISTS status_incidents (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  service text NOT NULL,
  started_at timestamptz NOT NULL,
  resolved_at timestamptz
);
ALTER TABLE status_incidents ADD COLUMN IF NOT EXISTS kind text NOT NULL DEFAULT 'down' CHECK (kind IN ('down', 'errors'));  -- errors: it works, but too many requests fail
CREATE TABLE IF NOT EXISTS status_beat (id boolean PRIMARY KEY DEFAULT true CHECK (id), at timestamptz NOT NULL);
