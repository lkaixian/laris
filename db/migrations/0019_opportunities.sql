-- Opportunity board (src/api/opportunities.py): a buyer posts what they need; matching SMEs that opted in are alerted.
-- opportunity_posts belongs to no business: it is readable only with laris.tenant = '*' (the public routes and the platform admin). A business reads the public
-- fields of a post it was matched to only through opportunity_for_me(); it never sees the buyer's email or manage link, and never another business's match.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS opp_opted_in_at timestamptz;
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS opp_tags text[] NOT NULL DEFAULT '{}' CHECK (cardinality(opp_tags) <= 10);

CREATE TABLE IF NOT EXISTS opportunity_posts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  company text NOT NULL CHECK (length(company) BETWEEN 2 AND 120),
  contact_email text CHECK (length(contact_email) <= 254),  -- emptied when the post ends: nobody needs it afterwards
  need text NOT NULL CHECK (length(need) BETWEEN 1 AND 500),
  category text NOT NULL CHECK (length(category) <= 40),
  msic text CHECK (msic ~ '^[0-9]{5}$'),
  quantity text CHECK (length(quantity) <= 40),
  needed_by date NOT NULL,
  currencies text[] NOT NULL CHECK (currencies <@ ARRAY['MYR','SGD'] AND cardinality(currencies) >= 1),
  location text NOT NULL CHECK (length(location) <= 40),
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','live','filled','closed','expired','removed')),
  verify_hash text UNIQUE,
  manage_hash text UNIQUE,
  manage_expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  live_at timestamptz,
  ended_at timestamptz,
  moderation_note text CHECK (length(moderation_note) <= 300)
);
CREATE INDEX IF NOT EXISTS opportunity_posts_status_idx ON opportunity_posts (status, needed_by);

CREATE TABLE IF NOT EXISTS opportunity_matches (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  post_id uuid NOT NULL REFERENCES opportunity_posts ON DELETE CASCADE,
  tenant_id uuid NOT NULL REFERENCES tenants ON DELETE CASCADE,
  rank smallint NOT NULL CHECK (rank BETWEEN 1 AND 20),
  alerted_at timestamptz,
  seen_at timestamptz,
  party_id uuid REFERENCES parties ON DELETE SET NULL,
  enquiry_id uuid REFERENCES enquiries ON DELETE SET NULL,
  quoted_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (post_id, tenant_id)
);
CREATE INDEX IF NOT EXISTS opportunity_matches_tenant_idx ON opportunity_matches (tenant_id, created_at DESC);

ALTER TABLE opportunity_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE opportunity_posts FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS system_only ON opportunity_posts;
CREATE POLICY system_only ON opportunity_posts USING (laris_system_only()) WITH CHECK (laris_system_only());
ALTER TABLE opportunity_matches ENABLE ROW LEVEL SECURITY;
ALTER TABLE opportunity_matches FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON opportunity_matches;
CREATE POLICY tenant_scope ON opportunity_matches USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

-- The public fields of one post, only for a business that was matched to it. NULL otherwise.
CREATE OR REPLACE FUNCTION opportunity_for_me(p_post uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER STABLE SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); res jsonb;
BEGIN
  IF o = '' OR o = '*' THEN RETURN NULL; END IF;
  PERFORM set_config('laris.tenant', '*', true);
  SELECT jsonb_build_object('id', p.id, 'company', p.company, 'need', p.need, 'category', p.category, 'msic', p.msic, 'quantity', p.quantity,
                            'needed_by', p.needed_by, 'currencies', p.currencies, 'location', p.location,
                            'status', CASE WHEN p.status = 'live' AND p.needed_by < (now() AT TIME ZONE 'Asia/Kuala_Lumpur')::date THEN 'expired' ELSE p.status END)
    INTO res FROM opportunity_posts p JOIN opportunity_matches m ON m.post_id = p.id AND m.tenant_id::text = o WHERE p.id = p_post;
  PERFORM set_config('laris.tenant', o, true);
  RETURN res;
END $$;

-- The buyer's email for a customer record created from a match, released when the business sends its quote (src/api/routes.py send_quote). NULL for any other record.
CREATE OR REPLACE FUNCTION opportunity_reveal_email(p_party uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_temp
AS $$
DECLARE o text := coalesce(current_setting('laris.tenant', true), ''); res text;
BEGIN
  IF o = '' OR o = '*' THEN RETURN NULL; END IF;
  PERFORM set_config('laris.tenant', '*', true);
  SELECT p.contact_email INTO res FROM opportunity_matches m JOIN opportunity_posts p ON p.id = m.post_id WHERE m.party_id = p_party AND m.tenant_id::text = o;
  IF res IS NOT NULL THEN UPDATE opportunity_matches SET quoted_at = coalesce(quoted_at, now()) WHERE party_id = p_party AND tenant_id::text = o; END IF;
  PERFORM set_config('laris.tenant', o, true);
  RETURN res;
END $$;
