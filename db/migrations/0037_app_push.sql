-- Push to the LARIS phone app through Firebase Cloud Messaging (src/fcm.py): the phone registers its FCM token, signed with its listing key.
-- Only used to say "a sign-in is waiting"; the number and the answer never travel in a push.
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS push_token text CHECK (length(push_token) BETWEEN 20 AND 4096);
