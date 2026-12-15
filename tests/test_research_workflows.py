"""Collection retrieval, extraction provenance and reviewed proposal import."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.ingest import import_pdf
from academic_knowledge.knowledge import Knowledge
from academic_knowledge.projects import Projects, digest
from academic_knowledge.proposals import propose
from academic_knowledge.proposal_queue import ProposalQueue
from academic_knowledge.search_filters import resolve
from academic_knowledge.semantic import SemanticIndex
from academic_knowledge.store import Library
from academic_knowledge.text_quality import TextQuality, issues, repair
from academic_knowledge.web import WebApp, LocalServer
from test_library import fixture_pdf
from test_bibliography import tei
from test_semantic import FakeEncoder


class Engine:
    model = 'fixture:local'

    def generate(self, prompt):
        context = json.loads(prompt)
        return json.dumps({'proposals': [{'kind': 'argument', 'body': '<b>Proposed claim</b>',
            'evidence_ids': [s['id'] for s in context['sources']]}]}), {'engine': 'fixture', 'model': self.model, 'digest': 'a' * 64}


class ResearchWorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.lib = Library(root / 'library')
        source = root / 'article.pdf'
        fixture_pdf(source, ['Capital social /two.tnum/zero.tnum/two.tnum/two.tnum. Identity and sport.'])
        self.doc = import_pdf(self.lib, source)['id']
        self.projects = Projects(self.lib)
        self.project = self.projects.create('Project')
        self.projects.add_document(self.project, self.doc)
        self.e1 = self.projects.add_evidence(self.project, self.doc, 1, 'Capital social')
        self.e2 = self.projects.add_evidence(self.project, self.doc, 1, 'Identity and sport.')
        self.k = Knowledge(self.lib)
        self.k.add_domain('sport', 'Sport')
        self.term = self.k.add_term('sport', 'concept', 'es', 'Capital social')
        self.bib = Bibliography(self.lib)
        self.queue = ProposalQueue(self.lib)

    def report(self):
        return propose(self.lib, self.term, [self.e1, self.e2], Engine())

    def test_scoped_retrieval_filters_before_limits_in_all_modes(self):
        # More out-of-project hits than either retrieval pool can hold.
        for n in range(110):
            doc = f'{n:064x}'
            self.lib.save({'id': doc, 'source_name': 'outside.pdf', 'title': 'Outside',
                'author_text': '', 'page_count': 1, 'text_pages': 1, 'extractor': 'fixture'}, ['Capital social identity'])
        index = SemanticIndex(self.lib, FakeEncoder())
        self.assertTrue(all(r['status'] == 'indexed' for r in index.index()))
        ids = resolve(self.lib, self.project)
        self.assertEqual(ids, [self.doc])
        self.assertEqual(self.lib.search('capital', 1, document_ids=ids)[0]['document_id'], self.doc)
        for hybrid in (False, True):
            result = index.search('identity', 1, hybrid, document_ids=ids)
            self.assertEqual(result['results'][0]['document_id'], self.doc)
            self.assertEqual(result['coverage']['total_pages'], 1)
            self.assertEqual(index.search('identity', 1, hybrid, document_ids=[])['results'], [])
        empty = self.projects.create('Empty')
        self.assertEqual(self.lib.search('capital', document_ids=resolve(self.lib, empty)), [])

    def test_metadata_filters_and_saved_search_roundtrip(self):
        run = self.bib.ingest(self.doc, tei('Paper'), 'supplied_tei')['run_id']
        self.bib.correct_metadata(self.doc, {'year': 2022, 'venue': 'Revista Deporte',
            'authors': [{'given': 'Ana', 'family': 'García'}]}, expected_run_id=run, reviewer='Researcher', note='PDF checked')
        filters = {'year': '2022', 'author': 'garcia', 'venue': 'deporte'}
        self.assertEqual(resolve(self.lib, self.project, **filters), [self.doc])
        self.assertEqual(resolve(self.lib, self.project, year='2021'), [])
        self.projects.save_query(self.project, 'capital', 'hybrid', filters, scope_project=self.project)
        self.assertEqual(json.loads(self.projects.read(self.project)['queries'][0]['filters_json']), {**filters, '_scope_project': self.project})
        with self.assertRaises(ValueError):
            resolve(self.lib, year="2022' OR 1=1")

    def test_digit_repair_retains_history_invalidates_vectors_and_preserves_evidence(self):
        quality = TextQuality(self.lib)
        self.assertEqual(repair('/one.tnum/zero.tnum./two.tnum /twelve.tnum'), '10.2 /twelve.tnum')
        self.assertEqual(repair('ordinary 2022 text'), 'ordinary 2022 text')
        self.assertEqual(repair('/one.tnumResearch and /three.tnumshow'), '1 Research and 3 show')
        original_pdf = self.lib.pdf_path(self.doc).read_bytes()
        old_page = self.lib.page(self.doc, 1)['text']
        original_evidence = self.projects.read(self.project)['evidence'][0]
        index = SemanticIndex(self.lib, FakeEncoder())
        list(index.index())
        preview = quality.preview(self.doc)
        self.assertEqual(preview['affected_evidence'], 2)
        self.assertEqual(quality.apply(self.doc, preview['sha'], 'Researcher', 'Named glyphs checked'), 1)
        self.assertEqual(index.coverage()['indexed_pages'], 0)
        self.assertIn('2022.', self.lib.page(self.doc, 1)['text'])
        h = quality.history(self.doc)[0]
        self.assertEqual(h['before_text'], old_page)
        self.assertEqual(h['after_sha'], digest(self.lib.page(self.doc, 1)['text']))
        self.assertEqual(self.lib.pdf_path(self.doc).read_bytes(), original_pdf)
        current = self.projects.read(self.project)['evidence'][0]
        self.assertEqual(current['quote'], original_evidence['quote'])
        self.assertEqual(current['page_sha'], original_evidence['page_sha'])
        self.assertEqual(current['source_status'], 'stale_extraction')
        self.assertEqual(len(self.lib.search('2022')), 1)
        with self.assertRaises(ValueError):
            quality.apply(self.doc, preview['sha'], 'Researcher', 'Stale preview')
        self.assertFalse(any('glifos' in x for x in issues(self.lib.page(self.doc, 1)['text'])))

    def test_proposal_edit_import_is_atomic_preserves_provenance_and_remains_candidate(self):
        report = self.report()
        batch = self.queue.save(report)
        self.assertEqual(self.queue.save(report), batch)
        self.assertEqual(self.k.snapshot()['assertions'], [])
        item = self.queue.list(self.project)[0]
        self.queue.decide(self.project, item['id'], 0, 'edit', 'hypothesis', 'Edited hypothesis', 'Researcher', 'Narrowed claim')
        with self.assertRaises(ValueError):
            self.queue.decide(self.project, item['id'], 0, 'import', 'result', 'Stale', 'Researcher', 'Stale form')
        after = self.queue.decide(self.project, item['id'], 1, 'import', 'hypothesis', 'Edited hypothesis', 'Researcher', 'Create candidate only')
        assertion = self.k.snapshot()['assertions'][0]
        self.assertEqual(assertion['status'], 'candidate')
        self.assertEqual(assertion['body'], 'Edited hypothesis')
        self.assertEqual(len(assertion['supporting_evidence']), 1)
        self.assertEqual(after['assertion_id'], assertion['id'])
        current = self.queue.list(self.project)[0]
        self.assertEqual(current['report'], report)
        self.assertEqual([x['operation'] for x in current['events']], ['edit', 'import'])
        with self.assertRaises(ValueError):
            self.queue.decide(self.project, item['id'], 2, 'import', 'argument', 'Duplicate', 'Researcher', 'Again')
        self.assertEqual(len(self.k.snapshot()['assertions']), 1)

    def test_stale_sources_block_import_and_allow_discard_without_scientific_writes(self):
        self.queue.save(self.report())
        item = self.queue.list(self.project)[0]
        with self.lib.connect() as db:
            db.execute("UPDATE pages SET text=text || ' changed' WHERE document_id=?", (self.doc,))
        self.assertFalse(self.queue.list(self.project)[0]['sources_current'])
        with self.assertRaises(ValueError):
            self.queue.decide(self.project, item['id'], 0, 'import', 'argument', 'Candidate', 'Researcher', 'Stale source')
        self.assertEqual(self.k.snapshot()['assertions'], [])
        self.assertEqual(self.queue.list(self.project)[0]['events'], [])
        self.queue.decide(self.project, item['id'], 0, 'discard', '', '', 'Researcher', 'Source changed')
        self.assertEqual(self.queue.list(self.project)[0]['state'], 'discarded')

    def test_http_generation_review_filters_quality_and_csrf(self):
        app = WebApp(self.lib, self.bib, CitationNetwork(self.lib), import_pdf, projects=self.projects, proposal_engine=Engine())
        server = LocalServer(app, 0)
        thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

        def request(path, fields=None):
            conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                if fields is None:
                    conn.request('GET', path)
                else:
                    conn.request('POST', path, urlencode(fields, doseq=True).encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': server.origin})
                r = conn.getresponse()
                return r.status, r.read().decode()
            finally:
                conn.close()

        fields = {'csrf': 'wrong', 'project': self.project, 'action': 'generate', 'term': self.term, 'evidence': [self.e1, self.e2]}
        self.assertEqual(request('/proposal-action', fields)[0], 403)
        fields['csrf'] = app.token
        self.assertEqual(request('/proposal-action', fields)[0], 303)
        status, page = request('/proposals?project=' + str(self.project))
        self.assertEqual(status, 200)
        self.assertIn('&lt;b&gt;Proposed claim&lt;/b&gt;', page)
        self.assertIn('Capital social', page)
        self.assertIn('Incorporar como candidata', page)
        self.assertEqual(self.k.snapshot()['assertions'], [])
        self.assertIn('Vista previa de cifras', request('/quality?id=' + self.doc)[1])
        empty = self.projects.create('Empty')
        self.assertNotIn('class="hit"', request('/search?q=capital&project=' + str(empty))[1])
        preview = TextQuality(self.lib).preview(self.doc)
        fields = {'csrf': 'wrong', 'document': self.doc, 'expected_sha': preview['sha'], 'reviewer': 'Researcher', 'note': 'Checked'}
        self.assertEqual(request('/quality-repair', fields)[0], 403)
        fields['csrf'] = app.token
        self.assertEqual(request('/quality-repair', fields)[0], 303)
        self.assertIn('Texto anterior', request('/quality?id=' + self.doc)[1])


if __name__ == '__main__':
    unittest.main()
