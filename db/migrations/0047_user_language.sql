-- The language a person chose, so the website, the desktop app and the phone open in the same one. Null: not chosen yet, each keeps its own.
ALTER TABLE users ADD COLUMN IF NOT EXISTS language text CHECK (language IN ('en', 'ms', 'zh', 'ta'));
