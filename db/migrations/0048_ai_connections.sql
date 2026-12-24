-- An AI tool connected through the browser (src/api/ai_connect.py) instead of a copied key. One connection may cover several businesses: each is a
-- row in api_keys, made by that business's own owner while signed in there, with its own limits. mcp_links and mcp_tokens belong to no single
-- business, so they are only visible to the sign-in code, which works in the '*' scope. Tokens, codes and tickets are stored as hashes only.
CREATE TABLE IF NOT EXISTS mcp_links (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_name text NOT NULL,
  client_sha256 text NOT NULL,
  redirect_uri text NOT NULL,
  code_challenge text NOT NULL,
  ticket_sha256 text UNIQUE,          -- held by the browser page until the person presses the last button
  code_sha256 text UNIQUE,            -- handed to the tool, swapped once for tokens
  code_used_at timestamptz,
  expires_at timestamptz NOT NULL,    -- of the ticket, then of the code
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz
);
CREATE TABLE IF NOT EXISTS mcp_tokens (
  sha256 text PRIMARY KEY,
  link_id uuid NOT NULL REFERENCES mcp_links ON DELETE CASCADE,
  kind text NOT NULL CHECK (kind IN ('access','refresh')),
  expires_at timestamptz NOT NULL,
  used_at timestamptz                 -- a refresh token works once
);
CREATE INDEX IF NOT EXISTS mcp_tokens_link ON mcp_tokens (link_id);

ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS link_id uuid REFERENCES mcp_links ON DELETE CASCADE;
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS link_ready boolean NOT NULL DEFAULT true;  -- false until the tool has collected its tokens
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS tools text[];    -- NULL = every tool
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS sources text[];  -- NULL = every kind of record the role may see
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS note text CHECK (length(note) <= 500);
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS paused boolean NOT NULL DEFAULT false;
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS expires_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS api_keys_link ON api_keys (link_id, tenant_id) WHERE link_id IS NOT NULL;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['mcp_links','mcp_tokens'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS sign_in_only ON %I', t);
    EXECUTE format($p$CREATE POLICY sign_in_only ON %I USING (current_setting('laris.tenant', true) = '*') WITH CHECK (current_setting('laris.tenant', true) = '*')$p$, t);
  END LOOP;
END $$;
