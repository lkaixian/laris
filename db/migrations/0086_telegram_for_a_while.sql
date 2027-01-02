-- A person may link their Telegram for a while only: after telegram_until the link counts no more, and src/api/helper_bot.lapse takes it away.
ALTER TABLE users ADD COLUMN IF NOT EXISTS telegram_until timestamptz;
ALTER TABLE telegram_link_codes ADD COLUMN IF NOT EXISTS hours int CHECK (hours BETWEEN 1 AND 720);  -- null: until it is unlinked
