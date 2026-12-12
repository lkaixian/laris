-- JS-SEZ readiness check inside the customer Telegram bot (src/api/chat_check.py, /siap and /ready): one row per FINISHED check.
-- Anonymous by design: no name, phone number or Telegram user id, only the business and the bot it came through.
CREATE TABLE IF NOT EXISTS chat_readiness_checks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  bot_id bigint,  -- the business's own bot (tenant_telegram_bots.bot_id, the bot's public id); null = the LARIS bot
  created_at timestamptz NOT NULL DEFAULT date_trunc('day', now()),
  lang text NOT NULL CHECK (lang IN ('en','ms')),
  answers jsonb NOT NULL CHECK (jsonb_typeof(answers) = 'object'),  -- question key -> yes | no | not_sure
  score smallint NOT NULL CHECK (score BETWEEN 0 AND 10),
  district text CHECK (district IN ('johor_bahru','kulai','pontian','kota_tinggi','batu_pahat','muar','other'))  -- null = skipped
);
CREATE INDEX IF NOT EXISTS chat_readiness_checks_tenant_at ON chat_readiness_checks(tenant_id, created_at);
ALTER TABLE chat_readiness_checks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chat_readiness_checks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON chat_readiness_checks;
CREATE POLICY tenant_scope ON chat_readiness_checks USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
