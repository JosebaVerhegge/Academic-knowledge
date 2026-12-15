"""Quality notices, repair preview and extraction history in the local UI."""

from .text_quality import TextQuality, repair
from .web import e, hidden, link, table, url
from .interface import heading


def view(app, document=''):
    quality = TextQuality(app.library)
    body = heading('Calidad del texto','Comprueba las incidencias de extracción y conserva el historial de las correcciones.')
    if document:
        record = app.document(document)
        body += '<p>' + link(url('/document', id=document), 'Volver al artículo') + '</p>'
        preview = quality.preview(document)
        if preview['changes']:
            body += '<section class="panel"><h2>Vista previa de cifras</h2><p>Se sustituyen únicamente nombres explícitos como /two.tnum por su cifra. El PDF original y el texto anterior se conservan.</p>'
            body += table(['Página', 'Antes', 'Después'], [(e(p['page_number']), e(p['text'][:600]), e(p['after_text'][:600])) for p in preview['changes']])
            body += '<p class="notice">Se invalidará el índice semántico de las páginas modificadas. Fragmentos guardados afectados: ' + e(preview['affected_evidence']) + '. Tendrán que capturarse y revisarse de nuevo.</p>'
            body += '<form action="/quality-repair" method="post">' + hidden('csrf', app.token) + hidden('document', document) + hidden('expected_sha', preview['sha']) + '<label>Responsable<input name="reviewer" required maxlength="200"></label><label>Justificación<textarea name="note" required maxlength="4000"></textarea></label><button>Aplicar corrección y conservar versión anterior</button></form></section>'
        history = quality.history(document)
        if history:
            body += '<details class="panel"><summary>Historial del texto (' + e(len(history)) + ' páginas)</summary>'
            for h in history:
                body += '<details><summary>Página ' + e(h['page_number']) + ' · ' + e(h['created_at']) + ' · ' + e(h['reviewer']) + '</summary><p>' + e(h['note']) + '</p><p>Regla: ' + e(h['rule']) + '</p><h3>Texto anterior</h3><pre class="text">' + e(h['before_text']) + '</pre><h3>Texto posterior</h3><pre class="text">' + e(h['after_text']) + '</pre></details>'
            body += '</details><p>' + link('/settings', 'Actualizar índice semántico en Configuración') + '</p>'
    rows = quality.scan(document or None)
    body += '<section class="panel"><h2>Señales pendientes</h2>' + table(['Artículo y página', 'Señal', 'Acción'], [(link(url('/document', id=r['document_id'], page=r['page_number']), r['title'] + ' · ' + str(r['page_number'])), e('; '.join(r['issues'])), link(url('/quality', id=r['document_id']), 'Ver corrección') if r['repairable'] else link('/pdf?id=' + r['document_id'] + '#page=' + str(r['page_number']), 'Comprobar PDF')) for r in rows], 'No hay incidencias detectadas por estas reglas. Esto no equivale a texto verificado.') + '</section>'
    return app.layout('Calidad del texto', body, '/settings',heading_visible=False)
