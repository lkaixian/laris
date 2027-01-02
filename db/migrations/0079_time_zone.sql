-- The business's own time zone: its "today", opening hours, due dates, reports and reminders follow it (src/db.py zone()). Moments are stored as moments, so nothing old changes.
ALTER TABLE tenants ADD COLUMN IF NOT EXISTS time_zone text NOT NULL DEFAULT 'Asia/Kuala_Lumpur';
