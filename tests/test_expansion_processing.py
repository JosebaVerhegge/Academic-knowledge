"""Import resumption and provenance checks for the pilot processing workflow."""

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.store import Library
from evaluation.pilot.process_expansion import main, catalog_digest
from evaluation.pilot.curate_expansion import registry_changes
from test_library import fixture_pdf
from test_bibliography import tei


class ExpansionProcessingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        pdf = self.root / 'article.pdf'
        fixture_pdf(pdf, ['Sport and social inclusion'])
        self.sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        self.article = {'id': 'example', 'doi': '10.1234/abc', 'title': 'Sport and social inclusion'}
        self.catalog = self.root / 'catalog.json'
        self.catalog.write_text(json.dumps({'articles': [self.article]}), encoding='utf-8')
        self.manifest = self.root / 'acquisition.json'
        self.record = {'id': 'example', 'status': 'downloaded', 'path': str(pdf), 'sha256': self.sha,
                       'catalog_sha256': catalog_digest(self.article)}
        self.manifest.write_text(json.dumps([self.record]), encoding='utf-8')
        self.library = self.root / 'library'
        self.args = ['--library', str(self.library), '--catalog', str(self.catalog), '--manifest', str(self.manifest),
                     '--output', str(self.root / 'reports'), '--backup-root', str(self.root / 'backups')]

    def run_stage(self, stage):
        with contextlib.redirect_stdout(io.StringIO()):
            return main(self.args + ['--stage', stage])

    def test_import_resume_preserves_active_bibliography(self):
        self.assertEqual(self.run_stage('import'), 0)
        lib = Library(self.library)
        run = Bibliography(lib).ingest(self.sha, tei('Curated existing title'), 'supplied_tei')['run_id']
        self.assertEqual(self.run_stage('import'), 0)
        with patch('evaluation.pilot.process_expansion.extract_local', side_effect=AssertionError('Must not replace active bibliography')):
            self.assertEqual(self.run_stage('bibliography'), 0)
        self.assertEqual(len(lib.documents()), 1)
        self.assertEqual(Bibliography(lib).read(self.sha)['id'], run)
        self.assertEqual(len(list((self.root / 'backups').iterdir())), 2)

    def test_changed_catalog_is_rejected_before_library_creation(self):
        self.catalog.write_text(json.dumps({'articles': [{**self.article, 'title': 'Changed title'}]}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Catalogue changed'):
            self.run_stage('import')
        self.assertFalse(self.library.exists())

    def test_changed_pdf_is_rejected_before_library_creation(self):
        Path(self.record['path']).write_bytes(b'changed original')
        with self.assertRaisesRegex(ValueError, 'PDF changed'):
            self.run_stage('import')
        self.assertFalse(self.library.exists())

    def test_registry_enrichment_preserves_source_checked_correction(self):
        self.assertEqual(self.run_stage('import'), 0)
        bib = Bibliography(Library(self.library))
        run = bib.ingest(self.sha, tei('Initial extraction'), 'supplied_tei')['run_id']
        bib.correct_metadata(self.sha, {'title': 'Title checked against original', 'year': 2010},
                             expected_run_id=run, reviewer='Researcher', note='Printed volume, page 1')
        before = bib.read(self.sha)
        self.assertTrue(before['metadata']['correction'])
        self.assertEqual(registry_changes(before['metadata'], self.article, {}), {})
        self.assertEqual(bib.read(self.sha), before)


if __name__ == '__main__':
    unittest.main()
