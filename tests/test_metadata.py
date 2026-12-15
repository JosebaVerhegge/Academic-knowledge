"""Versioned curation must preserve sources, links and optimistic concurrency."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.bibliography import Bibliography, parse_tei
from academic_knowledge.cli import main
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library
from academic_knowledge.metadata import corrected_tei
from test_bibliography import tei, work
from test_library import fixture_pdf


class MetadataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root / 'library')
        pdf = self.root / 'source.pdf'
        fixture_pdf(pdf, ['Capital social', 'Original page'])
        self.document = import_pdf(self.library, pdf)['id']
        self.bib = Bibliography(self.library)
        self.xml = tei('Wrong title', '10.1234/old', references=work('Reference', ref_id='b0'),
                       body='<p>Context <ref type="bibr" target="#b0" coords="2,1,2,3,4">[1]</ref>.</p>')
        self.base = self.bib.ingest(self.document, self.xml, 'local_grobid')['run_id']

    def correct(self, changes, **kwargs):
        return self.bib.correct_metadata(self.document, changes,
            expected_run_id=kwargs.get('expected_run_id', self.base),
            reviewer='Researcher', note='Checked against PDF pages 1-2')

    def test_corrected_version_preserves_extraction_pdf_and_references(self):
        before = self.bib.read(self.document)
        pdf_bytes = self.library.pdf_path(self.document).read_bytes()
        result = self.correct({'title': 'Correct title', 'year': 2023,
            'authors': [{'given': 'Ana María', 'family': 'Pérez García'}],
            'doi': 'https://doi.org/10.1234/NEW', 'venue': 'Journal'})
        current = self.bib.read(self.document)
        self.assertNotEqual(result['run_id'], self.base)
        self.assertEqual(current['source'], 'supplied_tei')
        self.assertEqual(current['metadata']['title'], 'Correct title')
        self.assertEqual(current['metadata']['year'], 2023)
        self.assertEqual(current['metadata']['authors'], [{'name': 'Ana María Pérez García', 'family': 'Pérez García'}])
        self.assertEqual(current['metadata']['doi'], '10.1234/new')
        self.assertEqual(current['metadata']['venue'], 'Journal')
        audit = current['metadata']['correction']
        self.assertEqual(audit['base_run'], self.base)
        self.assertEqual(audit['reviewer'], 'Researcher')
        self.assertEqual(audit['document_id'], self.document)
        self.assertEqual(current['references'], before['references'])
        self.assertEqual(current['citation_mentions'], before['citation_mentions'])
        self.assertEqual(self.bib.read(self.document, self.base), before)
        with self.library.connect() as db:
            self.assertEqual(db.execute('SELECT tei_xml FROM bibliography_runs WHERE id=?', (self.base,)).fetchone()[0], self.xml)
        self.assertEqual(self.library.pdf_path(self.document).read_bytes(), pdf_bytes)
        self.assertEqual(self.library.search('capital')[0]['title'], 'Correct title')
        self.assertEqual(self.library.get(self.document)['title'], 'Synthetic sociology')

    def test_invalid_changes_and_noop_leave_current_version_intact(self):
        for changes in ({}, {'unexpected': 'x'}, {'year': True}, {'year': '2023'},
                        {'title': ''}, {'title': None}, {'doi': 'invalid'},
                        {'authors': 'Ana'}, {'authors': [{}]}, {'authors': [{'given': '', 'family': ''}]},
                        {'title': 'Wrong title'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.correct(changes)
        self.assertEqual(len(self.bib.history(self.document)), 1)
        self.assertEqual(self.bib.read(self.document)['id'], self.base)

    def test_explicit_clears_and_revision_chain(self):
        first = self.correct({'year': None, 'authors': [], 'doi': '', 'venue': ''})
        meta = first['metadata']
        self.assertIsNone(meta['year'])
        self.assertEqual(meta['authors'], [])
        self.assertEqual(meta['doi_candidates'], [])
        second = self.correct({'year': 2024}, expected_run_id=first['run_id'])
        self.assertEqual(second['metadata']['correction']['base_run'], first['run_id'])
        self.assertEqual(self.bib.read(self.document, first['run_id'])['metadata'], meta)
        self.assertEqual([r['active'] for r in self.bib.history(self.document)], [0, 0, 1])

    def test_stale_write_rejected_even_if_version_changes_during_preparation(self):
        def interleave(*args, **kwargs):
            result = corrected_tei(*args, **kwargs)
            self.bib.ingest(self.document, tei('Concurrent update'), 'supplied_tei')
            return result
        with patch('academic_knowledge.metadata.corrected_tei', side_effect=interleave):
            with self.assertRaisesRegex(ValueError, 'version changed'):
                self.correct({'year': 2024})
        self.assertEqual(self.bib.read(self.document)['metadata']['title'], 'Concurrent update')
        self.assertEqual(len(self.bib.history(self.document)), 2)
        with self.assertRaisesRegex(ValueError, 'version changed'):
            self.correct({'year': 2024})

    def test_cli_and_wrong_pdf_provenance(self):
        changes = self.root / 'changes.json'
        changes.write_text(json.dumps({'title': 'CLI corrected title', 'year': 2023}), encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = main(['--library', str(self.library.root), 'metadata-correct', self.document,
                          str(changes), '--expected-run', str(self.base), '--reviewer', 'Researcher', '--note', 'PDF checked'])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue())['metadata']['year'], 2023)
        with self.library.connect() as db:
            xml = db.execute('SELECT tei_xml FROM bibliography_runs WHERE id=?', (self.bib.read(self.document)['id'],)).fetchone()[0]
        other = self.root / 'other.pdf'
        fixture_pdf(other, ['Different PDF'])
        other_id = import_pdf(self.library, other)['id']
        with self.assertRaisesRegex(ValueError, 'another PDF'):
            self.bib.ingest(other_id, xml, 'supplied_tei')
        self.assertIsNone(self.bib.read(other_id))

    def test_metadata_change_invalidates_prior_citation_review(self):
        from academic_knowledge.bibliometrics import CitationNetwork
        pdf = self.root / 'target.pdf'
        fixture_pdf(pdf, ['Target text'])
        target = import_pdf(self.library, pdf)['id']
        run = self.bib.ingest(target, tei('Reference', '10.1234/target'), 'local_grobid')['run_id']
        network = CitationNetwork(self.library)
        network.review(self.document, 'b0', 'accept', 'Synthetic check', target,
                       expected_source_run=self.base, expected_target_run=run)
        self.bib.correct_metadata(target, {'year': 2024}, expected_run_id=run,
                                  reviewer='Researcher', note='Publication year checked')
        link = next(r for r in network.links() if r['source_document_id'] == self.document)
        self.assertEqual(link['effective_status'], 'stale_review')

    def test_semantic_titles_and_web_provenance_without_reindexing(self):
        from academic_knowledge.bibliometrics import CitationNetwork
        from academic_knowledge.projects import Projects
        from academic_knowledge.semantic import SemanticIndex
        from academic_knowledge.web import WebApp
        from test_semantic import FakeEncoder
        index = SemanticIndex(self.library, FakeEncoder())
        list(index.index())
        with self.library.connect() as db:
            before = [tuple(r) for r in db.execute('SELECT * FROM semantic_chunks ORDER BY page_id,start_char')]
        self.bib.correct_metadata(self.document, {'title': 'Curated title'}, expected_run_id=self.base,
            reviewer='<script>actor</script>', note='Checked <img src=x>')
        for hybrid in (False, True):
            self.assertEqual(index.search('capital', 10, hybrid)['results'][0]['title'], 'Curated title')
        with self.library.connect() as db:
            self.assertEqual([tuple(r) for r in db.execute('SELECT * FROM semantic_chunks ORDER BY page_id,start_char')], before)
        app = WebApp(self.library, self.bib, CitationNetwork(self.library), import_pdf, projects=Projects(self.library))
        self.assertIn('Curated title', app.library_view())
        body = app.document_view(self.document, 1, tab='details')
        self.assertIn('Corrección bibliográfica documentada', body)
        self.assertIn('&lt;script&gt;actor&lt;/script&gt;', body)
        self.assertNotIn('<img src=x>', body)

    def test_explicit_author_clear_does_not_restore_title_statement_authors(self):
        xml = self.xml.replace(b'<fileDesc>', b'<fileDesc><titleStmt><title>Fallback</title><author><persName><forename>Old</forename><surname>Author</surname></persName></author></titleStmt>')
        self.base = self.bib.ingest(self.document, xml, 'supplied_tei')['run_id']
        result = self.correct({'authors': []})
        self.assertEqual(result['metadata']['authors'], [])
        with self.library.connect() as db:
            corrected = db.execute('SELECT tei_xml FROM bibliography_runs WHERE id=?', (result['run_id'],)).fetchone()[0]
        self.assertNotIn(b'Old', corrected)


if __name__ == '__main__':
    unittest.main()
