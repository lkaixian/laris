-- LARIS 2.0 wave 2 tables. Applied by the owner on every start (idempotent), after einvoice.sql. Row level security FORCE like every other table.

-- Why a quote was won or lost: one editable row per quote, kept beside documents so a decided quote itself is never touched.
CREATE TABLE IF NOT EXISTS quote_outcomes (
  tenant_id uuid NOT NULL REFERENCES tenants,
  document_id uuid PRIMARY KEY REFERENCES documents ON DELETE CASCADE,
  category text NOT NULL CHECK (category IN ('price','timing','competitor','product','relationship','no_reply','other')),
  set_by uuid REFERENCES users,
  set_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE quote_outcomes ENABLE ROW LEVEL SECURITY;
ALTER TABLE quote_outcomes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON quote_outcomes;
CREATE POLICY tenant_scope ON quote_outcomes USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Who sent this customer to the business (free text typed by the owner or staff). Cleared when the person is erased.
ALTER TABLE parties ADD COLUMN IF NOT EXISTS referred_by text CHECK (length(referred_by) <= 120);

-- Licences and permits the business must renew. reminded_at_days is the closest threshold (days left) already emailed, so each is sent once.
CREATE TABLE IF NOT EXISTS permits (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  name text NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
  number text CHECK (length(number) <= 60),
  expires_on date NOT NULL,
  reminded_at_days int,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE permits ENABLE ROW LEVEL SECURITY;
ALTER TABLE permits FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON permits;
CREATE POLICY tenant_scope ON permits USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- The owner's daily Telegram briefing: off until switched on; the date stops a second one the same day.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS daily_briefing boolean NOT NULL DEFAULT false;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS briefing_sent_on date;
-- Which counts the briefing lists (null = all) and the owner's own line under the title.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS briefing_lines text[];
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS briefing_note text CHECK (length(briefing_note) <= 500);

-- Automatic quote follow-ups: off until the owner switches them on, and only within the owner's limits.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS auto_followups boolean NOT NULL DEFAULT false;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS auto_followup_daily_max int NOT NULL DEFAULT 5 CHECK (auto_followup_daily_max BETWEEN 1 AND 50);
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS auto_followup_max_value numeric(14,2) NOT NULL DEFAULT 1000 CHECK (auto_followup_max_value > 0);
ALTER TABLE followups ADD COLUMN IF NOT EXISTS auto_tried_at timestamptz;   -- when the scheduler last tried; counts toward the daily limit

-- Material or work thrown away. cost is what it was worth, typed by someone who may see costs; it is never used to price anything.
CREATE TABLE IF NOT EXISTS waste_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  wasted_on date NOT NULL,
  item text NOT NULL CHECK (length(item) BETWEEN 1 AND 160),
  qty numeric(14,3) NOT NULL CHECK (qty > 0),
  uom text NOT NULL CHECK (length(uom) BETWEEN 1 AND 20),
  reason text NOT NULL CHECK (reason IN ('error','damaged','expired','offcut','rework','other')),
  cost numeric(14,2) CHECK (cost >= 0),
  note text CHECK (length(note) <= 300),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS waste_log_idx ON waste_log (tenant_id, wasted_on);
ALTER TABLE waste_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE waste_log FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON waste_log;
CREATE POLICY tenant_scope ON waste_log USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Internal notes between the team on one order. Never shown to a customer.
CREATE TABLE IF NOT EXISTS job_comments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  body text NOT NULL CHECK (length(body) BETWEEN 1 AND 1000),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS job_comments_idx ON job_comments (tenant_id, job_id, created_at);
ALTER TABLE job_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_comments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON job_comments;
CREATE POLICY tenant_scope ON job_comments USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Proof of delivery: the driver's photo and, when the phone allows it, where it was taken. Kept like the customer's signature.
CREATE TABLE IF NOT EXISTS delivery_proofs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  deal_doc_id uuid NOT NULL,
  photo bytea NOT NULL CHECK (length(photo) BETWEEN 1 AND 3000000),
  mime text NOT NULL CHECK (mime IN ('image/jpeg','image/png')),
  lat numeric(9,6) CHECK (lat BETWEEN -90 AND 90),
  lng numeric(9,6) CHECK (lng BETWEEN -180 AND 180),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id),
  FOREIGN KEY (tenant_id, deal_doc_id) REFERENCES deal_docs (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS delivery_proofs_idx ON delivery_proofs (tenant_id, job_id);
ALTER TABLE delivery_proofs ENABLE ROW LEVEL SECURITY;
ALTER TABLE delivery_proofs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON delivery_proofs;
CREATE POLICY tenant_scope ON delivery_proofs USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Goods that came back or work that had to be done again, against an order. Closed with what was done about it.
CREATE TABLE IF NOT EXISTS job_returns (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  job_id uuid NOT NULL,
  kind text NOT NULL CHECK (kind IN ('return','rework')),
  reason text NOT NULL CHECK (length(reason) BETWEEN 1 AND 500),
  resolution text CHECK (length(resolution) <= 500),
  closed_at timestamptz,
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, job_id) REFERENCES jobs (tenant_id, id)
);
CREATE INDEX IF NOT EXISTS job_returns_idx ON job_returns (tenant_id, job_id);
ALTER TABLE job_returns ENABLE ROW LEVEL SECURITY;
ALTER TABLE job_returns FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON job_returns;
CREATE POLICY tenant_scope ON job_returns USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- The customer's rating after signing for a delivery, from their own delivery link. One per delivery order.
CREATE TABLE IF NOT EXISTS delivery_feedback (
  deal_doc_id uuid PRIMARY KEY,
  tenant_id uuid NOT NULL REFERENCES tenants,
  rating int NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment text CHECK (length(comment) <= 500),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (tenant_id, deal_doc_id) REFERENCES deal_docs (tenant_id, id)
);
ALTER TABLE delivery_feedback ENABLE ROW LEVEL SECURITY;
ALTER TABLE delivery_feedback FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON delivery_feedback;
CREATE POLICY tenant_scope ON delivery_feedback USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Calendar feed: only the SHA-256 of the secret in the feed address is kept. Null = no feed.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS ics_token_hash text;
CREATE UNIQUE INDEX IF NOT EXISTS tenants_ics_uq ON tenants (ics_token_hash) WHERE ics_token_hash IS NOT NULL;

-- Outbound webhooks: where to tell the business's own systems about events. The signing secret is encrypted (src/tgbots.py, SECRET_KEY).
CREATE TABLE IF NOT EXISTS outbound_webhooks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants,
  url text NOT NULL CHECK (length(url) <= 500),
  secret_enc text NOT NULL,
  sent_upto timestamptz NOT NULL DEFAULT now(),   -- events up to this time have been delivered
  failures int NOT NULL DEFAULT 0,
  last_error text CHECK (length(last_error) <= 200),
  created_by uuid REFERENCES users,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE outbound_webhooks ENABLE ROW LEVEL SECURITY;
ALTER TABLE outbound_webhooks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON outbound_webhooks;
CREATE POLICY tenant_scope ON outbound_webhooks USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- Two-step sign-in (TOTP). Secrets are encrypted (SECRET_KEY); recovery codes are kept as hashes; last_step stops a code being used twice.
ALTER TABLE users ADD COLUMN IF NOT EXISTS totp_secret_enc text;
ALTER TABLE users ADD COLUMN IF NOT EXISTS totp_pending_enc text;
ALTER TABLE users ADD COLUMN IF NOT EXISTS totp_last_step bigint;
ALTER TABLE users ADD COLUMN IF NOT EXISTS totp_recovery text[];

-- Where signed-in people may use the business from (addresses or CIDR ranges). Null or empty = anywhere.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS ip_allowlist text[];
