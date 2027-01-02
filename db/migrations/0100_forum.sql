-- The Forum (src/api/forum.py): everybody may read it, a signed-in person with a proven email writes under a name they choose. It belongs to no business, so only
-- system work sees these tables. Deleting an account deletes the chosen name; what was written stays without one.
CREATE TABLE IF NOT EXISTS forum_people (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id uuid NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  name text NOT NULL CHECK (length(name) BETWEEN 2 AND 40),
  team boolean NOT NULL DEFAULT false,
  blocked_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS forum_people_name ON forum_people(lower(name));
CREATE TABLE IF NOT EXISTS forum_topics (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  cat text NOT NULL CHECK (cat IN ('question', 'idea', 'show', 'news')),
  title text NOT NULL CHECK (length(title) BETWEEN 3 AND 140),
  closed boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS forum_topics_last ON forum_topics(last_at DESC);
CREATE TABLE IF NOT EXISTS forum_posts (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  topic_id bigint NOT NULL REFERENCES forum_topics(id) ON DELETE CASCADE,
  person_id bigint,  -- forum_people.id, and no foreign key on purpose: deleting a business (0022) follows those, and would take the answers of others with it
  first boolean NOT NULL DEFAULT false,  -- the post that opens the topic: hidden, it hides the topic
  body text CHECK (length(body) BETWEEN 1 AND 5000),  -- null: its writer took it back, and others had answered
  hidden_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS forum_posts_first ON forum_posts(topic_id) WHERE first;
CREATE INDEX IF NOT EXISTS forum_posts_topic ON forum_posts(topic_id, id);
CREATE INDEX IF NOT EXISTS forum_posts_person ON forum_posts(person_id);
CREATE TABLE IF NOT EXISTS forum_reports (
  post_id bigint NOT NULL REFERENCES forum_posts(id) ON DELETE CASCADE,
  user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  why text NOT NULL CHECK (why IN ('spam', 'rude', 'private', 'other')),
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (post_id, user_id)
);
CREATE INDEX IF NOT EXISTS forum_reports_user ON forum_reports(user_id);
DO $$ DECLARE t text; BEGIN
  FOREACH t IN ARRAY ARRAY['forum_people', 'forum_topics', 'forum_posts', 'forum_reports'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS system_only ON %I', t);
    EXECUTE format('CREATE POLICY system_only ON %I USING (laris_system_only()) WITH CHECK (laris_system_only())', t);
  END LOOP;
END $$;
