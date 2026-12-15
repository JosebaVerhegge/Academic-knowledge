"""Curation through HTTP with real SQLite, version history and source preservation."""

import http.client
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library
from academic_knowledge.web import LocalServer, WebApp
from test_bibliography import tei, work
from test_library import fixture_pdf


class MetadataWebTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.library = Library(root / 'library')
        pdf = root / 'article.pdf'
        fixture_pdf(pdf, ['Capital social'])
        self.doc = import_pdf(self.library, pdf)['id']
        self.bib = Bibliography(self.library)
        self.base = self.bib.ingest(self.doc, tei('Original title', references=work('Reference', ref_id='b0')), 'supplied_tei')['run_id']
        self.app = WebApp(self.library, self.bib, CitationNetwork(self.library), import_pdf)
        self.server = LocalServer(self.app, 0)
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        def close():
            self.server.shutdown()
            self.server.server_close()
            thread.join()
        self.addCleanup(close)

    def request(self, method, path, form=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        headers = {'Origin': self.server.origin}
        body = None
        if form is not None:
            body = urlencode(form).encode('utf-8')
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        result = response.status, dict(response.getheaders()), response.read().decode('utf-8')
        conn.close()
        return result

    def form(self, **updates):
        return dict(csrf=self.app.token, document=self.doc, source_run=self.base,
                    update_year='1', year='2023', reviewer='Investigador', note='PDF página 1', **updates)

    def test_selected_fields_history_and_originals(self):
        before = self.bib.read(self.doc)
        original = self.library.pdf_path(self.doc).read_bytes()
        status, _, page = self.request('GET', '/document?id=' + self.doc)
        self.assertEqual(status, 200)
        self.assertIn('/metadata?id=', page)
        status, _, page = self.request('GET', '/metadata?id=' + self.doc)
        self.assertEqual(status, 200)
        self.assertIn('Original title', page)
        form = self.form(title='Unselected title must be ignored', update_authors='1',
                         authors='Ana María | Pérez García\n | Universidad',
                         update_doi='1', doi='https://doi.org/10.1234/NEW')
        status, headers, _ = self.request('POST', '/metadata-correct', form)
        self.assertEqual(status, 303)
        self.assertEqual(headers['Location'], '/metadata?id=' + self.doc)
        current = self.bib.read(self.doc)
        self.assertEqual(current['metadata']['title'], 'Original title')
        self.assertEqual(current['metadata']['year'], 2023)
        self.assertEqual(current['metadata']['doi'], '10.1234/new')
        self.assertEqual(current['metadata']['authors'][0]['family'], 'Pérez García')
        self.assertEqual(current['references'], before['references'])
        self.assertEqual(self.bib.read(self.doc, self.base), before)
        self.assertEqual(self.library.pdf_path(self.doc).read_bytes(), original)
        status, _, page = self.request('GET', headers['Location'] + '&history=1')
        self.assertEqual(status, 200)
        self.assertIn('Investigador', page)
        self.assertIn('PDF página 1', page)
        self.assertIn('Anterior', page)

    def test_rejects_stale_invalid_and_unauthenticated_writes(self):
        form = self.form()
        for update, expected in [({'csrf': 'wrong'}, 403),
                                 ({'year': 'invalid'}, 400),
                                 ({'update_year': ''}, 400),
                                 ({'update_authors': '1', 'authors': 'Missing separator'}, 400),
                                 ({'reviewer': ''}, 400)]:
            with self.subTest(update=update):
                self.assertEqual(self.request('POST', '/metadata-correct', {**form, **update})[0], expected)
                self.assertEqual(self.bib.read(self.doc)['id'], self.base)
        self.assertEqual(self.request('POST', '/metadata-correct', form)[0], 303)
        self.assertEqual(self.request('POST', '/metadata-correct', form)[0], 400)
        self.assertEqual(len(self.bib.history(self.doc)), 2)

    def test_history_escapes_user_text_and_explicit_clear(self):
        self.assertEqual(self.request('POST', '/metadata-correct', self.form())[0], 303)
        form = self.form()
        form.update(source_run=self.bib.read(self.doc)['id'], year='',
                    reviewer='<script>alert(1)</script>', note='<b>PDF</b>')
        self.assertEqual(self.request('POST', '/metadata-correct', form)[0], 303)
        self.assertIsNone(self.bib.read(self.doc)['metadata']['year'])
        status, _, page = self.request('GET', '/metadata?id=' + self.doc + '&history=1')
        self.assertEqual(status, 200)
        self.assertIn('&lt;script&gt;', page)
        self.assertNotIn('<script>', page)


if __name__ == '__main__':
    unittest.main()
