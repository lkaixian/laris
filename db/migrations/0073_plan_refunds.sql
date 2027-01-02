-- A paid LARIS bill the owner asked back under the refund rules (/terms, "Refunds"). LARIS pays it by bank transfer, by hand; the plan or the photo reads end when it is asked.
ALTER TABLE plan_bills
  ADD COLUMN IF NOT EXISTS refund_sen bigint CHECK (refund_sen > 0),
  ADD COLUMN IF NOT EXISTS refund_asked_at timestamptz,
  ADD COLUMN IF NOT EXISTS refund_to text CHECK (length(refund_to) <= 200),    -- the bank account to pay; emptied once it is paid
  ADD COLUMN IF NOT EXISTS refund_paid_at timestamptz,
  ADD COLUMN IF NOT EXISTS refund_ref text CHECK (length(refund_ref) <= 100);  -- the transfer's reference
