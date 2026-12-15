"""Integration smoke tests for the real local library and web adapters."""

import tempfile
import unittest
from pathlib import Path

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library
from academic_knowledge.web import WebApp
from test_bibliography import tei, work
from test_library import fixture_pdf


class WebIntegrationTests(unittest.TestCase):
    def test_import_search_reader_and_review_with_real_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            library = Library(root / "library")
            bibliography = Bibliography(library)
            network = CitationNetwork(library)
            app = WebApp(library, bibliography, network, import_pdf)
            source, target = root / "upload.pdf", root / "target.pdf"
            fixture_pdf(source, ["Capital social en el deporte"])
            fixture_pdf(target, ["Identidad colectiva"])
            a = import_pdf(library, source, source_name="articulo.pdf")
            b = import_pdf(library, target)
            self.assertEqual(a["source_name"], "articulo.pdf")
            self.assertEqual(import_pdf(library, source)["status"], "duplicate")
            self.assertIn("Capital", app.search_view("capital", "text"))
            self.assertIn("Capital social en el deporte", app.document_view(a["id"], 1))
            self.assertIn("2", app.library_view())
            arun = bibliography.ingest(a["id"], tei("A", "10.1234/a", references=work("B", "10.1234/b", ref_id="b0")), "supplied_tei")["run_id"]
            brun = bibliography.ingest(b["id"], tei("B", "10.1234/b"), "supplied_tei")["run_id"]
            self.assertIn("DOI coincidente", app.document_view(a["id"], 1, tab='references'))
            self.assertEqual(len(bibliography.active_documents()), 2)
            with self.assertRaises(ValueError):
                network.review(a["id"], "b0", "accept", "stale", b["id"], expected_source_run=arun + 100, expected_target_run=brun)
            updated = bibliography.ingest(b["id"], tei("B revised", "10.1234/b"), "supplied_tei")["run_id"]
            with self.assertRaises(ValueError):
                network.review(a["id"], "b0", "accept", "stale", b["id"], expected_source_run=arun, expected_target_run=brun)
            self.assertEqual(network.history(a["id"]), [])
            network.review(a["id"], "b0", "accept", "checked", b["id"], expected_source_run=arun, expected_target_run=updated)
            self.assertIn("Revisada", app.document_view(a["id"], 1, tab='references'))
            self.assertEqual(len(network.graph()["citation_edges"]), 1)
            self.assertIn("Red de citas", app.graph_view(False, False))


if __name__ == "__main__":
    unittest.main()
