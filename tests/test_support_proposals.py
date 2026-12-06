"""Supplementary evidence and local proposal tests with isolated SQLite fixtures."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from academic_knowledge.knowledge import Knowledge
from academic_knowledge.proposals import LocalOllama, parse_response, propose
from test_knowledge import FixtureLibrary


class SupportProposalTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library=FixtureLibrary(Path(tmp.name)/'test.sqlite3')
        self.k=Knowledge(self.library)
        self.k.add_domain('sports','Sport')
        self.term=self.k.add_term('sports','concept','es','Capital social')
        self.other=self.k.add_term('sports','concept','es','Identidad')

    def rows(self):
        return {r['id']:r for r in self.k.snapshot()['assertions']}

    def test_multiple_sources_reopen_and_preserve_history(self):
        a=self.k.add_statement(self.term,'argument','Researcher formulation',1)
        self.k.review(a,'accept','Checked')
        self.k.change_evidence(a,2,'attach','Additional source')
        r=self.rows()[a]
        self.assertEqual(r['status'],'candidate')
        self.assertEqual(r['supporting_evidence'][0]['quote'],'Identidad')
        self.k.review(a,'accept','Both checked')
        self.assertEqual(self.rows()[a]['status'],'reviewed')
        self.k.change_evidence(a,2,'detach','Not relevant')
        self.assertEqual(self.rows()[a]['supporting_evidence'],[])
        self.assertEqual(self.rows()[a]['status'],'candidate')
        self.assertEqual([x['action'] for x in self.k.snapshot()['evidence_history']],['attach','detach'])
        self.assertEqual(self.k.snapshot(project=2)['evidence_history'],[])

    def test_invalid_support_and_stale_sources(self):
        a=self.k.add_statement(self.term,'definition','Definition',1)
        for evidence,action in [(1,'attach'),(3,'attach'),(99,'attach'),(2,'detach')]:
            with self.assertRaises(ValueError):
                self.k.change_evidence(a,evidence,action,'Invalid')
        self.k.change_evidence(a,2,'attach','Checked')
        with self.assertRaises(ValueError):
            self.k.change_evidence(a,2,'attach','Duplicate')
        self.k.review(a,'accept','Checked')
        with self.library.connect() as db:
            db.execute("UPDATE pages SET text='Changed' WHERE document_id='b'")
        self.assertEqual(self.rows()[a]['status'],'stale_source')
        self.assertEqual(self.rows()[a]['primary_source_status'],'exact_in_extracted_text')
        with self.assertRaises(ValueError):
            self.k.review(a,'accept','Stale')
        self.k.change_evidence(a,2,'detach','Stale source')
        self.k.review(a,'accept','Checked remaining source')
        self.assertEqual(self.rows()[a]['status'],'reviewed')

    def test_dependent_relation_requires_fresh_review(self):
        a=self.k.add_statement(self.term,'argument','A',1)
        b=self.k.add_statement(self.other,'argument','B',2)
        r=self.k.add_argument_relation(a,'questions',b,'Relation',1)
        for key in (a,b,r):
            self.k.review(key,'accept','Checked')
        self.k.change_evidence(a,2,'attach','New source')
        self.assertEqual(self.rows()[r]['status'],'stale_dependency')
        self.k.review(a,'accept','Checked')
        self.assertEqual(self.rows()[r]['status'],'stale_dependency')
        self.k.review(r,'accept','Compared again')
        self.assertEqual(self.rows()[r]['status'],'reviewed')

    def test_model_output_checked_and_no_database_writes(self):
        class Engine:
            def generate(self,prompt):
                context=json.loads(prompt)
                assert context['sources'][0]['quote']=='Capital social'
                return json.dumps({'proposals':[{'kind':'argument','body':'Candidate','evidence_ids':[1,2]}]}),{'engine':'fixture'}
        report=propose(self.library,self.term,[1,2],Engine())
        self.assertEqual(report['proposals'][0]['status'],'unreviewed_model_proposal')
        self.assertEqual(report['project_id'],1)
        self.assertEqual(len(report['input_sha']),64)
        self.assertEqual(self.rows(),{})
        for ids in ([1,3],[1,1],[99],[]):
            with self.assertRaises(ValueError):
                propose(self.library,self.term,ids,Engine())

    def test_invalid_model_output_rejected(self):
        for item in ({'kind':'argument','body':'A','evidence_ids':[99]},
                     {'kind':'argument','body':'A','evidence_ids':[True]},
                     {'kind':'argument','body':'A','evidence_ids':[1,1]},
                     {'kind':'unsupported','body':'A','evidence_ids':[1]},
                     {'kind':'result','body':'','evidence_ids':[1]},
                     {'kind':'argument','body':'A','evidence_ids':[1],'reviewed':True}):
            with self.assertRaises(ValueError):
                parse_response(json.dumps({'proposals':[item]}),{1})
        with self.assertRaises(ValueError):
            parse_response('{"proposals":[],"proposals":[]}',{1})
        self.assertEqual(parse_response('{"proposals":[]}',{1}),[])

    def test_source_changes_during_model_call(self):
        library=self.library
        class Engine:
            def generate(self,prompt):
                with library.connect() as db:
                    db.execute("UPDATE pages SET text='Changed' WHERE document_id='a'")
                return '{"proposals":[]}',{'engine':'fixture'}
        with self.assertRaises(ValueError):
            propose(self.library,self.term,[1],Engine())

    @patch('academic_knowledge.proposals.http.client.HTTPConnection')
    def test_local_adapter_checks_model_and_structured_output(self,connection):
        with self.assertRaises(ValueError):
            LocalOllama('qwen3:4b')
        with self.assertRaises(ValueError):
            LocalOllama('qwen3:cloud',offline_confirmed=True)
        adapter=LocalOllama('qwen3:4b',offline_confirmed=True)
        instance=connection.return_value
        response=instance.getresponse.return_value
        response.status=200
        tags={'models':[{'name':'qwen3:4b','size':100,'digest':'a'*64,'details':{'format':'gguf'}}]}
        output={'model':'qwen3:4b','done':True,'done_reason':'stop','response':'{"proposals":[]}'}
        response.read.side_effect=[json.dumps(x).encode() for x in (tags,{},output,tags,{})]
        raw,meta=adapter.generate('fixture')
        self.assertEqual(raw,'{"proposals":[]}')
        self.assertEqual(meta['digest'],'a'*64)
        self.assertEqual(connection.call_count,5)
        self.assertTrue(all(c.args==('127.0.0.1',11434) for c in connection.call_args_list))
        payload=json.loads(instance.request.call_args_list[2].kwargs['body'])
        self.assertFalse(payload['stream'])
        self.assertEqual(payload['format']['type'],'object')
        self.assertEqual(instance.close.call_count,5)

    @patch('academic_knowledge.proposals.http.client.HTTPConnection')
    def test_local_adapter_rejects_redirect_and_remote_model(self,connection):
        adapter=LocalOllama('qwen3:4b',offline_confirmed=True)
        response=connection.return_value.getresponse.return_value
        response.status=302
        with self.assertRaises(RuntimeError):
            adapter.generate('fixture')
        response.status=200
        response.read.return_value=json.dumps({'models':[{'name':'qwen3:4b','size':100,'digest':'a'*64,'details':{'format':'gguf'},'remote_host':'example.com'}]}).encode()
        with self.assertRaises(ValueError):
            adapter.generate('fixture')
        self.assertEqual(connection.return_value.request.call_count,2)


if __name__=='__main__':
    unittest.main()
