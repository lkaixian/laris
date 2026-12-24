-- What a paired phone says it is ("Samsung SM-S911B, Android 16"), so its owner can tell their phones apart. Its own word, never used to decide anything.
ALTER TABLE app_devices ADD COLUMN IF NOT EXISTS model text CHECK (length(model) BETWEEN 1 AND 100);
