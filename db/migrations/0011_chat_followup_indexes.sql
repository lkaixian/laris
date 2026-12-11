-- Chat messages and follow-ups are looked up by their quote or enquiry (and row level security joins through the same columns).
CREATE INDEX IF NOT EXISTS messages_document_idx ON messages (document_id);
CREATE INDEX IF NOT EXISTS messages_enquiry_idx ON messages (enquiry_id);
CREATE INDEX IF NOT EXISTS followups_document_idx ON followups (document_id);
