"""Integration test for the schema 6 -> 7 migration and evidence editing."""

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
from academic_knowledge.projects import Projects
from academic_knowledge.store import Library, SCHEMA_VERSION
from academic_knowledge.web import LocalServer, WebApp
from test_library import fixture_pdf


class SupportIntegrationTests(unittest.TestCase):
    def test_migration_and_http_evidence_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            library=Library(root/'library')
            projects=Projects(library)
            knowledge=Knowledge(library)
            pdf=root/'article.pdf'
            fixture_pdf(pdf,['Capital social e identidad colectiva.'])
            document=import_pdf(library,pdf)['id']
            project=projects.create('Pilot')
            first=projects.add_evidence(project,document,1,'Capital social')
            second=projects.add_evidence(project,document,1,'identidad colectiva')
            knowledge.add_domain('sports','Sport')
            term=knowledge.add_term('sports','concept','es','Capital social')
            assertion=knowledge.add_statement(term,'argument','Researcher formulation',first)
            knowledge.review(assertion,'accept','Checked')
            # Reconstruct the v6 table set without changing prior knowledge or documents.
            with library.connect() as db:
                db.execute('DROP TABLE knowledge_evidence_events')
                for name in ('project_task_events','project_tasks','reading_positions','proposal_events','proposal_items','proposal_batches','text_revisions','project_events','project_state'):
                    db.execute('DROP TABLE IF EXISTS '+name)
                db.execute('ALTER TABLE research_queries DROP COLUMN filters_json')
                db.execute('PRAGMA user_version=6')
            library=Library(library.root)
            with library.connect() as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
            app=WebApp(library,Bibliography(library),CitationNetwork(library),import_pdf,projects=Projects(library))
            self.assertEqual(app.knowledge.snapshot()['assertions'][0]['status'],'reviewed')
            server=LocalServer(app,0)
            thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.02},daemon=True)
            thread.start()
            try:
                def request(path,fields=None):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        if fields is None:
                            conn.request('GET',path)
                        else:
                            conn.request('POST',path,urlencode(fields),{'Content-Type':'application/x-www-form-urlencoded'})
                        response=conn.getresponse()
                        return response.status,response.read().decode()
                    finally:
                        conn.close()

                fields={'csrf':app.token,'action':'evidence_change','assertion':assertion,'evidence':second,
                        'operation':'attach','note':'Additional source'}
                status,body=request('/knowledge?project='+str(project))
                self.assertEqual(status,200)
                self.assertIn('Añadir evidencia complementaria',body)
                self.assertEqual(request('/knowledge-action',dict(fields,csrf='bad'))[0],403)
                self.assertEqual(request('/knowledge-action',fields)[0],303)
                status,body=request('/knowledge.json?project='+str(project))
                self.assertEqual(status,200)
                report=json.loads(body)
                self.assertEqual(report['assertions'][0]['status'],'candidate')
                self.assertEqual(report['assertions'][0]['supporting_evidence'][0]['quote'],'identidad colectiva')
                self.assertEqual(len(report['evidence_history']),1)
                self.assertEqual(request('/knowledge-action',dict(fields,operation='detach',note='Remove'))[0],303)
                self.assertEqual(app.knowledge.snapshot()['assertions'][0]['supporting_evidence'],[])
            finally:
                server.shutdown()
                thread.join(2)
                server.server_close()


if __name__=='__main__':
    unittest.main()
