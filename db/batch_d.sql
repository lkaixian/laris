-- LARIS 2.0 batch D. Applied by the owner on every start (idempotent), after batch_c.sql. Row level security FORCE at the end, like every table.

-- Customer credit: a limit and payment terms per customer; an order over the limit (or with something overdue) is held until the owner releases it.
ALTER TABLE parties ADD COLUMN IF NOT EXISTS credit_limit numeric(14,2) CHECK (credit_limit >= 0);
ALTER TABLE parties ADD COLUMN IF NOT EXISTS payment_terms_days int CHECK (payment_terms_days BETWEEN 0 AND 365);
ALTER TABLE jobs ADD COLUMN IF NOT EXISTS credit_released_at timestamptz;
