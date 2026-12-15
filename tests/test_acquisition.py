"""Corpus acquisition checks without network requests or real research papers."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evaluation.pilot.acquire import assess, acquire
from test_library import fixture_pdf


class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.article = {'id': 'example', 'title': 'Social inclusion through sport', 'doi': '10.1234/abc',
                        'year': 2023, 'authors': [{'family': 'Researcher'}], 'pdf_urls': []}

    def test_identity_checks_distinguish_doi_and_title_only(self):
        pdf = self.root / 'article.pdf'
        fixture_pdf(pdf, ['Social inclusion through sport. Researcher Li 2023. 10.1234/abc'])
        report = assess(pdf.read_bytes(), {**self.article, 'authors': [{'family': 'Researcher'}, {'family': 'Li'}]})
        self.assertEqual(report['identity_check'], 'doi_and_title')
        self.assertEqual(report['author_families_found'], 2)
        self.assertFalse(report['human_reviewed'])
        fixture_pdf(pdf, ['Social inclusion through sport. Researcher 2023.'])
        self.assertEqual(assess(pdf.read_bytes(), self.article)['identity_check'], 'title_only_pending_human_check')

    def test_mismatched_and_incomplete_documents_are_rejected(self):
        pdf = self.root / 'article.pdf'
        fixture_pdf(pdf, ['Unrelated clinical material'])
        with self.assertRaisesRegex(ValueError, 'identity not established'):
            assess(pdf.read_bytes(), self.article)
        with self.assertRaisesRegex(ValueError, 'complete PDF'):
            assess(b'<html>Access denied</html>', self.article)

    def test_existing_files_are_verified_and_never_overwritten(self):
        target = self.root / 'example.pdf'
        fixture_pdf(target, ['Social inclusion through sport 10.1234/abc'])
        original = target.read_bytes()
        with patch('evaluation.pilot.acquire.urlopen', side_effect=AssertionError('No network needed')):
            self.assertEqual(acquire(self.article, self.root)['status'], 'existing')
        self.assertEqual(target.read_bytes(), original)
        target.write_bytes(b'Broken original')
        with self.assertRaises(ValueError):
            acquire(self.article, self.root)
        self.assertEqual(target.read_bytes(), b'Broken original')

    def test_paths_and_nonpublisher_urls_are_rejected_before_fetching(self):
        with self.assertRaisesRegex(ValueError, 'identifier'):
            acquire({**self.article, 'id': '../escape'}, self.root)
        with patch('evaluation.pilot.acquire.urlopen', side_effect=AssertionError('Must not fetch')):
            result = acquire({**self.article, 'pdf_urls': ['https://unapproved.example/paper.pdf']}, self.root)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse((self.root / 'example.pdf').exists())


if __name__ == '__main__':
    unittest.main()
