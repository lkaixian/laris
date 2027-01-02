-- Settings, Advanced, Calendar feed says whether it is on, since when, and when a calendar last read it.
alter table tenants add column if not exists ics_made_at timestamptz, add column if not exists ics_read_at timestamptz;
