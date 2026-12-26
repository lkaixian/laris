-- What the owner of an own server allows LARIS to use, whom to tell, what is wrong now and the last measurement (src/watch.py). One row for the whole server, no business in it.
-- to_enc is ciphertext (src/tgbots.py): it can hold phone numbers, email addresses and the secret address of a chat channel.
CREATE TABLE IF NOT EXISTS server_watch (
  one boolean PRIMARY KEY DEFAULT true CHECK (one),
  settings jsonb NOT NULL DEFAULT '{}',
  to_enc text,
  open jsonb NOT NULL DEFAULT '{}',
  seen jsonb NOT NULL DEFAULT '{}'
);
INSERT INTO server_watch DEFAULT VALUES ON CONFLICT DO NOTHING;
