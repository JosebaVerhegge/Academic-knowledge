"""A calm, self-contained research report, with screen and A4 print layouts."""

import json
from urllib.parse import quote

from .knowledge_web import LABELS
from .web import e, link, url

PRINT_JS = "document.getElementById('print-report').addEventListener('click', () => window.print());"

CSS = r"""
:root{font:15px/1.65 'Segoe UI',system-ui,sans-serif;color:#263c35;background:#f2f3ef;--green:#205b4b;--muted:#66736d;--line:#dce4dc;--amber:#855922}
*{box-sizing:border-box}body{margin:0}a{color:var(--green);text-underline-offset:3px}a:hover{color:#103d30}a:focus-visible,button:focus-visible{outline:3px solid #aa7436;outline-offset:4px}button{font:inherit;cursor:pointer}.skip{position:absolute;top:-80px}.skip:focus{top:12px;background:white;padding:12px;z-index:5}
.toolbar{max-width:1120px;margin:0 auto;padding:22px 10px;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;font-size:13px}.toolbar p{margin:0}.toolbar-actions{display:flex;flex-wrap:wrap;gap:9px;align-items:center}.toolbar a,.toolbar button{display:inline-flex;align-items:center;padding:9px 14px;border:1px solid #cfdad1;border-radius:7px;background:white;text-decoration:none;color:#315b4a;font-size:13px;font-weight:600}.toolbar button{background:var(--green);border-color:var(--green);color:white}.toolbar .back{border:0;background:transparent;padding-left:0}
.paper{max-width:1100px;margin:0 auto 48px;background:#fffefb;border:1px solid #e0e5dc;box-shadow:0 12px 40px #253d2d09;border-radius:4px;overflow:hidden}.cover{padding:52px 64px 32px;border-top:7px solid var(--green);background:linear-gradient(120deg,#f7faf4,#fffefb 70%)}.eyebrow{font-size:11px;letter-spacing:1.9px;text-transform:uppercase;font-weight:700;color:var(--green);margin:0 0 20px}.cover h1{font:normal clamp(27px,3vw,40px)/1.2 Georgia,'Times New Roman',serif;letter-spacing:-.7px;max-width:25ch;margin:0 0 24px;overflow-wrap:anywhere}.meta{display:flex;flex-wrap:wrap;gap:8px 24px;font-size:12px;color:var(--muted)}.scope{font-size:12px;color:var(--muted);max-width:82ch;margin:18px 0 0}.archived{color:var(--amber);font-weight:600}.metrics{display:grid;grid-template-columns:repeat(4,1fr);margin:32px 0 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}.metric{padding:20px 20px 20px 0}.metric strong{display:block;font:normal 30px/1.1 Georgia,serif;color:var(--green)}.metric span{display:block;font-size:12px;color:var(--muted);margin-top:7px}.contents{display:flex;flex-wrap:wrap;gap:8px 22px;padding:20px 64px;border-bottom:1px solid var(--line);font-size:12px}.contents a{text-decoration:none}.report-body{padding:6px 64px 40px}.section{padding:32px 0;border-bottom:1px solid var(--line);scroll-margin-top:20px}.section:last-child{border-bottom:0}.section-title{display:flex;gap:14px;align-items:baseline;margin:0 0 20px;font-size:21px;font-weight:600;letter-spacing:-.3px}.section-number{font:13px/1.5 'Segoe UI',sans-serif;color:#83948a;font-weight:500;letter-spacing:1px}.section-intro,.empty{color:var(--muted);font-size:13px;margin:0 0 18px}.empty{padding:18px 20px;border:1px dashed #dce4dc;border-radius:6px;background:#fafbf7}.question{font:normal 23px/1.5 Georgia,serif;margin:0 0 18px;white-space:pre-wrap;overflow-wrap:anywhere}.prose{white-space:pre-wrap;overflow-wrap:anywhere;margin:0 0 14px}.concepts{display:grid;grid-template-columns:1fr 1fr;gap:14px}.concept{border:1px solid var(--line);border-radius:7px;padding:18px}.concept h3{margin:0 0 5px;font-size:16px}.concept p{font-size:13px;margin:7px 0 0;color:var(--muted)}.tag{display:inline-block;font-size:11px;line-height:1.5;font-weight:600;padding:3px 9px;border-radius:4px;background:#edf4ed;color:#2e624b}.tag.pending{background:#fcf1da;color:#855922}.tag.stale{background:#f9eae5;color:#914738}.tag.rejected{background:#edf0ef;color:#62706a}.kind{font-size:11px;color:var(--muted);margin-left:9px}.statement{padding:20px 22px;background:#f6faf4;border:1px solid #dfe9db;border-left:3px solid #5b8064;border-radius:4px;margin:0 0 15px;overflow-wrap:anywhere}.statement.pending{background:#fffaf0;border-color:#eee3c9;border-left-color:#c49c50}.statement.rejected{background:#f8f9f7;border-color:#dfe3dd;border-left-color:#a6afa7}.statement .body{font-size:15px;line-height:1.8;white-space:pre-wrap;margin:12px 0}.context{font-size:12px;color:var(--muted);margin:9px 0 0}.references{font-size:12px;margin:12px 0 0;display:flex;flex-wrap:wrap;gap:7px 14px}.references a{text-decoration:none}.source-card{border:1px solid var(--line);border-radius:6px;padding:22px 24px;margin-bottom:16px;scroll-margin-top:20px}.source-head{display:flex;justify-content:space-between;gap:15px;align-items:baseline}.source-head h3{font-size:14px;margin:0;font-weight:650}.source-head span{white-space:nowrap;font-size:12px;color:var(--muted)}.source-title{font-size:12px;color:var(--muted);margin:8px 0}.quote{font:normal 16px/1.8 Georgia,serif;border-left:2px solid #c3d2c2;padding-left:17px;margin:18px 0;white-space:pre-wrap;overflow-wrap:anywhere}.interpretation{font-size:13px;border-top:1px solid #e6eae1;padding-top:13px;white-space:pre-wrap;overflow-wrap:anywhere}.interpretation strong{display:block;font-size:10px;letter-spacing:.8px;text-transform:uppercase;color:var(--muted);margin-bottom:5px}.biblio{display:grid;grid-template-columns:35px minmax(0,1fr);gap:10px;padding:18px 0;border-bottom:1px solid #e8ece4;scroll-margin-top:20px}.biblio:last-child{border:0}.ref-label{font-size:12px;font-weight:600;color:#6b8372;padding-top:2px}.biblio h3{font-size:14px;line-height:1.6;margin:4px 0;font-weight:600;overflow-wrap:anywhere}.biblio p{font-size:12px;margin:3px 0;overflow-wrap:anywhere}.biblio .authors{font-size:13px}.small{font-size:12px;color:var(--muted)}.note{padding:16px 0;border-bottom:1px solid #e8ece4}.note p{margin:0}.query{font-size:13px;padding:12px 0;border-bottom:1px solid #e8ece4}.query strong{font-weight:600;display:block}.query small{font-size:11px;color:var(--muted)}.subheading{font-size:15px;margin:26px 0 12px}.footer{padding:22px 64px 30px;background:#f8faf5;border-top:1px solid var(--line);font-size:11px;color:var(--muted)}.footer p{margin:5px 0;overflow-wrap:anywhere}.fingerprint{font-family:Consolas,monospace;font-size:10px}.print-help{font-size:12px;color:var(--muted);margin:0 0 20px;text-align:right}.audit-link{font-size:11px;white-space:nowrap}h2,h3{break-after:avoid}.statement,.source-head,.concept,.biblio,.query{break-inside:avoid}blockquote,p{orphans:3;widows:3}
@media(max-width:700px){.toolbar{padding:14px 18px}.toolbar-actions{gap:7px}.toolbar a,.toolbar button{padding:8px 10px}.paper{margin:0;border:0;border-radius:0}.cover{padding:30px 24px 24px}.cover h1{max-width:none}.contents{padding:18px 24px;gap:10px 18px}.report-body{padding:0 24px 24px}.section{padding:26px 0}.section-title{font-size:19px}.concepts{grid-template-columns:1fr}.source-card{padding:18px}.source-head{flex-wrap:wrap;gap:4px}.footer{padding:20px 24px}.metrics{grid-template-columns:repeat(2,1fr)}.metric{padding:16px 0}.cover .scope{font-size:11px}.fingerprint{overflow-wrap:anywhere}}
@page{size:A4;margin:16mm 17mm 18mm}
@media print{:root{font:10.5pt/1.55 Georgia,'Times New Roman',serif;color:#172c22;background:white}body{background:white}.toolbar,.skip,.contents,.print-help,.local-link,.screen-only{display:none!important}.paper{max-width:none;margin:0;border:0;box-shadow:none;background:white;overflow:visible}.cover{padding:0 0 6mm;background:none;border-top:3px solid #205b4b}.eyebrow{font-size:8pt;margin:5mm 0 4mm}.cover h1{font-size:25pt;max-width:none;margin-bottom:4mm}.meta{font-size:8pt}.scope{font-size:8pt;margin-top:3mm}.metrics{margin-top:5mm}.metric{padding:3mm 0}.metric strong{font-size:20pt}.metric span{font-size:8pt}.report-body{padding:0}.section{padding:6mm 0}.section-title{font-size:15pt;margin-bottom:4mm}.question{font-size:15pt}.statement{background:white!important;padding:4mm 5mm}.statement .body{font-size:10.5pt}.source-card{padding:4mm;margin-bottom:4mm;break-inside:auto}.source-head h3{font-size:10pt}.quote{font-size:11pt;margin:4mm 0}.concepts{grid-template-columns:1fr 1fr}.concept{padding:3mm}.footer{padding:4mm 0;background:none;font-size:8pt}.tag{border:1px solid #c6d4c8;font-size:8pt}.references,.context,.small,.biblio p,.interpretation{font-size:8.5pt}.biblio{padding:3mm 0}.biblio h3{font-size:10pt}.empty{padding:3mm;background:none;font-size:9pt}.section-intro{font-size:9pt}.query{font-size:9pt}.note{font-size:10pt}a{color:inherit;text-decoration:none}.fingerprint{font-size:7.5pt}*{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@media print{.metrics{grid-template-columns:repeat(4,minmax(0,1fr))}.section-intro{break-after:avoid}.source-card{break-inside:avoid}}
"""


def _section(number, key, title, contents):
    return '<section class="section" id="' + key + '" aria-labelledby="heading-' + key + '"><h2 class="section-title" id="heading-' + key + '"><span class="section-number">' + number + '</span> ' + title + '</h2>' + contents + '</section>'


def _empty(text):
    return '<p class="empty">' + e(text) + '</p>'


def render(report, *, origin='', download=False):
    p = report['project']
    evidence = {s['id']: s for s in report['evidence']}
    references = {r['document_id']: r for r in report['bibliography']}
    terms = {t['id']: t for t in report['concepts']}
    project = p['id']

    def local_link(path, title):
        return '' if download else '<a class="local-link" href="' + e(origin + path) + '">' + e(title) + '</a>'

    def statement(a):
        status = a['status']
        style = '' if status == 'reviewed' else 'rejected' if status == 'rejected' else 'pending'
        tag_style = 'stale' if status.startswith('stale') else style
        title = terms.get(a['term_id'], {}).get('label', '')
        if a['kind'] == 'term_relation':
            title += ' · ' + LABELS.get(a['predicate'], a['predicate']) + ' · ' + terms.get(a['object_term_id'], {}).get('label', '')
        elif a['kind'] == 'argument_relation':
            title = 'A' + str(a['left_id']) + ' · ' + LABELS.get(a['predicate'], a['predicate']) + ' · A' + str(a['right_id'])
        body = '<article id="assertion-' + e(a['id']) + '" class="statement ' + style + '"><span class="tag ' + tag_style + '">' + e(LABELS.get(status, status)) + '</span><span class="kind">A' + e(a['id']) + ' · ' + e(LABELS.get(a['kind'], a['kind'])) + '</span>'
        if title:
            body += '<p class="context">' + e(title) + '</p>'
        body += '<p class="body">' + e(a['body']) + '</p><div class="references">'
        ids = [a['evidence_id']] + [s['evidence_id'] for s in a['supporting_evidence']]
        for n, source_id in enumerate(ids):
            s = evidence[source_id]
            body += link('#evidence-' + str(s['id']), s['label'] + ' · ' + s['reference'] + ', p. ' + str(s['page_number']) + (' · primaria' if n == 0 else ' · complementaria'))
        body += '</div>'
        if a['attribution']:
            body += '<p class="context">Atribución declarada: ' + e(a['attribution']) + '</p>'
        if a['review_note']:
            body += '<p class="context">Nota de revisión: ' + e(a['review_note']) + '</p>'
        return body + '</article>'

    toolbar = ''
    if not download:
        toolbar = '<div class="toolbar"><a class="back" href="' + e(origin + url('/project', id=project)) + '">← Volver al proyecto</a><div class="toolbar-actions">' + link(url('/project-report.html', project=project), 'Descargar HTML') + link(url('/project-report.json', project=project), 'Datos y trazabilidad · JSON') + '<button id="print-report" type="button">Imprimir / Guardar PDF</button></div></div>'
    cover = '<header class="cover"><p class="eyebrow">Academic Knowledge / Informe de investigación</p><h1>' + e(p['title']) + '</h1><div class="meta"><span>Proyecto ' + e(project) + '</span><span>' + e(report['display_generated_at']) + '</span><span>' + ('<span class="archived">Archivado</span>' if p['archived'] else 'Documento de trabajo') + '</span></div><p class="scope">Instantánea de tu investigación. Las afirmaciones revisadas, las pendientes y las interpretaciones personales conservan su propio lugar. No se ha generado una síntesis automática.</p><div class="metrics">'
    for key, label in [('articles', 'artículos en el proyecto'), ('evidence', 'fragmentos guardados'), ('reviewed', 'afirmaciones revisadas'), ('pending', 'pendientes de revisión')]:
        if report['summary'][key] == 1:
            label = {'articles': 'artículo en el proyecto', 'evidence': 'fragmento guardado', 'reviewed': 'afirmación revisada', 'pending': 'pendiente de revisión'}[key]
        cover += '<div class="metric"><strong>' + e(report['summary'][key]) + '</strong><span>' + label + '</span></div>'
    cover += '</div></header>'
    sections = [('question', 'Pregunta'), ('concepts', 'Conceptos'), ('reviewed', 'Revisadas'), ('pending', 'Pendientes'), ('evidence', 'Evidencias'), ('bibliography', 'Bibliografía'), ('notebook', 'Cuaderno')]
    contents = '<nav class="contents" aria-label="Secciones del informe">' + ''.join(link('#' + key, str(n) + '. ' + label) for n, (key, label) in enumerate(sections, 1)) + '</nav>'
    question = '<p class="question">' + e(p['question']) + '</p>' if p['question'] else _empty('Todavía no hay una pregunta de investigación registrada.')
    if p['description']:
        question += '<p class="prose">' + e(p['description']) + '</p>'
    body = _section('01', 'question', 'Pregunta y alcance', question)
    concept_html = '<div class="concepts">'
    for t in report['concepts']:
        concept_html += '<article class="concept"><h3>' + e(t['label']) + '</h3><span class="tag">' + e(t['language']) + '</span>'
        if t['scope']:
            concept_html += '<p>' + e(t['scope']) + '</p>'
        if t['aliases']:
            concept_html += '<p>Variantes: ' + e('; '.join(a['label'] for a in t['aliases'])) + '</p>'
        concept_html += '</article>'
    concept_html += '</div>'
    body += _section('02', 'concepts', 'Conceptos del proyecto', concept_html if terms else _empty('Los conceptos aparecerán cuando los vincules a afirmaciones o relaciones de este proyecto.'))
    body += _section('03', 'reviewed', 'Afirmaciones revisadas', '<p class="section-intro">Aceptadas por el investigador con fuentes vigentes. La revisión declarada no constituye una certificación de verdad científica.</p>' + (''.join(statement(a) for a in report['assertions']['reviewed']) or _empty('Todavía no hay afirmaciones revisadas. Los registros pendientes se muestran en la siguiente sección.')))
    pending = ''.join(statement(a) for a in report['assertions']['pending']) or _empty('No hay afirmaciones pendientes registradas.')
    proposals = report['proposal_counts'].get('pending', 0)
    if proposals:
        text = ' propuesta de IA en su bandeja que aún no se ha incorporado como afirmación. ' if proposals == 1 else ' propuestas de IA en su bandeja que aún no se han incorporado como afirmaciones. '
        pending += '<p class="small">Hay ' + e(proposals) + text + local_link(url('/proposals', project=project), 'Abrir bandeja') + '</p>'
    body += _section('04', 'pending', 'Pendiente de revisión', pending)
    sources = ''
    for s in report['evidence']:
        sources += '<article class="source-card" id="evidence-' + e(s['id']) + '"><div class="source-head"><h3>' + e(s['label']) + ' · ' + link('#reference-' + s['reference'], s['reference']) + '</h3><span>Página física ' + e(s['page_number']) + '</span></div><p class="source-title">' + e(references[s['document_id']]['title']) + '</p>'
        if s['source_status'] != 'exact_in_extracted_text':
            sources += '<span class="tag stale">Fuente modificada · volver a comprobar</span>'
        sources += '<blockquote class="quote">' + e(s['quote']) + '</blockquote>'
        if s['interpretation']:
            sources += '<div class="interpretation"><strong>Interpretación del investigador</strong>' + e(s['interpretation']) + '</div>'
        if s['tag']:
            sources += '<p><span class="tag">' + e(s['tag']) + '</span></p>'
        sources += local_link(url('/document', id=s['document_id'], page=s['page_number'], project=project), 'Abrir página de origen →') + '</article>'
    body += _section('05', 'evidence', 'Cuaderno de evidencias', '<p class="section-intro">Las citas reproducen fragmentos guardados del texto extraído. Las páginas son posiciones físicas dentro del PDF.</p>' + (sources or _empty('Todavía no hay fragmentos guardados en este proyecto.')))
    biblio = ''
    for r in report['bibliography']:
        authors = '; '.join(a['name'] for a in r['authors']) or r['pdf_author_text'] or 'Autoría sin identificar'
        biblio += '<article class="biblio" id="reference-' + r['label'] + '"><div class="ref-label">' + r['label'] + '</div><div><p class="authors">' + e(authors) + ' · ' + e(r['year'] or 's. f.') + '</p><h3>' + e(r['title']) + '</h3>'
        if r['venue']:
            biblio += '<p>' + e(r['venue']) + '</p>'
        if r['doi']:
            biblio += '<p>DOI: ' + link('https://doi.org/' + quote(r['doi'], safe='/'), r['doi']) + '</p>'
        if r['metadata_correction']:
            biblio += '<p class="small">Datos con corrección documentada · versión ' + e(r['bibliography_run_id']) + '</p>'
        biblio += local_link(url('/document', id=r['document_id'], project=project), 'Consultar artículo →') + '</div></article>'
    body += _section('06', 'bibliography', 'Bibliografía del proyecto', '<p class="section-intro">Metadatos disponibles al generar el informe. Las referencias sin año o autoría identificados se mantienen como tales.</p>' + (biblio or _empty('El proyecto todavía no contiene artículos.')))
    notebook = '<h3 class="subheading">Notas del investigador</h3>'
    for n in report['notes']:
        notebook += '<article class="note"><p class="prose">' + e(n['body']) + '</p></article>'
    if not report['notes']:
        notebook += _empty('No hay notas registradas.')
    notebook += '<h3 class="subheading">Búsquedas guardadas</h3>'
    for q in report['queries']:
        filters = json.loads(q['filters_json'])
        scope = filters.pop('_scope_project', None)
        scope_label = 'Toda la biblioteca' if scope is None else 'Proyecto ' + str(scope)
        mode = {'text': 'Textual', 'semantic': 'Semántica', 'hybrid': 'Híbrida'}[q['mode']]
        notebook += '<div class="query"><strong>' + e(q['query']) + '</strong><small>' + e(mode + ' · ' + scope_label + (' · ' + ', '.join(filters.values()) if filters else '')) + '</small></div>'
    if not report['queries']:
        notebook += _empty('No hay búsquedas guardadas.')
    body += _section('07', 'notebook', 'Cuaderno de trabajo', notebook)
    if report['assertions']['rejected']:
        body += _section('08', 'rejected', 'Registro de afirmaciones descartadas', '<p class="section-intro">Se conserva el registro de lo descartado; no forma parte de las afirmaciones revisadas.</p>' + ''.join(statement(a) for a in report['assertions']['rejected']))
    footer = '<footer class="footer"><p><strong>Academic Knowledge · Informe privado del proyecto</strong></p><p>El informe contiene los registros del proyecto, no una conclusión automática. Los originales PDF no están incluidos. Los enlaces a evidencias y bibliografía dentro del informe funcionan sin conexión.</p><p>La exportación JSON conserva identificadores, huellas y el historial de revisión. Para conservar esta instantánea, guarda el HTML o el JSON.</p><p class="fingerprint">Instantánea SHA-256: ' + e(report['snapshot_sha256']) + '</p></footer>'
    script = '' if download else '<script src="/report.js" defer></script>'
    help_text = '<p class="print-help">Para imprimir o guardar como PDF, pulsa Ctrl+P (⌘P en macOS).</p>' if download else ''
    return '<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer"><title>Informe · ' + e(p['title']) + '</title><style>' + CSS + '</style>' + script + '</head><body><a class="skip" href="#report-content">Saltar al informe</a>' + toolbar + '<main id="report-content" class="paper">' + cover + contents + '<div class="report-body">' + help_text + body + '</div>' + footer + '</main></body></html>'
