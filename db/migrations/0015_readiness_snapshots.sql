-- Readiness history: one snapshot of the JS-SEZ readiness figures per business per week (src/snapshots.py).
-- A snapshot is never edited: the app role has no INSERT / UPDATE / DELETE on the table (db/roles.sql), and readiness_snapshot_put() below is the only
-- writer. Saving again in the same week replaces that week's row and nothing else.
CREATE TABLE IF NOT EXISTS readiness_snapshots (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  week_of date NOT NULL CHECK (extract(isodow from week_of) = 1),  -- the Monday of the week (Malaysia time)
  taken_on date NOT NULL,
  score smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
  done smallint NOT NULL CHECK (done >= 0),
  total smallint NOT NULL CHECK (total > 0 AND done <= total),
  checks jsonb NOT NULL CHECK (jsonb_typeof(checks) = 'object'),  -- check key -> ok | todo | no_data | info
  median_quote_minutes integer CHECK (median_quote_minutes >= 0),  -- null = no quote sent from an enquiry in the period
  on_time_pct smallint CHECK (on_time_pct BETWEEN 0 AND 100),      -- null = no finished job with a due date
  chain_pct smallint CHECK (chain_pct BETWEEN 0 AND 100),          -- null = no finished job
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (tenant_id, week_of)
);
ALTER TABLE readiness_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE readiness_snapshots FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON readiness_snapshots;
CREATE POLICY tenant_scope ON readiness_snapshots USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Store this week's snapshot. p_replace false keeps an existing row for the week (the weekly job); true replaces it (the owner's "Save snapshot now").
-- -> true when a row was written. Runs as the schema owner but only for the tenant the caller's request is scoped to (the policy above still applies).
CREATE OR REPLACE FUNCTION readiness_snapshot_put(p_tenant uuid, p_taken date, p_score int, p_done int, p_total int, p_checks jsonb,
                                                  p_median int, p_ontime int, p_chain int, p_replace boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE w date := p_taken - (extract(isodow from p_taken)::int - 1); n int;
BEGIN
  IF NOT laris_tenant_ok(p_tenant) THEN RAISE EXCEPTION 'snapshot: not this business'; END IF;
  INSERT INTO readiness_snapshots(tenant_id, week_of, taken_on, score, done, total, checks, median_quote_minutes, on_time_pct, chain_pct)
  VALUES (p_tenant, w, p_taken, p_score, p_done, p_total, p_checks, p_median, p_ontime, p_chain)
  ON CONFLICT (tenant_id, week_of) DO UPDATE SET taken_on = EXCLUDED.taken_on, score = EXCLUDED.score, done = EXCLUDED.done, total = EXCLUDED.total,
      checks = EXCLUDED.checks, median_quote_minutes = EXCLUDED.median_quote_minutes, on_time_pct = EXCLUDED.on_time_pct,
      chain_pct = EXCLUDED.chain_pct, created_at = now()
    WHERE p_replace;
  GET DIAGNOSTICS n = ROW_COUNT;
  RETURN n > 0;
END $$;
