"""Generate and review local suggestions alongside their captured evidence."""

import json

from .knowledge_web import LABELS
from .proposal_queue import ProposalQueue
from .proposals import propose
from .web import e, hidden, link, url
from .interface import heading


def view(app, project):
    p = app.projects.read(project)
    body = '<p class="breadcrumb">' + link(url('/project', id=project), p['title']) + '</p>' + heading('Propuestas de IA','Revisa las sugerencias y comprueba sus fragmentos de origen. Incorporarlas crea afirmaciones pendientes de revisión.')
    body += '<p>' + link(url('/proposals.json', project=project), 'Exportar propuestas, fuentes e historial (.json)') + '</p>'
    if not p['archived'] and app.proposal_engine is not None:
        terms = app.knowledge.snapshot()['terms']
        sources = [s for s in p['evidence'] if s['source_status'] == 'exact_in_extracted_text']
        if terms and sources:
            body += '<details class="panel"><summary>Generar propuestas con el modelo local</summary><form action="/proposal-action" method="post" data-busy="Generando propuestas locales…">' + hidden('csrf', app.token) + hidden('project', project) + hidden('action', 'generate')
            body += '<label>Concepto<select name="term" required>' + ''.join('<option value="' + e(t['id']) + '">' + e(t['label']) + '</option>' for t in terms) + '</select></label><p>Elige de uno a ocho fragmentos. Solo se utilizarán estos textos.</p>'
            for s in sources:
                body += '<label><input type="checkbox" name="evidence" value="' + e(s['id']) + '"> Página ' + e(s['page_number']) + ': ' + e(s['quote'][:300]) + '</label>'
            body += '<button>Generar propuestas</button><small>Puede tardar unos minutos. El resultado se guarda en esta bandeja.</small></form></details>'
        else:
            body += '<p class="notice">Crea un concepto y guarda al menos un fragmento en este proyecto para generar propuestas.</p>'
    elif app.proposal_engine is None:
        body += '<p class="notice">La generación local no está configurada para esta sesión. Las propuestas guardadas siguen disponibles.</p>'
    items = ProposalQueue(app.library).list(project)
    if not items:
        body += '<p>No hay propuestas guardadas en este proyecto.</p>'
    for item in items:
        report = item['report']
        labels = {'pending': 'Pendiente', 'discarded': 'Descartada', 'imported': 'Incorporada como candidata'}
        body += '<article class="panel"><h2>' + e(report['term']['label']) + ' · ' + e(labels[item['state']]) + '</h2><p class="text">' + e(item['body']) + '</p>'
        ids = json.loads(item['evidence_json'])
        for s in report['sources']:
            if s['id'] in ids:
                body += '<blockquote class="text">' + e(s['quote']) + '</blockquote><p>' + link(url('/document', id=s['document_id'], page=s['page_number'], project=project), 'Comprobar fuente · página ' + str(s['page_number'])) + '</p>'
        body += '<details><summary>Procedencia del modelo</summary><p>' + e(report['model']['model']) + '</p><p><code>' + e(report['model']['digest']) + '</code></p><p>Entrada: <code>' + e(report['input_sha']) + '</code></p><p>' + e(report['generated_at']) + '</p></details>'
        if not item['sources_current']:
            body += '<p class="notice error">La fuente, el concepto o el estado del proyecto ha cambiado. No se puede incorporar esta propuesta.</p>'
        if item['state'] == 'pending' and not p['archived']:
            body += '<details><summary>Revisar propuesta</summary><form action="/proposal-action" method="post">' + hidden('csrf', app.token) + hidden('project', project) + hidden('item', item['id']) + hidden('revision', item['revision'])
            body += '<label>Tipo<select name="kind">' + ''.join('<option value="' + k + '"' + (' selected' if k == item['kind'] else '') + '>' + e(LABELS[k]) + '</option>' for k in ('definition', 'argument', 'hypothesis', 'result', 'critique', 'method')) + '</select></label><label>Texto editable<textarea name="body" required maxlength="2000" rows="5">' + e(item['body']) + '</textarea></label><label>Responsable<input name="reviewer" required maxlength="200"></label><label>Justificación<textarea name="note" required maxlength="4000"></textarea></label><div class="actions"><button name="action" value="edit">Guardar edición</button><button name="action" value="discard" class="secondary">Descartar</button>'
            if item['sources_current']:
                body += '<button name="action" value="import">Incorporar como candidata</button>'
            body += '</div></form></details>'
        if item['assertion_id']:
            body += '<p>' + link(url('/knowledge', project=project, section='statements', term=report['term']['id']), 'Revisar afirmación incorporada') + '</p>'
        if item['events']:
            body += '<details><summary>Historial de decisiones</summary>'
            for event in item['events']:
                body += '<p>' + e(event['operation']) + ' · ' + e(event['reviewer']) + ' · ' + e(event['created_at']) + '</p><p>' + e(event['note']) + '</p>'
            body += '</details>'
        body += '</article>'
    return app.layout('Propuestas de IA', body, '/projects',heading_visible=False)


def submit(app, get, evidence_ids):
    project = int(get('project'))
    if get('action') == 'generate':
        if app.proposal_engine is None:
            raise ValueError('Modelo local no configurado')
        p = app.projects.read(project)
        if p['archived'] or not set(evidence_ids) <= {s['id'] for s in p['evidence']}:
            raise ValueError('Selecciona fragmentos actuales de este proyecto')
        report = propose(app.library, int(get('term')), evidence_ids, app.proposal_engine)
        ProposalQueue(app.library).save(report)
    else:
        ProposalQueue(app.library).decide(project, int(get('item')), int(get('revision')), get('action'), get('kind'), get('body'), get('reviewer'), get('note'))
    return project
