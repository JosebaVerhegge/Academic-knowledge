"""Integration checks for the knowledge module and the existing local server."""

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
from academic_knowledge.projects import Projects
from academic_knowledge.store import Library, SCHEMA_VERSION
from academic_knowledge.web import LocalServer, WebApp
from test_library import fixture_pdf


class KnowledgeIntegrationTests(unittest.TestCase):
    def test_create_review_and_export_through_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            library=Library(root/'library')
            projects=Projects(library)
            app=WebApp(library,Bibliography(library),CitationNetwork(library),import_pdf,projects=projects)
            pdf=root/'article.pdf'
            fixture_pdf(pdf,['Capital social en el deporte'])
            document=import_pdf(library,pdf)['id']
            project=projects.create('Pilot')
            evidence=projects.add_evidence(project,document,1,'Capital social')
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

                def post(**fields):
                    return request('/knowledge-action',{'csrf':app.token,**fields})

                self.assertIn('Conceptos',request('/explore')[1])
                self.assertIn('Afirmaciones',request('/project?id='+str(project))[1])
                self.assertEqual(request('/knowledge-action',{'csrf':'bad','action':'domain','domain':'sociology','label':'Sociology'})[0],403)
                self.assertEqual(post(action='domain',domain='sociology',label='Sociology')[0],303)
                self.assertEqual(post(action='term',domain='sociology',kind='concept',language='es',label='Capital social')[0],303)
                term=app.knowledge.snapshot()['terms'][0]['id']
                self.assertEqual(post(action='statement',term=term,kind='definition',body='<script>Definition</script>',evidence=evidence)[0],303)
                assertion=app.knowledge.snapshot()['assertions'][0]['id']
                self.assertEqual(post(action='review',assertion=assertion,decision='accept',note='Checked')[0],303)
                status,body=request('/knowledge?project='+str(project)+'&section=statements')
                self.assertEqual(status,200)
                self.assertIn('&lt;script&gt;Definition&lt;/script&gt;',body)
                self.assertIn('Revisada por investigador',body)
                status,body=request('/knowledge.json?project='+str(project))
                self.assertEqual(status,200)
                data=json.loads(body)
                self.assertEqual(data['assertions'][0]['document_id'],document)
                self.assertEqual(data['assertions'][0]['quote'],'Capital social')
                self.assertEqual(data['assertions'][0]['status'],'reviewed')
                self.assertEqual(len(data['review_history']),1)
                with library.connect() as db:
                    self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
            finally:
                server.shutdown()
                thread.join(2)
                server.server_close()


if __name__=='__main__':
    unittest.main()
