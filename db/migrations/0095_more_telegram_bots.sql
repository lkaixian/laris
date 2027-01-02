-- More than one Telegram bot for a business (an Enterprise account: up to 10). The first one stays in tenant_telegram_bots, untouched, so an older version keeps working with it.
-- welcome, help, language: null = the same as the shop's (tenant_bot_settings). Opening hours belong to the shop, not to a bot.
CREATE TABLE IF NOT EXISTS telegram_more_bots (
  bot_id bigint PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants,
  bot_key text NOT NULL UNIQUE,
  username text NOT NULL,
  name text,
  token_enc text NOT NULL,
  secret_enc text NOT NULL,
  welcome text,
  help text,
  language text CHECK (language IN ('auto','en','ms','zh','ta')),
  created_at timestamptz NOT NULL DEFAULT now(),
  connected_by uuid REFERENCES users ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS telegram_more_bots_tenant_idx ON telegram_more_bots (tenant_id);
-- Which of them a chat last wrote to: a bot can only write to people who opened it, so answers must go out through the same one. No row = the first bot.
CREATE TABLE IF NOT EXISTS telegram_chat_bots (
  tenant_id uuid NOT NULL REFERENCES tenants,
  chat text NOT NULL,
  bot_id bigint NOT NULL REFERENCES telegram_more_bots ON DELETE CASCADE,
  PRIMARY KEY (tenant_id, chat)
);
CREATE INDEX IF NOT EXISTS telegram_chat_bots_bot_idx ON telegram_chat_bots (bot_id);

-- On larisniaga.com only: bots that the LARIS bot made for somebody's own server (src/own_bots.py). Never a token, and nothing of what customers write.
CREATE TABLE IF NOT EXISTS own_server_bots (
  bot_id bigint PRIMARY KEY,
  license_id text NOT NULL,
  shop text NOT NULL,
  chat text NOT NULL,          -- the Telegram user who made it, and who may change it in the LARIS bot
  username text NOT NULL,
  name text,
  created_at timestamptz NOT NULL DEFAULT now(),
  gone_at timestamptz          -- that server no longer uses it: only the numbers stay, so that a later change of the bot is not taken for a new one
);
CREATE INDEX IF NOT EXISTS own_server_bots_licence_idx ON own_server_bots (license_id);
CREATE INDEX IF NOT EXISTS own_server_bots_chat_idx ON own_server_bots (chat);
CREATE TABLE IF NOT EXISTS own_server_bot_codes (
  code_hash text PRIMARY KEY,
  license_id text NOT NULL,
  shop text NOT NULL,
  expires_at timestamptz NOT NULL,
  chat text,                   -- who opened the link
  bot_id bigint                -- what came of it
);
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['telegram_more_bots','telegram_chat_bots'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_scope ON %I', t);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id))', t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['own_server_bots','own_server_bot_codes'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
