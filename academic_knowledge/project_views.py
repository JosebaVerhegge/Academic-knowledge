"""Project workspaces with one activity per tab."""

import json

from .interface import empty, heading, tabs
from .library_web import documents
from .web import e, hidden, link, table, url


def project_tabs(project, active):
    return tabs([(key, label, url('/project', id=project, tab=key)) for key, label in
                 [('articles', 'Artículos'), ('fragments', 'Fragmentos'), ('notes', 'Notas')]] +
                [('statements', 'Afirmaciones', url('/knowledge', project=project, section='statements')),
                 ('proposals', 'Propuestas de IA', url('/proposals', project=project)),
                 ('report', 'Informe', url('/project-report', project=project)),
                 ('map', 'Mapa', url('/knowledge-map', project=project)),
                 ('search', 'Buscar en el proyecto', url('/search', project=project))], active)


def fields(title='', question='', description=''):
    return '<label>Título del proyecto<input name="title" required maxlength="200" value="' + e(title) + '"></label><label>Pregunta de investigación (opcional)<textarea name="question" maxlength="2000" rows="2">' + e(question) + '</textarea></label><details><summary>Descripción adicional</summary><label><textarea aria-label="Descripción" name="description" maxlength="8000" rows="3">' + e(description) + '</textarea></label></details>'


def query_row(query):
    specification = json.loads(query['filters_json'])
    scope = specification.pop('_scope_project',None)
    target = {'q':query['query'],'mode':query['mode'],**specification}
    if scope is not None:
        target['project'] = scope
    labels = {'text':'Palabras del texto','semantic':'Por significado','hybrid':'Palabras y significado'}
    corpus = specification.pop('corpus', '')
    scope_label = 'Corpus ' + corpus if corpus else 'Proyecto seleccionado' if scope is not None else 'Toda la biblioteca'
    if corpus and scope is not None:
        scope_label += ' · Proyecto seleccionado'
    year_from, year_to = specification.pop('year_from', ''), specification.pop('year_to', '')
    if year_from and year_to:
        scope_label += ' · ' + year_from + '–' + year_to
    elif year_from:
        scope_label += ' · Desde ' + year_from
    elif year_to:
        scope_label += ' · Hasta ' + year_to
    return link(url('/search',**target),query['query']), e(labels[query['mode']]), e(scope_label + (' · ' + ', '.join(specification.values()) if specification else ''))


def list_view(app, archived=False):
    from .project_web import form
    projects = [p for p in app.projects.list(include_archived=archived) if bool(p['archived']) == archived]
    create = '<details class="popover"><summary class="button">＋ Nuevo proyecto</summary><div class="popover-content"><h2>Nuevo proyecto</h2>' + form(app, 'create', fields() + '<div class="actions"><button>Crear proyecto</button></div>') + '</div></details>'
    body = heading('Proyectos', 'Reúne artículos, fragmentos y notas alrededor de una pregunta.', create)
    body += tabs([('active', 'En curso', '/projects'), ('archived', 'Archivados', '/projects?archived=1')], 'archived' if archived else 'active')
    body += '<div class="project-grid">'
    for p in projects:
        body += '<a class="project-card" href="' + e(url('/project', id=p['id'])) + '"><h2>' + e(p['title']) + '</h2><p>' + e(p['question'] or 'Añade artículos y empieza a guardar fragmentos.') + '</p><small>' + e(p['documents']) + ' artículos · ' + e(p['evidence']) + ' fragmentos</small></a>'
    body += '</div>'
    if not projects:
        body += '<section class="panel">' + empty('Sin proyectos archivados' if archived else 'Empieza con una pregunta', 'Aquí aparecerán los proyectos que archives. Podrás restaurarlos cuando quieras.' if archived else 'Crea un proyecto y reúne los artículos y fragmentos que te ayuden a responderla.') + '</section>'
    return app.layout('Proyectos', body, '/projects', heading_visible=False)


def detail_view(app, project, tab='articles'):
    from .project_web import form
    if tab not in ('articles', 'fragments', 'notes', 'queries', 'settings'):
        raise ValueError('Sección de proyecto no válida')
    p = app.projects.read(project)
    menu = '<details class="popover menu"><summary class="button secondary">Opciones</summary><div class="popover-content">' + link(url('/project', id=project, tab='settings'), 'Editar proyecto') + link(url('/project', id=project, tab='queries'), 'Búsquedas guardadas') + link(url('/project-report', project=project), 'Ver y exportar informe') + link(url('/project.ris', id=project), 'Exportar bibliografía (.ris)') + link(url('/project.json', id=project), 'Exportar proyecto (.json)') + '</div></details>'
    body = '<p class="breadcrumb">' + link('/projects', 'Proyectos') + '</p>' + heading(p['title'], p['question'], menu)
    if p['archived']:
        body += '<div class="notice">Proyecto archivado. Su contenido se conserva.' + form(app, 'restore', '<button class="secondary">Restaurar proyecto</button>', project=project, revision=p['revision']) + '</div>'
    body += project_tabs(project, tab)
    docs = p['documents']
    if tab == 'articles':
        from .continuation_web import resume
        body += resume(app, p)
        remaining = [d for d in documents(app) if d['id'] not in {x['id'] for x in docs}]
        if remaining and not p['archived']:
            opts = ''.join('<option value="' + e(d['id']) + '">' + e(d['title']) + '</option>' for d in remaining)
            body += '<details class="panel"><summary>＋ Añadir artículos de la biblioteca</summary>' + form(app, 'document', '<label>Buscar artículo<input type="search" data-filter-select="project-articles" placeholder="Filtrar por título"></label><label>Artículo<select id="project-articles" name="document" size="5" required>' + opts + '</select></label><button>Añadir artículo</button>', project=project) + '</details>'
        if docs:
            rows = [(link(url('/document', id=d['id'], project=project), d['metadata'].get('title') or d['title']) + '<p class="byline">' + e('; '.join(a['name'] for a in d['metadata'].get('authors', [])) or d['author_text']) + '</p>', e(d['metadata'].get('year') or '—'), e(d['page_count'])) for d in docs]
            body += '<section class="panel library-panel">' + table(['Artículo', 'Año', 'Páginas'], rows) + '</section>'
        else:
            body += '<section class="panel">' + empty('Añade los primeros artículos', 'Elige artículos de tu biblioteca o guarda un fragmento mientras lees. El artículo se incorporará automáticamente.', link('/', 'Ir a la biblioteca →')) + '</section>'
    elif tab == 'fragments':
        if not p['evidence']:
            body += '<section class="panel">' + empty('Aquí estarán tus fragmentos', 'Abre un artículo, selecciona un pasaje y guárdalo en este proyecto.', link(url('/project', id=project), 'Ver artículos →')) + '</section>'
        else:
            titles = {d['id']: d['metadata'].get('title') or d['title'] for d in docs}
            body += '<section class="panel"><h2>Fragmentos guardados <span class="tag">' + e(len(p['evidence'])) + '</span></h2>'
            for item in p['evidence']:
                body += '<article class="reference"><p><small>' + link(url('/document', id=item['document_id'], page=item['page_number'], project=project), titles[item['document_id']] + ' · página ' + str(item['page_number'])) + '</small></p>'
                if item['source_status'] != 'exact_in_extracted_text':
                    body += '<p class="notice error">La fuente ha cambiado. Revisa este fragmento en el artículo.</p>'
                body += '<blockquote class="text">' + e(item['quote']) + '</blockquote>'
                if item['interpretation']:
                    body += '<p class="text">' + e(item['interpretation']) + '</p>'
                if item['tag']:
                    body += '<span class="tag">' + e(item['tag']) + '</span>'
                body += '</article>'
            body += '</section>'
    elif tab == 'notes':
        if not p['archived']:
            body += '<details class="panel"' + (' open' if not p['notes'] else '') + '><summary>＋ Nueva nota</summary>' + form(app, 'note', '<label>Tu nota<textarea name="body" required maxlength="12000" rows="5" placeholder="Ideas, preguntas o próximos pasos…"></textarea></label><button>Guardar nota</button>', project=project) + '</details>'
        for n in reversed(p['notes']):
            body += '<article class="panel" id="note-' + e(n['id']) + '"><small>' + e(n['created_at']) + '</small><p class="text">' + e(n['body']) + '</p></article>'
    elif tab == 'queries':
        body += '<section class="panel"><h2>Búsquedas guardadas</h2><p class="muted">Al guardar de nuevo la misma consulta y modo, se actualizan sus filtros.</p>' + table(['Consulta', 'Búsqueda', 'Ámbito y filtros'], [query_row(q) for q in p['queries']], 'Guarda una búsqueda desde sus resultados para volver a ejecutarla más adelante.') + '</section>'
    else:
        if not p['archived']:
            body += '<section class="panel"><h2>Editar proyecto</h2>' + form(app, 'edit', fields(p['title'], p['question'], p['description']) + '<div class="actions"><button>Guardar cambios</button></div>', project=project, revision=p['revision']) + '</section><details class="panel"><summary>Archivar proyecto</summary><div class="detail-body"><p class="muted">Dejará de aparecer entre los proyectos en curso. Sus artículos, fragmentos y notas se conservan y podrás restaurarlo.</p>' + form(app, 'archive', '<button class="secondary">Archivar proyecto</button>', project=project, revision=p['revision']) + '</div></details>'
        if p['history']:
            body += '<details class="panel"><summary>Historial del proyecto</summary><div class="detail-body">' + table(['Acción', 'Fecha'], [(e({'edit':'Edición','archive':'Archivado','restore':'Restauración'}[h['operation']]), e(h['created_at'])) for h in p['history']]) + '</div></details>'
    return app.layout(p['title'], body, '/projects', heading_visible=False)
