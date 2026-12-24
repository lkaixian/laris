-- Customer deposits through Billplz (src/api/deposits.py). As with Stripe, each business uses ITS OWN account: LARIS holds the keys (encrypted) and
-- never the money. deposit_links.session_id is the Billplz bill id for provider 'billplz' and the Checkout session id for 'stripe'.
CREATE TABLE IF NOT EXISTS tenant_billplz (
  tenant_id uuid PRIMARY KEY REFERENCES tenants,
  secret_enc text NOT NULL,             -- API secret key, Fernet-encrypted
  xsign_enc text NOT NULL,              -- X Signature key: proves a payment notice really came from Billplz
  collection_id text NOT NULL,          -- the Billplz collection LARIS made for this business's deposits
  sandbox boolean NOT NULL,
  webhook_key text NOT NULL UNIQUE,     -- random part of the callback address
  notice_ok_at timestamptz,             -- last payment notice whose signature matched
  notice_bad_at timestamptz,            -- last one that did not: the X Signature key was pasted wrong or changed
  updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE tenant_billplz ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_billplz FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_scope ON tenant_billplz;
CREATE POLICY tenant_scope ON tenant_billplz USING (laris_tenant_ok(tenant_id)) WITH CHECK (laris_tenant_ok(tenant_id));

ALTER TABLE deposit_links ADD COLUMN IF NOT EXISTS provider text NOT NULL DEFAULT 'stripe' CHECK (provider IN ('stripe', 'billplz'));
