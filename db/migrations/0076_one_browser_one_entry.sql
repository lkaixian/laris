-- Which browser a sign-in belongs to: the hash of the secret in its cookie (src/devices.py). A sign-in lives in one tab, so a second tab made a second "Chrome on Windows"
-- in the list of devices; the list now shows each browser once (src/api/auth_routes.py).
alter table sessions add column if not exists browser_sha256 text;
