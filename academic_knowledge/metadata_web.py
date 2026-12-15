"""Human bibliographic curation through the local reader."""

from .web import e, hidden, link, table, url


def view(app, doc, history=False, draft=None, error=""):
    from .interface import heading, tabs
    app.document(doc)
    bib = app.bibliography.read(doc)
    if bib is None:
        raise ValueError('Este artículo todavía no tiene datos bibliográficos para editar.')
    meta = bib['metadata']
    draft = draft or {}
    body = '<p class="breadcrumb">' + link(url('/document', id=doc, tab='details'), '← Datos del artículo') + '</p>'
    body += heading('Editar datos', meta.get('title', ''))
    body += tabs([('edit', 'Datos bibliográficos', url('/metadata', id=doc)), ('history', 'Historial', url('/metadata', id=doc, history=1))], 'history' if history else 'edit')
    if error:
        body += '<p class="notice error" role="alert">' + e(error) + ' Se conservan tus cambios en el formulario.</p>'
    if history:
        rows = []
        for run in app.bibliography.history(doc):
            snapshot = app.bibliography.read(doc, run['run_id'])['metadata']
            correction = snapshot.get('correction', {})
            rows.append((e('Actual' if run['active'] else 'Anterior'), e(snapshot.get('title')), e(snapshot.get('year')), e(correction.get('reviewer')), e(correction.get('note')), e(run['created_at'])))
        body += '<section class="panel"><h2>Historial bibliográfico</h2>' + table(['Estado', 'Título', 'Año', 'Responsable', 'Justificación', 'Fecha'], rows) + '</section>'
    else:
        body += '<section class="panel" style="max-width:850px"><form id="metadata-form" action="/metadata-correct" method="post">' + hidden('csrf', app.token) + hidden('document', doc) + hidden('source_run', draft.get('source_run', bib['id']))
        body += '<div class="form-grid">'
        for name, label in [('title','Título'),('year','Año'),('doi','DOI'),('venue','Revista o publicación')]:
            value = draft.get(name, meta.get(name))
            body += '<div' + (' class="full"' if name == 'title' else '') + '><label class="manual-change"><input type="checkbox" name="update_' + name + '" value="1"' + (' checked' if draft.get('update_' + name) == '1' else '') + '> Cambiar ' + label.lower() + '</label>'
            body += '<label>' + label + '<input data-metadata-field="' + name + '" name="' + name + '" value="' + e(value) + '"' + (' type="number" min="1000" max="2999"' if name == 'year' else ' maxlength="' + ('500' if name == 'doi' else '2000') + '"') + '></label></div>'
        body += '</div><div class="form-section"><h2>Autores</h2>'
        authors = []
        for author in meta.get('authors', []):
            name, family = author['name'], author.get('family', '')
            given = name[:-len(family)].strip() if family and name.endswith(family) else name
            authors.append(given + ' | ' + family)
        body += '<label class="manual-change"><input type="checkbox" name="update_authors" value="1"' + (' checked' if draft.get('update_authors') == '1' else '') + '> Cambiar autoría</label><label id="authors-fallback">Una persona por línea: nombre | apellidos<textarea id="meta-authors" name="authors" rows="5" maxlength="65000">' + e(draft.get('authors', '\n'.join(authors))) + '</textarea></label><div id="author-editor" hidden></div></div>'
        body += '<div class="form-section"><div class="form-grid"><label>Tu nombre<input id="meta-reviewer" name="reviewer" required maxlength="200" value="' + e(draft.get('reviewer','')) + '"></label><label>Motivo de la corrección<textarea name="note" required maxlength="4000" rows="2" placeholder="Por ejemplo: comprobado en la primera página del PDF.">' + e(draft.get('note','')) + '</textarea></label></div></div>'
        body += '<p class="muted"><small>Se conservará la versión anterior. Los enlaces bibliográficos afectados necesitarán una nueva revisión.</small></p><p id="metadata-changes" role="status" class="muted"></p><div class="actions"><button id="metadata-save">Guardar cambios</button>' + link(url('/document',id=doc,tab='details'),'Cancelar') + '</div></form></section>'
    return app.layout('Editar datos', body, '/', heading_visible=False)


def submit(app, get):
    doc = get('document')
    app.document(doc)
    changes = {}
    for field in ('title', 'year', 'doi', 'venue', 'authors'):
        selected = get('update_' + field)
        if selected not in ('', '1'):
            raise ValueError('Selección de campo no válida')
        if selected != '1':
            continue
        value = get(field)
        if field == 'year':
            value = int(value) if value.strip() else None
        elif field == 'authors':
            authors = []
            for line in value.splitlines():
                if not line.strip():
                    continue
                if line.count('|') != 1:
                    raise ValueError('Escribe cada autor como nombre | apellidos.')
                given, family = line.split('|')
                authors.append({'given': given.strip(), 'family': family.strip()})
            value = authors
        changes[field] = value
    if not changes:
        raise ValueError('Marca al menos un campo para corregir.')
    app.bibliography.correct_metadata(doc, changes, expected_run_id=int(get('source_run')),
                                     reviewer=get('reviewer'), note=get('note'))
    return doc
