"""Small, server-rendered controls for resuming a project, without a model."""

import secrets

from .web import e, link, url


def reader_marker(app, research, document, page, text):
    from .project_web import form
    from .projects import digest
    if not research or research['archived'] or document not in {d['id'] for d in research['documents']}:
        return ''
    position = research['reading_position']
    current = position and (position['document_id'],position['page_number'],position['page_sha']) == (document,page,digest(text))
    body = '<section class="panel"><h2>Punto de lectura</h2><p class="muted">En «' + e(research['title']) + '».</p>'
    if current:
        body += '<p>Continuarás desde esta página.</p>'
    else:
        body += form(app, 'bookmark', '<button class="secondary">Continuar desde aquí la próxima vez</button>',
                     project=research['id'], document=document, page=page, page_sha=digest(text),
                     revision=position['revision'] if position else 0, return_reader='1')
    return body + '</section>'


def resume(app, project):
    from .project_web import form
    p = project
    titles = {d['id']: d['metadata'].get('title') or d['title'] for d in p['documents']}
    position = p['reading_position']
    pending = [t for t in p['tasks'] if not t['done']]
    completed = [t for t in p['tasks'] if t['done']]
    body = '<section class="panel" id="resume">'
    if position:
        body += '<h2>Retomar investigación</h2><p>' + e(titles[position['document_id']]) + ' · página ' + e(position['page_number']) + '</p>'
        if position['source_status'] == 'changed':
            body += '<p class="notice">El texto de esta página ha cambiado desde que guardaste el punto de lectura.</p>'
        body += '<div class="actions"><a class="button" href="' + e(url('/document',id=position['document_id'],page=position['page_number'],project=p['id'])) + '">Continuar lectura →</a></div>'
    def task_row(task):
        label = 'Reabrir' if task['done'] else 'Completar'
        control = '' if p['archived'] else form(app,'task_set','<button class="quiet" aria-label="' + e(label + ': ' + task['body'][:100]) + '">' + label + '</button>',
            project=p['id'],task=task['id'],done=0 if task['done'] else 1,revision=task['revision'])
        return '<article class="resume-step"><p class="text">' + e(task['body']) + '</p>' + control + '</article>'
    if pending:
        body += '<h3>Próximos pasos <span class="tag">' + e(len(pending)) + '</span></h3>' + ''.join(task_row(t) for t in pending[:3])
        if len(pending) > 3:
            body += '<details><summary>Ver los demás pasos (' + e(len(pending)-3) + ')</summary>' + ''.join(task_row(t) for t in pending[3:]) + '</details>'
    if not p['archived']:
        body += '<details><summary>Añadir próximo paso</summary>' + form(app,'task_add',
            '<label>¿Qué quieres hacer después?<textarea name="body" required maxlength="1000" rows="2" placeholder="Por ejemplo: contrastar este fragmento con el segundo artículo."></textarea></label><button>Guardar paso</button>',
            project=p['id'],request_key=secrets.token_urlsafe(18)) + '</details>'
    if completed:
        body += '<details><summary>Pasos completados (' + e(len(completed)) + ')</summary>' + ''.join(task_row(t) for t in reversed(completed)) + '</details>'
    activity = []
    for item in p['evidence']:
        activity.append((item['created_at'], item['id'], link(url('/document',id=item['document_id'],page=item['page_number'],project=p['id']), 'Fragmento guardado · ' + titles[item['document_id']])))
    for item in p['notes']:
        activity.append((item['created_at'], item['id'], link(url('/project',id=p['id'],tab='notes')+'#note-'+str(item['id']), 'Nota · ' + item['body'][:100])))
    if activity:
        body += '<details><summary>Fragmentos y notas recientes</summary><ul>' + ''.join('<li>' + label + '</li>' for _,__,label in sorted(activity, key=lambda a:(a[0],a[1]), reverse=True)[:5]) + '</ul></details>'
    if not position and not pending:
        body = body.replace('<section class="panel" id="resume">', '<details class="panel" id="resume"><summary>Próximos pasos y actividad</summary>',1)
        return body + '</details>'
    return body + '</section>'
