"""Persist generated proposals; human edits/imports never imply scientific acceptance."""

import json
import re

from .knowledge import Knowledge, KINDS
from .projects import Projects, clean, digest
from .proposals import parse_response


class ProposalQueue:
    def __init__(self, library):
        self.library = library

    @staticmethod
    def _sources(db, report):
        if Projects._require(db, report['project_id'])['archived']:
            raise ValueError('Restaura el proyecto para trabajar con propuestas')
        term = Knowledge._require(db, 'knowledge_terms', report['term']['id'])
        if any(term[k] != v for k, v in report['term'].items()):
            raise ValueError('El concepto ha cambiado; genera nuevas propuestas')
        for source in report['sources']:
            current = Knowledge._evidence(db, source['id'])
            if current['project_id'] != report['project_id'] or any(current[k] != v for k, v in source.items()):
                raise ValueError('La fuente ha cambiado; genera nuevas propuestas')

    def save(self, report):
        if report.get('status') != 'unreviewed_model_output' or not report.get('sources') or len(report['sources']) > 8:
            raise ValueError('Informe de propuestas no válido')
        if not re.fullmatch('[0-9a-f]{64}', report.get('model', {}).get('digest', '')):
            raise ValueError('Falta la huella del modelo')
        allowed = {s['id'] for s in report['sources']}
        if len(allowed) != len(report['sources']):
            raise ValueError('Fuentes duplicadas')
        proposals = parse_response(json.dumps({'proposals': [{k: p[k] for k in ('kind', 'body', 'evidence_ids')} for p in report['proposals']]}), allowed)
        raw = json.dumps(report, ensure_ascii=False, sort_keys=True)
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            self._sources(db, report)
            old = db.execute('SELECT id FROM proposal_batches WHERE report_sha=?', (digest(raw),)).fetchone()
            if old:
                return old[0]
            batch = db.execute('INSERT INTO proposal_batches(project_id,term_id,report_json,report_sha) VALUES (?,?,?,?)',
                (report['project_id'], report['term']['id'], raw, digest(raw))).lastrowid
            for n, p in enumerate(proposals):
                db.execute('INSERT INTO proposal_items(batch_id,ordinal,kind,body,evidence_json) VALUES (?,?,?,?,?)',
                    (batch, n, p['kind'], p['body'], json.dumps(p['evidence_ids'])))
        return batch

    def list(self, project):
        with self.library.connect() as db:
            Projects._require(db, project)
            result = []
            for r in db.execute('''SELECT i.*,b.report_json FROM proposal_items i JOIN proposal_batches b ON b.id=i.batch_id
                WHERE b.project_id=? ORDER BY i.id DESC''', (project,)):
                item = dict(r)
                item['report'] = json.loads(item.pop('report_json'))
                try:
                    self._sources(db, item['report'])
                    item['sources_current'] = True
                except ValueError:
                    item['sources_current'] = False
                item['events'] = [dict(x) for x in db.execute('SELECT * FROM proposal_events WHERE item_id=? ORDER BY id', (item['id'],))]
                result.append(item)
            return result

    def decide(self, project, item_id, expected_revision, operation, kind, body, reviewer, note):
        if operation not in ('edit', 'discard', 'import'):
            raise ValueError('Decisión no válida')
        reviewer, note = clean(reviewer, 200), clean(note, 4000)
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if Projects._require(db, project)['archived']:
                raise ValueError('Restaura el proyecto para trabajar con propuestas')
            row = db.execute('''SELECT i.*,b.report_json,b.project_id FROM proposal_items i JOIN proposal_batches b ON b.id=i.batch_id
                WHERE i.id=? AND b.project_id=?''', (item_id, project)).fetchone()
            if row is None:
                raise ValueError('Propuesta no encontrada en este proyecto')
            before = dict(row)
            if before['revision'] != expected_revision or before['state'] != 'pending':
                raise ValueError('La propuesta ya ha cambiado. Recarga la bandeja.')
            report = json.loads(before.pop('report_json'))
            after = dict(before)
            after['revision'] += 1
            if operation != 'discard':
                if kind not in KINDS:
                    raise ValueError('Tipo de afirmación no válido')
                after['kind'], after['body'] = kind, clean(body, 2000)
            if operation == 'import':
                self._sources(db, report)
                ids = json.loads(before['evidence_json'])
                assertion = db.execute('''INSERT INTO knowledge_assertions(kind,term_id,predicate,body,attribution,evidence_id)
                    VALUES (?,?,'',?,?,?)''', (kind, report['term']['id'], after['body'],
                    clean('Propuesta de ' + report['model']['model'] + '; incorporada por ' + reviewer, 500), ids[0])).lastrowid
                for evidence in ids[1:]:
                    db.execute("INSERT INTO knowledge_evidence_events(assertion_id,evidence_id,action,note) VALUES (?,?,'attach',?)", (assertion, evidence, 'Fuente de propuesta asistida; ' + note))
                after['assertion_id'], after['state'] = assertion, 'imported'
            elif operation == 'discard':
                after['state'] = 'discarded'
            db.execute('UPDATE proposal_items SET revision=?,kind=?,body=?,state=?,assertion_id=? WHERE id=?',
                (after['revision'], after['kind'], after['body'], after['state'], after['assertion_id'], item_id))
            db.execute('''INSERT INTO proposal_events(item_id,operation,before_json,after_json,reviewer,note)
                VALUES (?,?,?,?,?,?)''', (item_id, operation, json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False), reviewer, note))
        return after
