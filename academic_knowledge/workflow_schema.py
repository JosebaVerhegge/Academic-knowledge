"""Additive v9 storage for extraction history and local proposal review."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS text_revisions (
    id INTEGER PRIMARY KEY, page_id INTEGER NOT NULL REFERENCES pages(id),
    before_text TEXT NOT NULL, after_text TEXT NOT NULL,
    before_sha TEXT NOT NULL, after_sha TEXT NOT NULL,
    rule TEXT NOT NULL, reviewer TEXT NOT NULL, note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS proposal_batches (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    term_id INTEGER NOT NULL REFERENCES knowledge_terms(id),
    report_json TEXT NOT NULL, report_sha TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS proposal_items (
    id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL REFERENCES proposal_batches(id),
    ordinal INTEGER NOT NULL, revision INTEGER NOT NULL DEFAULT 0,
    kind TEXT NOT NULL, body TEXT NOT NULL, evidence_json TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','discarded','imported')),
    assertion_id INTEGER REFERENCES knowledge_assertions(id),
    UNIQUE(batch_id,ordinal)
);
CREATE TABLE IF NOT EXISTS proposal_events (
    id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES proposal_items(id),
    operation TEXT NOT NULL CHECK(operation IN ('edit','discard','import')),
    before_json TEXT NOT NULL, after_json TEXT NOT NULL,
    reviewer TEXT NOT NULL, note TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE research_queries ADD COLUMN filters_json TEXT NOT NULL DEFAULT '{}';
"""
