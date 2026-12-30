-- Builder forms (src/api/forms.py, docs/FORMS.md): the form, each answer to it, and the pictures sent with an answer.
-- The pictures sit in the database, so they count as the business's storage and are in its backup.
CREATE TABLE IF NOT EXISTS forms (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  slug text NOT NULL UNIQUE CHECK (slug ~ '^[a-z0-9]{12,32}$'),  -- the public address; it never changes, so a printed QR code keeps working
  draft jsonb NOT NULL,
  published jsonb,                                               -- the only thing customers see
  published_at timestamptz,
  open boolean NOT NULL DEFAULT false,
  keep_days int CHECK (keep_days BETWEEN 1 AND 3650),            -- answers older than this are deleted (src/scheduler.py); null: they stay until the owner deletes them
  day_max int CHECK (day_max > 0),                               -- answers in 24 hours, below what the plan allows; null: what the plan allows
  version int,                                                   -- the number (form_versions) of what customers see
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS forms_tenant_idx ON forms (tenant_id);
-- Save points: one made by hand with a name, and one by itself at every publishing. An answer remembers which one the visitor saw.
CREATE TABLE IF NOT EXISTS form_versions (
  form_id uuid NOT NULL REFERENCES forms ON DELETE CASCADE,
  tenant_id uuid NOT NULL REFERENCES tenants,
  number int NOT NULL,
  name text NOT NULL DEFAULT '' CHECK (length(name) <= 80),      -- '': made by publishing
  draft jsonb NOT NULL,
  published_at timestamptz,
  made_by uuid,
  at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (form_id, number)
);
CREATE TABLE IF NOT EXISTS form_answers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  form_id uuid NOT NULL REFERENCES forms ON DELETE CASCADE,
  enquiry_id uuid REFERENCES enquiries ON DELETE SET NULL,
  answers jsonb NOT NULL,                                        -- the words of the questions as they were, with what was typed
  name text,
  version int,                                                   -- the version that was filled in
  at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS form_answers_newest_idx ON form_answers (form_id, at DESC);
CREATE INDEX IF NOT EXISTS form_answers_tenant_idx ON form_answers (tenant_id, at);
CREATE INDEX IF NOT EXISTS form_answers_enquiry_idx ON form_answers (enquiry_id);
CREATE TABLE IF NOT EXISTS form_files (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  answer_id uuid NOT NULL REFERENCES form_answers ON DELETE CASCADE,
  data bytea NOT NULL CHECK (octet_length(data) <= 1000000),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS form_files_answer_idx ON form_files (answer_id);
ALTER TABLE forms ENABLE ROW LEVEL SECURITY;
ALTER TABLE forms FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON forms;
CREATE POLICY tenant_scope ON forms USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE form_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE form_versions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON form_versions;
CREATE POLICY tenant_scope ON form_versions USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE form_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE form_answers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON form_answers;
CREATE POLICY tenant_scope ON form_answers USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
ALTER TABLE form_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE form_files FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON form_files;
CREATE POLICY tenant_scope ON form_files USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
