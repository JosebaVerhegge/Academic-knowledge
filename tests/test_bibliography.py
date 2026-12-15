import hashlib
from contextlib import closing
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.bibliography import Bibliography, normalize_doi, parse_tei
from academic_knowledge.grobid import extract_local
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library, SCHEMA, SCHEMA_VERSION
from test_library import fixture_pdf


def work(title, doi="", year=2020, family="García", ref_id=""):
    attr = f' xml:id="{ref_id}"' if ref_id else ""
    identifier = f'<idno type="DOI">{doi}</idno>' if doi else ""
    return f'''<biblStruct{attr}><analytic><title>{title}</title><author><persName>
    <forename>Ana</forename><surname>{family}</surname></persName></author></analytic>
    <monogr><title>Journal</title><imprint><date when="{year}"/></imprint></monogr>{identifier}
    </biblStruct>'''


def tei(title="Source", doi="", references="", body="", year=2020, family="García"):
    return f'''<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc>
    <sourceDesc>{work(title, doi, year, family)}</sourceDesc></fileDesc></teiHeader>
    <text><body>{body}</body><back><div><listBibl>{references}</listBibl></div></back></text></TEI>'''.encode()


class BibliographyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root / "library")
        self.bib = Bibliography(self.library)
        self.source = self.document("Source")
        self.target = self.document("Target")

    def document(self, label):
        pdf = self.root / f"{label}.pdf"
        fixture_pdf(pdf, [label, "Second page"])
        return import_pdf(self.library, pdf)["id"]

    def add(self, doc, data):
        return self.bib.ingest(doc, data, "supplied_tei")

    def test_metadata_raw_reference_and_mention_provenance(self):
        ref = work("Capital social", "10.1234/ABC", ref_id="b0").replace("</biblStruct>", '<note type="raw_reference">Raw citation.</note></biblStruct>')
        data = tei(references=ref, body='<p>Texto <ref type="bibr" target="#b0 #missing" coords="2,1,2,3,4;9,1,2,3,4">[1]</ref>.</p><p><ref type="bibr">[?]</ref></p>')
        result = self.add(self.source, data)
        current = self.bib.read(self.source)
        self.assertEqual(result["tei_sha"], hashlib.sha256(data).hexdigest())
        self.assertEqual(current["metadata"]["authors"][0]["family"], "García")
        self.assertEqual(current["references"][0]["doi"], "10.1234/abc")
        self.assertEqual(current["references"][0]["raw_reference"], "Raw citation.")
        mentions = current["citation_mentions"]
        self.assertEqual(mentions[0]["reference_ids"], ["b0"])
        self.assertEqual(mentions[0]["targets"], ["#b0", "#missing"])
        self.assertEqual(mentions[0]["pdf_pages_reported"], [2])
        self.assertEqual(mentions[0]["context"], "Texto [1].")
        self.assertEqual(mentions[1]["pdf_pages_reported"], [])

    def test_doi_link_and_ambiguity_after_new_document(self):
        self.add(self.source, tei(references=work("Other title", "https://doi.org/10.1234/ABC", ref_id="b0")))
        self.assertEqual(self.bib.links()[0]["status"], "unresolved")
        self.add(self.target, tei("Target", "10.1234/abc"))
        match = self.bib.links()[0]
        self.assertEqual(match["status"], "doi_match")
        self.assertEqual(match["target_document_ids"], [self.target])
        self.assertFalse(match["human_verified"])
        third = self.document("Other version")
        self.add(third, tei("Target version", "10.1234/abc"))
        self.assertEqual(self.bib.links()[0]["status"], "ambiguous")

    def test_title_candidates_are_not_verified_and_conflicts_excluded(self):
        self.add(self.target, tei("Sociología del deporte", "10.1234/target"))
        self.add(self.source, tei(references=work("Sociologia del deporte", ref_id="a") +
            work("Sociologia del deporte", "10.1234/other", ref_id="b") +
            work("Sociologia del deporte", year=2021, ref_id="c") +
            work("Sociologia del deporte", family="Jones", ref_id="d")))
        self.assertEqual([x["status"] for x in self.bib.links()], ["candidate", "unresolved", "unresolved", "unresolved"])

    def test_history_idempotence_and_failed_import_preserves_active(self):
        first = self.add(self.source, tei("First"))
        self.assertEqual(first["run_id"], self.add(self.source, tei("First"))["run_id"])
        second = self.add(self.source, tei("Second"))
        with self.assertRaises(ValueError):
            self.add(self.source, b"<broken>")
        self.assertEqual(self.bib.read(self.source)["id"], second["run_id"])
        self.assertEqual(self.bib.read(self.source, first["run_id"])["metadata"]["title"], "First")
        self.assertEqual([r["active"] for r in self.bib.history(self.source)], [0, 1])
        self.assertIsNone(self.bib.read(self.target, first["run_id"]))

    def test_unsafe_xml_and_duplicate_reference_ids_rejected(self):
        for data in [b'<!DOCTYPE TEI [<!ENTITY x "bad">]><TEI>&x;</TEI>',
                     tei(references=work("First", ref_id="b0") + work("Second", ref_id="b0"))]:
            with self.assertRaises(ValueError):
                self.add(self.source, data)
        self.assertIsNone(self.bib.read(self.source))

    def test_normalize_doi_and_conflicting_identifiers(self):
        self.assertEqual(normalize_doi(" DOI:10.1234/XYZ "), "10.1234/xyz")
        self.assertEqual(normalize_doi("not a doi"), "")
        data = tei("Source", "10.1234/a").replace(b"</biblStruct>", b'<idno type="DOI">10.1234/b</idno></biblStruct>', 1)
        meta, _, _ = parse_tei(data, 2)
        self.assertEqual(meta["doi"], "")
        self.assertEqual(meta["doi_candidates"], ["10.1234/a", "10.1234/b"])

    def test_migration_from_v1_preserves_pages(self):
        root = self.root / "legacy"
        root.mkdir()
        with closing(sqlite3.connect(root / "library.sqlite3")) as db, db:
            db.executescript(SCHEMA + "PRAGMA user_version=1;")
            db.execute("INSERT INTO documents(id,source_name,title,author_text,page_count,text_pages,extractor) VALUES (?,?,?,?,?,?,?)", ("a"*64,"old.pdf","Old","",1,1,"legacy"))
            db.execute("INSERT INTO pages(document_id,page_number,text) VALUES (?,?,?)", ("a"*64,1,"Sociologia"))
        migrated = Library(root)
        self.assertEqual(migrated.search("sociologia")[0]["page_number"], 1)
        with migrated.connect() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        self.assertEqual(Bibliography(migrated).ingest("a"*64, tei("Old"), "supplied_tei")["references"], 0)

    @patch("academic_knowledge.grobid.http.client.HTTPConnection")
    def test_local_adapter_disables_external_consolidation(self, connection):
        instance = connection.return_value
        response = instance.getresponse.return_value
        response.status = 200
        response.read.return_value = tei()
        self.assertEqual(extract_local(self.library, self.source), tei())
        connection.assert_called_once_with("127.0.0.1", 8070, timeout=180)
        args, kwargs = instance.request.call_args
        self.assertEqual(args, ("POST", "/api/processFulltextDocument"))
        for key in (b"consolidateHeader", b"consolidateCitations", b"consolidateFunders"):
            self.assertIn(b'name="' + key + b'"\r\n\r\n0\r\n', kwargs["body"])
        instance.close.assert_called_once()
        response.status = 302
        with self.assertRaises(RuntimeError):
            extract_local(self.library, self.source)
        self.assertEqual(instance.request.call_count, 2)


if __name__ == "__main__":
    unittest.main()
