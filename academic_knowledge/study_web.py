"""Read and review study records in the article reader."""

from uuid import uuid4

from .studies import FIELDS, ORIGINS, QUOTE_LIMIT, VALUE_LIMIT, Studies, decode_proposal
from .web import e, hidden, link, url


def _draft(label, fields, **details):
    form = {'label': label, **details}
    for key, field in fields.items():
        if field:
            source = field['source']
            form.update({key: field['value'], key + '_page': source['page_number'], key + '_quote': source['quote']})
            if not field.get('stale'):
                form[key + '_source_page'] = source['page_number']
                form[key + '_sha'] = source['page_sha']
    return form


def preview(app, document, raw):
    label, fields = decode_proposal(document, raw)
    label, values = Studies(app.library).preview(document, label, fields)
    return _draft(label, values, origin='codex')


def save(app, document, form):
    fields = {}
    for key in FIELDS:
        page = form.get(key + '_page', '')
        if page and (not page.isascii() or not page.isdecimal() or len(page) > 9):
            raise ValueError(f'Indica un número de página válido para {FIELDS[key].lower()}.')
        fields[key] = {'value': form.get(key, ''), 'page': int(page) if page else None,
                       'quote': form.get(key + '_quote', '')}
        if page == form.get(key + '_source_page'):
            fields[key]['page_sha'] = form.get(key + '_sha', '')
    return Studies(app.library).save(document, form.get('label', ''), fields, form.get('reviewer', ''),
        form.get('origin', ''), form.get('request_key', ''),
        study=int(form['study']) if form.get('study') else None, revision=int(form.get('revision', '0')))


def _textarea(name, label, value, limit):
    return f'<label>{e(label)}<textarea name="{e(name)}" rows="2" maxlength="{limit}">{e(value)}</textarea></label>'


def _editor(app, doc, page, context, draft, study=None, revision=0):
    origin = draft.get('origin', 'manual')
    body = '<form action="/study-action" method="post">'
    for name, value in {'csrf': app.token, 'action': 'save', 'document': doc, 'page': page,
                        'study': study or '', 'revision': revision, 'origin': origin,
                        'request_key': draft.get('request_key') or uuid4().hex, **context}.items():
        body += hidden(name, value)
    body += '<div class="form-grid">'
    body += '<label>Nombre del estudio<input name="label" value="' + e(draft.get('label', '')) + '" required maxlength="200"></label>'
    body += '<label>Revisado por<input name="reviewer" value="' + e(draft.get('reviewer', '')) + '" required maxlength="200"></label></div>'
    body += '<p class="muted">Para cada campo que rellenes, indica la página del PDF y pega el fragmento literal. Los campos vacíos quedan pendientes.</p>'
    for key, label in FIELDS.items():
        body += '<section class="form-section"><h3>' + e(label) + '</h3>'
        body += _textarea(key, 'Valor', draft.get(key, ''), VALUE_LIMIT)
        body += f'<label>Página del PDF<input type="number" min="1" name="{key}_page" value="' + e(draft.get(key + '_page', '')) + '"></label>'
        body += _textarea(key + '_quote', 'Fragmento literal', draft.get(key + '_quote', ''), QUOTE_LIMIT)
        body += hidden(key + '_source_page', draft.get(key + '_source_page', ''))
        body += hidden(key + '_sha', draft.get(key + '_sha', '')) + '</section>'
    return body + '<div class="actions"><button type="submit">Confirmar y guardar ficha</button></div></form>'


def _values(record, context):
    parts = ['<dl>']
    for key, label in FIELDS.items():
        field = record['fields'].get(key)
        parts.append(f'<dt><strong>{e(label)}</strong></dt>')
        if not field:
            parts.append('<dd><p class="muted">Pendiente</p></dd>')
            continue
        source = field['source']
        page = source['page_number']
        focus = {} if field['stale'] else {'focus_start': source['start_char'], 'focus_end': source['end_char'],
                                           'focus_sha': source['page_sha']}
        target = url('/document', id=source['document_id'], page=page, **context, **focus)
        if focus:
            target += '#connected-passage'
        parts.append('<dd><p class="text">' + e(field['value']) + '</p><blockquote class="text">' + e(source['quote']) + '</blockquote>')
        parts.append('<p>' + link(target, f'Página {page}') + (' · Texto cambiado, requiere revisión' if field['stale'] else '') + '</p></dd>')
    return ''.join(parts) + '</dl>'


def _provenance(record):
    return '<p class="muted">' + e(f"{ORIGINS[record['origin']]} · Revisado por {record['reviewer']} · {record['created_at']} UTC") + '</p>'


def section(app, doc, page, context, draft=None):
    draft = draft or {}
    body = '<section class="panel"><h2>Fichas de estudio</h2>'
    histories = Studies(app.library).list(doc)
    if not histories:
        body += '<p class="muted">Este artículo todavía no tiene fichas.</p>'
    for current, *history in histories:
        study = current['id']
        body += f'<article class="reference" id="study-{study}"><h3>{e(current["label"])}</h3>'
        body += _provenance(current) + _values(current, context)
        if current['document_id'] == doc:
            edit = draft if str(draft.get('study')) == str(study) else _draft(current['label'], current['fields'],
                origin=current['origin'])
            active = edit is draft
            previous_revision = draft.get('revision') if active else current['revision']
            body += '<details' + (' open' if active else '') + '><summary>Editar ficha</summary><div class="detail-body">'
            body += _editor(app, doc, page, context, edit, study, previous_revision) + '</div></details>'
        else:
            target = url('/document', id=current['document_id'], tab='studies', **context)
            body += '<p>' + link(target + f'#study-{study}', 'Editar en el PDF de origen') + '</p>'
        if history:
            body += '<details><summary>Versiones anteriores</summary><div class="detail-body">'
            for record in history:
                body += f'<h4>Versión {record["revision"]} · {e(record["label"])}</h4>' + _provenance(record) + _values(record, context)
            body += '</div></details>'
        body += '</article>'
    new_draft = draft if not draft.get('study') else {}
    show_editor = bool(new_draft) and new_draft.get('action') != 'preview'
    body += '<details class="form-section"' + (' open' if show_editor else '') + '><summary>Nueva ficha</summary><div class="detail-body">'
    if new_draft.get('origin') == 'codex':
        body += '<p class="notice">Propuesta de Codex cargada. Revisa cada valor y su cita antes de guardar.</p>'
    body += _editor(app, doc, page, context, new_draft) + '</div></details>'
    proposal = new_draft.get('action') == 'preview'
    body += '<details class="form-section"' + (' open' if proposal else '') + '><summary>Cargar propuesta de Codex</summary><div class="detail-body">'
    body += '<p>' + link(url('/study-template.json', id=doc), 'Descargar plantilla JSON de este PDF') + '</p>'
    body += '<form action="/study-action" method="post">'
    for name, value in {'csrf': app.token, 'action': 'preview', 'document': doc, 'page': page, **context}.items():
        body += hidden(name, value)
    body += '<label>Propuesta JSON<textarea name="proposal" rows="6" maxlength="30000" required>' + e(new_draft.get('proposal', '')) + '</textarea></label>'
    return body + '<button class="secondary">Revisar propuesta</button></form></div></details></section>'
