-- Bukku (src/api/bukku.py): the business's own Bukku company, by its own API token, and which of our documents are already there.
CREATE TABLE IF NOT EXISTS tenant_bukku (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  subdomain text NOT NULL CHECK (subdomain ~ '^[a-z0-9][a-z0-9-]{0,61}$'),
  token_enc text NOT NULL,
  staging boolean NOT NULL DEFAULT false,
  start_on date NOT NULL,                                                           -- documents older than this stay out: they may be in the books already
  choices jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(choices) = 'object'),     -- {income, tax, cash, transfer, duitnow, cheque, card, other}: Bukku's ids
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bukku_sent (
  tenant_id uuid NOT NULL REFERENCES tenants,
  kind text NOT NULL CHECK (kind IN ('contact','invoice','payment','credit_note','refund')),
  ref_id uuid NOT NULL,                                                             -- parties, deal_docs or payments; a refund uses its credit note
  bukku_id bigint,                                                                  -- empty: not there yet
  state text NOT NULL CHECK (state IN ('ready','draft','void','problem')),          -- draft: there, but its total differs from ours
  note text CHECK (length(note) <= 300),
  tried_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, kind, ref_id)
);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['tenant_bukku','bukku_sent'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
END $$;
