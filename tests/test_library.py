import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject, DictionaryObject, NameObject,
)

from academic_knowledge.cli import main
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library


def fixture_pdf(path, texts):
    """Synthetic documents only; no copyrighted articles in the test suite."""
    writer = PdfWriter()
    writer.add_metadata({"/Title": "Synthetic sociology", "/Author": "Test Author"})
    for text in texts:
        page = writer.add_blank_page(width=612, height=792)
        if text:
            font = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
                NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            })
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
            })
            stream = DecodedStreamObject()
            stream.set_data(b"BT /F1 12 Tf 40 700 Td (" + text.encode("cp1252") + b") Tj ET")
            page[NameObject("/Contents")] = writer._add_object(stream)
    with path.open("wb") as handle:
        writer.write(handle)


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.library = Library(self.root / "library")
        self.pdf = self.root / "article.pdf"
        fixture_pdf(self.pdf, ["Sociología del deporte", "Desigualdad y capital social"])

    def test_import_metadata_and_original(self):
        result = import_pdf(self.library, self.pdf)
        self.assertEqual(result["status"], "imported")
        self.assertEqual(result["title"], "Synthetic sociology")
        self.assertEqual(result["page_count"], 2)
        self.assertEqual(self.library.pdf_path(result["id"]).read_bytes(), self.pdf.read_bytes())

    def test_exact_duplicate_under_new_filename(self):
        first = import_pdf(self.library, self.pdf)
        copy = self.root / "copy.pdf"
        copy.write_bytes(self.pdf.read_bytes())
        second = import_pdf(self.library, copy)
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(self.library.documents()), 1)
        self.assertEqual(len(self.library.search("capital")), 1)

    def test_page_search_and_accent_insensitive_query(self):
        result = import_pdf(self.library, self.pdf)
        self.assertEqual(self.library.search("sociologia")[0]["page_number"], 1)
        hit = self.library.search("capital social")[0]
        self.assertEqual(hit["document_id"], result["id"])
        self.assertEqual(hit["page_number"], 2)
        self.assertIn("capital social", self.library.page(result["id"], 2)["text"])
        self.assertEqual(self.library.search('"*'), [])
        self.assertEqual(self.library.search("inexistente"), [])
        self.assertIsNone(self.library.page(result["id"], 3))

    def test_no_text_is_not_claimed_as_extracted(self):
        blank = self.root / "blank.pdf"
        fixture_pdf(blank, [""])
        result = import_pdf(self.library, blank)
        self.assertEqual(result["status"], "no_text")
        self.assertEqual(result["text_pages"], 0)

    def test_batch_continues_after_corrupt_document(self):
        bad = self.root / "bad.pdf"
        bad.write_bytes(b"not a PDF")
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = main(["--library", str(self.library.root), "import", str(bad), str(self.pdf)])
        self.assertEqual(status, 1)
        self.assertIn('"status": "error"', output.getvalue())
        self.assertIn('"status": "imported"', output.getvalue())
        self.assertEqual(len(self.library.documents()), 1)

    def test_index_persists_after_reopening(self):
        import_pdf(self.library, self.pdf)
        reopened = Library(self.library.root)
        self.assertEqual(len(reopened.search("desigualdad")), 1)


if __name__ == "__main__":
    unittest.main()
