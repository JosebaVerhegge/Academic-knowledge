"""Connections preserve exact sources, collection scope and evidence integrity."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.connections import search, save
from academic_knowledge.projects import Projects, digest
from academic_knowledge.semantic import SemanticIndex
from academic_knowledge.sources import capture
from academic_knowledge.store import Library
from academic_knowledge.web import LocalServer, WebApp
from test_semantic import FakeEncoder
from test_bibliography import tei


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library=Library(Path(tmp.name)/'library')
        self.projects=Projects(self.library)
        self.project=self.projects.create('Lecturas')
        self.encoder=FakeEncoder()
        self.index=SemanticIndex(self.library,self.encoder)
        self.origin=self.document('a',['Identidad colectiva en el deporte.'])
        self.target=self.document('b',['Identity and belonging in a team.'])

    def document(self,char,pages):
        doc=char*64
        self.library.save({'id':doc,'source_name':char+'.pdf','title':char,'author_text':'',
                          'page_count':len(pages),'text_pages':sum(bool(p.strip()) for p in pages),'extractor':'fixture'},pages)
        return doc

    def query(self,**changes):
        quote=self.library.page(self.origin,1)['text']
        args={'document':self.origin,'page':1,'quote':quote,'start':0,'page_sha':digest(quote),**changes}
        return search(self.library,self.index,**args)

    def index_all(self):
        self.assertTrue(all(r['status']!='error' for r in self.index.index()))

    def test_exact_sources_multilingual_and_model_budget(self):
        self.document('c',['Identidade coletiva e redes de apoio.'])
        self.index_all()
        report=self.query()
        self.assertEqual(report['relation'],'semantic_similarity_only')
        self.assertEqual(report['relevance'],'unreviewed')
        self.assertEqual(len(report['results']),2)
        for hit in report['results']:
            text=self.library.page(hit['document_id'],hit['page_number'])['text']
            self.assertEqual(text[hit['start_char']:hit['end_char']],hit['quote'])
            self.assertEqual(digest(text),hit['page_sha'])
            self.assertNotEqual(hit['document_id'],self.origin)
        quote='Identidad colectiva en el deporte. '*50
        long=self.document('d',[quote])
        report=self.query(document=long,quote=quote,start=0,page_sha=digest(quote))
        self.assertGreater(report['query_segments'],1)
        with self.assertRaises(ValueError):
            self.query(quote='x'*4001)

    def test_diversity_scope_and_duplicate_publications_before_ranking(self):
        for char in 'cdef012':
            self.document(char,['Identidad y pertenencia '+char]*4)
        # A second PDF of the origin and two PDFs of the same destination work.
        bib=Bibliography(self.library)
        bib.ingest(self.origin,tei('Origin','10.1234/origin'),'supplied_tei')
        bib.ingest('c'*64,tei('Other origin PDF','10.1234/origin'),'supplied_tei')
        bib.ingest('d'*64,tei('Shared work','10.1234/shared'),'supplied_tei')
        bib.ingest('e'*64,tei('Shared work copy','10.1234/shared'),'supplied_tei')
        self.index_all()
        report=self.query()
        self.assertEqual(len(report['results']),5)
        self.assertNotIn('c'*64,{r['document_id'] for r in report['results']})
        self.assertEqual(len({r['publication_key'] for r in report['results']}),5)
        self.projects.add_document(self.project,self.target)
        scoped=self.query(scope='project',project=self.project)
        self.assertEqual([r['document_id'] for r in scoped['results']],[self.target])
        self.assertEqual(scoped['coverage']['total_pages'],1)

    def test_no_model_empty_scope_and_missing_index_are_explicit(self):
        self.assertEqual(self.query()['state'],'needs_index')
        self.assertEqual(self.query(scope='project',project=self.project)['state'],'no_other_documents')
        with self.assertRaises(ValueError):
            self.query(scope='project')
        with self.assertRaises(ValueError):
            search(self.library,None,self.origin,1,'Identidad',0,digest(self.library.page(self.origin,1)['text']))

    def test_explicit_bibliography_is_filtered_without_removing_body_or_appendices(self):
        doc=self.document('d',['Identity as an ordinary reference in the introduction.',
            'Body evidence.\nReferencias\nIdentidad colectiva en una referencia bibliografica.',
            'Identidad en otra referencia.',
            'Anexo 1\nIdentidad y datos de participantes en el apendice.'])
        self.index_all()
        from academic_knowledge.semantic import reference_ranges
        with self.library.connect() as db:
            spans=reference_ranges(db.execute('SELECT p.document_id,p.page_number,p.text,d.page_count FROM pages p JOIN documents d ON d.id=p.document_id ORDER BY p.document_id,p.page_number'))
        self.assertNotIn((doc,1),spans)
        self.assertIn((doc,3),spans)
        self.assertNotIn((doc,4),spans)
        candidates=self.index.passage_candidates('Identidad',document_ids=[doc])
        self.assertGreater(candidates['excluded_reference_chunks'],0)
        self.assertNotIn(3,{r['page_number'] for r in candidates['results']})
        self.assertIn(4,{r['page_number'] for r in candidates['results']})
        self.assertIn('referencia',self.library.page(doc,3)['text'])

    def test_repeated_selection_uses_offset_and_changed_source_is_rejected(self):
        text='🟢 Identidad. Identidad.'
        repeated=self.document('d',[text])
        with self.library.connect() as db:
            source=capture(db,repeated,1,'Identidad.',13,digest(text))
            self.assertEqual(source.start_char,13)
            with self.assertRaises(ValueError):
                capture(db,repeated,1,'Identidad.',None,digest(text))
        self.index_all()
        def mutate(texts,kind):
            with self.library.connect() as db:
                db.execute('UPDATE pages SET text=? WHERE document_id=? AND page_number=1',('Changed',self.origin))
            return [[1,0,0] for _ in texts]
        with patch.object(self.encoder,'encode',side_effect=mutate),self.assertRaises(ValueError):
            self.query()

    def test_save_is_atomic_idempotent_and_preserves_interpretations(self):
        self.index_all()
        report=self.query()
        hit=report['results'][0]
        origin=(self.origin,1,report['source']['quote'],0,report['source']['page_sha'])
        target=(hit['document_id'],hit['page_number'],hit['quote'],hit['start_char'],hit['page_sha'])
        result=save(self.library,self.projects,origin=origin,target=target,project=self.project)
        self.assertFalse(result['already_saved'])
        self.assertTrue(save(self.library,self.projects,origin=origin,target=target,project=self.project)['already_saved'])
        evidence=self.projects.read(self.project)['evidence']
        self.assertEqual(len(evidence),1)
        self.assertEqual(evidence[0]['quote'],hit['quote'])
        self.assertEqual(evidence[0]['interpretation'],'')
        self.assertEqual(len(self.projects.read(self.project)['documents']),1)

    def test_source_change_between_validation_and_write_cannot_save(self):
        self.index_all()
        report=self.query();hit=report['results'][0]
        origin=(self.origin,1,report['source']['quote'],0,report['source']['page_sha'])
        target=(hit['document_id'],hit['page_number'],hit['quote'],hit['start_char'],hit['page_sha'])
        original=self.projects.add_evidence
        def race(*args,**kwargs):
            with self.library.connect() as db:
                db.execute('UPDATE pages SET text=? WHERE document_id=?',('Changed',self.origin))
            return original(*args,**kwargs)
        with patch.object(self.projects,'add_evidence',side_effect=race),self.assertRaises(ValueError):
            save(self.library,self.projects,origin=origin,target=target,project=self.project)
        self.assertEqual(self.projects.read(self.project)['evidence'],[])
        self.assertEqual(self.projects.read(self.project)['documents'],[])

    def test_http_selection_context_save_and_security(self):
        self.index_all()
        app=WebApp(self.library,Bibliography(self.library),CitationNetwork(self.library),None,self.index,self.projects)
        server=LocalServer(app,0)
        thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(thread.join,2);self.addCleanup(server.shutdown)
        def request(path,fields=None,extra=None):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                headers={'Origin':server.origin,**(extra or {})}
                body=None if fields is None else urlencode(fields).encode('utf-8')
                if body is not None:headers['Content-Type']='application/x-www-form-urlencoded'
                conn.request('GET' if fields is None else 'POST',path,body,headers)
                r=conn.getresponse();return r.status,dict(r.getheaders()),r.read().decode('utf-8')
            finally:conn.close()
        quote=self.library.page(self.origin,1)['text']
        form={'csrf':app.token,'document':self.origin,'page':1,'quote':quote,'start':0,'page_sha':digest(quote),'scope':'library','project':self.project}
        self.assertEqual(request('/connections',{**form,'csrf':'wrong'})[0],403)
        self.assertEqual(request('/connections',form,{'Origin':'https://external.example'})[0],403)
        status,headers,body=request('/connections',form)
        self.assertEqual(status,200)
        self.assertIn("connect-src 'self'",headers['Content-Security-Policy'])
        report=json.loads(body);hit=report['results'][0]
        page=request('/document?'+urlencode({'id':hit['document_id'],'page':hit['page_number'],'focus_start':hit['start_char'],'focus_end':hit['end_char'],'focus_sha':hit['page_sha']}))[2]
        self.assertIn('<mark id="connected-passage"',page)
        fields={'csrf':app.token,'project':self.project,'document':hit['document_id'],'page':hit['page_number'],'quote':hit['quote'],'start':hit['start_char'],'page_sha':hit['page_sha'],
                'origin_document':self.origin,'origin_page':1,'origin_quote':quote,'origin_start':0,'origin_sha':digest(quote)}
        self.assertEqual(request('/connections/save',fields)[0],200)
        self.assertEqual(len(self.projects.read(self.project)['evidence']),1)
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=? WHERE document_id=?',('Changed',hit['document_id']))
        self.assertEqual(request('/connections/save',fields)[0],400)
        changed_status,_,changed=request('/document?'+urlencode({'id':hit['document_id'],'page':1,'focus_start':hit['start_char'],'focus_end':hit['end_char'],'focus_sha':hit['page_sha']}))
        self.assertEqual(changed_status,200)
        self.assertNotIn('<mark id="connected-passage"',changed)
        self.assertIn('El texto ha cambiado',changed)


if __name__=='__main__':
    unittest.main()
