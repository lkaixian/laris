-- How often each AI service of this server was asked in a month, and how it went (src/ai_services.py). Numbers only, for the whole server, no business in it.
CREATE TABLE IF NOT EXISTS ai_service_use (
  service text NOT NULL CHECK (length(service) <= 60),
  month date NOT NULL,
  kind text NOT NULL CHECK (kind IN ('text','photo','voice')),
  calls int NOT NULL DEFAULT 0,
  failed int NOT NULL DEFAULT 0,
  error text,
  at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (service, month, kind)
);
-- a call can now go to a service the owner named
ALTER TABLE ai_calls DROP CONSTRAINT IF EXISTS ai_calls_provider_check;
ALTER TABLE ai_calls ADD CONSTRAINT ai_calls_provider_check CHECK (length(provider) BETWEEN 1 AND 60);
