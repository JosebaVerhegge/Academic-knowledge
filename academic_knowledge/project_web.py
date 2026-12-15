"""Research views for the private local browser application."""

from .projects import digest
from .web import e, hidden, link, table, url


def project_select(app, selected=None):
    projects = app.projects.list()
    if selected is None and len(projects) == 1:
        selected = projects[0]['id']
    return '<select name="project" required><option value="">Seleccionar proyecto</option>' + ''.join(
        f'<option value="{p["id"]}"' + (' selected' if p['id'] == selected else '') + f'>{e(p["title"])}</option>' for p in projects) + '</select>'


def form(app, action, contents, **fields):
    return '<form method="post" action="/project-action">' + hidden('csrf', app.token) + hidden('action', action) + ''.join(
        hidden(k,v) for k,v in fields.items()) + contents + '</form>'


def list_view(app, archived=False):
    from .project_views import list_view as render
    return render(app, archived)


def detail_view(app, project, tab='articles'):
    from .project_views import detail_view as render
    return render(app, project, tab)


def document_form(app, doc, page, text, project=None, draft=None):
    if project is not None and app.projects.read(project)['archived']:
        return '<section class="panel"><h2>Proyecto archivado</h2><p class="muted">Restaura el proyecto para guardar nuevos fragmentos.</p>' + link(url('/project',id=project), 'Ver proyecto') + '</section>'
    if not app.projects.list():
        return '<section class="panel"><h2>Tu investigación</h2><p class="muted">Crea un proyecto para reunir tus lecturas y fragmentos.</p>'+link('/projects','Crear un proyecto →')+'</section>'
    draft = draft or {}
    body = '<section class="panel" id="research"><h2>Tu investigación</h2>'
    if text.strip():
        body += '<details id="evidence-details"' + (' open' if draft else '') + '><summary>Guardar fragmento</summary>' + form(app,'evidence','<label>Proyecto'+project_select(app, project)+'</label><label>Fragmento exacto<textarea id="evidence-quote" name="quote" required maxlength="12000" rows="4" placeholder="Selecciona texto del artículo o pégalo aquí.">'+e(draft.get('quote',''))+'</textarea></label><details><summary>Añadir interpretación o etiqueta</summary><div class="detail-body"><label>Interpretación personal<textarea name="interpretation" maxlength="12000" rows="3">'+e(draft.get('interpretation',''))+'</textarea></label><label>Etiqueta<input name="tag" maxlength="100" value="'+e(draft.get('tag',''))+'"></label></div></details><div class="actions"><button>Guardar fragmento</button></div><p class="muted"><small>El artículo se añadirá al proyecto al guardar.</small></p>',document=doc,page=page,page_sha=digest(text),return_reader='1')+'</details>'
    body += '<div class="form-section"><details><summary>Añadir artículo al proyecto</summary>' + form(app,'document','<label>Proyecto'+project_select(app, project)+'</label><button class="secondary">Añadir a colección</button>',document=doc,page=page,return_reader='1') + '</details></div>'
    body += '<div class="form-section"><details><summary>Escribir una nota</summary>' + form(app,'note','<label>Proyecto'+project_select(app, project)+'</label><label>Nota<textarea name="body" required maxlength="12000" rows="3"></textarea></label><button class="secondary">Guardar nota</button>',document=doc,page=page,return_reader='1') + '</details></div>'
    return body+'</section>'


def query_form(app, query, mode, project=None, filters=None):
    if not app.projects.list():
        return ''
    return '<details class="popover"><summary>Guardar búsqueda</summary><div class="popover-content">'+form(app,'query','<label>Guardar en el proyecto'+project_select(app, project)+'</label><button>Guardar consulta</button>',query=query,mode=mode,scope_project=project or '', **(filters or {}))+'</div></details>'


def submit(app, get):
    action = get('action')
    if action=='create':
        return app.projects.create(get('title'),get('question'),get('description'))
    project = int(get('project'))
    if action in ('edit', 'archive', 'restore'):
        app.projects.change(project, action, int(get('revision')), get('title'), get('question'), get('description'))
    elif action=='document':
        app.projects.add_document(project,get('document'))
    elif action=='note':
        app.projects.add_note(project,get('body'))
    elif action=='evidence':
        sha = get('page_sha')
        if len(sha)!=64:
            raise ValueError('Missing source page fingerprint')
        app.projects.add_evidence(project,get('document'),int(get('page')),get('quote'),get('interpretation'),get('tag'),expected_sha=sha,browser_text=True)
    elif action=='query':
        from .search_filters import FILTER_FIELDS
        app.projects.save_query(project, get('query'), get('mode'), {key: get(key) for key in FILTER_FIELDS},
                                scope_project=int(get('scope_project')) if get('scope_project') else None)
    elif action == 'bookmark':
        from .continuation import bookmark
        bookmark(app.projects,project,get('document'),int(get('page')),get('page_sha'),int(get('revision')))
    elif action == 'task_add':
        from .continuation import add_task
        add_task(app.projects,project,get('body'),get('request_key'))
    elif action == 'task_set':
        from .continuation import set_task
        set_task(app.projects,project,int(get('task')),int(get('done')),int(get('revision')))
    else:
        raise ValueError('Unknown research action')
    return project
