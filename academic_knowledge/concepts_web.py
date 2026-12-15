"""A searchable concept directory and project statements, instead of one large form."""

from .interface import empty, heading
from .web import e, hidden, link, url

KINDS = {'concept':'Concepto','theory':'Teoría','method':'Método','actor':'Actor','context':'Contexto','phenomenon':'Fenómeno','sport':'Deporte'}


def assertion_card(app, row, terms, sources, writable=True):
    from .knowledge_web import LABELS, form, select, textarea
    name = terms.get(row['term_id'], {}).get('label', 'Relación entre afirmaciones')
    body = '<article class="reference"><p><span class="tag">' + e(LABELS[row['kind']]) + '</span> <span class="tag' + (' warning' if row['status'].startswith('stale') else '') + '">' + e(LABELS[row['status']]) + '</span></p><h3>' + e(name) + '</h3><p class="text">' + e(row['body']) + '</p>'
    if row['attribution']:
        body += '<small>' + e(row['attribution']) + '</small>'
    body += '<details><summary>Consultar fuentes</summary><div class="detail-body"><blockquote class="text">' + e(row['quote']) + '</blockquote><p>' + link(url('/document', id=row['document_id'], page=row['page_number'], project=row['project_id']), row['document_title'] + ' · página ' + str(row['page_number'])) + '</p>'
    for source in row['supporting_evidence']:
        body += '<p><small>Evidencia complementaria</small></p><blockquote class="text">' + e(source['quote']) + '</blockquote>' + link(url('/document', id=source['document_id'], page=source['page_number'], project=row['project_id']), source['document_title'] + ' · página ' + str(source['page_number']))
        if source['source_status'] != 'exact_in_extracted_text':
            body += '<p class="notice error">La fuente ha cambiado.</p>'
        if writable:
            body += '<details><summary>Retirar evidencia complementaria</summary>' + form(app, 'evidence_change', textarea('note','Justificación',4000) + '<button class="secondary">Retirar y reabrir revisión</button>', assertion=row['id'], evidence=source['evidence_id'], operation='detach') + '</details>'
    body += '</div></details>'
    if writable:
        used = {row['evidence_id']} | {x['evidence_id'] for x in row['supporting_evidence']}
        choices = [(s['id'], 'p. ' + str(s['page_number']) + ' · ' + s['quote'][:100]) for s in sources.get(row['project_id'], []) if s['id'] not in used and s['source_status'] == 'exact_in_extracted_text']
        body += '<details><summary>Revisar afirmación</summary>' + form(app,'review',select('decision','Decisión',[('accept','Aceptar'),('reject','Descartar'),('reset','Reabrir')]) + textarea('note','Justificación',4000) + '<button>Guardar revisión</button>', assertion=row['id']) + '</details>'
        if choices:
            body += '<details><summary>Añadir evidencia complementaria</summary>' + form(app,'evidence_change',select('evidence','Fragmento del proyecto',choices) + textarea('note','Justificación',4000) + '<button>Añadir y reabrir revisión</button>', assertion=row['id'], operation='attach') + '</details>'
    if row['review_note']:
        body += '<p><small>Última revisión: ' + e(row['review_note']) + '</small></p>'
    return body + '</article>'


def view(app, query='', project=None, section='concepts', term=None):
    from .knowledge_web import LABELS, form, select, field, textarea
    from .knowledge import KINDS as STATEMENT_KINDS, TERM_PREDICATES, ARGUMENT_PREDICATES
    if section not in ('concepts', 'statements'):
        raise ValueError('Sección de conocimiento no válida')
    data = app.knowledge.snapshot(project)
    matching = app.knowledge.snapshot(project, query)['terms'] if query else data['terms']
    terms = {t['id']: t for t in data['terms']}
    if term is not None and term not in terms:
        raise ValueError('Concepto no encontrado')
    domains = {d['id']: d['label'] for d in data['domains']}
    research = app.projects.read(project) if project is not None else None
    all_projects = app.projects.list(include_archived=True)
    archives = {p['id']: bool(p['archived']) for p in all_projects}
    sources = {p['id']: app.projects.read(p['id'])['evidence'] for p in all_projects if project is None or p['id'] == project}
    source_choices = [(s['id'], p['title'] + ' · p. ' + str(s['page_number']) + ' · ' + s['quote'][:75]) for p in all_projects if (project is None or p['id'] == project) and not p['archived'] for s in sources[p['id']] if s['source_status'] == 'exact_in_extracted_text']
    choices = [(t['id'],t['label']) for t in data['terms']]
    context = {'project': project} if project is not None else {}
    body = ''
    if research and section == 'statements':
        from .project_views import project_tabs
        body += '<p class="breadcrumb">' + link('/projects', 'Proyectos') + '</p>' + heading(research['title'], research['question']) + project_tabs(project, 'statements')
    else:
        create = ''
        if domains:
            create = '<details class="popover"><summary class="button">＋ Nuevo concepto</summary><div class="popover-content"><h2>Nuevo concepto</h2>' + form(app,'term',field('label','Nombre') + select('domain','Disciplina',list(domains.items())) + select('kind','Tipo',list(KINDS.items())) + '<label>Idioma<select name="language"><option value="es">Español</option><option value="en">Inglés</option><option value="pt">Portugués</option><option value="fr">Francés</option></select></label>' + field('scope','Contexto (opcional)',500,False) + '<button>Añadir término</button>') + '</div></details>'
        body += heading('Conceptos', 'Tu vocabulario de investigación y sus fuentes.', create)
    if section == 'concepts':
        body += '<form class="toolbar" action="/knowledge">' + ''.join(hidden(k,v) for k,v in context.items()) + '<label class="wide">Buscar concepto<input name="q" value="' + e(query) + '" placeholder="Nombre o variante" maxlength="200"></label><button class="secondary">Buscar</button></form>'
        if not matching:
            body += '<section class="panel">' + empty('Sin conceptos para esta selección', 'Prueba otra palabra o añade un concepto a tu vocabulario.') + '</section>'
        else:
            selected = terms[term] if term is not None else matching[0]
            term = selected['id']
            body += '<div class="split"><section class="panel library-panel concept-list" aria-label="Lista de conceptos">'
            for item in matching:
                body += '<a href="' + e(url('/knowledge', term=item['id'], q=query, **context)) + '"' + (' aria-current="page"' if item['id'] == term else '') + '>' + e(item['label']) + '<small>' + e(KINDS.get(item['kind'], item['kind'])) + '</small></a>'
            body += '</section><section class="panel"><div class="concept-header"><div><h2>' + e(selected['label']) + '</h2><p class="muted">' + e(domains.get(selected['domain_id'], selected['domain_id'])) + ' · ' + e(selected['language'].upper()) + '</p></div><span class="tag">' + e(KINDS.get(selected['kind'],selected['kind'])) + '</span></div>'
            if selected['scope']:
                body += '<p>' + e(selected['scope']) + '</p>'
            if selected['aliases']:
                body += '<p><small>También: ' + e(', '.join(a['label'] for a in selected['aliases'])) + '</small></p>'
            related = [a for a in data['assertions'] if a['term_id'] == term or a['object_term_id'] == term]
            if related:
                for row in related:
                    body += assertion_card(app,row,terms,sources,not archives[row['project_id']])
            else:
                body += empty('Todavía no hay afirmaciones', 'Guarda fragmentos en un proyecto y úsalos para formular definiciones o argumentos sobre este concepto.', link('/projects','Abrir proyectos →'))
            body += '<div class="actions">' + link(url('/knowledge-mentions', term=term, **context), 'Buscar menciones en artículos')
            body += link(url('/knowledge-map', **{**context,**({'term':term} if project is None or any(a['status']!='rejected' for a in related) else {})}), 'Explorar mapa de conceptos')
            body += '</div><div class="form-section"><details><summary>Añadir variante o traducción</summary>' + form(app,'alias',field('label','Variante') + field('language','Idioma (es, en, pt…) ',32) + '<button>Añadir variante</button>',term=term) + '</details></div></section></div>'
    else:
        body += '<div class="page-heading"><div><h2>Afirmaciones del proyecto</h2><p class="muted">Cada afirmación conserva los fragmentos que la sustentan.</p></div></div>'
        if choices and source_choices:
            body += '<details class="panel"><summary>＋ Nueva afirmación</summary>' + form(app,'statement',select('term','Concepto',choices) + select('kind','Tipo',[(k,LABELS[k]) for k in sorted(STATEMENT_KINDS)]) + textarea('body','Afirmación') + select('evidence','Fragmento de origen',source_choices) + field('attribution','Autoría indicada (opcional)',500,False) + '<button>Guardar propuesta</button>') + '</details>'
        elif not research or not research['archived']:
            body += '<section class="panel">' + empty('Empieza por un fragmento', 'Necesitas un concepto y un fragmento guardado para formular una afirmación con fuente.', link(url('/project',id=project) if project is not None else '/projects','Abrir artículos del proyecto →')) + '</section>'
        if data['assertions']:
            body += '<section class="panel">'
            for row in data['assertions']:
                body += assertion_card(app,row,terms,sources,not archives[row['project_id']])
            body += '</section>'
        if choices and source_choices:
            body += '<details class="panel"><summary>Relacionar conceptos y argumentos</summary><div class="detail-body">' + form(app,'term_relation',select('term','Concepto de origen',choices) + select('predicate','Relación',[(k,LABELS[k]) for k in sorted(TERM_PREDICATES)]) + select('other','Concepto de destino',choices) + textarea('body','Justificación') + select('evidence','Fragmento de origen',source_choices) + '<button>Guardar relación</button>')
            arguments = [(a['id'],a['body'][:100]) for a in data['assertions'] if a['kind'] in STATEMENT_KINDS]
            if len(arguments) >= 2:
                body += '<div class="form-section">' + form(app,'argument_relation',select('left','Afirmación de origen',arguments) + select('predicate','Relación',[(k,LABELS[k]) for k in sorted(ARGUMENT_PREDICATES)]) + select('right','Afirmación de destino',arguments) + textarea('body','Justificación') + select('evidence','Fragmento de origen',source_choices) + '<button>Guardar relación</button>') + '</div>'
            body += '</div></details>'
    if section == 'concepts':
        body += '<details class="panel"><summary>Organizar disciplinas y exportar vocabulario</summary><div class="detail-body">' + form(app,'domain',field('label','Nombre de la disciplina') + field('domain','Código de la disciplina (ej. sociology)',64) + '<button>Crear disciplina</button>') + '<div class="actions">' + link(url('/knowledge.json',**context),'Exportar conocimiento (.json)') + '</div></div></details>'
    hidden_context = (hidden('context_project',project) if project is not None else '') + (hidden('context_term',term) if term is not None and section == 'concepts' else '') + hidden('context_section',section)
    body = body.replace('<form method="post" action="/knowledge-action">', '<form method="post" action="/knowledge-action">' + hidden_context)
    return app.layout('Afirmaciones' if section == 'statements' else 'Conceptos', body, '/projects' if research and section == 'statements' else '/knowledge', heading_visible=False)
