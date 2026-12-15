import sqlite3
import tempfile
import unittest
from pathlib import Path

from academic_knowledge.bibliography import Bibliography, SCHEMA as BIBLIOGRAPHY_SCHEMA
from academic_knowledge.bibliometrics import CitationNetwork
from academic_knowledge.semantic import SCHEMA as SEMANTIC_SCHEMA
from academic_knowledge.store import Library, SCHEMA, SCHEMA_VERSION
from test_bibliography import tei, work


class NetworkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = Library(self.root / 'library')
        self.bib = Bibliography(self.library)
        self.network = CitationNetwork(self.library)
        self.ids = {label: label*64 for label in 'abcd'}
        for label, doc in self.ids.items():
            self.library.save({'id': doc, 'source_name': label+'.pdf', 'title': label,
                               'author_text': '', 'page_count': 1, 'text_pages': 1, 'extractor': 'synthetic'}, ['Text'])
        self.add('a', work('C', '10.1234/c', ref_id='c0') + work('C', '10.1234/c', ref_id='c1') + work('D', ref_id='d0'))
        self.add('b', work('C', '10.1234/c', ref_id='c0') + work('D', '10.1234/d', ref_id='d0'))
        self.add('c')
        self.add('d')

    def add(self, label, refs='', title=None):
        return self.bib.ingest(self.ids[label], tei(title or label.upper(), '10.1234/'+label, references=refs), 'supplied_tei')

    def review(self, source, ref, decision, target=None):
        return self.network.review(self.ids[source], ref, decision, 'Checked original reference', self.ids[target] if target else None)

    def link(self, label, ref):
        return next(x for x in self.network.links() if x['source_document_id'] == self.ids[label] and x['ref_id'] == ref)

    def test_default_excludes_all_unreviewed(self):
        self.assertEqual(self.network.graph()['citation_edges'], [])
        graph = self.network.graph(include_doi=True)
        self.assertEqual(len(graph['citation_edges']), 3)
        first = graph['citation_edges'][0]
        self.assertEqual(first['reference_count'], 2)
        self.assertEqual(graph['coverage']['references'], 5)
        self.assertEqual(graph['coverage']['reference_statuses'], {'doi_match':4,'candidate':1})

    def test_reviews_override_and_reset(self):
        self.review('a','d0','accept','d')
        self.assertTrue(self.link('a','d0')['human_verified'])
        self.review('b','c0','reject')
        self.assertEqual(self.link('b','c0')['effective_status'], 'rejected')
        self.assertEqual(len(self.network.graph()['citation_edges']), 1)
        self.review('b','c0','reset')
        self.assertEqual(self.link('b','c0')['effective_status'], 'doi_match')
        self.assertEqual([x['decision'] for x in self.network.history(self.ids['b'])], ['reject','reset'])

    def test_review_bound_to_both_extraction_versions(self):
        self.review('a','d0','accept','d')
        self.add('d', title='D revised')
        self.assertEqual(self.link('a','d0')['effective_status'], 'stale_review')
        self.assertFalse(self.link('a','d0')['human_verified'])
        self.assertEqual(self.network.graph(include_doi=True)['coverage']['reference_statuses']['stale_review'],1)
        self.review('a','d0','accept','d')
        self.add('a', work('D', '10.1234/d', ref_id='d0'), title='A revised')
        self.assertEqual(self.link('a','d0')['effective_status'],'doi_match')
        self.assertFalse(self.network.history(self.ids['a'])[-1]['source_active'])

    def test_cocitation_coupling_and_degree(self):
        for source in 'ab':
            for target in 'cd':
                self.review(source,target+'0','accept',target)
        graph = self.network.graph()
        self.assertEqual(len(graph['citation_edges']),4)
        self.assertEqual(graph['cocitation'],[{'source':self.ids['c'],'target':self.ids['d'],'weight':2,'shared_documents':[self.ids['a'],self.ids['b']]}])
        self.assertEqual(graph['bibliographic_coupling'],[{'source':self.ids['a'],'target':self.ids['b'],'weight':2,'shared_documents':[self.ids['c'],self.ids['d']]}])
        self.assertEqual([n['incoming'] for n in graph['nodes']],[0,0,2,2])
        self.assertEqual(graph['publications_by_year'],[{'year':2020,'documents':4}])

    def test_invalid_reviews_and_unknown_metadata(self):
        for args in [('a','missing','accept','c'),('a','c0','accept','a'),('a','c0','reject','c'),('a','c0','accept',None)]:
            with self.assertRaises(ValueError):
                self.review(*args)
        with self.assertRaises(ValueError):
            self.network.review(self.ids['a'],'c0','reject','  ')
        self.library.save({'id':'e'*64,'source_name':'e.pdf','title':'E','author_text':'','page_count':1,'text_pages':0,'extractor':'synthetic'},[''])
        graph=self.network.graph()
        self.assertEqual(graph['coverage']['enriched'],4)
        self.assertEqual(graph['publications_by_year'][-1],{'year':None,'documents':1})

    def test_migration_from_v3(self):
        root=self.root/'old'
        root.mkdir()
        db=sqlite3.connect(root/'library.sqlite3')
        try:
            db.executescript(SCHEMA+BIBLIOGRAPHY_SCHEMA+SEMANTIC_SCHEMA+'PRAGMA user_version=3;')
            db.commit()
        finally:
            db.close()
        library=Library(root)
        with library.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],SCHEMA_VERSION)
        self.assertEqual(CitationNetwork(library).graph()['coverage']['documents'],0)


if __name__ == '__main__':
    unittest.main()
