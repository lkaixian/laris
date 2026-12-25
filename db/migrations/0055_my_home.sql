-- Each person's own arrangement of the Home cards (card ids, sizes, hidden or not; checked by src/api/roles.py). NULL = what their role shows.
ALTER TABLE users ADD COLUMN IF NOT EXISTS home_layout jsonb;
