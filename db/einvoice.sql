-- LHDN MyInvois e-invoicing: the business's tax identity, the customer's TIN and address parts, and the log of every document sent to LHDN.
-- Applied by the owner on every start (idempotent), after payments_my.sql. Row level security FORCE and the audit trigger, like every other table.
-- One live submission per issued document is enforced by a partial unique index, so a double click or a retry cannot send an invoice twice.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_tin text CHECK (einvoice_tin ~ '^[A-Z0-9]{6,20}$');
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_msic text CHECK (einvoice_msic ~ '^[0-9]{5}$');
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_msic_desc text CHECK (length(einvoice_msic_desc) <= 150);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_state text CHECK (einvoice_state ~ '^(0[1-9]|1[0-7])$');
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_postcode text CHECK (einvoice_postcode ~ '^[0-9]{5}$');
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_city text CHECK (length(einvoice_city) <= 60);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_tax_type text NOT NULL DEFAULT '01' CHECK (einvoice_tax_type IN ('01','02'));   -- 01 sales tax, 02 service tax
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS einvoice_production boolean NOT NULL DEFAULT false;                                       -- false = LHDN's pre-production sandbox

ALTER TABLE parties ADD COLUMN IF NOT EXISTS tin text CHECK (tin ~ '^[A-Z0-9]{6,20}$');
ALTER TABLE parties ADD COLUMN IF NOT EXISTS postcode text CHECK (postcode ~ '^[0-9]{5}$');
ALTER TABLE parties ADD COLUMN IF NOT EXISTS city text CHECK (length(city) <= 60);
ALTER TABLE parties ADD COLUMN IF NOT EXISTS state_code text CHECK (state_code ~ '^(0[1-9]|1[0-7])$');

CREATE TABLE IF NOT EXISTS einvoice_submissions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  deal_doc_id uuid,                                   -- the invoice or credit note; null for a consolidated document
  kind text NOT NULL CHECK (kind IN ('invoice','credit_note','consolidated')),
  doc_no text NOT NULL CHECK (length(doc_no) <= 60),
  period text CHECK (period ~ '^[0-9]{4}-[0-9]{2}$'),  -- a consolidated document's month
  covers jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(covers) = 'array'),   -- the invoices a consolidated document stands for
  submission_uid text,
  doc_uuid text,                                      -- LHDN's id for the document
  long_id text,                                       -- LHDN's validation link id, once valid
  status text NOT NULL CHECK (status IN ('submitted','valid','invalid','cancelled','rejected')),
  errors jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(errors) = 'array'),
  document_hash text,
  document jsonb,                                     -- exactly what was sent, for the auditor
  production boolean NOT NULL DEFAULT false,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, deal_doc_id) REFERENCES deal_docs (tenant_id, id),
  CONSTRAINT einvoice_doc_or_consolidated CHECK ((kind = 'consolidated') = (deal_doc_id IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS einvoice_one_live ON einvoice_submissions (deal_doc_id) WHERE deal_doc_id IS NOT NULL AND status IN ('submitted','valid');
CREATE UNIQUE INDEX IF NOT EXISTS einvoice_one_period ON einvoice_submissions (tenant_id, period, production) WHERE kind = 'consolidated' AND status IN ('submitted','valid');
CREATE INDEX IF NOT EXISTS einvoice_tenant_idx ON einvoice_submissions (tenant_id, created_at DESC);

-- Only the outcome may change (status, ids LHDN gives back, errors); what was sent is frozen, and a row is never deleted.
CREATE OR REPLACE FUNCTION einvoice_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE k text[] := ARRAY['status','long_id','errors','doc_uuid','submission_uid','updated_at'];
BEGIN
  IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'einvoice_submissions rows cannot be deleted'; END IF;
  IF OLD.status IN ('cancelled','rejected') THEN RAISE EXCEPTION 'einvoice_submissions: this document is already %', OLD.status; END IF;
  IF to_jsonb(NEW) - k <> to_jsonb(OLD) - k THEN RAISE EXCEPTION 'einvoice_submissions: what was sent to LHDN cannot be edited'; END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS einvoice_guard ON einvoice_submissions;
CREATE TRIGGER einvoice_guard BEFORE UPDATE OR DELETE ON einvoice_submissions FOR EACH ROW EXECUTE FUNCTION einvoice_guard();
DROP TRIGGER IF EXISTS einvoice_no_trunc ON einvoice_submissions;
CREATE TRIGGER einvoice_no_trunc BEFORE TRUNCATE ON einvoice_submissions FOR EACH STATEMENT EXECUTE FUNCTION chain_immutable();
REVOKE DELETE, TRUNCATE ON einvoice_submissions FROM PUBLIC;

ALTER TABLE einvoice_submissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE einvoice_submissions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON einvoice_submissions;
CREATE POLICY tenant_scope ON einvoice_submissions USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
