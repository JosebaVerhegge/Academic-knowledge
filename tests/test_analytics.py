"""Tests against SQLite fixtures; no scientific corpus or model required."""

import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path

from academic_knowledge.analytics import KnowledgeAnalytics
from academic_knowledge.analytics_web import summary_view, compare_view, mentions_view
from academic_knowledge.knowledge import Knowledge
from academic_knowledge.projects import digest
from test_knowledge import FixtureLibrary


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library=FixtureLibrary(Path(tmp.name)/'test.sqlite3')
        with self.library.connect() as db:
            db.executescript('''ALTER TABLE pages ADD COLUMN id INTEGER;
                UPDATE pages SET id=rowid;
                CREATE TABLE project_documents(project_id INTEGER,document_id TEXT,PRIMARY KEY(project_id,document_id));
                CREATE TABLE bibliography_current(document_id TEXT,run_id INTEGER);
                CREATE TABLE bibliography_runs(id INTEGER,metadata_json TEXT);''')
            db.execute('INSERT INTO documents VALUES (?,?)',('c','No bibliographic year'))
            db.execute('INSERT INTO pages(document_id,page_number,text,id) VALUES (?,?,?,?)',('c',1,'SOCIAL CAPITAL and capital  social; capital sociale.',3))
            db.execute('INSERT INTO pages(document_id,page_number,text,id) VALUES (?,?,?,?)',('c',2,'',4))
            db.executemany('INSERT INTO project_documents VALUES (?,?)',[(1,'a'),(1,'b'),(2,'a'),(2,'c')])
            db.executemany('INSERT INTO bibliography_runs VALUES (?,?)',[(1,'{"title":"A","year":2020}'),(2,'{"year":2021}')])
            db.executemany('INSERT INTO bibliography_current VALUES (?,?)',[('a',1),('b',2)])
        self.k=Knowledge(self.library)
        self.a=KnowledgeAnalytics(self.library)
        self.k.add_domain('sports','Sport')
        self.k.add_domain('general','Sociology')
        self.capital=self.k.add_term('sports','concept','es','Capital social','Bourdieu')
        self.identity=self.k.add_term('sports','concept','es','Identidad')
        self.other=self.k.add_term('general','concept','es','Capital social','Putnam')
        self.k.add_alias(self.capital,'en','Social capital')
        self.k.add_alias(self.other,'en','Social capital')

    def reviewed(self,term,evidence,kind='argument'):
        key=self.k.add_statement(term,kind,'Researcher interpretation',evidence)
        self.k.review(key,'accept','Checked')
        return key

    def test_matrix_counts_distinct_documents_and_unknown_years(self):
        self.reviewed(self.capital,1)
        self.reviewed(self.capital,1,'definition')
        self.reviewed(self.capital,3)
        self.reviewed(self.identity,2)
        report=self.a.summary()
        self.assertEqual(report['corpus_documents'],3)
        self.assertEqual(report['covered_documents'],2)
        self.assertEqual(report['corpus_by_year'],[{'year':2020,'documents':1},{'year':2021,'documents':1},{'year':None,'documents':1}])
        top=next(r for r in report['terms'] if r['term']['id']==self.capital)
        self.assertEqual((top['documents'],top['assertions'],top['evidence']),(1,3,2))
        self.assertEqual([y['documents'] for y in top['by_year']],[1,0,0])

    def test_candidate_stale_rejected_exclusion_and_project_domain_scope(self):
        reviewed=self.reviewed(self.capital,1)
        self.k.add_statement(self.identity,'hypothesis','Unreviewed',2)
        self.reviewed(self.other,3)
        self.assertEqual(self.a.summary(1,'sports')['covered_documents'],1)
        self.assertEqual(self.a.summary(1,'sports',True)['covered_documents'],2)
        self.assertEqual(self.a.summary(2,'sports')['covered_documents'],0)
        self.k.review(reviewed,'reject','Reconsidered')
        self.assertEqual(self.a.summary(1,'sports')['covered_documents'],0)
        with self.library.connect() as db:
            db.execute("UPDATE pages SET text='Changed' WHERE document_id='a'")
        self.assertEqual(self.a.summary()['covered_documents'],0)
        self.assertEqual(self.a.summary()['statement_statuses']['stale_source'],1)
        with self.assertRaises(ValueError):
            self.a.summary(domain='unknown')

    def test_cooccurrence_and_comparison_keep_provenance(self):
        self.reviewed(self.capital,1)
        self.reviewed(self.identity,1)
        self.reviewed(self.identity,2)
        rel=self.k.add_term_relation(self.capital,'related_to',self.identity,'Relation',1)
        self.k.review(rel,'accept','Checked')
        report=self.a.summary(1)
        self.assertEqual(report['cooccurrence'][0]['shared_documents'],['a'])
        self.assertEqual(report['cooccurrence'][0]['jaccard'],0.5)
        self.assertEqual(sum(r['assertions'] for r in report['terms']),3)
        cmp=self.a.compare(self.capital,self.identity,1)
        self.assertEqual([d['document_id'] for d in cmp['shared_documents']],['a'])
        self.assertEqual(cmp['left']['statements'][0]['quote'],'Capital social')
        self.assertEqual(cmp['right']['statements'][1]['document_id'],'b')
        with self.assertRaises(ValueError):
            self.a.compare(self.capital,self.capital)

    def test_mentions_exact_offsets_aliases_ambiguity_and_boundaries(self):
        report=self.a.mentions(self.capital)
        self.assertEqual(report['total_pages'],4)
        self.assertEqual(report['blank_pages'],1)
        self.assertEqual(report['matches_in_batch'],3)
        self.assertEqual([r['quote'] for r in report['results']],['Capital social','SOCIAL CAPITAL','capital  social'])
        self.assertTrue(all(r['status']=='ambiguous_label' for r in report['results']))
        self.assertTrue(all(r['candidate_term_ids']==[self.capital,self.other] for r in report['results']))
        for hit in report['results']:
            with self.library.connect() as db:
                text=db.execute('SELECT text FROM pages WHERE document_id=? AND page_number=?',(hit['document_id'],hit['page_number'])).fetchone()[0]
            self.assertEqual(text[hit['start_char']:hit['end_char']],hit['quote'])
            self.assertEqual(hit['page_sha'],digest(text))
        self.assertEqual(self.k.snapshot()['assertions'],[])

    def test_mention_scope_pagination_and_truncation(self):
        first=self.a.mentions(self.capital,2,page_limit=1)
        self.assertEqual(first['total_pages'],3)
        self.assertEqual(first['next_after_page_id'],1)
        second=self.a.mentions(self.capital,2,after=1,page_limit=1,hit_limit=1)
        self.assertEqual(second['matches_in_batch'],2)
        self.assertTrue(second['results_truncated'])
        self.assertEqual(second['next_after_page_id'],3)
        self.assertEqual(self.a.mentions(self.capital,2,after=3)['next_after_page_id'],None)
        self.assertEqual(self.a.mentions(self.capital,1)['matches_in_batch'],1)
        with self.assertRaises(ValueError):
            self.a.mentions(self.capital,99)
        with self.assertRaises(ValueError):
            self.a.mentions(self.capital,page_limit=0)

    def test_supplementary_sources_are_counted_separately(self):
        a=self.k.add_statement(self.capital,'argument','Researcher formulation',1)
        self.k.change_evidence(a,2,'attach','Supplementary source')
        self.k.review(a,'accept','Checked')
        stats=next(r for r in self.a.summary(1)['terms'] if r['term']['id']==self.capital)
        self.assertEqual((stats['documents'],stats['evidence'],stats['supplementary_documents']),(1,2,1))
        app=SimpleNamespace(library=self.library,layout=lambda title,body,active:body)
        html=compare_view(app,self.capital,self.identity,1)
        self.assertIn('Evidencia complementaria',html)
        self.assertIn('Identidad',html)

    def test_views_render_and_escape_research_content(self):
        a=self.k.add_statement(self.capital,'argument','<script>Unsafe</script>',1)
        self.k.review(a,'accept','Checked')
        self.reviewed(self.identity,1)
        app=SimpleNamespace(library=self.library,knowledge=self.k,
            projects=SimpleNamespace(list=lambda:[{'id':1,'title':'<script>Project</script>'}]),
            layout=lambda title,body,active:body)
        html=summary_view(app,1,'sports')
        self.assertIn('Conceptos por año',html)
        self.assertIn('Coocurrencia documental',html)
        self.assertIn('&lt;script&gt;Project&lt;/script&gt;',html)
        self.assertNotIn('<script>',html)
        html=compare_view(app,self.capital,self.identity,1)
        self.assertIn('&lt;script&gt;Unsafe&lt;/script&gt;',html)
        self.assertNotIn('<script>',html)
        self.assertIn('page=1',html)
        html=mentions_view(app,self.capital,2,page_limit=1)
        self.assertIn('Etiqueta ambigua',html)
        self.assertIn('Siguiente lote',html)
        self.assertIn('project=2',html)


if __name__=='__main__':
    unittest.main()
