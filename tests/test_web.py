"""HTTP contract tests; no external services or real corpus required."""

import hashlib
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from academic_knowledge.web import LocalServer, WebApp


class WebTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        buf = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(buf)
        self.pdf = buf.getvalue()
        self.doc = hashlib.sha256(self.pdf).hexdigest()
        self.original = self.root / (self.doc + '.pdf')
        self.original.write_bytes(self.pdf)
        self.record = {"id": self.doc, "title": "<script>alert(1)</script>", "author_text": "Autor", "page_count": 1, "text_pages": 1}
        self.library = Mock()
        # This isolated HTTP fixture has no SQLite; quality/history is exercised
        # separately with a real library in test_research_workflows.
        history = patch('academic_knowledge.text_quality.TextQuality.history', return_value=[])
        history.start()
        self.addCleanup(history.stop)
        corpora = patch('academic_knowledge.library_web.list_corpora', return_value=[])
        corpora.start()
        self.addCleanup(corpora.stop)
        self.library.documents.return_value = [self.record]
        self.library.get.side_effect = lambda doc: self.record if doc == self.doc else None
        self.library.page.side_effect = lambda doc, page: {"text": "Capital social <b>literal</b>"} if doc == self.doc and page == 1 else None
        self.library.pdf_path.return_value = self.original
        self.library.search.return_value = [{"document_id": self.doc, "title": self.record["title"], "page_number": 1, "snippet": "[Capital] social"}]
        self.bib = Mock()
        self.bib.read.return_value = None
        self.bib.active_documents.return_value = []
        self.network = Mock()
        self.network.links.return_value = []
        self.network.history.return_value = []
        self.network.graph.return_value = {"coverage": {"documents": 1, "enriched": 0, "references": 0, "reference_statuses": {}}, "nodes": [{"document_id": self.doc, "title": self.record["title"], "incoming": 0, "outgoing": 0}], "citation_edges": [], "cocitation": [], "bibliographic_coupling": [], "publications_by_year": [{"year": None, "documents": 1}]}
        self.importer = Mock(return_value={"id": self.doc, "status": "imported"})
        self.app = WebApp(self.library, self.bib, self.network, self.importer)
        self.server = LocalServer(self.app, 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers or {})
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def test_library_search_reader_escape_untrusted_text(self):
        for path in ("/", "/search?q=capital+social", "/document?id="+self.doc):
            status, headers, body = self.request("GET", path)
            self.assertEqual(status, 200)
            self.assertNotIn(b"<script>alert", body)
            self.assertIn(b"&lt;script&gt;", body)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(headers["X-Frame-Options"], "DENY")
            self.assertEqual(headers["Referrer-Policy"], "same-origin")
        self.library.search.assert_called_once_with("capital social", 50)
        self.assertIn(b"&lt;b&gt;literal&lt;/b&gt;", body)

    def test_pdf_integrity_and_invalid_routes(self):
        status, headers, body = self.request("GET", "/pdf?id="+self.doc)
        self.assertEqual((status, headers["Content-Type"], body), (200, "application/pdf", self.pdf))
        self.assertEqual(self.request("GET", "/pdf?id=../secret")[0], 400)
        self.assertEqual(self.request("GET", "/document?id="+self.doc+"&page=2")[0], 404)
        self.assertEqual(self.request("GET", "/missing")[0], 404)
        self.original.write_bytes(self.pdf + b"tampered")
        self.assertEqual(self.request("GET", "/pdf?id="+self.doc)[0], 400)

    def test_loopback_and_csrf(self):
        self.assertEqual(self.request("GET", "/", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.request("GET", "/", headers={"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.assertEqual(self.request("POST", "/review", urlencode({"csrf": self.app.token}), {"Content-Type": "application/x-www-form-urlencoded", "Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/review", "csrf=wrong", {"Content-Type": "application/x-www-form-urlencoded"})[0], 403)
        self.network.review.assert_not_called()

    def test_native_form_origin_is_allowed_but_null_origin_is_rejected(self):
        form = {"csrf": self.app.token, "document": self.doc, "reference": "b0",
                "decision": "accept", "note": "Checked", "source_run": "8",
                "target": "b" * 64 + ":3"}
        for origin in ("null", "http://evil.example"):
            with self.subTest(origin=origin):
                status, _, _ = self.request("POST", "/review", urlencode(form), {
                    "Content-Type": "application/x-www-form-urlencoded", "Origin": origin})
                self.assertEqual(status, 403)
        self.network.review.assert_not_called()
        status, _, _ = self.request("POST", "/review", urlencode(form), {
            "Content-Type": "application/x-www-form-urlencoded", "Origin": self.server.origin,
            "Sec-Fetch-Site": "same-origin"})
        self.assertEqual(status, 303)
        self.network.review.assert_called_once()

    def test_review_uses_exact_versions_and_redirect(self):
        form = {"csrf": self.app.token, "document": self.doc, "reference": "b0", "decision": "accept", "note": "Revisado", "source_run": "8", "target": "b"*64+":3"}
        status, headers, _ = self.request("POST", "/review", urlencode(form), {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/document?id="+self.doc+"&tab=references")
        self.network.review.assert_called_once_with(self.doc, "b0", "accept", "Revisado", "b"*64, expected_source_run=8, expected_target_run=3)

    def test_multipart_pdf_import_preserves_bytes_and_filename(self):
        def upload(data, token, filename="article.pdf"):
            boundary = b"ak-test-boundary"
            body = b"--"+boundary+b'\r\nContent-Disposition: form-data; name="csrf"\r\n\r\n'+token.encode()+b"\r\n--"+boundary+b'\r\nContent-Disposition: form-data; name="pdf"; filename="'+filename.encode()+b'"\r\nContent-Type: application/pdf\r\n\r\n'+data+b"\r\n--"+boundary+b"--\r\n"
            return self.request("POST", "/import", body, {"Content-Type": "multipart/form-data; boundary="+boundary.decode()})
        def importer(library, source, source_name):
            self.assertEqual(source.read_bytes(), self.pdf)
            self.assertEqual(source.name, "article.pdf")
            self.assertEqual(source_name, "research.pdf")
            return {"id": self.doc, "status": "imported"}
        self.importer.side_effect = importer
        self.assertEqual(upload(self.pdf, "wrong")[0], 403)
        self.assertEqual(upload(b"html", self.app.token)[0], 400)
        status, headers, _ = upload(self.pdf, self.app.token, "../research.pdf")
        self.assertEqual(status, 303)
        self.assertIn("imported=imported", headers["Location"])
        self.assertEqual(self.importer.call_count, 1)

    def test_graph_export_and_disabled_semantic(self):
        self.assertEqual(self.request("GET", "/search?q=capital&mode=hybrid")[0], 400)
        self.assertIn(b"Red de citas", self.request("GET", "/explore")[2])
        self.assertIn(b"Conceptos y evidencias", self.request("GET", "/analyze")[2])
        status, headers, body = self.request("GET", "/graph.json?doi=1")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["coverage"]["documents"], 1)
        self.network.graph.assert_called_with(True)

    def test_reference_view_with_context_and_form(self):
        self.bib.read.return_value = {"id": 8, "source": "supplied_tei", "metadata": {"title": "Article", "authors": [{"name": "Ana"}], "year": 2020}, "references": [{"ref_id": "b0", "title": "Ref", "doi": "10.1234/abc"}], "citation_mentions": [{"reference_ids": ["b0"], "context": "Texto [1]", "pdf_pages_reported": [1]}]}
        self.bib.active_documents.return_value = [{"document_id": "b"*64, "run_id": 3, "title": "Destino"}]
        self.network.links.return_value = [{"source_document_id": self.doc, "source_run_id": 8, "ref_id": "b0", "effective_status": "candidate", "target_document_ids": ["b"*64], "human_verified": False}]
        status, _, body = self.request("GET", "/document?id="+self.doc+"&tab=references")
        self.assertEqual(status, 200)
        for fragment in (b"Texto [1]", b"Destino", b"Candidata", b'name="source_run" value="8"'):
            self.assertIn(fragment, body)


if __name__ == "__main__":
    unittest.main()
