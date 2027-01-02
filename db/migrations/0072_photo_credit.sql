-- Photo reads a business can still use besides its plan's monthly number (src/ai_quota.py). Used in this order: the month's number, what was saved, what was bought.
CREATE TABLE IF NOT EXISTS photo_credit (
  tenant_id uuid PRIMARY KEY REFERENCES tenants ON DELETE CASCADE,
  month date NOT NULL,                                        -- the month (Kuala Lumpur) the numbers below are for
  cap int NOT NULL CHECK (cap >= 0),                          -- the plan's number that month; a change to a smaller plan counts from the next month
  saved int NOT NULL DEFAULT 0 CHECK (saved >= 0),            -- left over from earlier months when this one began
  bought bigint NOT NULL DEFAULT 0 CHECK (bought >= 0)        -- bought and not used when this month began, and bought since; never expires
);
ALTER TABLE photo_credit ENABLE ROW LEVEL SECURITY;
ALTER TABLE photo_credit FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON photo_credit;
CREATE POLICY tenant_scope ON photo_credit USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Photo reads are bought with a bill of their own, which must not take the place of the plan's open bill.
ALTER TABLE plan_bills DROP CONSTRAINT IF EXISTS plan_bills_kind_check;
ALTER TABLE plan_bills ADD CONSTRAINT plan_bills_kind_check CHECK (kind IN ('start', 'change', 'renew', 'photos'));
DROP INDEX IF EXISTS plan_bills_one_open;
CREATE UNIQUE INDEX plan_bills_one_open ON plan_bills (tenant_id, (kind = 'photos')) WHERE status = 'open';
