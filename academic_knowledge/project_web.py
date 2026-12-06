"""Research views for the private local browser application."""

from .projects import digest
from .web import e, hidden, link, table, url


def project_select(app):
    return '<select name="project" required><option value="">Seleccionar proyecto</option>' + ''.join(
        f'<option value="{p["id"]}">{e(p["title"])}</option>' for p in app.projects.list()) + '</select>'


def form(app, action, contents, **fields):
    return '<form method="post" action="/project-action">' + hidden('csrf', app.token) + hidden('action', action) + ''.join(
        hidden(k,v) for k,v in fields.items()) + contents + '</form>'


def list_view(app):
    rows = [(link(url('/project',id=p['id']),p['title']),e(p['question']),e(p['documents']),e(p['evidence'])) for p in app.projects.list()]
    body = '<p class="muted">Organiza preguntas, colecciones y evidencias sin modificar el corpus original.</p><section class="panel"><h2>Proyectos de investigación</h2>' + table(['Proyecto','Pregunta','Artículos','Evidencias'],rows) + '</section>'
    body += '<section class="panel"><h2>Nuevo proyecto</h2>' + form(app,'create','<label>Título<input name="title" required maxlength="200"></label><label>Pregunta de investigación<textarea name="question" maxlength="2000" rows="2"></textarea></label><label>Descripción<textarea name="description" maxlength="8000" rows="3"></textarea></label><button>Crear proyecto</button>') + '</section>'
    return app.layout('Investigar',body,'/projects')


def detail_view(app, project):
    p = app.projects.read(project)
    body = '<p>' + link('/projects','← Todos los proyectos') + '</p><section class="panel"><h2>Pregunta de investigación</h2><p class="text">' + e(p['question'] or 'Sin pregunta definida') + '</p><p class="text">' + e(p['description']) + '</p><div class="actions">' + link(url('/project.json',id=project),'Exportar proyecto JSON') + ' · ' + link(url('/project.ris',id=project),'Exportar referencias RIS') + '</div><p class="muted">Las exportaciones pueden contener material privado.</p></section>'
    if app.knowledge is not None:
        body += '<p>' + link(url('/knowledge',project=project),'Explorar conocimiento del proyecto') + '</p>'
    docs = p['documents']
    body += '<section class="panel"><h2>Colección de artículos</h2>' + table(['Publicación','Páginas'],[(link(url('/document',id=d['id']),d['metadata'].get('title') or d['title']),e(d['page_count'])) for d in docs])
    remaining = [d for d in app.library.documents() if d['id'] not in {x['id'] for x in docs}]
    if remaining:
        opts = ''.join(f'<option value="{e(d["id"])}">{e(d["title"])}</option>' for d in remaining)
        body += form(app,'document','<label>Añadir de la biblioteca<select name="document" required><option value="">Seleccionar artículo</option>'+opts+'</select></label><button>Añadir artículo</button>',project=project)
    body += '</section><section class="panel"><h2>Evidencias</h2><p class="muted">Una coincidencia textual no certifica que el argumento sea correcto ni que el PDF se haya revisado.</p>'
    titles = {d['id']:d['metadata'].get('title') or d['title'] for d in docs}
    for item in p['evidence']:
        source = link(url('/document',id=item['document_id'],page=item['page_number']),titles[item['document_id']]+' · página '+str(item['page_number']))
        status = 'Coincide con texto extraído' if item['source_status']=='exact_in_extracted_text' else 'Extracción modificada: revisar original'
        body += '<article class="reference"><p>'+source+' <span class="tag">'+e(status)+'</span></p><blockquote class="text">'+e(item['quote'])+'</blockquote><p class="muted">Etiqueta: '+e(item['tag'] or 'Sin etiqueta')+'</p><p class="text">'+e(item['interpretation'])+'</p></article>'
    if not p['evidence']:
        body += '<p class="muted">Abre una publicación y guarda un fragmento desde su lector.</p>'
    body += '</section><section class="panel"><h2>Notas del investigador</h2>'
    for n in p['notes']:
        body += '<article class="reference"><small>'+e(n['created_at'])+'</small><p class="text">'+e(n['body'])+'</p></article>'
    body += form(app,'note','<label>Nueva nota<textarea name="body" required maxlength="12000" rows="4"></textarea></label><button>Guardar nota</button>',project=project)
    body += '</section><section class="panel"><h2>Consultas guardadas</h2><p class="muted">Se vuelven a ejecutar sobre el corpus actual; no son resultados congelados.</p>'+table(['Consulta','Modo'],[(link(url('/search',q=q['query'],mode=q['mode']),q['query']),e(q['mode'])) for q in p['queries']])+'</section>'
    return app.layout(p['title'],body,'/projects')


def document_form(app, doc, page, text):
    if not app.projects.list():
        return '<section class="panel"><h2>Investigar</h2>'+link('/projects','Crear un proyecto para guardar artículos y evidencias')+'</section>'
    body = '<section class="panel"><h2>Guardar en una investigación</h2>' + form(app,'document','<label>Proyecto'+project_select(app)+'</label><button>Añadir a colección</button>',document=doc)
    if text.strip():
        body += '<details><summary>Guardar evidencia textual</summary><p class="muted">Copia un fragmento exacto del texto extraído. Si aparece varias veces, selecciona más contexto. Comprueba el PDF original.</p>' + form(app,'evidence','<label>Proyecto'+project_select(app)+'</label><label>Fragmento exacto<textarea name="quote" required maxlength="12000" rows="4"></textarea></label><label>Interpretación personal<textarea name="interpretation" maxlength="12000" rows="3"></textarea></label><label>Etiqueta<input name="tag" maxlength="100"></label><button>Guardar evidencia</button>',document=doc,page=page,page_sha=digest(text))+'</details>'
    return body+'</section>'


def query_form(app, query, mode):
    if not app.projects.list():
        return ''
    return '<details class="panel"><summary>Guardar consulta en proyecto</summary>'+form(app,'query','<label>Proyecto'+project_select(app)+'</label><button>Guardar consulta</button>',query=query,mode=mode)+'</details>'


def submit(app, get):
    action = get('action')
    if action=='create':
        return app.projects.create(get('title'),get('question'),get('description'))
    project = int(get('project'))
    if action=='document':
        app.projects.add_document(project,get('document'))
    elif action=='note':
        app.projects.add_note(project,get('body'))
    elif action=='evidence':
        sha = get('page_sha')
        if len(sha)!=64:
            raise ValueError('Missing source page fingerprint')
        app.projects.add_evidence(project,get('document'),int(get('page')),get('quote').replace('\r\n','\n'),get('interpretation'),get('tag'),expected_sha=sha)
    elif action=='query':
        app.projects.save_query(project,get('query'),get('mode'))
    else:
        raise ValueError('Unknown research action')
    return project
