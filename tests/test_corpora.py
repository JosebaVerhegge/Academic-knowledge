import contextlib
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from academic_knowledge.cli import main
from academic_knowledge.corpora import apply_corpus, read_corpus
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library
from test_library import fixture_pdf


class CorpusTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.library = Library(self.root / "library")
        self.first = self.import_document("first.pdf", "Educacion y formacion en academias")
        self.second = self.import_document("second.pdf", "Educacion y formacion en clubes")
        self.outside = self.import_document("outside.pdf", "Educacion fuera del corpus")

    def import_document(self, name, content):
        path = self.root / name
        fixture_pdf(path, [content])
        return import_pdf(self.library, path)["id"]

    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = main(["--library", str(self.library.root), *args])
        return status, json.loads(output.getvalue())

    def manifest(self, *publications, catalog="fixture"):
        return {"catalog": catalog, "publications": list(publications)}

    def test_confirmed_batch_counts_works_once_and_reuses_them_across_corpora(self):
        manifest = self.manifest(
            {"external_id": "P-1", "title": "Educación en el deporte", "year": 2022,
             "doi": "https://doi.org/10.1234/ED", "documents": [self.first, self.second, self.first]},
            {"external_id": "P-2", "title": "Publicación sin PDF"},
        )
        path = self.root / "decisions.json"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        status, result = self.run_cli("corpus-apply", "piloto", str(path))
        self.assertEqual(status, 0)
        self.assertEqual(result["summary"], {"publications": 2, "with_documents": 1,
                                            "without_documents": 1, "documents": 2})
        self.assertEqual(self.run_cli("corpus-apply", "piloto", str(path)), (0, result))
        overlap = apply_corpus(self.library, "otra colección", self.manifest(
            {"external_id": "REF-9", "title": "Educacion en el deporte", "doi": "10.1234/ed"},
            catalog="second-source",
        ))
        self.assertEqual(overlap["summary"]["publications"], 1)
        self.assertEqual(overlap["publications"][0]["id"], result["publications"][0]["id"])
        self.assertEqual(overlap["publications"][0]["catalog_ids"], [
            {"catalog": "fixture", "id": "P-1"}, {"catalog": "second-source", "id": "REF-9"},
        ])
        self.assertEqual(overlap["summary"]["documents"], 2)

    def test_filters_by_publication_year_and_never_searches_outside_corpus(self):
        apply_corpus(self.library, "educación", self.manifest(
            {"external_id": "early", "title": "Primera obra", "year": 2022, "documents": [self.first]},
            {"external_id": "later", "title": "Obra posterior", "year": 2024, "documents": [self.second]},
            {"external_id": "unknown", "title": "Año desconocido"},
        ))
        with self.library.connect() as db:
            db.execute("UPDATE documents SET imported_at = '2024-01-01' WHERE id = ?", (self.first,))
        self.assertEqual(self.run_cli("corpus-show", "educación", "--year-from", "2000", "--year-to", "2022")[1]
                         ["summary"]["publications"], 1)
        status, results = self.run_cli("search", "educacion", "--corpus", "educación", "--year-to", "2022")
        self.assertEqual(status, 0)
        self.assertEqual([hit["document_id"] for hit in results], [self.first])
        self.assertEqual(self.run_cli("search", "educacion", "--corpus", "educación", "--year-to", "2000"), (0, []))
        self.assertEqual(self.run_cli("search", "educacion", "--corpus", "ausente")[0], 1)
        self.assertEqual(self.run_cli("search", "educacion", "--year-to", "2000")[0], 1)
        self.assertEqual(self.run_cli("corpus-show", "educación", "--year-from", "2024", "--year-to", "2022")[0], 1)
        with patch("academic_knowledge.cli.semantic_index") as index:
            index.return_value.search.return_value = {"mode": "hybrid", "results": []}
            self.run_cli("search", "educacion", "--corpus", "educación", "--year-to", "2022", "--mode", "hybrid")
            index.return_value.search.assert_called_once_with("educacion", 20, True, document_ids=[self.first])

    def test_rejects_conflicting_identifications_and_rolls_back_whole_batch(self):
        before = apply_corpus(self.library, "piloto", self.manifest(
            {"external_id": "existing", "title": "Obra existente", "doi": "10.1234/one", "documents": [self.first]},
            {"external_id": "another", "title": "Otra obra", "doi": "10.1234/two"},
        ))
        with self.assertRaisesRegex(ValueError, "ya pertenece"):
            apply_corpus(self.library, "conflictivo", self.manifest(
                {"external_id": "new-1", "title": "Primera incorporación", "documents": [self.second]},
                {"external_id": "new-2", "title": "Segunda incorporación", "documents": [self.first]},
            ))
        with self.assertRaisesRegex(ValueError, "distintas"):
            apply_corpus(self.library, "piloto", self.manifest(
                {"external_id": "existing", "title": "Otra obra", "doi": "10.1234/two"},
            ))
        with self.assertRaisesRegex(ValueError, "no está importado"):
            apply_corpus(self.library, "piloto", self.manifest(
                {"external_id": "unknown", "title": "Archivo desconocido", "documents": ["f" * 64]},
            ))
        self.assertEqual(read_corpus(self.library, "piloto"), before)
        with self.assertRaisesRegex(ValueError, "Corpus desconocido"):
            read_corpus(self.library, "conflictivo")
        with self.library.connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM publications").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM publication_documents").fetchone()[0], 1)

    def test_concurrent_batches_cannot_assign_one_file_to_two_works(self):
        start = Barrier(2, timeout=5)

        def claim(external_id):
            start.wait()
            try:
                apply_corpus(self.library, "piloto", self.manifest(
                    {"external_id": external_id, "title": external_id, "documents": [self.first]},
                ))
            except ValueError as exc:
                self.assertIn("ya pertenece a otra publicación", str(exc))
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(claim, ["Obra-1", "Obra-2"])), [False, True])
        self.assertEqual(read_corpus(self.library, "piloto")["summary"],
                         {"publications": 1, "with_documents": 1, "without_documents": 0, "documents": 1})
