"""Reader workflow keeps the page, project and unsaved evidence across submissions."""

import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.corpora import apply_corpus
from academic_knowledge.ingest import import_pdf
from academic_knowledge.projects import Projects, digest
from academic_knowledge.project_web import project_select
from academic_knowledge.store import Library
from academic_knowledge.studies import Studies
from academic_knowledge.web import LocalServer, WebApp
from test_library import fixture_pdf


class ReaderWorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.library = Library(root / 'library')
        source = root / 'article.pdf'
        fixture_pdf(source, ['Primera pagina', 'Capital social en el deporte'])
        self.doc = import_pdf(self.library, source)['id']
        self.projects = Projects(self.library)
        self.project = self.projects.create('Mi proyecto')
        self.app = WebApp(self.library, Bibliography(self.library), CitationNetwork(self.library),
                          import_pdf, projects=self.projects)
        self.server = LocalServer(self.app, 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': .02}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def request(self, path, fields=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        try:
            if fields is None:
                conn.request('GET', path)
            else:
                conn.request('POST', path, urlencode(fields).encode('utf-8'),
                             {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': self.server.origin})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read().decode('utf-8')
        finally:
            conn.close()

    def evidence_form(self, **updates):
        return {'csrf': self.app.token, 'action': 'evidence', 'return_reader': '1',
                'project': self.project, 'document': self.doc, 'page': 2,
                'page_sha': digest(self.library.page(self.doc, 2)['text']),
                'quote': 'Capital social', 'interpretation': 'Mi lectura', 'tag': 'Redes', **updates}

    def test_save_continue_and_project_context(self):
        status, headers, _ = self.request('/project-action', self.evidence_form())
        self.assertEqual(status, 303)
        target = urlsplit(headers['Location'])
        self.assertEqual(target.path, '/document')
        self.assertEqual(parse_qs(target.query)['page'], ['2'])
        self.assertEqual(parse_qs(target.query)['project'], [str(self.project)])
        status, _, page = self.request(headers['Location'].split('#')[0])
        self.assertEqual(status, 200)
        self.assertIn('Evidencia guardada', page)
        self.assertIn('Mi proyecto', page)
        self.assertIn('page=1&amp;project=' + str(self.project), page)
        self.assertIn('value="' + str(self.project) + '" selected', page)
        data = self.projects.read(self.project)
        self.assertEqual(len(data['documents']), 1)
        self.assertEqual(data['evidence'][0]['interpretation'], 'Mi lectura')
        self.assertIn('project=' + str(self.project), self.request('/project?id=' + str(self.project))[2])

    def test_failed_save_keeps_draft_and_does_not_add_document(self):
        fields = self.evidence_form(quote='<b>Not on this page</b>', interpretation='Personal <script>note</script>')
        status, _, page = self.request('/project-action', fields)
        self.assertEqual(status, 400)
        self.assertIn('incluye más contexto', page)
        self.assertIn('&lt;b&gt;Not on this page&lt;/b&gt;', page)
        self.assertIn('Personal &lt;script&gt;note&lt;/script&gt;', page)
        self.assertIn('value="Redes"', page)
        self.assertIn('id="evidence-details" open', page)
        self.assertEqual(self.projects.read(self.project)['documents'], [])
        self.assertEqual(self.request('/project-action', self.evidence_form())[0], 303)
        status, _, page = self.request('/project-action', self.evidence_form())
        self.assertEqual(status, 400)
        self.assertIn('ya está guardado', page)
        self.assertEqual(len(self.projects.read(self.project)['evidence']), 1)

    def test_local_enhancement_navigation_and_project_defaults(self):
        self.assertIn('selected', project_select(self.app))
        another = self.projects.create('Segundo proyecto')
        self.assertNotIn(' selected', project_select(self.app))
        self.assertIn(f'value="{another}" selected', project_select(self.app, another))
        status, headers, script = self.request('/reader.js')
        self.assertEqual(status, 200)
        self.assertIn('text/javascript', headers['Content-Type'])
        self.assertIn("script-src 'self'", headers['Content-Security-Policy'])
        self.assertNotIn('unsafe-inline', headers['Content-Security-Policy'].split('script-src')[1].split(';')[0])
        self.assertIn('text.contains(selection.anchorNode)', script)
        self.assertIn('window.confirm', script)
        status, _, page = self.request('/document?id=' + self.doc + '&page=2')
        self.assertEqual(status, 200)
        self.assertIn('Ir a página', page)
        self.assertIn('id="page-text"', page)
        self.assertIn('Guardar selección', page)
        self.assertIn('Filtrar biblioteca', self.request('/')[2])
        self.assertEqual(self.request('/project-action', self.evidence_form(csrf='wrong'))[0], 403)
        self.assertEqual(self.request('/project-action', self.evidence_form(page=99))[0], 400)
        self.assertEqual(self.projects.read(self.project)['evidence'], [])

    def test_study_proposal_has_to_be_reviewed_and_keeps_field_sources(self):
        path = f'/document?id={self.doc}&tab=studies'
        self.assertIn('Nueva ficha', self.request(path)[2])
        status, _, template = self.request(f'/study-template.json?id={self.doc}')
        self.assertEqual(status, 200)
        proposal = json.loads(template)
        proposal['label'] = 'Primer estudio'
        proposal['fields']['population'] = {'value': 'Nombre de la población', 'page': 2, 'quote': 'Capital social'}
        base = {'csrf': self.app.token, 'document': self.doc, 'page': 2, 'project': self.project}
        status, _, body = self.request('/study-action', {**base, 'action': 'preview', 'proposal': json.dumps(proposal)})
        self.assertEqual(status, 200)
        self.assertIn('Propuesta de Codex cargada', body)
        self.assertEqual(Studies(self.library).list(self.doc), [])
        request_key = re.search(r'name="request_key" value="([0-9a-f]{32})"', body)[1]
        page_sha = digest(self.library.page(self.doc, 2)['text'])
        fields = {**base, 'action': 'save', 'request_key': request_key, 'origin': 'codex',
                  'label': proposal['label'], 'reviewer': 'Revisor', 'population': 'Población revisada',
                  'population_page': 2, 'population_quote': 'Capital social',
                  'population_source_page': 2, 'population_sha': page_sha}
        self.assertEqual(self.request('/study-action', {**fields, 'csrf': 'wrong'})[0], 403)
        status, _, body = self.request('/study-action', {**fields, 'population_quote': 'Cita inventada'})
        self.assertEqual(status, 400)
        self.assertIn('Cita inventada', body)
        self.assertEqual(Studies(self.library).list(self.doc), [])
        status, headers, _ = self.request('/study-action', fields)
        self.assertEqual(status, 303)
        self.assertEqual(self.request('/study-action', fields)[1]['Location'], headers['Location'])
        body = self.request(headers['Location'].split('#')[0])[2]
        self.assertIn('Ficha guardada', body)
        self.assertIn('focus_start=', body)
        [[first]] = Studies(self.library).list(self.doc)
        self.assertEqual(first['fields']['population']['source']['page_number'], 2)
        self.assertIsNone(first['fields']['method'])
        edit = {**fields, 'study': first['id'], 'revision': 1, 'request_key': uuid4().hex,
                'population': 'Población corregida'}
        self.assertEqual(self.request('/study-action', edit)[0], 303)
        self.assertEqual(self.request('/study-action', {**edit, 'request_key': uuid4().hex})[0], 400)
        [[current, original]] = Studies(self.library).list(self.doc)
        self.assertEqual(current['fields']['population']['value'], 'Población corregida')
        self.assertEqual(original, first)
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=? WHERE document_id=? AND page_number=2',
                       ('Capital social, con texto revisado', self.doc))
        body = self.request(path)[2]
        self.assertIn('Versiones anteriores', body)
        self.assertIn('Texto cambiado, requiere revisión', body)
        self.assertNotIn('focus_start=', body)
        self.assertEqual(self.request('/study-action', {**edit, 'revision': 2, 'request_key': uuid4().hex})[0], 400)

    def test_multiple_studies_keep_distinct_records_on_linked_pdfs(self):
        source = self.library.root.parent / 'alternate.pdf'
        fixture_pdf(source, ['Otra copia del articulo'])
        alternate = import_pdf(self.library, source)['id']
        apply_corpus(self.library, 'Observatorio', {'catalog': 'fixture', 'publications': [
            {'external_id': 'PUB-1', 'title': 'Artículo', 'documents': [self.doc, alternate]},
        ]})
        fields = {'csrf': self.app.token, 'action': 'save', 'document': self.doc,
                  'reviewer': 'Revisor', 'origin': 'manual', 'method': 'Método codificado',
                  'method_page': 2, 'method_quote': 'Capital social'}
        for label in ('Estudio A', 'Estudio B'):
            response = self.request('/study-action', {**fields, 'label': label, 'request_key': uuid4().hex})
            self.assertEqual(response[0], 303)
        records = Studies(self.library).list(alternate)
        self.assertEqual([current['label'] for current, in records], ['Estudio B', 'Estudio A'])
        self.assertEqual(len({current['id'] for current, in records}), 2)
        body = self.request(f'/document?id={alternate}&tab=studies')[2]
        self.assertIn(f'/document?id={self.doc}&amp;tab=studies', body)
        self.assertIn('Editar en el PDF de origen', body)


if __name__ == '__main__':
    unittest.main()
