"""Research reports preserve scope, review states and exact source provenance."""

import hashlib
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.ingest import import_pdf
from academic_knowledge.knowledge import Knowledge
from academic_knowledge.projects import Projects
from academic_knowledge.reports import build_report
from academic_knowledge.report_web import render
from academic_knowledge.store import Library
from academic_knowledge.web import WebApp, LocalServer
from test_library import fixture_pdf
from test_bibliography import tei


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.lib = Library(root / 'library')
        self.projects = Projects(self.lib)
        self.project = self.projects.create('Lectura <script>alert(1)</script>', 'Research question?', 'Description preserved')
        self.other = self.projects.create('PRIVATE_PROJECT_NEVER_EXPORT')
        docs = []
        for n, text in enumerate(('Capital social and sporting associations.', 'Identity through shared participation.', 'PRIVATE_QUOTE_NEVER_EXPORT')):
            path = root / ('article-' + str(n) + '.pdf')
            fixture_pdf(path, [text])
            docs.append(import_pdf(self.lib, path)['id'])
        self.a, self.b, self.private = docs
        self.e1 = self.projects.add_evidence(self.project, self.a, 1, 'Capital social', 'Interpretation <img src=x>', 'Redes')
        self.e2 = self.projects.add_evidence(self.project, self.b, 1, 'Identity through shared participation.')
        self.ep = self.projects.add_evidence(self.other, self.private, 1, 'PRIVATE_QUOTE_NEVER_EXPORT')
        self.bib = Bibliography(self.lib)
        run = self.bib.ingest(self.a, tei('Current bibliography title', '10.1234/visible'), 'supplied_tei')['run_id']
        self.bib.correct_metadata(self.a, {'year': 2022, 'authors': [{'given': 'Ana', 'family': 'Núñez'}], 'venue': 'Revista Deporte'}, expected_run_id=run, reviewer='Researcher', note='PDF checked')
        self.k = Knowledge(self.lib)
        self.k.add_domain('sports', 'Sport')
        self.term = self.k.add_term('sports', 'concept', 'es', 'Capital social')
        self.unused = self.k.add_term('sports', 'concept', 'es', 'UNUSED_GLOBAL_TERM')
        private_term = self.k.add_term('sports', 'concept', 'es', 'PRIVATE_TERM_NEVER_EXPORT')
        self.reviewed = self.k.add_statement(self.term, 'definition', 'Reviewed formulation', self.e1)
        self.k.change_evidence(self.reviewed, self.e2, 'attach', 'Complementary source')
        self.k.review(self.reviewed, 'accept', 'Both sources checked')
        self.pending = self.k.add_statement(self.term, 'hypothesis', 'Pending formulation', self.e1)
        self.rejected = self.k.add_statement(self.term, 'result', 'Rejected formulation', self.e2)
        self.k.review(self.rejected, 'reject', 'Not supported')
        self.k.add_statement(private_term, 'argument', 'PRIVATE_ASSERTION_NEVER_EXPORT', self.ep)
        self.projects.add_note(self.project, 'Researcher note')
        self.projects.save_query(self.project, 'capital', 'hybrid', {'year': '2022'}, scope_project=self.project)

    def test_scoped_report_preserves_metadata_supplements_and_review_states(self):
        report = build_report(self.lib, self.project)
        self.assertEqual(report['summary'], {'articles': 2, 'evidence': 2, 'reviewed': 1, 'pending': 1, 'rejected': 1, 'stale_evidence': 0})
        self.assertEqual([a['id'] for a in report['assertions']['reviewed']], [self.reviewed])
        self.assertEqual(report['assertions']['reviewed'][0]['supporting_evidence'][0]['evidence_id'], self.e2)
        primary = next(r for r in report['bibliography'] if r['document_id'] == self.a)
        self.assertEqual(primary['title'], 'Current bibliography title')
        self.assertEqual(primary['authors'][0]['name'], 'Ana Núñez')
        self.assertEqual(primary['year'], 2022)
        self.assertIsNotNone(primary['metadata_correction'])
        serialized = json.dumps(report)
        self.assertNotIn('PRIVATE_', serialized)
        self.assertNotIn('UNUSED_GLOBAL_TERM', serialized)
        self.assertNotIn('pdf_path', serialized)
        self.assertEqual([t['id'] for t in report['concepts']], [self.term])
        self.assertEqual({e['reference'] for e in report['evidence']}, {r['label'] for r in report['bibliography']})
        self.assertEqual(json.loads(report['queries'][0]['filters_json'])['_scope_project'], self.project)

    def test_export_is_read_only_and_content_hash_is_stable(self):
        original = self.lib.db_path.read_bytes()
        one = build_report(self.lib, self.project)
        self.assertEqual(self.lib.db_path.read_bytes(), original)
        self.projects.add_note(self.other, 'PRIVATE_NOTE_NEVER_EXPORT')
        two = build_report(self.lib, self.project)
        self.assertEqual(one['snapshot_sha256'], two['snapshot_sha256'])
        self.projects.add_note(self.project, 'A new project note')
        three = build_report(self.lib, self.project)
        self.assertNotEqual(two['snapshot_sha256'], three['snapshot_sha256'])
        payload = {k:v for k,v in three.items() if k not in ('snapshot_sha256', 'generated_at', 'display_generated_at')}
        self.assertEqual(hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest(), three['snapshot_sha256'])

    def test_changed_supplement_removes_reviewed_claim_from_reviewed_section(self):
        with self.lib.connect() as db:
            db.execute("UPDATE pages SET text=text || ' changed' WHERE document_id=?", (self.b,))
        report = build_report(self.lib, self.project)
        self.assertEqual(report['summary']['reviewed'], 0)
        self.assertEqual(report['summary']['stale_evidence'], 1)
        row = next(a for a in report['assertions']['pending'] if a['id'] == self.reviewed)
        self.assertEqual(row['status'], 'stale_source')
        self.assertEqual(row['supporting_evidence'][0]['quote'], 'Identity through shared participation.')
        self.assertIn('Fuente modificada', render(report, download=True))

    def test_single_snapshot_survives_an_external_commit_between_reads(self):
        original_read = Projects.read
        def racing_read(instance, project):
            result = original_read(instance, project)
            self.projects.add_note(self.project, 'Commit after SQLite snapshot')
            self.k.add_statement(self.term, 'argument', 'Commit after SQLite snapshot', self.e1)
            return result
        with patch.object(Projects, 'read', racing_read):
            report = build_report(self.lib, self.project)
        self.assertNotIn('Commit after SQLite snapshot', json.dumps(report))
        self.assertIn('Commit after SQLite snapshot', json.dumps(build_report(self.lib, self.project)))

    def test_empty_and_archived_projects_have_honest_reports(self):
        empty = self.projects.create('Empty')
        report = build_report(self.lib, empty)
        self.assertEqual(report['summary']['articles'], 0)
        self.assertEqual(report['concepts'], [])
        self.assertIn('Todavía no hay afirmaciones revisadas', render(report, download=True))
        state = self.projects.read(empty)
        self.projects.change(empty, 'archive', state['revision'])
        self.assertTrue(build_report(self.lib, empty)['project']['archived'])
        with self.assertRaises(ValueError):
            build_report(self.lib, 99999)

    def test_relations_include_both_concepts_and_stale_dependencies_stay_pending(self):
        other = self.k.add_term('sports', 'concept', 'es', 'Identidad')
        second = self.k.add_statement(other, 'argument', 'Second reviewed argument', self.e2)
        self.k.review(second, 'accept', 'Checked')
        relation = self.k.add_argument_relation(self.reviewed, 'questions', second, 'Argument relation', self.e1)
        self.k.review(relation, 'accept', 'Both endpoints checked')
        conceptual = self.k.add_term_relation(self.term, 'related_to', other, 'Concept relation', self.e1)
        report = build_report(self.lib, self.project)
        self.assertIn(relation, {a['id'] for a in report['assertions']['reviewed']})
        self.assertIn(conceptual, {a['id'] for a in report['assertions']['pending']})
        self.assertEqual({t['id'] for t in report['concepts']}, {self.term, other})
        self.assertIn('Relacionado con', render(report, download=True))
        self.k.review(second, 'reset', 'Reopen endpoint review')
        report = build_report(self.lib, self.project)
        row = next(a for a in report['assertions']['pending'] if a['id'] == relation)
        self.assertEqual(row['status'], 'stale_dependency')

    def test_unincorporated_model_output_is_counted_but_not_presented_as_a_claim(self):
        from academic_knowledge.proposals import propose
        from academic_knowledge.proposal_queue import ProposalQueue
        from test_research_workflows import Engine
        ProposalQueue(self.lib).save(propose(self.lib, self.term, [self.e1], Engine()))
        report = build_report(self.lib, self.project)
        self.assertEqual(report['proposal_counts']['pending'], 1)
        self.assertEqual(report['summary']['pending'], 1)
        self.assertNotIn('Proposed claim', json.dumps(report))
        self.assertIn('1 propuesta de IA', render(report, download=True))

    def test_http_downloads_print_script_links_and_escaping(self):
        app = WebApp(self.lib, self.bib, CitationNetwork(self.lib), import_pdf, projects=self.projects)
        server = LocalServer(app, 0)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        def request(path):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                conn.request('GET', path)
                r = conn.getresponse()
                return r.status, dict(r.getheaders()), r.read().decode('utf-8')
            finally:
                conn.close()
        original = self.lib.db_path.read_bytes()
        status, headers, live = request('/project-report?project=' + str(self.project))
        self.assertEqual(status, 200)
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertIn('Imprimir / Guardar PDF', live)
        self.assertIn('/report.js', live)
        self.assertNotIn('<script>alert(1)', live)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', live)
        self.assertIn('&lt;img src=x&gt;', live)
        self.assertIn('Complementaria'.lower(), live)
        status, headers, standalone = request('/project-report.html?project=' + str(self.project))
        self.assertEqual(status, 200)
        self.assertIn('attachment', headers['Content-Disposition'])
        self.assertNotIn('<script ', standalone)
        self.assertNotIn(server.origin, standalone)
        self.assertIn('@media print', standalone)
        self.assertIn('https://doi.org/10.1234/visible', standalone)
        self.assertIn('href="#evidence-', standalone)
        self.assertIn('href="#reference-', standalone)
        status, headers, raw = request('/project-report.json?project=' + str(self.project))
        self.assertEqual(status, 200)
        self.assertIn('application/json', headers['Content-Type'])
        self.assertEqual(json.loads(raw)['summary']['reviewed'], 1)
        self.assertNotIn('PRIVATE_', raw)
        self.assertEqual(self.lib.db_path.read_bytes(), original)
        self.assertIn('window.print()', request('/report.js')[2])
        self.assertIn('project-report', request('/project?id=' + str(self.project))[2])
        self.assertEqual(request('/project-report?project=bad')[0], 400)
        self.assertEqual(request('/project-report?project=99999')[0], 400)


if __name__ == '__main__':
    unittest.main()
