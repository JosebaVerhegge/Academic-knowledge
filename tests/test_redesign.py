"""Integrated product contracts: focused views, current titles and reversible projects."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch, Mock

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.corpora import apply_corpus
from academic_knowledge.ingest import import_pdf
from academic_knowledge.projects import Projects
from academic_knowledge.store import Library
from academic_knowledge.web import WebApp, LocalServer
from test_library import fixture_pdf
from test_bibliography import tei, work


class RedesignTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.library = Library(root / 'library')
        source = root / 'article.pdf'
        fixture_pdf(source, ['Capital social en el deporte', 'Otra pagina'])
        self.doc = import_pdf(self.library,source)['id']
        self.bib = Bibliography(self.library)
        self.projects = Projects(self.library)
        self.project = self.projects.create('Proyecto de lectura')
        self.app = WebApp(self.library,self.bib,CitationNetwork(self.library),import_pdf,projects=self.projects)
        self.server = LocalServer(self.app,0)
        thread = threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.02},daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(self.server.shutdown)

    def request(self,path,fields=None):
        connection = http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            if fields is None:
                connection.request('GET',path)
            else:
                connection.request('POST',path,urlencode({'csrf':self.app.token,**fields}).encode('utf-8'),{'Content-Type':'application/x-www-form-urlencoded','Origin':self.server.origin})
            response = connection.getresponse()
            return response.status,dict(response.getheaders()),response.read().decode('utf-8')
        finally:
            connection.close()

    def test_reader_focus_and_paginated_references(self):
        refs=''.join(work('Reference '+str(i),ref_id='b'+str(i)) for i in range(25))
        self.bib.ingest(self.doc,tei('Current article',references=refs),'supplied_tei')
        status,_,body=self.request('/document?id='+self.doc)
        self.assertEqual(status,200)
        self.assertIn('id="page-text"',body)
        self.assertNotIn('Reference 0',body)
        self.assertNotIn('name="source_run"',body)
        self.assertNotIn('Historial de revisión',body)
        status,_,body=self.request('/document?id='+self.doc+'&tab=references')
        self.assertEqual(status,200)
        self.assertEqual(body.count('action="/review"'),20)
        self.assertIn('ref_page=2',body)
        body=self.request('/document?id='+self.doc+'&tab=references&ref_page=2')[2]
        self.assertEqual(body.count('action="/review"'),5)
        self.assertIn('Reference 24',body)
        self.assertEqual(self.request('/document?id='+self.doc+'&tab=unknown')[0],400)

    def test_library_filter_and_project_picker_use_current_metadata(self):
        self.bib.ingest(self.doc,tei('Título corregido'),'supplied_tei')
        status,_,body=self.request('/?filter=corregido')
        self.assertEqual(status,200)
        self.assertIn('Título corregido',body)
        self.assertNotIn('Synthetic sociology',body)
        self.assertIn('Título corregido',self.request('/project?id='+str(self.project))[2])
        self.assertIn('Sin coincidencias',self.request('/?filter=no-matching-title')[2])
        self.assertEqual(self.request('/?sort=unsafe')[0],400)

    def test_project_edit_archive_restore_preserves_sources_and_rejects_stale_form(self):
        self.projects.add_evidence(self.project,self.doc,1,'Capital social')
        self.projects.add_note(self.project,'Nota conservada')
        form={'action':'edit','project':self.project,'revision':0,'title':'Título nuevo','question':'Pregunta','description':'Descripción'}
        self.assertEqual(self.request('/project-action',form)[0],303)
        self.assertEqual(self.request('/project-action',form)[0],400)
        self.assertEqual(self.request('/project-action',{'action':'archive','project':self.project,'revision':1})[0],303)
        self.assertEqual(self.projects.list(),[])
        archived=self.projects.read(self.project)
        self.assertEqual(archived['archived'],1)
        self.assertEqual(archived['evidence'][0]['quote'],'Capital social')
        self.assertEqual(archived['notes'][0]['body'],'Nota conservada')
        self.assertIn('Título nuevo',self.request('/projects?archived=1')[2])
        with self.assertRaises(ValueError):
            self.projects.add_note(self.project,'Must not be inserted')
        self.assertEqual(self.request('/project-action',{'action':'restore','project':self.project,'revision':2})[0],303)
        self.assertEqual(self.projects.read(self.project)['archived'],0)
        self.assertEqual(len(self.projects.read(self.project)['history']),3)
        self.assertEqual(len(self.projects.list()),1)
        self.assertEqual(json.loads(self.projects.read(self.project)['history'][0]['before_json'])['title'],'Proyecto de lectura')
        self.app.knowledge.add_domain('sports','Sport')
        term=self.app.knowledge.add_term('sports','concept','es','Capital social')
        evidence=self.projects.read(self.project)['evidence'][0]['id']
        assertion=self.app.knowledge.add_statement(term,'definition','Original formulation',evidence)
        self.projects.change(self.project,'archive',3)
        with self.assertRaises(ValueError):
            self.app.knowledge.add_statement(term,'definition','Must not be added',evidence)
        with self.assertRaises(ValueError):
            self.app.knowledge.review(assertion,'accept','Must not change')
        self.assertEqual(self.app.knowledge.snapshot(self.project)['assertions'][0]['body'],'Original formulation')

    def test_local_preparation_is_explicit_csrf_protected_and_never_replaces_existing_extraction(self):
        with patch('academic_knowledge.grobid.extract_local',return_value=tei('Prepared article')) as extract:
            self.assertEqual(self.request('/prepare-document',{'document':self.doc,'csrf':'wrong'})[0],403)
            extract.assert_not_called()
            self.assertEqual(self.request('/prepare-document',{'document':self.doc})[0],303)
            extract.assert_called_once_with(self.library,self.doc)
            self.assertEqual(self.bib.read(self.doc)['metadata']['title'],'Prepared article')
            self.assertEqual(self.request('/prepare-document',{'document':self.doc})[0],400)
            self.assertEqual(extract.call_count,1)
        semantic=Mock()
        semantic.index.return_value=iter([{'status':'indexed'},{'status':'error'}])
        self.app.semantic=semantic
        self.assertEqual(self.request('/index-pending',{})[0],400)
        semantic.index.assert_called_once()

    def test_concepts_analysis_and_metadata_have_separate_working_views(self):
        self.app.knowledge.add_domain('sports','Sociología del deporte')
        term=self.app.knowledge.add_term('sports','concept','es','Capital social')
        self.bib.ingest(self.doc,tei('Article'),'supplied_tei')
        evidence=self.projects.add_evidence(self.project,self.doc,1,'Capital social')
        assertion=self.app.knowledge.add_statement(term,'definition','Definición conservada',evidence)
        body=self.request('/knowledge?term='+str(term))[2]
        self.assertIn('Definición conservada',body)
        self.assertNotIn('sports · es',body)
        self.assertIn('Todavía no hay afirmaciones para analizar',self.request('/knowledge-analytics')[2])
        self.app.knowledge.review(assertion,'accept','Fuente revisada')
        self.assertIn('Conceptos por año',self.request('/knowledge-analytics')[2])
        body=self.request('/project?id='+str(self.project))[2]
        self.assertNotIn('Definición conservada',body)
        body=self.request('/knowledge?project='+str(self.project)+'&section=statements')[2]
        self.assertIn('Definición conservada',body)
        self.assertIn('context_project',body)
        self.assertNotIn('Historial bibliográfico',self.request('/metadata?id='+self.doc)[2])
        self.assertIn('Historial bibliográfico',self.request('/metadata?id='+self.doc+'&history=1')[2])

    def test_search_scope_and_saved_query_retain_the_original_collection(self):
        source=self.library.root.parent/'other.pdf'
        fixture_pdf(source,['Capital social fuera del proyecto'])
        other=import_pdf(self.library,source)['id']
        self.bib.ingest(self.doc,tei('Included article'),'supplied_tei')
        self.bib.ingest(other,tei('Excluded article'),'supplied_tei')
        self.projects.add_document(self.project,self.doc)
        global_body=self.request('/search?q=Capital')[2]
        self.assertIn('Excluded article',global_body)
        scoped=self.request('/search?q=Capital&project='+str(self.project))[2]
        self.assertIn('Included article',scoped)
        self.assertNotIn('Excluded article',scoped)
        self.assertEqual(self.request('/project-action',{'action':'query','project':self.project,'query':'Capital','mode':'text'})[0],303)
        queries=self.request('/project?id='+str(self.project)+'&tab=queries')[2]
        self.assertIn('/search?q=Capital&amp;mode=text"',queries)
        self.assertEqual(self.request('/project-action',{'action':'query','project':self.project,'query':'Capital','mode':'text','scope_project':self.project,'year':'2020'})[0],303)
        queries=self.request('/project?id='+str(self.project)+'&tab=queries')[2]
        self.assertIn('year=2020',queries)
        self.assertIn('project='+str(self.project),queries)
        self.assertEqual(len(self.projects.read(self.project)['queries']),1)

    def test_corpus_search_reports_unique_works_and_opens_the_pdf_page(self):
        editions = self.library.root.parent / 'editions.pdf'
        fixture_pdf(editions, ['Introducción', 'Capital social en una segunda edición'])
        edition = import_pdf(self.library, editions)['id']
        later_file = self.library.root.parent / 'later.pdf'
        fixture_pdf(later_file, ['Capital social en un trabajo posterior'])
        later = import_pdf(self.library, later_file)['id']
        self.bib.ingest(self.doc, tei('Archivo con otro año'), 'supplied_tei')
        apply_corpus(self.library, 'Observatorio & piloto', {'catalog': 'test', 'publications': [
            {'external_id': 'A', 'title': 'Una publicación con dos archivos', 'year': 2022,
             'documents': [self.doc, edition]},
            {'external_id': 'B', 'title': 'Publicación posterior', 'year': 2024, 'documents': [later]},
            {'external_id': 'C', 'title': 'Sin PDF', 'year': 2021},
        ]})

        start = self.request('/')[2]
        self.assertIn('Buscar en corpus', start)
        name = 'Observatorio & piloto'
        parameters = {'q': 'Capital', 'corpus': name, 'year_from': '2000', 'year_to': '2022'}
        status, _, body = self.request('/search?' + urlencode(parameters))
        self.assertEqual(status, 200)
        self.assertIn('Observatorio &amp; piloto', body)
        self.assertIn('2 publicaciones en el corpus y periodo seleccionados', body)
        self.assertIn('1 publicación con texto disponible para buscar', body)
        self.assertIn('2 PDF en el ámbito de búsqueda', body)
        self.assertIn('2 resultados · 1 publicación entre los resultados mostrados', body)
        self.assertIn('Una publicación con dos archivos', body)
        self.assertNotIn('Publicación posterior', body)
        self.assertIn(f'/document?id={edition}&amp;page=2', body)
        self.assertIn(f'/pdf?id={edition}#page=2', body)
        reader = self.request(f'/document?id={edition}&page=2')[2]
        self.assertIn('Capital social en una segunda edición', reader)
        self.assertIn(f'/pdf?id={edition}#page=2', reader)

        newer = self.request('/search?' + urlencode({**parameters, 'year_from': '2024', 'year_to': '2024'}))[2]
        self.assertIn('Publicación posterior', newer)
        self.assertNotIn('Una publicación con dos archivos', newer)
        self.assertEqual(self.request('/search?' + urlencode({**parameters, 'year_to': '1999'}))[0], 400)
        self.assertEqual(self.request('/search?' + urlencode({**parameters, 'corpus': 'Ausente'}))[0], 400)

    def test_corpus_scope_intersects_project_and_survives_saving_a_search(self):
        apply_corpus(self.library, 'Piloto', {'catalog': 'test', 'publications': [
            {'external_id': 'A', 'title': 'Publicación piloto', 'year': 2022, 'documents': [self.doc]},
        ]})
        parameters = {'q': 'Capital', 'corpus': 'Piloto', 'year_from': '2022', 'year_to': '2022'}
        scoped_to_project = {**parameters, 'project': self.project}
        empty = self.request('/search?' + urlencode(scoped_to_project))[2]
        self.assertIn('Sin texto para buscar en esta selección', empty)
        self.assertNotIn('Publicación piloto', empty)
        self.projects.add_document(self.project, self.doc)
        with patch.object(self.app, 'semantic', Mock()) as semantic:
            semantic.search.return_value = {'results': [], 'coverage': {'indexed_pages': 2, 'total_pages': 2}}
            self.assertEqual(self.request('/search?' + urlencode({**scoped_to_project, 'mode': 'hybrid'}))[0], 200)
            semantic.search.assert_called_once_with('Capital', 50, True, document_ids=[self.doc])

        body = self.request('/search?' + urlencode(scoped_to_project))[2]
        self.assertIn('name="corpus" value="Piloto"', body)
        self.assertIn('name="year_to" value="2022"', body)
        saved = {'action': 'query', 'project': self.project, 'scope_project': self.project,
                 'query': 'Capital', 'mode': 'text', 'corpus': 'Piloto', 'year_from': '2022', 'year_to': '2022'}
        self.assertEqual(self.request('/project-action', saved)[0], 303)
        stored = json.loads(self.projects.read(self.project)['queries'][0]['filters_json'])
        self.assertEqual(stored, {'corpus': 'Piloto', 'year_from': '2022', 'year_to': '2022',
                                  '_scope_project': self.project})
        queries = self.request(f'/project?id={self.project}&tab=queries')[2]
        self.assertIn('corpus=Piloto', queries)
        self.assertIn('year_from=2022', queries)
        self.assertIn('Corpus Piloto', queries)


if __name__ == '__main__':
    unittest.main()
