-- Web push (src/webpush.py, src/push.py): one row per signed-in device that turned alerts on. The browser's endpoint and keys are secrets of that device:
-- they stay on the server, are shown to nobody, and a row goes when the push service says the device is gone (404 or 410) or the person turns alerts off.
CREATE TABLE IF NOT EXISTS push_subscriptions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  endpoint text NOT NULL CHECK (length(endpoint) BETWEEN 20 AND 1000),
  p256dh text NOT NULL CHECK (length(p256dh) BETWEEN 80 AND 100),
  auth text NOT NULL CHECK (length(auth) BETWEEN 20 AND 30),
  user_agent text CHECK (length(user_agent) <= 40),  -- a short label such as "Chrome on Android", never the full header
  created_at timestamptz NOT NULL DEFAULT now(),
  last_ok_at timestamptz,
  UNIQUE (endpoint)
);
CREATE INDEX IF NOT EXISTS push_subscriptions_tenant_idx ON push_subscriptions (tenant_id, user_id);
ALTER TABLE push_subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE push_subscriptions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON push_subscriptions;
CREATE POLICY tenant_scope ON push_subscriptions USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));
