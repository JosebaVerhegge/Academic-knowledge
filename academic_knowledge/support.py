"""Append-only supplementary evidence for knowledge assertions."""

from collections import defaultdict

from .projects import digest

SCHEMA = """
CREATE TABLE IF NOT EXISTS knowledge_evidence_events (
    id INTEGER PRIMARY KEY,
    assertion_id INTEGER NOT NULL REFERENCES knowledge_assertions(id),
    evidence_id INTEGER NOT NULL REFERENCES research_evidence(id),
    action TEXT NOT NULL CHECK(action IN ('attach','detach')),
    note TEXT NOT NULL CHECK(length(trim(note))>0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS knowledge_evidence_history
ON knowledge_evidence_events(assertion_id,evidence_id,id);
"""


def current_supports(db):
    """Return active supplementary evidence, never expose full extracted pages."""
    result = defaultdict(list)
    for row in db.execute("""SELECT v.id AS event_id,v.assertion_id,v.note,v.created_at,
        e.id AS evidence_id,e.project_id,e.document_id,e.page_number,e.start_char,e.end_char,e.page_sha,e.quote,
        p.text AS current_text,d.title AS document_title
        FROM knowledge_evidence_events v JOIN research_evidence e ON e.id=v.evidence_id
        JOIN pages p ON p.document_id=e.document_id AND p.page_number=e.page_number
        JOIN documents d ON d.id=e.document_id
        WHERE v.action='attach' AND v.id=(SELECT max(x.id) FROM knowledge_evidence_events x
            WHERE x.assertion_id=v.assertion_id AND x.evidence_id=v.evidence_id)
        ORDER BY v.id"""):
        item = dict(row)
        text = item.pop('current_text')
        item['source_status'] = ('exact_in_extracted_text' if digest(text)==item['page_sha'] and
            text[item['start_char']:item['end_char']]==item['quote'] else 'stale_extraction')
        result[item['assertion_id']].append(item)
    return result
