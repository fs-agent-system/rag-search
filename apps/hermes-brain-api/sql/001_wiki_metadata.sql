CREATE TABLE IF NOT EXISTS wiki_sources (
  id TEXT PRIMARY KEY,
  source_type TEXT NOT NULL,
  source_path TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  title TEXT,
  authority TEXT DEFAULT 'normal',
  owner_role TEXT,
  created_at TIMESTAMPTZ DEFAULT now(),
  ingested_at TIMESTAMPTZ,
  status TEXT DEFAULT 'pending'
);

CREATE TABLE IF NOT EXISTS wiki_pages (
  id TEXT PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  type TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT DEFAULT 'active',
  owner_role TEXT,
  confidence TEXT DEFAULT 'medium',
  content_hash TEXT,
  last_verified TIMESTAMPTZ,
  updated_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wiki_page_sources (
  page_id TEXT REFERENCES wiki_pages(id) ON DELETE CASCADE,
  source_id TEXT REFERENCES wiki_sources(id) ON DELETE CASCADE,
  PRIMARY KEY (page_id, source_id)
);

CREATE TABLE IF NOT EXISTS wiki_patch_proposals (
  id BIGSERIAL PRIMARY KEY,
  page_id TEXT REFERENCES wiki_pages(id) ON DELETE SET NULL,
  actor_role TEXT NOT NULL,
  patch TEXT NOT NULL,
  reason TEXT,
  status TEXT DEFAULT 'pending',
  created_at TIMESTAMPTZ DEFAULT now(),
  reviewed_at TIMESTAMPTZ,
  reviewed_by TEXT
);

CREATE TABLE IF NOT EXISTS wiki_audit_events (
  id BIGSERIAL PRIMARY KEY,
  actor_role TEXT NOT NULL,
  action TEXT NOT NULL,
  page_id TEXT REFERENCES wiki_pages(id) ON DELETE SET NULL,
  source_id TEXT REFERENCES wiki_sources(id) ON DELETE SET NULL,
  summary TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wiki_lint_findings (
  id BIGSERIAL PRIMARY KEY,
  page_id TEXT REFERENCES wiki_pages(id) ON DELETE CASCADE,
  severity TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT DEFAULT 'open',
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS wiki_verification_records (
  id BIGSERIAL PRIMARY KEY,
  page_id TEXT REFERENCES wiki_pages(id) ON DELETE SET NULL,
  source_id TEXT REFERENCES wiki_sources(id) ON DELETE SET NULL,
  actor_role TEXT NOT NULL,
  claim TEXT NOT NULL,
  verdict TEXT NOT NULL,
  confidence TEXT DEFAULT 'unknown',
  evidence_path TEXT,
  evidence_hash TEXT,
  created_at TIMESTAMPTZ DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_wiki_pages_path ON wiki_pages(path);
CREATE INDEX IF NOT EXISTS idx_wiki_sources_path ON wiki_sources(source_path);
CREATE INDEX IF NOT EXISTS idx_wiki_audit_page ON wiki_audit_events(page_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_wiki_verification_page ON wiki_verification_records(page_id, created_at DESC);
