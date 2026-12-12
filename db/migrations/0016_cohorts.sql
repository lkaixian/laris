-- Cohorts and the programme-partner dashboard (src/api/cohorts.py, src/api/partner.py).
-- A cohort is a group of businesses run by a partner organisation (for example an agency or a chamber). A partner account belongs to no business.
-- WHAT A PARTNER CAN REACH, in the database:
--   * the partner tables (orgs, cohorts, codes, accounts, sessions, invites) are readable only with laris.tenant = '*' (sign-in, platform admin);
--   * a partner's request runs with NO tenant set, so row-level security hides every business table from it;
--   * the only door into business figures is partner_cohort_report(), which returns aggregates over at least 3 businesses, plus a named row only for
--     a business whose owner ticked "show my name". It never reads prices, costs, customers, quotes or personal data.
-- Memberships are written only through cohort_join / cohort_leave / cohort_show_name (the app role has no INSERT / UPDATE / DELETE on cohort_members).
CREATE OR REPLACE FUNCTION laris_system_only() RETURNS boolean LANGUAGE sql STABLE AS $$ SELECT current_setting('laris.tenant', true) = '*' $$;

CREATE TABLE IF NOT EXISTS partner_orgs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL CHECK (length(name) BETWEEN 2 AND 120),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS partner_orgs_name_uq ON partner_orgs (lower(name));

CREATE TABLE IF NOT EXISTS cohorts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id uuid NOT NULL REFERENCES partner_orgs,
  name text NOT NULL CHECK (length(name) BETWEEN 2 AND 120),
  synthetic boolean NOT NULL DEFAULT false,  -- demo data: every screen and the PDF say so
  created_at timestamptz NOT NULL DEFAULT now(),
  closed_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS cohorts_name_uq ON cohorts (org_id, lower(name));

CREATE TABLE IF NOT EXISTS cohort_join_codes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cohort_id uuid NOT NULL REFERENCES cohorts ON DELETE CASCADE,
  code_hash text NOT NULL UNIQUE,  -- SHA-256 of the code; the code itself is shown once to the platform admin
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz
);

CREATE TABLE IF NOT EXISTS cohort_members (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  cohort_id uuid NOT NULL REFERENCES cohorts,
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  district text CHECK (district IN ('johor_bahru','kulai','pontian','kota_tinggi','batu_pahat','muar','other')),
  show_name boolean NOT NULL DEFAULT false,  -- the owner's choice: the partner sees the business name and district, else "SME 1", "SME 2"
  consent_version text NOT NULL,             -- the wording the owner accepted (src/api/cohorts.py CONSENT_VERSION)
  consented_at timestamptz NOT NULL DEFAULT now(),
  joined_on date NOT NULL,
  left_on date,                              -- sharing stops on this day: snapshots from this day on are not counted
  CHECK (left_on IS NULL OR left_on >= joined_on)
);
CREATE UNIQUE INDEX IF NOT EXISTS cohort_members_active_uq ON cohort_members (cohort_id, tenant_id) WHERE left_on IS NULL;
CREATE INDEX IF NOT EXISTS cohort_members_tenant_idx ON cohort_members (tenant_id);

CREATE TABLE IF NOT EXISTS partner_users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id uuid NOT NULL REFERENCES partner_orgs,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
  email text NOT NULL CHECK (length(email) <= 254 AND email = lower(email)),
  password_hash text NOT NULL,
  active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS partner_users_email_uq ON partner_users (email);

CREATE TABLE IF NOT EXISTS partner_sessions (
  token_sha256 text PRIMARY KEY,
  partner_id uuid NOT NULL REFERENCES partner_users ON DELETE CASCADE,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);

CREATE TABLE IF NOT EXISTS partner_invites (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  org_id uuid NOT NULL REFERENCES partner_orgs,
  email text NOT NULL CHECK (length(email) <= 254 AND email = lower(email)),
  token_sha256 text NOT NULL UNIQUE,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'revoked')),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '7 days',
  accepted_at timestamptz
);

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['partner_orgs','cohorts','cohort_join_codes','partner_users','partner_sessions','partner_invites'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
ALTER TABLE cohort_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE cohort_members FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON cohort_members;
CREATE POLICY tenant_scope ON cohort_members USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- ---------- owner side: the functions run as the schema owner and set laris.tenant = '*' only for their own statements ----------
-- The cohort behind a join code, for the owner's "is this the right group?" screen. NULL for an unknown or revoked code, or a closed cohort.
CREATE OR REPLACE FUNCTION cohort_preview(p_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
BEGIN
  PERFORM set_config('laris.tenant', '*', true);
  SELECT jsonb_build_object('name', c.name, 'partner', g.name, 'synthetic', c.synthetic) INTO res
    FROM cohort_join_codes k JOIN cohorts c ON c.id = k.cohort_id JOIN partner_orgs g ON g.id = c.org_id
   WHERE k.code_hash = p_hash AND k.revoked_at IS NULL AND c.closed_at IS NULL;
  PERFORM set_config('laris.tenant', o, true);
  RETURN res;
END $$;

-- Join with a code: records the consent text version and the owner's two choices. NULL for a bad code; a second active join of the same cohort fails (unique index).
CREATE OR REPLACE FUNCTION cohort_join(p_tenant uuid, p_hash text, p_show_name boolean, p_district text, p_consent text, p_today date) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); co cohorts; org text;
BEGIN
  IF NOT laris_tenant_ok(p_tenant) THEN RAISE EXCEPTION 'cohort: not this business'; END IF;
  PERFORM set_config('laris.tenant', '*', true);
  SELECT c.* INTO co FROM cohort_join_codes k JOIN cohorts c ON c.id = k.cohort_id WHERE k.code_hash = p_hash AND k.revoked_at IS NULL AND c.closed_at IS NULL;
  IF NOT FOUND THEN PERFORM set_config('laris.tenant', o, true); RETURN NULL; END IF;
  INSERT INTO cohort_members(cohort_id, tenant_id, district, show_name, consent_version, joined_on) VALUES (co.id, p_tenant, p_district, p_show_name, p_consent, p_today);
  SELECT name INTO org FROM partner_orgs WHERE id = co.org_id;
  PERFORM set_config('laris.tenant', o, true);
  RETURN jsonb_build_object('cohort_id', co.id, 'name', co.name, 'partner', org, 'synthetic', co.synthetic);
END $$;

-- Leave every cohort this business is in, from p_today. -> how many.
CREATE OR REPLACE FUNCTION cohort_leave(p_tenant uuid, p_today date) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE n int;
BEGIN
  IF NOT laris_tenant_ok(p_tenant) THEN RAISE EXCEPTION 'cohort: not this business'; END IF;
  UPDATE cohort_members SET left_on = p_today WHERE tenant_id = p_tenant AND left_on IS NULL;
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

CREATE OR REPLACE FUNCTION cohort_show_name(p_tenant uuid, p_show boolean) RETURNS int
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE n int;
BEGIN
  IF NOT laris_tenant_ok(p_tenant) THEN RAISE EXCEPTION 'cohort: not this business'; END IF;
  UPDATE cohort_members SET show_name = p_show WHERE tenant_id = p_tenant AND left_on IS NULL;
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n;
END $$;

-- The cohorts this business is in now (what the owner sees in Settings).
CREATE OR REPLACE FUNCTION cohort_mine(p_tenant uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
BEGIN
  IF NOT laris_tenant_ok(p_tenant) THEN RAISE EXCEPTION 'cohort: not this business'; END IF;
  PERFORM set_config('laris.tenant', '*', true);
  SELECT coalesce(jsonb_agg(jsonb_build_object('name', c.name, 'partner', g.name, 'synthetic', c.synthetic, 'joined_on', m.joined_on,
                                               'show_name', m.show_name, 'district', m.district) ORDER BY m.joined_on, m.id), '[]'::jsonb) INTO res
    FROM cohort_members m JOIN cohorts c ON c.id = m.cohort_id JOIN partner_orgs g ON g.id = c.org_id WHERE m.tenant_id = p_tenant AND m.left_on IS NULL;
  PERFORM set_config('laris.tenant', o, true);
  RETURN res;
END $$;

-- ---------- partner side ----------
CREATE OR REPLACE FUNCTION partner_cohorts(p_partner uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
BEGIN
  PERFORM set_config('laris.tenant', '*', true);
  SELECT coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'name', c.name, 'partner', g.name, 'synthetic', c.synthetic,
                                               'members', (SELECT count(*) FROM cohort_members m WHERE m.cohort_id = c.id AND m.left_on IS NULL)) ORDER BY c.name, c.id), '[]'::jsonb) INTO res
    FROM partner_users u JOIN cohorts c ON c.org_id = u.org_id AND c.closed_at IS NULL JOIN partner_orgs g ON g.id = c.org_id WHERE u.id = p_partner AND u.active;
  PERFORM set_config('laris.tenant', o, true);
  RETURN res;
END $$;

-- Everything a partner may see about one cohort. NULL when the partner's organisation does not run it. Group figures need at least 3 businesses
-- (with a snapshot for the checks and the before / after); fewer and only the head count and the named rows come back.
CREATE OR REPLACE FUNCTION partner_cohort_report(p_partner uuid, p_cohort uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); k constant int := 3;
        co cohorts; org text; n int; nd int; pairs jsonb; series jsonb := '[]'; checks jsonb := '[]'; ba jsonb; smes jsonb;
BEGIN
  PERFORM set_config('laris.tenant', '*', true);
  SELECT c.* INTO co FROM cohorts c JOIN partner_users u ON u.org_id = c.org_id AND u.active WHERE u.id = p_partner AND c.id = p_cohort;
  IF NOT FOUND THEN PERFORM set_config('laris.tenant', o, true); RETURN NULL; END IF;
  SELECT name INTO org FROM partner_orgs WHERE id = co.org_id;
  -- each active member's first and latest snapshot while shared (from the join day on); the name and district only when the owner ticked "show my name"
  SELECT coalesce(jsonb_agg(jsonb_build_object('ord', r.ord, 'show', r.show_name, 'name', CASE WHEN r.show_name THEN r.biz END,
                                               'district', CASE WHEN r.show_name THEN r.district END, 'last', r.last_score, 'first', r.first_score,
                                               'checks', r.checks, 'done', r.done, 'total', r.total) ORDER BY r.ord), '[]'::jsonb) INTO pairs FROM (
    SELECT row_number() OVER (ORDER BY m.joined_on, m.consented_at, m.id) AS ord, m.show_name, m.district, coalesce(t.display_name, t.name) AS biz,
           (SELECT s.score FROM readiness_snapshots s WHERE s.tenant_id = m.tenant_id AND s.taken_on >= m.joined_on ORDER BY s.taken_on, s.week_of LIMIT 1) AS first_score,
           l.score AS last_score, l.checks, l.done, l.total
      FROM cohort_members m JOIN tenants t ON t.id = m.tenant_id
      LEFT JOIN LATERAL (SELECT s.score, s.checks, s.done, s.total FROM readiness_snapshots s WHERE s.tenant_id = m.tenant_id AND s.taken_on >= m.joined_on
                          ORDER BY s.taken_on DESC, s.week_of DESC LIMIT 1) l ON true
     WHERE m.cohort_id = p_cohort AND m.left_on IS NULL) r;
  n := jsonb_array_length(pairs);
  SELECT count(*) INTO nd FROM jsonb_array_elements(pairs) e WHERE e->>'last' IS NOT NULL;
  IF n >= k THEN
    SELECT coalesce(jsonb_agg(jsonb_build_object('week_of', w, 'n', cnt, 'avg', av, 'median', md) ORDER BY w), '[]'::jsonb) INTO series FROM (
      SELECT s.week_of AS w, count(*) AS cnt, round(avg(s.score), 1) AS av, round((percentile_cont(0.5) WITHIN GROUP (ORDER BY s.score))::numeric, 1) AS md
        FROM cohort_members m JOIN readiness_snapshots s ON s.tenant_id = m.tenant_id AND s.taken_on >= m.joined_on AND (m.left_on IS NULL OR s.taken_on < m.left_on)
       WHERE m.cohort_id = p_cohort GROUP BY s.week_of HAVING count(*) >= k) x;
  END IF;
  IF nd >= k THEN
    SELECT coalesce(jsonb_agg(jsonb_build_object('key', key, 'passing', passing, 'total', total) ORDER BY key), '[]'::jsonb) INTO checks FROM (
      SELECT c.key, count(*) FILTER (WHERE c.value = 'ok') AS passing, count(*) FILTER (WHERE c.value <> 'info') AS total
        FROM jsonb_array_elements(pairs) e, jsonb_each_text(e->'checks') c WHERE e->>'last' IS NOT NULL GROUP BY c.key) y;
    SELECT jsonb_build_object('n', nd, 'before', round(avg((e->>'first')::numeric), 1), 'after', round(avg((e->>'last')::numeric), 1)) INTO ba
      FROM jsonb_array_elements(pairs) e WHERE e->>'last' IS NOT NULL;
  END IF;
  SELECT coalesce(jsonb_agg(jsonb_build_object('ref', e->'ord', 'name', e->'name', 'district', e->'district', 'score', e->'last', 'done', e->'done',
                                               'total', e->'total') ORDER BY (e->>'ord')::int), '[]'::jsonb) INTO smes
    FROM jsonb_array_elements(pairs) e WHERE (e->>'show')::boolean OR n >= k;
  PERFORM set_config('laris.tenant', o, true);
  RETURN jsonb_build_object('cohort', jsonb_build_object('id', co.id, 'name', co.name, 'partner', org, 'synthetic', co.synthetic), 'members', n, 'min_group', k,
                            'enough', n >= k AND nd >= k, 'series', series, 'checks', checks, 'before_after', ba, 'smes', smes);
END $$;
