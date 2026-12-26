-- The shop's own words in the emails and messages that carry its papers: {quote, proforma, invoice, receipt, delivery_order: text} (src/api/mail_own.py)
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS mail_own jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(mail_own) = 'object');
