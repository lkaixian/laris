-- Tags on the LARIS team's help desk (src/api/tickets.py), like labels on GitHub: free words, for the team only. A tag exists while a report carries it.
ALTER TABLE tickets ADD COLUMN IF NOT EXISTS tags text[] NOT NULL DEFAULT '{}' CHECK (cardinality(tags) <= 10);
