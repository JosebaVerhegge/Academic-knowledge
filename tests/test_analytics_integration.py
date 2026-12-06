"""HTTP and database integration checks for the analytical views."""

import contextlib
import http.client
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.cli import main
from academic_knowledge.ingest import import_pdf
from academic_knowledge.projects import Projects
from academic_knowledge.store import Library
from academic_knowledge.web import LocalServer, WebApp
from test_library import fixture_pdf
from test_bibliography import tei


class AnalyticsIntegrationTests(unittest.TestCase):
    def test_scoped_report_comparison_mentions_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            library=Library(root/'library')
            projects=Projects(library)
            bibliography=Bibliography(library)
            app=WebApp(library,bibliography,CitationNetwork(library),import_pdf,projects=projects)
            source,other=root/'source.pdf',root/'other.pdf'
            fixture_pdf(source,['Capital social e identidad colectiva.'])
            fixture_pdf(other,['Capital social fuera del proyecto.'])
            document=import_pdf(library,source)['id']
            import_pdf(library,other)
            bibliography.ingest(document,tei('Source','10.1234/abc'),'supplied_tei')
            project=projects.create('Pilot')
            evidence=projects.add_evidence(project,document,1,'Capital social')
            second=projects.add_evidence(project,document,1,'identidad colectiva')
            k=app.knowledge
            k.add_domain('sports','Sociologia del deporte')
            a=k.add_term('sports','concept','es','Capital social')
            b=k.add_term('sports','concept','es','Identidad colectiva')
            for term,source_id in [(a,evidence),(b,second)]:
                assertion=k.add_statement(term,'argument','Researcher formulation',source_id)
                k.review(assertion,'accept','Checked')
            server=LocalServer(app,0)
            thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':0.02},daemon=True)
            thread.start()
            try:
                def request(path,**params):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        conn.request('GET',path+('?' + urlencode(params) if params else ''))
                        response=conn.getresponse()
                        return response.status,response.read().decode()
                    finally:
                        conn.close()

                self.assertIn('Analítica del conocimiento',request('/analyze')[1])
                self.assertIn('Analizar conocimiento',request('/knowledge')[1])
                status,body=request('/knowledge-analytics',project=project,domain='sports')
                self.assertEqual(status,200)
                self.assertIn('Conceptos por año',body)
                status,body=request('/knowledge-analytics.json',project=project,domain='sports')
                self.assertEqual(status,200)
                report=json.loads(body)
                self.assertEqual(report['corpus_documents'],1)
                self.assertEqual(report['covered_documents'],1)
                self.assertEqual(report['cooccurrence'][0]['shared_documents'],[document])
                status,body=request('/knowledge-compare',left=a,right=b,project=project)
                self.assertEqual(status,200)
                self.assertIn('Researcher formulation',body)
                status,body=request('/knowledge-mentions',term=a,project=project)
                self.assertEqual(status,200)
                self.assertIn('Mención literal',body)
                self.assertNotIn('fuera del proyecto',body)
                self.assertEqual(request('/knowledge-mentions',term=a,page_limit=0)[0],400)
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(main(['--library',str(library.root),'knowledge-analyze','--project',str(project)]),0)
                self.assertEqual(json.loads(output.getvalue())['corpus_documents'],1)
            finally:
                server.shutdown()
                thread.join(2)
                server.server_close()


if __name__=='__main__':
    unittest.main()
