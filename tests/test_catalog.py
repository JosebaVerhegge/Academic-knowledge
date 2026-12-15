import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.cli import main
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library, SCHEMA

try:
    from openpyxl import Workbook
except ImportError:
    Workbook = None


@unittest.skipIf(Workbook is None, "Install the catalog extra to test XLSX reconciliation")
class CatalogTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = self.root / "library"
        self.pdfs = self.root / "pdfs"
        self.pdfs.mkdir()

    def workbook(self, rows, sheet="Publicaciones"):
        workbook = Workbook()
        active = workbook.active
        active.title = sheet
        active.append(["Guía de vaciado"])
        active.append(["ID", "Título", "Año", "DOI", "Archivo asociado", "Notas"])
        for row in rows:
            active.append(row)
        target = self.root / "catalog.xlsx"
        workbook.save(target)
        workbook.close()
        return target

    def pdf(self, name, title, doi="", *, width=100):
        path = self.pdfs / name
        writer = PdfWriter()
        writer.add_blank_page(width=width, height=100)
        writer.add_metadata({"/Title": title, "/DOI": doi})
        writer.write(path)
        return path

    def run_cli(self, catalog, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = main(["--library", str(self.library), "catalog-diagnose", str(catalog), *args])
        return status, json.loads(output.getvalue())

    def test_inventory_and_repeated_cli_leave_sources_unchanged(self):
        catalog = self.workbook([
            ["P1", "Tema común", 2022, "https://doi.org/10.1234/EXAMPLE", "original.pdf"],
            ["P1", "Tema común", 2022, "10.1234/example"],
            [None],
            ["P2", "Sin archivo", 2023],
        ])
        original = self.pdf("original.pdf", "Tema común", "10.1234/example")
        copy = self.pdfs / "copia.pdf"
        copy.write_bytes(original.read_bytes())
        orphan = self.pdf("otro.pdf", "Otro documento")
        sources = {path: path.read_bytes() for path in (catalog, original, copy, orphan)}

        status, report = self.run_cli(catalog, "--pdf", str(self.pdfs))

        self.assertEqual(status, 0)
        self.assertEqual(report["catalog"]["header_row"], 2)
        self.assertEqual(report["summary"]["statuses"], {"doi_match": 2, "missing_pdf": 1})
        self.assertEqual(report["summary"]["distinct_dois"], 1)
        self.assertEqual(report["summary"]["unique_pdfs"], 2)
        self.assertEqual(report["summary"]["pdf_copies"], 3)
        self.assertEqual(report["summary"]["duplicate_pdf_groups"], 1)
        self.assertEqual(len(report["pdfs_without_catalog_signal"]), 1)
        self.assertEqual(report["duplicate_catalog_keys"], [
            {"field": "id", "value": "p1", "rows": [3, 4]},
            {"field": "doi", "value": "10.1234/example", "rows": [3, 4]},
        ])
        self.assertEqual(report["rows"][0]["original"]["D3"]["value"], "https://doi.org/10.1234/EXAMPLE")
        self.assertFalse(report["human_verified"])
        self.assertEqual(self.run_cli(catalog, "--pdf", str(self.pdfs)), (status, report))
        self.assertFalse(self.library.exists())
        self.assertEqual({path: path.read_bytes() for path in sources}, sources)

    def test_ambiguous_conflicting_and_unreadable_inputs(self):
        catalog = self.workbook([
            ["P1", "Mismo título", None, "10.1234/main"],
            ["P2", "Referencia conflictiva", None, "10.1234/right", "wrong.pdf"],
            ["P3", "=1+1", None, "inválido"],
            ["P4", "Título para Ortega"],
            ["P5", "#N/A"],
            ["P6", "Título con DOI", None, "10.1234/actual", "wrong.pdf"],
        ])
        self.pdf("one.pdf", "Mismo título", "10.1234/main")
        self.pdf("two.pdf", "Mismo título", "10.1234/main", width=101)
        self.pdf("wrong.pdf", "Referencia conflictiva", "10.1234/wrong")
        self.pdf("metadata.pdf", "Titulo para Ortega")
        self.pdf("reliable.pdf", "Título con DOI", "10.1234/actual")
        (self.pdfs / "error.pdf").write_bytes(b"not a PDF")

        status, report = self.run_cli(catalog, "--pdf", str(self.pdfs))

        self.assertEqual(status, 1)
        self.assertEqual([row["status"] for row in report["rows"]],
                         ["ambiguous", "conflict", "invalid", "candidate", "invalid", "conflict"])
        self.assertEqual(report["rows"][1]["candidates"][0]["conflicts"], ["doi"])
        self.assertIn("Fórmula en B5", report["rows"][2]["errors"])
        self.assertIn("Error de Excel en B7", report["rows"][4]["errors"])
        self.assertEqual(report["summary"]["file_errors"], 1)

    def test_empty_template_and_unchecked_catalog_are_explicit(self):
        status, report = self.run_cli(self.workbook([]))
        self.assertEqual(status, 0)
        self.assertEqual(report["summary"]["catalog_rows"], 0)
        self.assertFalse(report["inventory_checked"])
        status, report = self.run_cli(self.workbook([["P1", "Sin inventario"]]))
        self.assertEqual(status, 0)
        self.assertEqual(report["rows"][0]["status"], "not_checked")

    def test_uses_active_bibliography_and_does_not_change_existing_library(self):
        library = Library(self.library)
        path = self.pdf("article.pdf", "Etiqueta provisional", "10.1234/provisional")
        document = import_pdf(library, path)
        tei = b'''<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc>
          <titleStmt><title>Material validado</title></titleStmt><sourceDesc><biblStruct>
          <analytic><title>Material validado</title><idno type="DOI">10.1234/current</idno></analytic>
          <monogr><imprint><date when="2022"/></imprint></monogr>
          </biblStruct></sourceDesc></fileDesc></teiHeader></TEI>'''
        Bibliography(library).ingest(document["id"], tei, "supplied_tei")
        database_before = library.db_path.read_bytes()
        catalog = self.workbook([["P1", "Material validado", 2022, "10.1234/current"]])

        status, report = self.run_cli(catalog, "--with-library", "--pdf", str(path))

        self.assertEqual(status, 0)
        self.assertEqual(report["rows"][0]["status"], "doi_match")
        self.assertEqual(report["pdfs"][0]["bibliography_run"], 1)
        self.assertEqual(report["pdfs"][0]["dois"], ["10.1234/current"])
        self.assertEqual(library.db_path.read_bytes(), database_before)

    def test_old_library_is_not_migrated_and_missing_library_is_not_created(self):
        catalog = self.workbook([["P1", "Sin archivos"]])
        status, report = self.run_cli(catalog, "--with-library")
        self.assertEqual(status, 1)
        self.assertIn("No se pudo leer la biblioteca", report["error"])
        self.assertFalse(self.library.exists())
        self.library.mkdir()
        db_path = self.library / "library.sqlite3"
        with contextlib.closing(sqlite3.connect(db_path)) as db:
            db.executescript(SCHEMA + "PRAGMA user_version=1;")
        before = db_path.read_bytes()
        status, report = self.run_cli(catalog, "--with-library")
        self.assertEqual(status, 0)
        self.assertEqual(report["rows"][0]["status"], "missing_pdf")
        self.assertEqual(db_path.read_bytes(), before)
