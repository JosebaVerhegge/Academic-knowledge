"""Explicit knowledge maps: scope, review changes, complete sources and exports."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from xml.etree import ElementTree

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.ingest import import_pdf
from academic_knowledge.knowledge import Knowledge
from academic_knowledge.knowledge_map import build_map, GRAPH_LIMIT, GRAPH_EDGE_LIMIT
from academic_knowledge.knowledge_map_web import graph_svg
from academic_knowledge.projects import Projects
from academic_knowledge.store import Library
from academic_knowledge.web import WebApp, LocalServer
from test_library import fixture_pdf
from test_bibliography import tei


class KnowledgeMapTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.lib=Library(root/'library')
        source=root/'one.pdf'; fixture_pdf(source,['Capital social and identity. Support through participation.'])
        self.doc=import_pdf(self.lib,source)['id']
        self.projects=Projects(self.lib)
        self.project=self.projects.create('Research project')
        self.other=self.projects.create('PRIVATE_PROJECT')
        self.e1=self.projects.add_evidence(self.project,self.doc,1,'Capital social')
        self.e2=self.projects.add_evidence(self.project,self.doc,1,'Support through participation.')
        self.ep=self.projects.add_evidence(self.other,self.doc,1,'identity')
        self.k=Knowledge(self.lib)
        self.k.add_domain('sports','Sport')
        self.a=self.k.add_term('sports','concept','es','Capital social <script>alert(1)</script>')
        self.b=self.k.add_term('sports','concept','es','Identidad')
        self.c=self.k.add_term('sports','concept','es','Participación')
        secret=self.k.add_term('sports','concept','es','PRIVATE_CONCEPT')
        self.sa=self.k.add_statement(self.a,'argument','Argument A',self.e1)
        self.sb=self.k.add_statement(self.b,'argument','Argument B',self.e2)
        for i in (self.sa,self.sb):
            self.k.review(i,'accept','Checked')
        self.ab=self.k.add_term_relation(self.a,'related_to',self.b,'Reviewed explicit relation',self.e1)
        self.k.change_evidence(self.ab,self.e2,'attach','Supplementary context')
        self.k.review(self.ab,'accept','Both sources checked')
        self.bc=self.k.add_term_relation(self.b,'applies_to',self.c,'Pending relation',self.e1)
        self.rejected=self.k.add_term_relation(self.a,'distinct_from',self.c,'Rejected relation',self.e1)
        self.k.review(self.rejected,'reject','Unsupported')
        self.arg=self.k.add_argument_relation(self.sa,'questions',self.sb,'Argument relation',self.e1)
        self.k.review(self.arg,'accept','Endpoints checked')
        self.k.add_statement(secret,'result','PRIVATE_CLAIM',self.ep)
        self.k.add_term_relation(secret,'related_to',self.b,'PRIVATE_RELATION',self.ep)

    def test_default_only_explicit_reviewed_relations_and_scoped_sources(self):
        m=build_map(self.lib,project=self.project)
        self.assertEqual([x['id'] for x in m['edges']],[self.ab])
        self.assertFalse(m['edges'][0]['directed'])
        sources=m['records'][self.ab]['sources']
        self.assertEqual([s['role'] for s in sources],['primary','supplementary'])
        self.assertEqual(sources[1]['quote'],'Support through participation.')
        self.assertNotIn('PRIVATE_',json.dumps(m))
        self.assertNotIn(self.rejected,m['records'])
        self.assertNotIn(self.bc,m['records'])
        # Sharing a publication never creates an inferred conceptual edge.
        self.assertEqual(m['coverage']['relationships'],1)

    def test_candidates_and_stale_sources_are_separate_and_rejections_never_included(self):
        with self.lib.connect() as db:
            db.execute("UPDATE pages SET text=text || ' changed' WHERE document_id=?",(self.doc,))
        self.assertEqual(build_map(self.lib,project=self.project)['edges'],[])
        m=build_map(self.lib,project=self.project,candidates=True)
        self.assertEqual({e['id'] for e in m['edges']},{self.ab,self.bc})
        self.assertTrue(all(e['status']=='stale_source' for e in m['edges']))
        self.assertTrue(m['records'][self.ab]['sources'][1]['source_status']=='stale_extraction')
        self.assertNotIn(self.rejected,m['records'])

    def test_focus_is_one_hop_and_unknown_or_foreign_terms_are_rejected(self):
        m=build_map(self.lib,project=self.project,term=self.a,candidates=True)
        self.assertEqual({n['id'] for n in m['nodes']},{self.a,self.b})
        self.assertEqual(m['graph_nodes'][0]['id'],self.a)
        self.assertEqual([e['id'] for e in m['edges']],[self.ab])
        foreign=next(t['id'] for t in self.k.snapshot()['terms'] if t['label']=='PRIVATE_CONCEPT')
        with self.assertRaises(ValueError):
            build_map(self.lib,project=self.project,term=foreign)
        with self.assertRaises(ValueError):
            build_map(self.lib,term=99999)

    def test_arguments_follow_endpoint_reviews_and_never_draw_rejected_endpoints(self):
        m=build_map(self.lib,project=self.project,mode='arguments',term=self.a)
        self.assertEqual([e['id'] for e in m['edges']],[self.arg])
        self.assertEqual({n['id'] for n in m['nodes']},{self.sa,self.sb})
        self.k.review(self.sb,'reset','Reopen')
        self.assertEqual(build_map(self.lib,project=self.project,mode='arguments')['edges'],[])
        m=build_map(self.lib,project=self.project,mode='arguments',candidates=True)
        self.assertEqual(m['edges'][0]['status'],'stale_dependency')
        self.k.review(self.sb,'reject','Discard endpoint')
        m=build_map(self.lib,project=self.project,mode='arguments',candidates=True)
        self.assertEqual(m['edges'],[])
        self.assertNotIn(self.sb,{n['id'] for n in m['nodes']})

    def test_graph_limit_retains_all_relations_in_data_and_selected_center(self):
        for i in range(GRAPH_LIMIT+4):
            t=self.k.add_term('sports','concept','es','Extra '+str(i))
            a=self.k.add_term_relation(self.a,'related_to',t,'Explicit relation '+str(i),self.e1)
            self.k.review(a,'accept','Checked')
        m=build_map(self.lib,project=self.project,term=self.a)
        self.assertEqual(len(m['graph_nodes']),GRAPH_LIMIT)
        self.assertGreater(len(m['nodes']),GRAPH_LIMIT)
        self.assertEqual(len(m['edges']),GRAPH_LIMIT+5)
        self.assertEqual(m['graph_nodes'][0]['id'],self.a)
        visible={n['id'] for n in m['graph_nodes']}
        self.assertTrue(all(e['source'] in visible and e['target'] in visible for e in m['graph_edges']))

    def test_map_is_read_only_uses_active_titles_and_svg_is_script_free(self):
        bib=Bibliography(self.lib)
        bib.ingest(self.doc,tei('Active curated title'),'supplied_tei')
        before=self.lib.db_path.read_bytes()
        m=build_map(self.lib,project=self.project)
        self.assertEqual(self.lib.db_path.read_bytes(),before)
        self.assertEqual(m['records'][self.ab]['sources'][0]['title'],'Active curated title')
        exported=graph_svg(m,download=True)
        ElementTree.fromstring(exported)
        self.assertNotIn('<script>',exported)
        self.assertNotIn('href=',exported)
        self.assertIn('&lt;script&gt;',exported)
        self.assertIn('Solo revisadas',exported)
        empty=self.projects.create('Empty')
        self.assertEqual(build_map(self.lib,project=empty)['nodes'],[])
        self.assertEqual(build_map(self.lib,project=empty)['concept_choices'],[])

    def test_paginated_list_and_detail_retain_records_omitted_from_svg(self):
        from academic_knowledge.knowledge_map_web import view
        for i in range(GRAPH_EDGE_LIMIT+4):
            a=self.k.add_term_relation(self.a,'applies_to',self.b,'Distinct stored context '+str(i),self.e1)
            self.k.review(a,'accept','Checked context '+str(i))
        m=build_map(self.lib,project=self.project,term=self.a)
        self.assertEqual(len(m['graph_edges']),GRAPH_EDGE_LIMIT)
        self.assertGreater(len(m['edges']),GRAPH_EDGE_LIMIT)
        last=m['edges'][-1]['id']
        self.assertNotIn(last,{r['id'] for r in m['graph_edges']})
        app=WebApp(self.lib,Bibliography(self.lib),CitationNetwork(self.lib),import_pdf,projects=self.projects)
        body=view(app,m,detail=last,page=2)
        self.assertIn('Distinct stored context '+str(GRAPH_EDGE_LIMIT+3),body)
        self.assertIn('Página 2 de 2',body)
        self.assertIn('Evidencia primaria',body)
        self.assertIn('map-mobile-relations',body)

    def test_http_list_sources_exports_scoping_and_no_writes(self):
        app=WebApp(self.lib,Bibliography(self.lib),CitationNetwork(self.lib),import_pdf,projects=self.projects)
        server=LocalServer(app,0)
        thread=threading.Thread(target=server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
        thread.start(); self.addCleanup(server.server_close); self.addCleanup(thread.join,2); self.addCleanup(server.shutdown)
        def request(path):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('GET',path); r=conn.getresponse()
                return r.status,dict(r.getheaders()),r.read().decode('utf-8')
            finally: conn.close()
        base='/knowledge-map?project='+str(self.project)
        before=self.lib.db_path.read_bytes()
        status,headers,body=request(base+'&detail='+str(self.ab))
        self.assertEqual(status,200)
        self.assertEqual(headers['Cache-Control'],'no-store')
        self.assertIn('Relaciones y fuentes',body)
        self.assertIn('Evidencia complementaria',body)
        self.assertIn('Support through participation.',body)
        self.assertNotIn('<script>alert(1)',body)
        self.assertIn('&lt;script&gt;',body)
        for value in ('PRIVATE_CONCEPT','PRIVATE_CLAIM','PRIVATE_RELATION'):
            self.assertNotIn(value,body)
        status,headers,body=request('/knowledge-map.svg?project='+str(self.project))
        self.assertEqual(status,200)
        self.assertIn('image/svg+xml',headers['Content-Type'])
        self.assertIn('attachment',headers['Content-Disposition'])
        ElementTree.fromstring(body)
        status,headers,body=request('/knowledge-map.json?project='+str(self.project))
        self.assertEqual(status,200)
        self.assertEqual(len(json.loads(body)['edges']),1)
        self.assertEqual(request(base+'&detail='+str(self.bc))[0],400)
        self.assertEqual(request(base+'&mode=bad')[0],400)
        self.assertEqual(request(base+'&page=99')[0],400)
        self.assertEqual(request(base+'&candidates=bad')[0],400)
        self.assertIn('pointerdown',request('/knowledge-map.js')[2])
        self.assertEqual(self.lib.db_path.read_bytes(),before)


if __name__=='__main__': unittest.main()
