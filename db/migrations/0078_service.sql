-- Serving people in time. The LARIS help desk (src/api/tickets.py): late_told_at = when we last warned ourselves that a report waits too long (src/ticket_mail.py),
-- helped = the sender's answer to "did this help?", cleared by our next answer.
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS late_told_at timestamptz;
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS helped boolean;
-- The waiting list of /download also keeps who wants an email when LARIS has an outage (src/statuspage.py): one address may be on both.
ALTER TABLE download_notify ADD COLUMN IF NOT EXISTS topic text NOT NULL DEFAULT 'mac' CHECK (topic IN ('mac', 'status'));
ALTER TABLE download_notify DROP CONSTRAINT IF EXISTS download_notify_email_key;
CREATE UNIQUE INDEX IF NOT EXISTS download_notify_email_topic ON download_notify (email, topic);
ALTER TABLE status_incidents ADD COLUMN IF NOT EXISTS told_at timestamptz;
ALTER TABLE status_incidents ADD COLUMN IF NOT EXISTS end_told_at timestamptz;
-- A customer who asked for a person in the chat: until the enquiry is closed, or a day after the last message, the program leaves this customer to people (src/api/webhooks.py).
ALTER TABLE enquiries ADD COLUMN IF NOT EXISTS person_at timestamptz;
CREATE INDEX IF NOT EXISTS enquiries_person ON enquiries (party_id, person_at DESC) WHERE person_at IS NOT NULL;
