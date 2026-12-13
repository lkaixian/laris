-- Customer imports (src/api/contact_import.py): one row per import so it can be undone for 24 hours.
-- updated_before holds {party_id: {field: [old, new]}}: an undo puts a field back only while it still holds the imported value.
CREATE TABLE IF NOT EXISTS contact_imports (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  created_by uuid REFERENCES users ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  added int NOT NULL DEFAULT 0,
  updated int NOT NULL DEFAULT 0,
  skipped int NOT NULL DEFAULT 0,
  created_ids uuid[] NOT NULL DEFAULT '{}',
  updated_before jsonb NOT NULL DEFAULT '{}',
  undone_at timestamptz
);
CREATE INDEX IF NOT EXISTS contact_imports_tenant_idx ON contact_imports (tenant_id, created_at DESC);
ALTER TABLE contact_imports ENABLE ROW LEVEL SECURITY;
ALTER TABLE contact_imports FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON contact_imports;
CREATE POLICY tenant_scope ON contact_imports USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
