-- A key of the business's own programs may also read what customers answered in its forms (src/api/read_api.py), when the owner ticks it.
ALTER TABLE api_keys DROP CONSTRAINT IF EXISTS api_keys_reads_check;
ALTER TABLE api_keys ADD CONSTRAINT api_keys_reads_check CHECK (reads <@ ARRAY['orders','papers','customers','form_answers']);
