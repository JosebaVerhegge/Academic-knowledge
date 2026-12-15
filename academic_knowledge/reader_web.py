"""Focused reading, with bibliography and provenance in separate views."""

from .interface import empty, tabs
from .web import e, hidden, link, table, url, STATES


def reference_view(app, doc, bib, context, page, ref_page):
    if not bib:
        from .settings_web import prepare_form
        return '<section class="panel">' + empty('Sin referencias extraídas', 'Puedes extraer los datos y las referencias con el servicio local. Podrás revisarlos antes de usarlos.') + prepare_form(app, doc) + '</section>'
    refs = bib['references']
    ref_page = max(1, ref_page)
    start = (ref_page - 1) * 20
    links = {r['ref_id']: r for r in app.network.links() if r['source_document_id'] == doc and r['source_run_id'] == bib['id']}
    targets = [(r['document_id'], r['run_id'], r['title']) for r in app.bibliography.active_documents() if r['document_id'] != doc]
    body = '<section class="panel"><h2>Referencias del artículo <span class="tag">' + e(len(refs)) + '</span></h2>'
    if not refs:
        body += empty('No se han encontrado referencias', 'La extracción de este artículo no contiene una bibliografía identificable.')
    for ref in refs[start:start + 20]:
        state = links.get(ref['ref_id'], {})
        body += '<article class="reference"><h3>' + e(ref.get('title') or ref.get('raw_reference') or ref['ref_id']) + '</h3><span class="tag">' + e(STATES.get(state.get('effective_status'), 'Sin resolver')) + '</span>'
        if ref.get('doi'):
            body += '<p class="muted"><small>' + e(ref['doi']) + '</small></p>'
        if ref.get('raw_reference') or ref.get('parsed_text'):
            body += '<p class="text muted">' + e(ref.get('raw_reference') or ref.get('parsed_text')) + '</p>'
        for target in state.get('target_document_ids', []):
            body += '<p>' + link(url('/document', id=target, **context), next((t[2] for t in targets if t[0] == target), 'Ver artículo relacionado')) + '</p>'
        if state.get('human_verified'):
            body += '<p>Destino revisado: ' + link(url('/document', id=state['effective_target'], **context), next((t[2] for t in targets if t[0] == state['effective_target']), 'Ver artículo')) + '</p>'
        mentions = [m for m in bib['citation_mentions'] if ref['ref_id'] in m.get('reference_ids', [])]
        if mentions:
            body += '<details><summary>Ver menciones en el texto</summary><div class="detail-body">'
            for mention in mentions:
                body += '<p class="text">' + e(mention.get('context') or mention.get('label')) + '</p>'
                body += ' '.join(link(url('/document', id=doc, page=n, **context), 'Página ' + str(n)) for n in mention.get('pdf_pages_reported', []))
            body += '</div></details>'
        body += '<details><summary>Revisar enlace interno</summary><form action="/review" method="post">' + hidden('csrf', app.token) + hidden('document', doc) + hidden('reference', ref['ref_id']) + hidden('source_run', bib['id']) + '<label>Artículo de destino<select name="target"><option value="">Seleccionar artículo</option>'
        body += ''.join('<option value="' + e(t[0] + ':' + str(t[1])) + '">' + e(t[2]) + '</option>' for t in targets)
        body += '</select></label><label>Justificación<textarea name="note" required maxlength="4000" rows="2"></textarea></label><div class="actions"><button name="decision" value="accept">Aceptar enlace</button><button class="secondary" name="decision" value="reject">Descartar</button><button class="quiet" name="decision" value="reset">Reabrir</button></div></form></details></article>'
    body += '<div class="actions">'
    if start:
        body += link(url('/document', id=doc, page=page, tab='references', ref_page=ref_page - 1, **context), '← Anteriores')
    if start + 20 < len(refs):
        body += link(url('/document', id=doc, page=page, tab='references', ref_page=ref_page + 1, **context), 'Más referencias →')
    body += '</div></section><details class="panel"><summary>Historial de revisión</summary><div class="detail-body">'
    body += table(['Referencia', 'Decisión', 'Motivo', 'Fecha'], [(e(h['ref_id']), e(h['decision']), e(h['note']), e(h['created_at'])) for h in app.network.history(doc)])
    return body + '</div></details>'


def view(app, doc, page, imported='', project=None, saved='', draft=None, error='', tab='read', ref_page=1, focus_start=None, focus_end=None, focus_sha=''):
    if tab not in ('read', 'references', 'details', 'studies') or ref_page < 1:
        raise ValueError('Sección de lectura no válida')
    record = app.document(doc)
    result = app.library.page(doc, page)
    if result is None:
        raise FileNotFoundError('Página no encontrada')
    projects = app.projects.list() if app.projects is not None else []
    if project is None and len(projects) == 1:
        project = projects[0]['id']
    context = {'project': project} if project is not None and app.projects is not None else {}
    research = app.projects.read(project) if context else None
    bib = app.bibliography.read(doc)
    meta = bib['metadata'] if bib else {}
    title = meta.get('title') or record['title']
    authors = ', '.join(a['name'] for a in meta.get('authors', [])) if bib else record['author_text']
    body = '<div class="breadcrumb">' + link('/', 'Biblioteca')
    if research:
        body += ' / ' + link(url('/project', id=project), research['title'])
    body += '</div><div class="page-heading reader-heading"><div><h1>' + e(title) + '</h1><p class="subtitle">' + e(authors or 'Autoría sin identificar') + ' · ' + e(meta.get('year') or 'Sin año') + '</p></div><div class="heading-actions"><a class="button secondary" target="_blank" rel="noopener" href="' + e(url('/pdf', id=doc) + '#page=' + str(page)) + '">Abrir PDF</a></div></div>'
    messages = {'imported': 'Artículo añadido a tu biblioteca.', 'duplicate': 'Este artículo ya estaba en tu biblioteca.', 'no_text': 'Artículo importado sin texto extraíble. Puedes consultar el PDF original.', 'partial_text': 'Algunas páginas no tienen texto extraíble. Consulta el PDF original si falta contenido.'}
    if imported in messages:
        body += '<p class="notice" role="status">' + e(messages[imported]) + '</p>'
    if saved in ('evidence', 'document', 'note', 'bookmark'):
        message = {'evidence': 'Evidencia guardada. Puedes seguir leyendo.', 'document': 'Artículo añadido al proyecto.', 'note': 'Nota guardada en el proyecto.', 'bookmark': 'Punto de lectura guardado. Podrás continuar desde tu proyecto.'}[saved]
        body += '<p class="notice" role="status">' + message + (' ' + link(url('/project', id=project, tab='fragments' if saved == 'evidence' else 'notes' if saved == 'note' else 'articles'), 'Ver proyecto') if context else '') + '</p>'
    if error:
        reminder = '' if tab == 'studies' else ' Tu fragmento y tus notas siguen en el formulario.'
        body += '<p class="notice error" role="alert">' + e(error) + reminder + '</p>'
    if tab == 'studies' and saved == 'study':
        body += '<p class="notice" role="status">Ficha guardada.</p>'
    sections = [('read', 'Lectura'), ('references', 'Referencias'), ('details', 'Datos del artículo'), ('studies', 'Estudios')]
    body += tabs([(key, label, url('/document', id=doc, page=page, tab=key, **context)) for key, label in sections], tab)
    if tab == 'references':
        body += reference_view(app, doc, bib, context, page, ref_page)
    elif tab == 'details':
        rows = [('Título', e(title)), ('Autores', e(authors or 'Sin identificar')), ('Año', e(meta.get('year') or 'Sin identificar')), ('Revista', e(meta.get('venue') or '—')), ('DOI', e(meta.get('doi') or '—')), ('Páginas', e(record['page_count']))]
        body += '<section class="panel"><h2>Datos bibliográficos</h2>' + table(['Campo', 'Valor'], rows)
        if bib:
            body += '<div class="actions">' + link(url('/metadata', id=doc), 'Editar datos bibliográficos') + '</div>'
        else:
            from .settings_web import prepare_form
            body += '<div class="form-section">' + prepare_form(app, doc) + '</div>'
        body += '</section>'
        if meta.get('correction'):
            correction = meta['correction']
            body += '<details class="panel"><summary>Corrección bibliográfica documentada</summary><div class="detail-body"><p>Responsable declarado: ' + e(correction['reviewer']) + '</p><p class="text">' + e(correction['note']) + '</p><small>La extracción anterior se conserva. Pendiente de comprobación humana cuando así se indique.</small></div></details>'
        body += '<details class="panel"><summary>Información del archivo</summary><div class="detail-body"><p>' + e(record.get('source_name', 'PDF original')) + '</p><p>' + link(url('/quality',id=doc),'Calidad e historial del texto') + '</p><small>Identificador del documento</small><p><code>' + e(doc) + '</code></p></div></details>'
    elif tab == 'studies':
        from .study_web import section
        body += section(app, doc, page, context, draft)
    else:
        from .projects import digest
        from .connections_web import panel
        from .text_quality import issues
        # HTML normalizes literal CR/CRLF before DOM ranges can see them.
        # Character references preserve exact source offsets for selections.
        exact_html = lambda value: e(value).replace('\r', '&#13;')
        page_text = exact_html(result['text'])
        if focus_start is not None or focus_end is not None:
            if (type(focus_start) is not int or type(focus_end) is not int
                    or not 0 <= focus_start < focus_end):
                raise ValueError('La posición del fragmento no es válida.')
            if focus_sha == digest(result['text']):
                if focus_end > len(result['text']):
                    raise ValueError('La posición del fragmento no es válida.')
                page_text = exact_html(result['text'][:focus_start]) + '<mark id="connected-passage" tabindex="-1">' + exact_html(result['text'][focus_start:focus_end]) + '</mark>' + exact_html(result['text'][focus_end:])
            else:
                body += '<p class="notice">El texto ha cambiado desde la búsqueda. Vuelve a buscar las conexiones para localizar el fragmento actualizado.</p>'
        problems = issues(result['text'])
        if problems:
            body += '<p class="notice warning">' + e('; '.join(problems)) + '. ' + link(url('/quality', id=doc), 'Revisar calidad del texto') + '</p>'
        body += '<div class="reader-toolbar"><form class="page-jump" id="page-jump" action="/document">' + hidden('id', doc) + hidden('project', project or '')
        if page > 1:
            body += '<a class="button secondary" data-reader-page aria-label="Página anterior" href="' + e(url('/document', id=doc, page=page - 1, **context)) + '">←</a>'
        body += '<label>Página<input aria-label="Página del PDF" type="number" name="page" min="1" max="' + e(record['page_count']) + '" value="' + e(page) + '" required> de ' + e(record['page_count']) + '</label><button class="quiet">Ir a página</button>'
        if page < record['page_count']:
            body += '<a class="button secondary" data-reader-page aria-label="Página siguiente" href="' + e(url('/document', id=doc, page=page + 1, **context)) + '">→</a>'
        body += '</form><small>Texto extraído del PDF</small></div><div class="reader-layout"><section class="panel reader-canvas" aria-label="Contenido de la página"><div class="selection-action"><div class="actions"><button id="use-selection" class="secondary" type="button" hidden disabled>Guardar selección</button><button id="connect-selection" class="secondary" type="button" hidden disabled>Conectar con mi biblioteca</button></div><p class="muted" id="selection-status" role="status">Selecciona un fragmento para guardarlo o buscar conexiones.</p></div><p id="page-text" class="reader-text" data-page-sha="' + e(digest(result['text'])) + '" data-document="' + e(doc) + '" data-page="' + e(page) + '" data-semantic="' + ('1' if app.semantic is not None else '0') + '">' + (page_text or 'Esta página no tiene texto extraíble. Puedes leerla en el PDF original.') + '</p></section><aside class="reader-side" aria-label="Trabajo con el artículo">' + panel(app,project)
        if app.projects is not None:
            from .project_web import document_form
            from .continuation_web import reader_marker
            body += reader_marker(app, research, doc, page, result['text'])
            body += document_form(app, doc, page, result['text'], project, draft)
        if bib:
            body += '<p class="help-row">' + link(url('/metadata', id=doc), 'Editar datos') + '</p>'
        body += '</aside></div>'
    return app.layout(title, body, '/', heading_visible=False)
