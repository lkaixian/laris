-- Two-step sign-in by an e-mailed code (src/api/auth_routes.py): the code lives in email_codes like the other emailed codes, so it expires
-- after 10 minutes, works once, and dies after 5 wrong tries. An account with an authenticator app uses the app; this is for accounts without one.
ALTER TABLE email_codes DROP CONSTRAINT IF EXISTS email_codes_purpose_check;
ALTER TABLE email_codes ADD CONSTRAINT email_codes_purpose_check CHECK (purpose IN ('verify', 'reset', 'delete', 'login'));
ALTER TABLE users ADD COLUMN IF NOT EXISTS email_2fa boolean NOT NULL DEFAULT false;
