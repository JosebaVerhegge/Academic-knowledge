"""Private research workspaces, exact evidence and portable exports."""

import hashlib
import json
import re
from collections import Counter

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL, question TEXT NOT NULL,
    description TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS project_documents (
    project_id INTEGER NOT NULL REFERENCES projects(id),
    document_id TEXT NOT NULL REFERENCES documents(id),
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY(project_id, document_id)
);
CREATE TABLE IF NOT EXISTS research_notes (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS research_evidence (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL,
    document_id TEXT NOT NULL, page_number INTEGER NOT NULL,
    start_char INTEGER NOT NULL, end_char INTEGER NOT NULL,
    page_sha TEXT NOT NULL, quote TEXT NOT NULL, interpretation TEXT NOT NULL,
    tag TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(project_id,document_id) REFERENCES project_documents(project_id,document_id),
    FOREIGN KEY(document_id,page_number) REFERENCES pages(document_id,page_number),
    CHECK(start_char >= 0 AND end_char > start_char),
    UNIQUE(project_id,document_id,page_number,start_char,end_char,page_sha)
);
CREATE TABLE IF NOT EXISTS research_queries (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    query TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode IN ('text','semantic','hybrid')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id,query,mode)
);
"""


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def clean(value, limit, required=True):
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f'Provide text of at most {limit} characters')
    return value.strip()


class Projects:
    def __init__(self, library):
        self.library = library

    @staticmethod
    def _require(db, project):
        row = db.execute('SELECT * FROM projects WHERE id=?', (project,)).fetchone()
        if row is None:
            raise ValueError('Unknown research project')
        return dict(row)

    def create(self, title, question='', description=''):
        fields = clean(title, 200), clean(question, 2000, False), clean(description, 8000, False)
        with self.library.connect() as db:
            return db.execute('INSERT INTO projects(title,question,description) VALUES (?,?,?)', fields).lastrowid

    def list(self):
        with self.library.connect() as db:
            return [dict(r) for r in db.execute('''SELECT p.*,
                (SELECT count(*) FROM project_documents d WHERE d.project_id=p.id) AS documents,
                (SELECT count(*) FROM research_evidence e WHERE e.project_id=p.id) AS evidence
                FROM projects p ORDER BY p.id DESC''')]

    def _add(self, db, project, document):
        self._require(db, project)
        if db.execute('SELECT 1 FROM documents WHERE id=?', (document,)).fetchone() is None:
            raise ValueError('Unknown document')
        db.execute('INSERT OR IGNORE INTO project_documents(project_id,document_id) VALUES (?,?)', (project, document))

    def add_document(self, project, document):
        with self.library.connect() as db:
            self._add(db, project, document)

    def add_note(self, project, body):
        body = clean(body, 12000)
        with self.library.connect() as db:
            self._require(db, project)
            return db.execute('INSERT INTO research_notes(project_id,body) VALUES (?,?)', (project, body)).lastrowid

    def save_query(self, project, query, mode='text'):
        query = clean(query, 2000)
        if mode not in ('text','semantic','hybrid'):
            raise ValueError('Invalid search mode')
        with self.library.connect() as db:
            self._require(db, project)
            db.execute('INSERT OR IGNORE INTO research_queries(project_id,query,mode) VALUES (?,?,?)', (project,query,mode))

    def add_evidence(self, project, document, page, quote, interpretation='', tag='', expected_sha=None, start=None):
        if not isinstance(quote, str) or not quote.strip() or len(quote)>12000:
            raise ValueError('Provide an exact nonempty quote of at most 12000 characters')
        interpretation, tag = clean(interpretation, 12000, False), clean(tag, 100, False)
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._require(db, project)
            row = db.execute('SELECT text FROM pages WHERE document_id=? AND page_number=?', (document,page)).fetchone()
            if row is None:
                raise ValueError('Unknown source page')
            text = row[0]
            sha = digest(text)
            if expected_sha is not None and expected_sha != sha:
                raise ValueError('Page changed; reload before saving evidence')
            if start is None:
                start = text.find(quote)
                if start < 0 or text.find(quote,start+1)>=0:
                    raise ValueError('Quote must occur exactly once; select more context or specify its offset')
            if type(start) is not int or start < 0 or text[start:start+len(quote)] != quote:
                raise ValueError('Quote does not match the extracted page at that offset')
            self._add(db, project, document)
            args = (project,document,page,start,start+len(quote),sha,quote,interpretation,tag)
            old = db.execute('''SELECT id FROM research_evidence WHERE project_id=? AND document_id=?
                AND page_number=? AND start_char=? AND end_char=? AND page_sha=?''', args[:6]).fetchone()
            if old:
                raise ValueError('This evidence is already saved')
            return db.execute('''INSERT INTO research_evidence(project_id,document_id,page_number,start_char,end_char,page_sha,quote,interpretation,tag)
                VALUES (?,?,?,?,?,?,?,?,?)''', args).lastrowid

    def read(self, project):
        with self.library.connect() as db:
            db.execute('BEGIN')
            result = self._require(db, project)
            docs = [dict(r) for r in db.execute('''SELECT d.id,d.title,d.author_text,d.page_count,c.run_id,r.metadata_json
                FROM project_documents pd JOIN documents d ON d.id=pd.document_id
                LEFT JOIN bibliography_current c ON c.document_id=d.id
                LEFT JOIN bibliography_runs r ON r.id=c.run_id
                WHERE pd.project_id=? ORDER BY d.title,d.id''', (project,))]
            for doc in docs:
                doc['metadata'] = json.loads(doc.pop('metadata_json') or '{}')
            evidence = [dict(r) for r in db.execute('''SELECT e.*,p.text AS current_text FROM research_evidence e
                JOIN pages p ON p.document_id=e.document_id AND p.page_number=e.page_number
                WHERE e.project_id=? ORDER BY e.id''', (project,))]
            for item in evidence:
                text = item.pop('current_text')
                item['source_status'] = ('exact_in_extracted_text' if digest(text)==item['page_sha'] and
                    text[item['start_char']:item['end_char']]==item['quote'] else 'stale_extraction')
            notes = [dict(r) for r in db.execute('SELECT * FROM research_notes WHERE project_id=? ORDER BY id', (project,))]
            queries = [dict(r) for r in db.execute('SELECT * FROM research_queries WHERE project_id=? ORDER BY id', (project,))]
        return {**result,'documents':docs,'evidence':evidence,'notes':notes,'queries':queries,
                'tags':dict(Counter(e['tag'] for e in evidence if e['tag'])),
                'scope_note':'Exact in extracted text does not mean verified against the printed PDF. Interpretations and notes are researcher contributions; saved queries are specifications, not frozen result sets.'}

    def ris(self, project):
        records = []
        def line(key,value):
            return key+'  - '+re.sub(r'\s+', ' ', str(value)).strip()
        for doc in self.read(project)['documents']:
            meta = doc['metadata']
            rows = ['TY  - GEN', line('TI',meta.get('title') or doc['title'])]
            rows += [line('AU',a['name']) for a in meta.get('authors',[]) if a.get('name')]
            for key,field in [('PY','year'),('JO','venue'),('DO','doi')]:
                if meta.get(field):
                    rows.append(line(key,meta[field]))
            rows += [line('ID',doc['id']), 'ER  - ']
            records.append('\n'.join(rows))
        return '\n\n'.join(records)+('\n' if records else '')
