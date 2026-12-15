"""Storage adapter for the local feasibility prototype (SQLite + FTS5)."""

import re
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .bibliography import SCHEMA as BIBLIOGRAPHY_SCHEMA
from .semantic import SCHEMA as SEMANTIC_SCHEMA
from .bibliometrics import SCHEMA as REVIEW_SCHEMA
from .projects import SCHEMA as PROJECT_SCHEMA
from .projects import LIFECYCLE_SCHEMA
from .knowledge import SCHEMA as KNOWLEDGE_SCHEMA
from .support import SCHEMA as SUPPORT_SCHEMA
from .workflow_schema import SCHEMA as WORKFLOW_SCHEMA
from .continuation import SCHEMA as CONTINUATION_SCHEMA
from .corpora import SCHEMA as CORPUS_SCHEMA
from .studies import SCHEMA as STUDY_SCHEMA

SCHEMA_VERSION = 12


SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    source_name TEXT NOT NULL,
    title TEXT NOT NULL,
    author_text TEXT NOT NULL,
    page_count INTEGER NOT NULL CHECK (page_count > 0),
    text_pages INTEGER NOT NULL CHECK (text_pages BETWEEN 0 AND page_count),
    extractor TEXT NOT NULL,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id),
    page_number INTEGER NOT NULL CHECK (page_number > 0),
    text TEXT NOT NULL,
    UNIQUE (document_id, page_number)
);
CREATE VIRTUAL TABLE IF NOT EXISTS page_index USING fts5(
    text, content='pages', content_rowid='id', tokenize='unicode61 remove_diacritics 2'
);
CREATE TRIGGER IF NOT EXISTS pages_insert AFTER INSERT ON pages BEGIN
    INSERT INTO page_index(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS pages_delete AFTER DELETE ON pages BEGIN
    INSERT INTO page_index(page_index, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER IF NOT EXISTS pages_update AFTER UPDATE ON pages BEGIN
    INSERT INTO page_index(page_index, rowid, text) VALUES ('delete', old.id, old.text);
    INSERT INTO page_index(rowid, text) VALUES (new.id, new.text);
END;
"""


class Library:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "objects").mkdir(exist_ok=True)
        self.db_path = self.root / "library.sqlite3"
        with self.connect() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version not in range(SCHEMA_VERSION + 1):
                raise RuntimeError(f"Unsupported schema version: {version}")
            if version < SCHEMA_VERSION:
                schemas = [SCHEMA, BIBLIOGRAPHY_SCHEMA, SEMANTIC_SCHEMA, REVIEW_SCHEMA,
                           PROJECT_SCHEMA, KNOWLEDGE_SCHEMA.removesuffix(SUPPORT_SCHEMA),
                           SUPPORT_SCHEMA, LIFECYCLE_SCHEMA, WORKFLOW_SCHEMA, CONTINUATION_SCHEMA, CORPUS_SCHEMA,
                           STUDY_SCHEMA]
                db.executescript("BEGIN IMMEDIATE;\n" + ''.join(schemas[version:]) +
                                 f"\nPRAGMA user_version={SCHEMA_VERSION};\nCOMMIT;")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db_path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def pdf_path(self, document_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", document_id):
            raise ValueError("Invalid document ID")
        return self.root / "objects" / f"{document_id}.pdf"

    def get(self, document_id: str):
        with self.connect() as db:
            row = db.execute("SELECT * FROM documents WHERE id=?", (document_id,)).fetchone()
            return dict(row) if row else None

    def save(self, record: dict, pages: list[str]) -> bool:
        with self.connect() as db:
            cursor = db.execute(
                """INSERT INTO documents(id, source_name, title, author_text, page_count,
                text_pages, extractor) VALUES (:id, :source_name, :title, :author_text,
                :page_count, :text_pages, :extractor) ON CONFLICT(id) DO NOTHING""", record
            )
            if cursor.rowcount == 0:
                return False
            db.executemany(
                "INSERT INTO pages(document_id, page_number, text) VALUES (?, ?, ?)",
                [(record["id"], number, text) for number, text in enumerate(pages, 1)],
            )
        return True

    def documents(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM documents ORDER BY title, id")]

    def page(self, document_id: str, number: int):
        with self.connect() as db:
            row = db.execute(
                """SELECT d.id AS document_id, d.title, p.page_number, p.text
                FROM pages p JOIN documents d ON d.id=p.document_id
                WHERE p.document_id=? AND p.page_number=?""", (document_id, number)
            ).fetchone()
        if row is None:
            return None
        return {**dict(row), "pdf_path": str(self.pdf_path(document_id))}

    @staticmethod
    def bibliographic_titles(db, document_ids):
        ids = sorted(set(document_ids))
        if not ids:
            return {}
        placeholders = ','.join('?' for _ in ids)
        rows = db.execute(f"""SELECT c.document_id,r.metadata_json FROM bibliography_current c
            JOIN bibliography_runs r ON r.id=c.run_id WHERE c.document_id IN ({placeholders})""", ids)
        return {r['document_id']: meta['title'] for r in rows
                for meta in [json.loads(r['metadata_json'])] if meta.get('title')}

    def search(self, query: str, limit: int = 20, *, document_ids=None):
        if not 1 <= limit <= 100:
            raise ValueError("Limit must be between 1 and 100")
        tokens = re.findall(r"[^\W_]+", query, flags=re.UNICODE)
        if not tokens:
            return []
        if len(tokens) > 32:
            raise ValueError("Use at most 32 search terms")
        expression = " AND ".join(f'"{token}"' for token in tokens)
        scope, args = self.search_scope(document_ids)
        with self.connect() as db:
            rows = db.execute(
                """SELECT d.id AS document_id, d.title, p.page_number,
                snippet(page_index, 0, '[', ']', ' … ', 32) AS snippet,
                bm25(page_index) AS score
                FROM page_index JOIN pages p ON p.id=page_index.rowid
                JOIN documents d ON d.id=p.document_id
                WHERE page_index MATCH ? """ + scope + " ORDER BY score, d.id, p.page_number LIMIT ?",
                (expression, *args, limit),
            ).fetchall()
            titles = self.bibliographic_titles(db, (r['document_id'] for r in rows))
        return [{**dict(r), "title": titles.get(r['document_id'], r['title']),
                 "pdf_path": str(self.pdf_path(r["document_id"]))} for r in rows]

    @staticmethod
    def search_scope(document_ids, column='d.id'):
        if document_ids is None:
            return '', ()
        ids = tuple(sorted(set(document_ids)))
        return (' AND ' + column + ' IN (SELECT value FROM json_each(?))', (json.dumps(ids),))
