-- "Is this the same person?" (src/api/same_person.py): what the owner answered about two customers, and what a join needs to be undone.
-- One way of writing a phone number: digits with the country code, a leading 0 means Malaysia. Null when it is no phone number (a chat id, a name).
CREATE OR REPLACE FUNCTION laris_phone(t text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE WHEN n ~ '^[0-9]{9,15}$' THEN n END
  FROM (SELECT regexp_replace(regexp_replace(regexp_replace(t, '[ ()+./-]', '', 'g'), '^00', ''), '^0', '60') AS n) x
$$;
CREATE TABLE IF NOT EXISTS same_person (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  keep_id uuid NOT NULL REFERENCES parties ON DELETE CASCADE,
  other_id uuid NOT NULL,                                        -- no reference: a joined customer has no row of its own any more
  joined boolean NOT NULL,                                       -- false: two different people, do not ask again
  other jsonb,                                                   -- joined: the row that went,
  moved jsonb,                                                   -- which enquiries and quotes came with it,
  filled jsonb,                                                  -- and which empty fields of the kept one it filled
  made_by uuid,
  at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (keep_id, other_id)
);
CREATE INDEX IF NOT EXISTS same_person_other_idx ON same_person (other_id);
ALTER TABLE same_person ENABLE ROW LEVEL SECURITY;
ALTER TABLE same_person FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON same_person;
CREATE POLICY tenant_scope ON same_person USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
