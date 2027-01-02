-- A question sent to the LARIS bot on Telegram is a report on the help desk; the answer goes back to that chat (src/api/helper_bot.py).
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS tg_chat text CHECK (tg_chat ~ '^-?[0-9]{1,20}$');
CREATE INDEX IF NOT EXISTS tickets_tg_chat ON tickets(tg_chat, no DESC) WHERE tg_chat IS NOT NULL;
-- The owner took the bot away that the server's own settings (TELEGRAM_BOT_TOKEN) give to this business.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS server_bot_off boolean NOT NULL DEFAULT false;
