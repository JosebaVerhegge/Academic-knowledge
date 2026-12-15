import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.batch import bibliography_status, enrich_pending
from academic_knowledge.bibliography import Bibliography, SCHEMA as BIBLIOGRAPHY_SCHEMA
from academic_knowledge.cli import main
from academic_knowledge.evaluation import evaluate
from academic_knowledge.semantic import LocalE5, SemanticIndex, passages
from academic_knowledge.store import Library, SCHEMA, SCHEMA_VERSION


class FakeEncoder:
    """Deterministic fixture; never a measurement of semantic model quality."""
    key = "fake/v1"
    dimension = 3

    def fits(self, text, kind="passage"):
        return len(text) <= 120

    def encode(self, texts, kind):
        vectors = []
        for text in texts:
            text = text.casefold()
            if any(word in text for word in ("identidad", "identity", "identité")):
                vectors.append([1, 0, 0])
            elif "capital" in text:
                vectors.append([0, 1, 0])
            else:
                vectors.append([0, 0, 1])
        return vectors


def tei(title):
    return f'<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>{title}</title></titleStmt></fileDesc></teiHeader></TEI>'.encode()


class SemanticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root / "library")
        self.a = self.add_document("a", ["Identidad colectiva en el fútbol", ""])
        self.b = self.add_document("b", ["Capital social en el deporte"])
        self.c = self.add_document("c", ["Identity and belonging"])
        self.encoder = FakeEncoder()
        self.index = SemanticIndex(self.library, self.encoder)

    def add_document(self, char, pages):
        doc = char*64
        self.library.save({"id": doc, "source_name": f"{char}.pdf", "title": char,
                           "author_text": "", "page_count": len(pages),
                           "text_pages": sum(bool(p.strip()) for p in pages), "extractor": "synthetic"}, pages)
        return doc

    def test_exact_offsets_and_token_budget(self):
        text = ("Identidad colectiva, fútbol y capital social. "*100) + "final"
        spans = list(passages(text, self.encoder.fits))
        covered = set()
        for a, b in spans:
            self.assertTrue(self.encoder.fits(text[a:b]))
            covered.update(range(a, b))
        self.assertTrue(all(i in covered for i, char in enumerate(text) if not char.isspace()))
        self.assertEqual(spans[-1][1], len(text))

    def test_incremental_search_and_hybrid(self):
        with self.assertRaises(ValueError):
            self.index.search("identity")
        self.assertEqual(len(list(self.index.index(limit=1))), 1)
        self.assertEqual(self.index.coverage()["indexed_pages"], 1)
        self.assertEqual(len(list(self.index.index())), 3)
        self.assertEqual(list(self.index.index()), [])
        hits = self.index.search("identity")["results"]
        self.assertEqual({h["document_id"] for h in hits[:2]}, {self.a, self.c})
        self.assertEqual(len(hits), 3)  # blank page has no vector
        for hit in hits:
            text = self.library.page(hit["document_id"], hit["page_number"])["text"]
            self.assertEqual(hit["passage"], text[hit["start_char"]:hit["end_char"]])
        hybrid = self.index.search("identidad", hybrid=True)["results"]
        self.assertEqual(hybrid[0]["document_id"], self.a)
        self.assertEqual(hybrid[0]["lexical_rank"], 1)
        self.assertEqual(hybrid[0]["semantic_rank"], 1)
        self.assertEqual(hybrid[0]["rrf_score"], 2/61)

    def test_bad_vector_retry_and_blank_pages(self):
        with patch.object(self.encoder, "encode", return_value=[[float("nan"), 0, 0]]):
            first = list(self.index.index())
        self.assertEqual(sum(r["status"] == "error" for r in first), 3)
        self.assertEqual(self.index.coverage()["indexed_pages"], 1)
        self.assertEqual(len(list(self.index.index())), 3)
        self.assertEqual(self.index.coverage()["indexed_pages"], 4)

    def test_models_are_separate_and_changed_pages_invalidated(self):
        list(self.index.index())
        second = FakeEncoder()
        second.key = "fake/v2"
        other = SemanticIndex(self.library, second)
        self.assertEqual(other.coverage()["indexed_pages"], 0)
        list(other.index())
        with self.library.connect() as db:
            db.execute("UPDATE pages SET text=? WHERE document_id=? AND page_number=1", ("Nuevo texto", self.a))
        self.assertEqual(self.index.coverage()["indexed_pages"], 3)
        self.assertEqual(other.coverage()["indexed_pages"], 3)
        self.assertEqual(len(list(self.index.index())), 1)
        self.assertEqual(other.coverage()["indexed_pages"], 3)

    def test_related_is_similarity_only(self):
        list(self.index.index())
        related = self.index.related(self.a)
        self.assertEqual(related["relation"], "semantic_similarity_only")
        self.assertEqual(related["results"][0]["document_id"], self.c)
        self.assertNotIn(self.a, [x["document_id"] for x in related["results"]])

    def test_resume_bibliography_and_skip_completed(self):
        Bibliography(self.library).ingest(self.a, tei("A"), "supplied_tei")
        with patch("academic_knowledge.batch.extract_local", side_effect=[RuntimeError("fixture failure"), tei("C")]):
            results = list(enrich_pending(self.library))
        self.assertEqual([x["status"] for x in results], ["error", "enriched"])
        self.assertEqual(bibliography_status(self.library), {"documents": 3, "enriched": 2, "pending": 1})
        with patch("academic_knowledge.batch.extract_local", return_value=tei("B")) as extractor:
            self.assertEqual(len(list(enrich_pending(self.library))), 1)
            self.assertEqual(extractor.call_args.args[1], self.b)
            self.assertEqual(list(enrich_pending(self.library)), [])
        self.assertEqual(bibliography_status(self.library)["pending"], 0)
        self.assertEqual(Bibliography(self.library).read(self.a)["source"], "supplied_tei")

    def test_retrieval_evaluation(self):
        questions = [{"query": "identity", "relevant_pages": [{"document_id": self.a, "page_number": 1}, {"document_id": self.c, "page_number": 1}]}]
        lexical = evaluate(self.library, questions, self.library.search, 10)
        self.assertEqual(lexical["mean_labelled_recall"], 0.5)
        list(self.index.index())
        report = evaluate(self.library, questions, lambda q, k: self.index.search(q, k)["results"], 10)
        self.assertEqual(report["hit_rate"], 1.0)
        self.assertEqual(report["mean_reciprocal_rank"], 1.0)
        self.assertEqual(report["mean_labelled_recall"], 1.0)
        questions[0]["relevant_pages"][0]["page_number"] = 999
        with self.assertRaises(ValueError):
            evaluate(self.library, questions, self.library.search)

    def test_v2_migration_and_cli_text_without_model(self):
        root = self.root / "v2"
        root.mkdir()
        db = sqlite3.connect(root / "library.sqlite3")
        try:
            db.executescript(SCHEMA + BIBLIOGRAPHY_SCHEMA + "PRAGMA user_version=2;")
            db.execute("INSERT INTO documents(id,source_name,title,author_text,page_count,text_pages,extractor) VALUES (?,?,?,?,?,?,?)", (self.a, "a.pdf", "A", "", 1, 1, "legacy"))
            db.execute("INSERT INTO pages(document_id,page_number,text) VALUES (?,?,?)", (self.a, 1, "identidad"))
            db.commit()
        finally:
            db.close()
        migrated = Library(root)
        self.assertEqual(migrated.search("identidad")[0]["document_id"], self.a)
        with migrated.connect() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            status = main(["--library", str(root), "search", "identidad"])
        self.assertEqual(status, 0)
        self.assertIn(self.a, output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["--library", str(root), "search", "identidad", "--mode", "hybrid"]), 1)

    def test_missing_local_model_is_rejected(self):
        with self.assertRaises(ValueError):
            LocalE5(self.root / "missing")


if __name__ == "__main__":
    unittest.main()
