-- A document template an AI tool suggests (src/api/mcp.py save_document_template). It waits here until the owner presses Use it: text that customers and
-- suppliers wrote reaches those tools too, and must not be able to change what the business prints. One per paper; a newer one replaces it.
CREATE TABLE IF NOT EXISTS doc_template_drafts (
  tenant_id uuid NOT NULL REFERENCES tenants,
  stage text NOT NULL CHECK (stage IN ('purchase_order','sales_order','proforma','delivery_order','invoice','receipt')),
  content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 2000000),
  made_by text NOT NULL CHECK (length(made_by) <= 80),        -- the name of the AI tool's connection
  made_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (tenant_id, stage)
);
ALTER TABLE doc_template_drafts ENABLE ROW LEVEL SECURITY;
ALTER TABLE doc_template_drafts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON doc_template_drafts;
CREATE POLICY tenant_scope ON doc_template_drafts USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
