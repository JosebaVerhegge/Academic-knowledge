"""Exercise complete schema upgrades and a stopped-library backup/restore."""

import hashlib
import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from academic_knowledge.bibliography import Bibliography, SCHEMA as BIBLIOGRAPHY_SCHEMA
from academic_knowledge.bibliometrics import SCHEMA as REVIEW_SCHEMA
from academic_knowledge.ingest import import_pdf
from academic_knowledge.knowledge import Knowledge, SCHEMA as KNOWLEDGE_SCHEMA
from academic_knowledge.projects import Projects, SCHEMA as PROJECT_SCHEMA, LIFECYCLE_SCHEMA
from academic_knowledge.semantic import SCHEMA as SEMANTIC_SCHEMA
from academic_knowledge.store import Library, SCHEMA, SCHEMA_VERSION
from academic_knowledge.workflow_schema import SCHEMA as WORKFLOW_SCHEMA
from academic_knowledge.continuation import SCHEMA as CONTINUATION_SCHEMA
from academic_knowledge.corpora import SCHEMA as CORPUS_SCHEMA
from academic_knowledge.studies import SCHEMA as STUDY_SCHEMA
from academic_knowledge.support import SCHEMA as SUPPORT_SCHEMA
from test_bibliography import tei
from test_library import fixture_pdf


class StorageLifecycleTests(unittest.TestCase):
    def test_every_supported_schema_upgrades_to_current(self):
        # Knowledge.SCHEMA includes the later support table for current callers.
        # Remove it explicitly to reconstruct the historical v6 table set.
        schemas = [SCHEMA, BIBLIOGRAPHY_SCHEMA, SEMANTIC_SCHEMA, REVIEW_SCHEMA,
                   PROJECT_SCHEMA, KNOWLEDGE_SCHEMA.removesuffix(SUPPORT_SCHEMA),
                   SUPPORT_SCHEMA, LIFECYCLE_SCHEMA, WORKFLOW_SCHEMA, CONTINUATION_SCHEMA, CORPUS_SCHEMA,
                   STUDY_SCHEMA]
        with tempfile.TemporaryDirectory() as tmp:
            expected = Library(Path(tmp) / 'current')
            with expected.connect() as db:
                expected_schema = db.execute(
                    "SELECT type,name,sql FROM sqlite_master "
                    "WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name"
                ).fetchall()
            for version in range(SCHEMA_VERSION + 1):
                with self.subTest(version=version):
                    root = Path(tmp) / str(version)
                    root.mkdir()
                    with closing(sqlite3.connect(root / 'library.sqlite3')) as db:
                        db.executescript(''.join(schemas[:version]) +
                                         f'PRAGMA user_version={version};')
                        if version:
                            db.execute(
                                'INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)',
                                ('a' * 64, 'old.pdf', 'Legacy', '', 1, 1, 'fixture', '2020-01-01'))
                            db.execute('INSERT INTO pages(document_id,page_number,text) VALUES (?,?,?)',
                                       ('a' * 64, 1, 'Capital social'))
                            db.commit()
                    library = Library(root)
                    with library.connect() as db:
                        self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], SCHEMA_VERSION)
                        actual = db.execute(
                            "SELECT type,name,sql FROM sqlite_master "
                            "WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name"
                        ).fetchall()
                        self.assertEqual([tuple(r) for r in actual],
                                         [tuple(r) for r in expected_schema])
                        self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                        self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
                    self.assertEqual(Knowledge(library).snapshot()['assertions'], [])
                    if version:
                        self.assertEqual(library.search('capital')[0]['document_id'], 'a' * 64)
                    self.assertEqual(Library(root).documents(), library.documents())

    def test_future_schema_is_rejected_without_changing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            library = Library(Path(tmp))
            with library.connect() as db:
                db.execute('PRAGMA user_version=999')
            before = library.db_path.read_bytes()
            with self.assertRaisesRegex(RuntimeError, 'Unsupported schema version: 999'):
                Library(library.root)
            self.assertEqual(library.db_path.read_bytes(), before)

    def test_full_directory_backup_restores_sources_reviews_and_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = Library(root / 'source')
            pdf = root / 'article.pdf'
            fixture_pdf(pdf, ['Capital social e identidad colectiva.'])
            doc = import_pdf(library, pdf)['id']
            Bibliography(library).ingest(doc, tei('Pilot', '10.1234/pilot'), 'supplied_tei')
            projects = Projects(library)
            project = projects.create('Pilot', 'Research question')
            primary = projects.add_evidence(project, doc, 1, 'Capital social')
            secondary = projects.add_evidence(project, doc, 1, 'identidad colectiva')
            projects.add_note(project, 'Researcher note')
            projects.save_query(project, 'capital', 'text')
            from academic_knowledge.continuation import add_task, bookmark, set_task
            from academic_knowledge.projects import digest
            bookmark(projects,project,doc,1,digest(library.page(doc,1)['text']),0)
            task = add_task(projects,project,'Read the next article','backup-task-key-123456')
            set_task(projects,project,task,1,1)
            knowledge = Knowledge(library)
            knowledge.add_domain('sports', 'Sport')
            term = knowledge.add_term('sports', 'concept', 'es', 'Capital social')
            assertion = knowledge.add_statement(term, 'argument', 'Researcher formulation', primary)
            knowledge.change_evidence(assertion, secondary, 'attach', 'Additional context')
            knowledge.review(assertion, 'accept', 'Sources checked')
            projects.change(project,'edit',0,'Pilot revised','Research question','')
            projects.change(project,'archive',1)
            projects.change(project,'restore',2)
            expected_project = projects.read(project)
            expected_knowledge = knowledge.snapshot()
            expected_history = Bibliography(library).history(doc)
            # All Library methods close connections; no server or writer is running.
            backup = root / 'backup'
            shutil.copytree(library.root, backup)
            # Modify the source after the backup, then restore to a separate directory.
            projects.add_note(project, 'Added after backup')
            restored_root = root / 'restored'
            shutil.copytree(backup, restored_root)
            restored = Library(restored_root)
            self.assertEqual(Projects(restored).read(project), expected_project)
            self.assertEqual(Knowledge(restored).snapshot(), expected_knowledge)
            self.assertEqual(Bibliography(restored).history(doc), expected_history)
            self.assertEqual(restored.search('capital')[0]['document_id'], doc)
            self.assertEqual(hashlib.sha256(restored.pdf_path(doc).read_bytes()).hexdigest(), doc)
            for path in backup.rglob('*'):
                if path.is_file():
                    self.assertEqual(path.read_bytes(), (restored_root / path.relative_to(backup)).read_bytes())
            with restored.connect() as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])


if __name__ == '__main__':
    unittest.main()
