-- LARIS 2.0 batch E (per-business customisation). Applied by the owner on every start (idempotent), after batch_d.sql.
-- Settings are data only: nothing here holds HTML, CSS or script.

-- The business's own home screen for each role: [{id, size, hidden}], checked by the API (src/api/roles.py). NULL = the built-in layout.
ALTER TABLE roles ADD COLUMN IF NOT EXISTS home_layout jsonb;
