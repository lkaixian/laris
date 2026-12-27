-- Places on the plans of this server (src/slots.py, PLAN_SLOTS). internal = ours, for testing: never counted, never refused. free = may use the Free plan.
-- none = signed up while the Free plan was full: read-only until it takes a plan, or a Free place opens and the owner takes it.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS slot text NOT NULL DEFAULT 'free' CHECK (slot IN ('internal', 'free', 'none'));
UPDATE tenants SET slot = 'internal';  -- every business from before the places is ours (the owner, 2026-12-27)
