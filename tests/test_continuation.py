"""Resume state persists, respects project boundaries and rejects stale writes."""

import json
import unittest

from academic_knowledge.continuation import add_task, bookmark, set_task
from academic_knowledge.projects import Projects, digest
from academic_knowledge.store import Library
import test_reader_workflow as reader_fixture


class ContinuationTests(unittest.TestCase):
    setUp = reader_fixture.ReaderWorkflowTests.setUp
    request = reader_fixture.ReaderWorkflowTests.request

    def mark(self, page=1, revision=0, **changes):
        return {'csrf':self.app.token,'action':'bookmark','project':self.project,
                'document':self.doc,'page':page,'page_sha':digest(self.library.page(self.doc,page)['text']),
                'revision':revision,'return_reader':'1', **changes}

    def test_explicit_reading_point_survives_reopen_without_get_writes(self):
        path = '/document?id='+self.doc+'&project='+str(self.project)
        self.assertNotIn('Continuar desde aquí',self.request(path)[2])
        self.assertEqual(self.request('/project-action',self.mark())[0],400)
        self.projects.add_document(self.project,self.doc)
        before = self.projects.read(self.project)
        self.assertIn('Continuar desde aquí',self.request(path)[2])
        self.assertEqual(self.projects.read(self.project),before)
        self.assertEqual(self.request('/project-action',self.mark(csrf='bad'))[0],403)
        status,headers,_ = self.request('/project-action',self.mark(page=2))
        self.assertEqual(status,303)
        self.assertIn('page=2',headers['Location'])
        self.assertIn('Punto de lectura guardado',self.request(headers['Location'])[2])
        self.request(path)
        p = Projects(Library(self.library.root)).read(self.project)
        self.assertEqual(p['reading_position']['page_number'],2)
        self.assertEqual(p['reading_position']['revision'],1)
        html = self.request('/project?id='+str(self.project))[2]
        self.assertIn('Continuar lectura',html)
        exported = json.loads(self.request('/project.json?id='+str(self.project))[2])
        self.assertEqual(exported['reading_position'],p['reading_position'])
        other = self.projects.create('Otro proyecto')
        self.assertIsNone(self.projects.read(other)['reading_position'])

    def test_bookmark_retries_conflicts_changed_source_and_archive(self):
        self.projects.add_document(self.project,self.doc)
        sha = digest(self.library.page(self.doc,1)['text'])
        args = self.projects,self.project,self.doc,1,sha,0
        self.assertEqual(bookmark(*args),1)
        self.assertEqual(bookmark(*args),1)
        self.assertEqual(self.request('/project-action',self.mark(page=2))[0],400)
        self.assertEqual(self.projects.read(self.project)['reading_position']['page_number'],1)
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=? WHERE document_id=? AND page_number=1',('Changed',self.doc))
        self.assertEqual(self.projects.read(self.project)['reading_position']['source_status'],'changed')
        self.assertIn('ha cambiado',self.request('/project?id='+str(self.project))[2])
        with self.assertRaises(ValueError):
            bookmark(*args)
        self.projects.change(self.project,'archive',0)
        self.assertEqual(self.request('/project-action',self.mark(page=2,revision=1))[0],400)

    def test_tasks_are_idempotent_reversible_scoped_and_exported(self):
        fields = {'csrf':self.app.token,'action':'task_add','project':self.project,
                  'body':'Contrastar <script>alert(1)</script>', 'request_key':'a'*24}
        for _ in range(2):
            self.assertEqual(self.request('/project-action',fields)[0],303)
        task = self.projects.read(self.project)['tasks'][0]
        self.assertEqual(len(self.projects.read(self.project)['tasks']),1)
        html = self.request('/project?id='+str(self.project))[2]
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>alert(1)</script>',html)
        self.assertEqual(self.request('/project-action',{**fields,'body':'Different'})[0],400)
        toggle = {'csrf':self.app.token,'action':'task_set','project':self.project,
                  'task':task['id'],'done':1,'revision':1}
        self.assertEqual(self.request('/project-action',toggle)[0],303)
        self.assertEqual(self.request('/project-action',toggle)[0],303)
        other = self.projects.create('Other')
        with self.assertRaises(ValueError):
            set_task(self.projects,other,task['id'],0,2)
        with self.assertRaises(ValueError):
            set_task(self.projects,self.project,task['id'],0,1)
        set_task(self.projects,self.project,task['id'],0,2)
        exported = json.loads(self.request('/project.json?id='+str(self.project))[2])
        self.assertEqual(exported['tasks'][0]['done'],0)
        self.assertEqual([e['done'] for e in exported['task_history']],[0,1,0])
        self.projects.change(self.project,'archive',0)
        with self.assertRaises(ValueError):
            add_task(self.projects,self.project,'After archive','b'*24)

    def test_reader_preserves_crlf_and_unicode_source_for_selection(self):
        text = 'Inicio\r\n\U0001f3c0 Identidad\rFinal <texto>'
        with self.library.connect() as db:
            db.execute('UPDATE pages SET text=? WHERE document_id=? AND page_number=1',(text,self.doc))
        html = self.request('/document?id='+self.doc)[2]
        self.assertIn('Inicio&#13;\n\U0001f3c0 Identidad&#13;Final &lt;texto&gt;',html)
        self.assertIn(digest(text),html)
        fields = {'csrf':self.app.token,'action':'evidence','project':self.project,
                  'document':self.doc,'page':1,'page_sha':digest(text),'quote':text.replace('\r\n','\n').replace('\r','\n')}
        self.assertEqual(self.request('/project-action',fields)[0],303)
        saved = self.projects.read(self.project)['evidence'][0]
        self.assertEqual(saved['quote'],text)
        self.assertEqual(saved['end_char'],len(text))
