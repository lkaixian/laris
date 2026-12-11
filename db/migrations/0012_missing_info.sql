-- A customer enquiry that left out something a quote cannot be priced without (for example the size of a banner): LARIS asks for it,
-- and the customer's next message is read together with the first one. Kept for a day, asked for at most twice.
ALTER TABLE parties ADD COLUMN IF NOT EXISTS pending_info jsonb;
ALTER TABLE parties ADD COLUMN IF NOT EXISTS pending_info_at timestamptz;
