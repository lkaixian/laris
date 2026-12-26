-- What a key for the business's own programs may read besides prices (src/api/public_api.py), and the owner's own commands for AI tools (src/api/mcp.py).
ALTER TABLE api_keys ADD COLUMN IF NOT EXISTS reads text[] CHECK (reads <@ ARRAY['orders','papers','customers']);   -- NULL = prices only, as every key made before this
CREATE TABLE IF NOT EXISTS ai_commands (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  name text NOT NULL CHECK (name ~ '^[a-z][a-z0-9-]{0,29}$'),
  description text NOT NULL CHECK (length(description) BETWEEN 1 AND 200),
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 4000),       -- {word} is something the person fills in
  updated_by uuid REFERENCES users,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, name)
);
ALTER TABLE ai_commands ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_commands FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON ai_commands;
CREATE POLICY tenant_scope ON ai_commands USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
