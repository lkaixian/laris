-- JS-SEZ Supplier Passport (src/passport.py, src/sector_packs.py): target sectors, document types on permits, and the owner's yes/no answers for sector-pack checks.

-- Up to three sectors the owner aims at. The ids are checked against config/sector_packs.yaml by the API, not here, so a pack can be added without a migration.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS target_sectors text[] NOT NULL DEFAULT '{}' CHECK (cardinality(target_sectors) <= 3);

-- A permit row is now any document the business holds. doc_type says which; the optional file is kept in the row (PDF, PNG or JPEG, 2 MB at most, checked by the API).
-- The file is never served by the passport: only the owner can download it. A bank letter or a certificate may not expire, so expires_on may be empty.
ALTER TABLE permits ADD COLUMN IF NOT EXISTS doc_type text NOT NULL DEFAULT 'other'
  CHECK (doc_type IN ('ssm_certificate', 'sst_registration', 'bank_letter', 'insurance', 'iso_certificate', 'safety_certificate', 'other'));
ALTER TABLE permits ALTER COLUMN expires_on DROP NOT NULL;
ALTER TABLE permits ADD COLUMN IF NOT EXISTS file_name text CHECK (length(file_name) <= 120);
ALTER TABLE permits ADD COLUMN IF NOT EXISTS file_mime text CHECK (file_mime IN ('application/pdf', 'image/png', 'image/jpeg'));
ALTER TABLE permits ADD COLUMN IF NOT EXISTS file_data bytea CHECK (octet_length(file_data) <= 2097152);
ALTER TABLE permits DROP CONSTRAINT IF EXISTS permits_file_complete;
ALTER TABLE permits ADD CONSTRAINT permits_file_complete CHECK ((file_data IS NULL) = (file_mime IS NULL) AND (file_data IS NULL) = (file_name IS NULL));

-- The owner's yes/no for a self-declared check of a pack. One row per business, pack and check; answering again replaces it and keeps the new time.
CREATE TABLE IF NOT EXISTS pack_answers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  pack_id text NOT NULL CHECK (pack_id ~ '^[a-z_]{1,40}$'),
  check_key text NOT NULL CHECK (check_key ~ '^[a-z_]{1,40}$'),
  answer boolean NOT NULL,
  answered_at timestamptz NOT NULL DEFAULT now(),
  answered_by uuid REFERENCES users ON DELETE SET NULL,
  UNIQUE (tenant_id, pack_id, check_key)
);
ALTER TABLE pack_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE pack_answers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON pack_answers;
CREATE POLICY tenant_scope ON pack_answers USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
