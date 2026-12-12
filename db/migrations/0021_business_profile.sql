-- What the owner told the plan finder and which plan they picked (src/api/plan_finder.py).
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS profile jsonb;
