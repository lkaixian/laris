-- These belong to the server, not to a business: only the server's own look across everything reads or writes them. They had been left open to every database session,
-- a partner's too (tests/test_cohorts.py caught server_watch; tests/test_rls_force.py now names every table that may be open).
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['server_watch', 'ai_service_use', 'cloud_usage'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
