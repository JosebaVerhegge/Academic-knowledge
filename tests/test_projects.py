from contextlib import closing
import http.client
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode, parse_qs, urlsplit

from academic_knowledge.bibliography import Bibliography, SCHEMA as BIBLIOGRAPHY_SCHEMA
from academic_knowledge.bibliometrics import CitationNetwork, SCHEMA as REVIEW_SCHEMA
from academic_knowledge.ingest import import_pdf
from academic_knowledge.projects import Projects, digest
from academic_knowledge.semantic import SCHEMA as SEMANTIC_SCHEMA
from academic_knowledge.store import Library, SCHEMA, SCHEMA_VERSION
from academic_knowledge.web import LocalServer, WebApp
from test_bibliography import tei
from test_library import fixture_pdf


class ProjectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root/'library')
        self.projects = Projects(self.library)
        self.pid = self.projects.create('Identidad', '¿Cómo se construye?', 'Corpus piloto')
        path = self.root/'article.pdf'
        fixture_pdf(path, ['Capital social y deporte. Identidad colectiva.'])
        self.doc = import_pdf(self.library, path)['id']
        self.text = self.library.page(self.doc,1)['text']

    def test_collections_isolate_projects_and_deduplicate(self):
        second = self.projects.create('Otro proyecto')
        self.projects.add_document(self.pid,self.doc)
        self.projects.add_document(self.pid,self.doc)
        self.assertEqual(len(self.projects.read(self.pid)['documents']),1)
        self.assertEqual(self.projects.read(second)['documents'],[])
        self.assertEqual(self.projects.list()[1]['documents'],1)

    def test_exact_quote_and_duplicate(self):
        quote = 'Identidad colectiva'
        self.projects.add_evidence(self.pid,self.doc,1,quote,'Interpretación','identidad',digest(self.text))
        result = self.projects.read(self.pid)
        evidence = result['evidence'][0]
        self.assertEqual(self.text[evidence['start_char']:evidence['end_char']],quote)
        self.assertEqual(evidence['source_status'],'exact_in_extracted_text')
        self.assertEqual(result['tags'],{'identidad':1})
        self.assertEqual(len(result['documents']),1)
        with self.assertRaises(ValueError):
            self.projects.add_evidence(self.pid,self.doc,1,quote)

    def test_reject_fabricated_missing_and_ambiguous_evidence(self):
        with self.assertRaises(ValueError):
            self.projects.add_evidence(self.pid,self.doc,1,'Texto inventado')
        with self.assertRaises(ValueError):
            self.projects.add_evidence(self.pid,self.doc,99,'Capital')
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=? WHERE document_id=?',('Capital Capital',self.doc))
        with self.assertRaises(ValueError):
            self.projects.add_evidence(self.pid,self.doc,1,'Capital')
        self.assertEqual(self.projects.read(self.pid)['documents'],[])
        self.projects.add_evidence(self.pid,self.doc,1,'Capital',start=8)
        self.assertEqual(self.projects.read(self.pid)['evidence'][0]['start_char'],8)

    def test_changed_page_preserves_evidence_but_marks_stale(self):
        self.projects.add_evidence(self.pid,self.doc,1,'Capital social')
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=text||? WHERE document_id=?',(' Modified',self.doc))
        with self.assertRaises(ValueError):
            self.projects.add_evidence(self.pid,self.doc,1,'Identidad',expected_sha=digest(self.text))
        item = self.projects.read(self.pid)['evidence'][0]
        self.assertEqual(item['source_status'],'stale_extraction')
        self.assertEqual(item['quote'],'Capital social')

    def test_notes_queries_and_ris(self):
        self.projects.add_note(self.pid,'Nota personal')
        self.projects.save_query(self.pid,'identidad','hybrid')
        self.projects.save_query(self.pid,'identidad','hybrid')
        self.projects.add_document(self.pid,self.doc)
        self.assertEqual(len(self.projects.read(self.pid)['queries']),1)
        self.assertEqual(self.projects.read(self.pid)['notes'][0]['body'],'Nota personal')
        self.assertNotIn('AU  -',self.projects.ris(self.pid))
        Bibliography(self.library).ingest(self.doc,tei('Article','10.1234/abc'),'supplied_tei')
        ris = self.projects.ris(self.pid)
        self.assertIn('TI  - Article',ris)
        self.assertIn('DO  - 10.1234/abc',ris)
        self.assertIn('PY  - 2020',ris)
        self.assertNotIn(str(self.root),ris)
        self.assertEqual(len(Projects(Library(self.library.root)).read(self.pid)['notes']),1)

    def test_migration_from_v4(self):
        root = self.root/'legacy'
        root.mkdir()
        with closing(sqlite3.connect(root/'library.sqlite3')) as db, db:
            db.executescript(SCHEMA+BIBLIOGRAPHY_SCHEMA+SEMANTIC_SCHEMA+REVIEW_SCHEMA+'PRAGMA user_version=4;')
        library = Library(root)
        with library.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
        self.assertEqual(Projects(library).list(),[])

    def test_real_http_research_workflow(self):
        app = WebApp(self.library,Bibliography(self.library),CitationNetwork(self.library),import_pdf,projects=self.projects)
        server = LocalServer(app,0)
        thread = threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.02},daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        def request(path, fields=None):
            conn = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                if fields is None:
                    conn.request('GET',path)
                else:
                    conn.request('POST',path,urlencode(fields),{'Content-Type':'application/x-www-form-urlencoded'})
                r = conn.getresponse()
                return r.status,dict(r.getheaders()),r.read().decode()
            finally:
                conn.close()
        def post(**fields):
            return request('/project-action',{'csrf':app.token,**fields})
        self.assertIn('Proyectos',request('/')[2])
        self.assertEqual(request('/project-action',{'action':'create','title':'bad','csrf':'wrong'})[0],403)
        status,headers,_ = post(action='create',title='<script>New</script>',question='Pregunta')
        self.assertEqual(status,303)
        pid = int(parse_qs(urlsplit(headers['Location']).query)['id'][0])
        self.assertIn('&lt;script&gt;New&lt;/script&gt;',request('/projects')[2])
        self.assertIn('Guardar fragmento',request('/document?id='+self.doc)[2])
        self.assertEqual(post(action='evidence',project=pid,document=self.doc,page=1,quote='Capital social',page_sha='0'*64)[0],400)
        self.assertEqual(post(action='evidence',project=pid,document=self.doc,page=1,quote='Capital social',page_sha=digest(self.text),interpretation='<b>Nota</b>')[0],303)
        self.assertEqual(post(action='note',project=pid,body='Personal')[0],303)
        self.assertIn('Guardar consulta',request('/search?q=capital')[2])
        self.assertEqual(post(action='query',project=pid,query='capital',mode='text')[0],303)
        page = request('/project?id='+str(pid)+'&tab=fragments')[2]
        self.assertIn('&lt;b&gt;Nota&lt;/b&gt;',page)
        self.assertIn('Fragmentos guardados',page)
        report = json.loads(request('/project.json?id='+str(pid))[2])
        self.assertEqual(report['evidence'][0]['quote'],'Capital social')
        self.assertEqual(len(report['documents']),1)
        self.assertIn('TY  - GEN',request('/project.ris?id='+str(pid))[2])


if __name__ == '__main__':
    unittest.main()
