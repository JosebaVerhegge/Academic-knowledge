"""Explicit reading bookmarks and researcher-written next steps."""

import re

from .projects import clean, digest

SCHEMA = """
CREATE TABLE reading_positions (
    project_id INTEGER PRIMARY KEY REFERENCES projects(id),
    document_id TEXT NOT NULL, page_number INTEGER NOT NULL,
    page_sha TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision > 0),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(project_id,document_id) REFERENCES project_documents(project_id,document_id),
    FOREIGN KEY(document_id,page_number) REFERENCES pages(document_id,page_number)
);
CREATE TABLE project_tasks (
    id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    body TEXT NOT NULL, request_key TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)),
    revision INTEGER NOT NULL DEFAULT 1 CHECK(revision > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(project_id,request_key)
);
CREATE TABLE project_task_events (
    id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES project_tasks(id),
    done INTEGER NOT NULL CHECK(done IN (0,1)),
    revision INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(task_id,revision)
);
"""


def snapshot(db, project):
    row = db.execute('''SELECT r.*,p.text FROM reading_positions r JOIN pages p
        ON p.document_id=r.document_id AND p.page_number=r.page_number
        WHERE r.project_id=?''', (project,)).fetchone()
    position = dict(row) if row else None
    if position:
        position['source_status'] = ('current' if digest(position.pop('text')) == position['page_sha'] else 'changed')
    tasks = [dict(r) for r in db.execute('SELECT * FROM project_tasks WHERE project_id=? ORDER BY id', (project,))]
    events = [dict(r) for r in db.execute('''SELECT e.* FROM project_task_events e
        JOIN project_tasks t ON t.id=e.task_id WHERE t.project_id=? ORDER BY e.id''', (project,))]
    return {'reading_position': position, 'tasks': tasks, 'task_history': events}


def bookmark(projects, project, document, page, page_sha, revision):
    if type(revision) is not int or revision < 0 or type(page) is not int:
        raise ValueError('Posición de lectura no válida.')
    with projects.library.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        projects._active(db, project)
        source = db.execute('''SELECT p.text FROM pages p JOIN project_documents d
            ON d.document_id=p.document_id WHERE d.project_id=? AND p.document_id=?
            AND p.page_number=?''', (project, document, page)).fetchone()
        if source is None:
            raise ValueError('Añade primero este artículo al proyecto.')
        if digest(source['text']) != page_sha:
            raise ValueError('El texto ha cambiado. Recarga antes de guardar tu punto de lectura.')
        old = db.execute('SELECT * FROM reading_positions WHERE project_id=?', (project,)).fetchone()
        # A retry cannot move a bookmark or create a new revision.
        if old and (old['document_id'],old['page_number'],old['page_sha']) == (document,page,page_sha):
            return old['revision']
        if (old['revision'] if old else 0) != revision:
            raise ValueError('Tu punto de lectura ha cambiado en otra pestaña. Recarga antes de sustituirlo.')
        db.execute('''INSERT INTO reading_positions(project_id,document_id,page_number,page_sha,revision)
            VALUES (?,?,?,?,?) ON CONFLICT(project_id) DO UPDATE SET
            document_id=excluded.document_id,page_number=excluded.page_number,page_sha=excluded.page_sha,
            revision=excluded.revision,updated_at=CURRENT_TIMESTAMP''',
            (project,document,page,page_sha,revision+1))
        return revision+1


def add_task(projects, project, body, request_key):
    body = clean(body, 1000)
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,64}', request_key):
        raise ValueError('Formulario caducado. Recarga para añadir el próximo paso.')
    with projects.library.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        projects._active(db, project)
        old = db.execute('SELECT id,body FROM project_tasks WHERE project_id=? AND request_key=?', (project,request_key)).fetchone()
        if old:
            if old['body'] != body:
                raise ValueError('Este formulario ya se usó. Recarga para añadir otro paso.')
            return old['id']
        task = db.execute('INSERT INTO project_tasks(project_id,body,request_key) VALUES (?,?,?)', (project,body,request_key)).lastrowid
        db.execute('INSERT INTO project_task_events(task_id,done,revision) VALUES (?,0,1)', (task,))
        return task


def set_task(projects, project, task, done, revision):
    if type(done) is not int or done not in (0,1) or type(revision) is not int:
        raise ValueError('Estado de próximo paso no válido.')
    with projects.library.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        projects._active(db, project)
        old = db.execute('SELECT * FROM project_tasks WHERE id=? AND project_id=?', (task,project)).fetchone()
        if old is None:
            raise ValueError('Próximo paso no encontrado en este proyecto.')
        if old['done'] == done:
            return
        if old['revision'] != revision:
            raise ValueError('Este paso ha cambiado en otra pestaña. Recarga para actualizarlo.')
        db.execute('UPDATE project_tasks SET done=?,revision=revision+1,updated_at=CURRENT_TIMESTAMP WHERE id=?', (done,task))
        db.execute('INSERT INTO project_task_events(task_id,done,revision) VALUES (?,?,?)', (task,done,revision+1))
