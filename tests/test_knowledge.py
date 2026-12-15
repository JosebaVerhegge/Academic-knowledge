"""Deterministic tests of the knowledge layer against a minimal SQLite fixture."""

from contextlib import contextmanager
import sqlite3
import tempfile
import unittest
from pathlib import Path

from academic_knowledge.knowledge import Knowledge, SCHEMA
from academic_knowledge.projects import digest, LIFECYCLE_SCHEMA


class FixtureLibrary:
    def __init__(self, path):
        self.path = path
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE projects(id INTEGER PRIMARY KEY);
                CREATE TABLE documents(id TEXT PRIMARY KEY,title TEXT NOT NULL);
                CREATE TABLE pages(document_id TEXT REFERENCES documents(id),page_number INTEGER,text TEXT,
                    PRIMARY KEY(document_id,page_number));
                CREATE TABLE research_evidence(id INTEGER PRIMARY KEY,project_id INTEGER REFERENCES projects(id),
                    document_id TEXT,page_number INTEGER,start_char INTEGER,end_char INTEGER,page_sha TEXT,quote TEXT,
                    FOREIGN KEY(document_id,page_number) REFERENCES pages(document_id,page_number));
            ''' + SCHEMA + LIFECYCLE_SCHEMA)
            db.executemany('INSERT INTO projects VALUES (?)',[(1,),(2,)])
            db.executemany('INSERT INTO documents VALUES (?,?)',[('a','Article A'),('b','Article B')])
            for i, project, doc, page, quote in [(1,1,'a',1,'Capital social'),(2,1,'b',1,'Identidad'),(3,2,'a',1,'Capital social')]:
                text=quote+' in sport'
                db.execute('INSERT OR IGNORE INTO pages VALUES (?,?,?)',(doc,page,text))
                db.execute('INSERT INTO research_evidence VALUES (?,?,?,?,?,?,?,?)',
                           (i,project,doc,page,0,len(quote),digest(text),quote))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library=FixtureLibrary(Path(tmp.name)/'fixture.sqlite3')
        self.k=Knowledge(self.library)
        self.k.add_domain('sports_sociology','Sociología del deporte')
        self.capital=self.k.add_term('sports_sociology','concept','es','Capital social','Bourdieu')
        self.identity=self.k.add_term('sports_sociology','concept','es','Identidad')

    def profile(self):
        return {'id':'sociology','version':1,'seed_language':'es','labels':{'es':'Sociología','en':'Sociology'},
                'dimensions':[{'id':'concept','seeds':['Habitus','Poder']}]}

    def statuses(self):
        return {r['id']:r['status'] for r in self.k.snapshot()['assertions']}

    def test_profile_version_and_seed_language(self):
        profile=self.profile()
        one=self.k.import_profile(profile,'en')
        two=self.k.import_profile(profile,'es')
        self.assertEqual(one['term_ids'],two['term_ids'])
        terms=self.k.snapshot()['terms']
        self.assertEqual({t['language'] for t in terms if t['domain_id']=='sociology'},{'es'})
        self.assertEqual(self.k.snapshot()['assertions'],[])
        profile['dimensions'][0]['seeds'].append('Clase social')
        with self.assertRaises(ValueError):
            self.k.import_profile(profile)
        self.assertEqual(len(self.k.snapshot()['profiles']),1)
        profile['version']=2
        self.assertEqual(len(self.k.import_profile(profile)['term_ids']),3)
        self.assertEqual(len(self.k.snapshot()['profiles']),2)

    def test_homonyms_and_explicit_aliases(self):
        self.assertEqual(self.capital,self.k.add_term('sports_sociology','concept','ES',' CAPITAL  SOCIAL ','bourdieu'))
        other=self.k.add_term('sports_sociology','concept','es','Capital social','Putnam')
        self.assertNotEqual(other,self.capital)
        self.k.add_alias(self.capital,'en','Social capital')
        self.k.add_alias(other,'en','Social capital')
        self.assertEqual({t['id'] for t in self.k.snapshot(query='social capital')['terms']},{self.capital,other})

    def test_definitions_and_attribution_are_separate_from_quote(self):
        a=self.k.add_statement(self.capital,'definition','Researcher formulation',1,'Author A')
        b=self.k.add_statement(self.capital,'definition','Alternative formulation',2,'Author B')
        rows=self.k.snapshot()['assertions']
        self.assertEqual([r['id'] for r in rows],[a,b])
        self.assertEqual(rows[0]['quote'],'Capital social')
        self.assertEqual(rows[0]['body'],'Researcher formulation')
        self.assertEqual(rows[0]['attribution'],'Author A')
        self.assertEqual(rows[0]['status'],'candidate')
        self.assertEqual(rows[0]['page_number'],1)
        self.assertEqual(rows[0]['document_id'],'a')

    def test_missing_evidence_and_invalid_terms(self):
        for term,evidence in [(self.capital,99),(999,1)]:
            with self.assertRaises(ValueError):
                self.k.add_statement(term,'argument','Text',evidence)
        with self.assertRaises(ValueError):
            self.k.add_statement(self.capital,'made_up','Text',1)
        with self.assertRaises(ValueError):
            self.k.add_term('unknown','concept','es','X')
        self.assertEqual(self.k.snapshot()['assertions'],[])

    def test_relations_require_reviewed_endpoints_and_history(self):
        a=self.k.add_statement(self.capital,'argument','A',1)
        b=self.k.add_statement(self.identity,'critique','B',2)
        r=self.k.add_argument_relation(b,'questions',a,'Researcher comparison',2)
        with self.assertRaises(ValueError):
            self.k.review(r,'accept','Not yet')
        for key in (a,b,r):
            self.k.review(key,'accept','Original checked by researcher')
        self.assertEqual(self.statuses()[r],'reviewed')
        self.k.review(a,'reject','Reconsidered')
        self.assertEqual(self.statuses()[r],'stale_dependency')
        self.k.review(a,'reset','Reopened')
        self.assertEqual(self.statuses()[a],'candidate')
        self.assertEqual(len(self.k.snapshot()['review_history']),5)

    def test_stale_source_preserves_original_quote(self):
        a=self.k.add_statement(self.capital,'argument','A',1)
        self.k.review(a,'accept','Checked')
        with self.library.connect() as db:
            db.execute("UPDATE pages SET text='Changed text' WHERE document_id='a'")
        row=self.k.snapshot()['assertions'][0]
        self.assertEqual(row['quote'],'Capital social')
        self.assertEqual(row['status'],'stale_source')
        with self.assertRaises(ValueError):
            self.k.review(a,'accept','Attempt')
        with self.assertRaises(ValueError):
            self.k.add_statement(self.capital,'argument','New',1)

    def test_project_boundary_and_term_relations(self):
        a=self.k.add_statement(self.capital,'argument','A',1)
        b=self.k.add_statement(self.identity,'argument','B',3)
        with self.assertRaises(ValueError):
            self.k.add_argument_relation(a,'supports',b,'Cross-project',1)
        with self.assertRaises(ValueError):
            self.k.add_term_relation(self.capital,'related_to',self.capital,'Self link',1)
        r=self.k.add_term_relation(self.capital,'related_to',self.identity,'Connection',1)
        self.assertEqual({x['id'] for x in self.k.snapshot(project=1)['assertions']},{a,r})
        self.assertEqual({x['id'] for x in self.k.snapshot(project=2)['assertions']},{b})
        with self.assertRaises(ValueError):
            self.k.snapshot(project=99)
        self.k.review(r,'accept','Checked')
        self.assertEqual(self.statuses()[r],'reviewed')

    def test_export_contains_provenance_and_no_full_page_text(self):
        self.k.add_statement(self.capital,'result','Observed association',1)
        row=self.k.snapshot()['assertions'][0]
        self.assertNotIn('current_text',row)
        self.assertEqual(row['page_sha'],digest('Capital social in sport'))
        self.assertEqual(row['start_char'],0)
        self.assertEqual(row['end_char'],len('Capital social'))
        self.assertEqual(row['source_status'],'exact_in_extracted_text')


if __name__=='__main__':
    unittest.main()
