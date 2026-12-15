"""Private, single-researcher web interface. No CDN or additional dependencies."""

import hashlib
import html
import hmac
import math
import re
import secrets
import tempfile
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from urllib.parse import parse_qs, urlencode, urlsplit

MAX_PDF = 64 * 1024 * 1024
ID = re.compile(r"[0-9a-f]{64}")
STATES = {"reviewed": "Revisada", "doi_match": "DOI coincidente", "candidate": "Candidata", "ambiguous": "Ambigua", "unresolved": "Sin resolver", "rejected": "Rechazada", "stale_review": "Revisión obsoleta"}



def e(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def url(path, **params):
    return path + ("?" + urlencode(params) if params else "")


def link(path, label):
    return f'<a href="{e(path)}">{e(label)}</a>'


def hidden(name, value):
    return f'<input type="hidden" name="{e(name)}" value="{e(value)}">'


def table(headers, rows, empty="No hay datos todavía."):
    if not rows:
        return f'<p class="muted">{e(empty)}</p>'
    return '<div class="tablewrap"><table><thead><tr>' + ''.join(f'<th>{e(h)}</th>' for h in headers) + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>' for row in rows) + '</tbody></table></div>'


def metric(label, number):
    return f'<div class="metric"><small>{e(label)}</small><strong>{e(number)}</strong></div>'


class WebApp:
    def __init__(self, library, bibliography, network, import_pdf, semantic=None, projects=None, proposal_engine=None):
        self.library, self.bibliography, self.network = library, bibliography, network
        self.import_pdf, self.semantic = import_pdf, semantic
        self.projects = projects
        self.proposal_engine = proposal_engine
        from .knowledge import Knowledge
        self.knowledge = Knowledge(library) if projects is not None else None
        self.token = secrets.token_urlsafe(32)
        self.lock = RLock()

    def layout(self, title, body, active="", heading_visible=True):
        from .interface import layout
        return layout(self, title, body, active, heading_visible)


    def document(self, doc):
        if not ID.fullmatch(doc):
            raise ValueError("Identificador no válido")
        record = self.library.get(doc)
        if record is None:
            raise FileNotFoundError("Documento no encontrado")
        return record

    def library_view(self, query="", year="", sort="recent"):
        from .library_web import view
        return view(self, query, year, sort)


    def search_view(self, query, mode, project=None, **filters):
        from .library_web import search_view
        return search_view(self, query, mode, project, **filters)


    def document_view(self, doc, page, imported="", project=None, saved="", draft=None, error="", tab="read", ref_page=1, focus_start=None, focus_end=None, focus_sha=''):
        from .reader_web import view
        return view(self, doc, page, imported, project, saved, draft, error, tab, ref_page, focus_start, focus_end, focus_sha)


    def graph_view(self, analyze, include_doi, kind="overview"):
        from .analysis_web import view
        return view(self, analyze, include_doi, kind)



def graph_svg(nodes, edges):
    if not nodes:
        return '<p class="muted">Importa documentos para construir una red.</p>'
    positions = {n["document_id"]: (260+190*math.cos(2*math.pi*i/len(nodes)), 235+190*math.sin(2*math.pi*i/len(nodes))) for i,n in enumerate(nodes)}
    parts = ['<svg class="graph" viewBox="0 0 520 470" role="img" aria-label="Red dirigida de citas"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10Z" fill="#718d83"/></marker></defs>']
    for edge in edges:
        if edge["source"] in positions and edge["target"] in positions:
            x,y = positions[edge["source"]]; a,b = positions[edge["target"]]
            distance = math.hypot(a-x,b-y)
            if distance:
                ux,uy = (a-x)/distance,(b-y)/distance
                parts.append(f'<line x1="{x+13*ux:.1f}" y1="{y+13*uy:.1f}" x2="{a-17*ux:.1f}" y2="{b-17*uy:.1f}" stroke="#718d83" marker-end="url(#arrow)"/>')
    for i,n in enumerate(nodes,1):
        x,y = positions[n["document_id"]]
        parts.append(f'<a href="{e(url("/document",id=n["document_id"]))}"><title>{e(n["title"])}</title><circle cx="{x:.1f}" cy="{y:.1f}" r="13" fill="#176b60"/><text x="{x:.1f}" y="{y+4:.1f}" fill="white" text-anchor="middle" font-size="10">{i}</text></a>')
    return ''.join(parts) + '</svg><p class="muted">Selecciona un nodo para abrir su publicación. Las flechas apuntan al documento citado.</p>'


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, app, port=8765):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)
        self.origin = f'http://127.0.0.1:{self.server_port}'


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, *args):
        pass  # do not log private queries or document identifiers

    def send(self, body, status=200, kind="text/html; charset=utf-8", extra=()):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        # no-referrer makes native form POSTs send Origin: null in Chromium,
        # which our strict origin guard correctly rejects. Keep the origin for
        # local forms while withholding referrers from external destinations.
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        for key,value in extra:
            self.send_header(key,value)
        self.end_headers()
        self.wfile.write(data)

    def error(self, status, message):
        messages = {
            'Unknown research project':'No se encuentra ese proyecto.',
            'Unknown source evidence':'No se encuentra el fragmento de origen.',
            'Source evidence is stale; capture a new fragment':'La fuente ha cambiado. Guarda un fragmento actualizado antes de continuar.',
            'Cannot accept stale evidence':'La fuente ha cambiado. Revisa y actualiza los fragmentos antes de aceptar.',
            'Review both argument endpoints first':'Revisa las dos afirmaciones antes de aceptar su relación.',
            'Bibliographic version changed; reload before applying corrections':'Los datos bibliográficos han cambiado. Recarga antes de aplicar tus correcciones.',
            'The correction does not change any metadata':'Los datos no han cambiado. Modifica un campo antes de guardar.',
            'Invalid DOI':'El DOI no tiene un formato válido.',
        }
        message = messages.get(message, message)
        match = re.fullmatch(r'Provide text of at most (\d+) characters', message)
        if match:
            message = 'Revisa los campos obligatorios y el límite de ' + match[1] + ' caracteres.'
        self.send(self.server.app.layout("No se pudo completar", '<p class="notice error" role="alert">' + e(message) + '</p><div class="actions"><button class="secondary" type="button" data-history-back>Volver e intentarlo de nuevo</button>' + link("/", "Ir a la biblioteca") + '</div>'), status)

    def guard(self):
        if self.headers.get_all("Host") != [self.server.origin.removeprefix("http://")] or self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.error(403, "Solo se admite acceso local directo")
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != self.server.origin:
            self.error(403, "Origen no autorizado")
            return False
        return True

    def do_GET(self):
        if not self.guard():
            return
        app = self.server.app
        try:
            path = urlsplit(self.path)
            params = parse_qs(path.query, max_num_fields=16)
            one = lambda key, default="": params.get(key, [default])[0]
            with app.lock:
                if path.path == "/":
                    self.send(app.library_view(one('filter'), one('year'), one('sort', 'recent')))
                elif path.path == "/reader.js":
                    from .reader_ui import READER_JS
                    self.send(READER_JS, kind="text/javascript; charset=utf-8")
                elif path.path == '/connections.js':
                    from .connection_ui import CONNECTION_JS
                    self.send(CONNECTION_JS,kind='text/javascript; charset=utf-8')
                elif path.path == '/report.js':
                    from .report_web import PRINT_JS
                    self.send(PRINT_JS, kind='text/javascript; charset=utf-8')
                elif path.path == '/knowledge-map.js':
                    from .map_ui import MAP_JS
                    self.send(MAP_JS, kind='text/javascript; charset=utf-8')
                elif path.path in ('/knowledge-map','/knowledge-map.json','/knowledge-map.svg') and app.knowledge is not None:
                    from .knowledge_map import build_map
                    from .knowledge_map_web import view, graph_svg as knowledge_svg
                    if one('candidates','0') not in ('0','1'):
                        raise ValueError('Filtro de revisión no válido')
                    data = build_map(app.library, project=int(one('project')) if one('project') else None,
                        term=int(one('term')) if one('term') else None, mode=one('mode','concepts'), candidates=one('candidates')=='1')
                    if path.path.endswith('.json'):
                        import json
                        self.send(json.dumps(data,ensure_ascii=False),kind='application/json; charset=utf-8',extra=(('Content-Disposition','attachment; filename="knowledge-map.json"'),))
                    elif path.path.endswith('.svg'):
                        self.send(knowledge_svg(data,download=True),kind='image/svg+xml; charset=utf-8',extra=(('Content-Disposition','attachment; filename="knowledge-map.svg"'),))
                    else:
                        self.send(view(app,data,detail=int(one('detail')) if one('detail') else None,page=int(one('page','1'))))
                elif path.path in ('/project-report', '/project-report.html', '/project-report.json') and app.projects is not None:
                    from .reports import build_report
                    from .report_web import render
                    report = build_report(app.library, int(one('project')))
                    if path.path == '/project-report.json':
                        import json
                        self.send(json.dumps(report, ensure_ascii=False), kind='application/json; charset=utf-8', extra=(('Content-Disposition', 'attachment; filename="project-report.json"'),))
                    else:
                        download = path.path.endswith('.html')
                        extra = (('Content-Disposition', 'attachment; filename="project-report.html"'),) if download else ()
                        self.send(render(report, origin=self.server.origin, download=download), extra=extra)
                elif path.path == "/search":
                    from .search_filters import FILTER_FIELDS
                    self.send(app.search_view(one("q"), one("mode", "text"), int(one('project')) if one('project') else None,
                                             **{key: one(key) for key in FILTER_FIELDS}))
                elif path.path == '/quality':
                    from .quality_web import view
                    self.send(view(app, one('id')))
                elif path.path in ('/proposals', '/proposals.json') and app.projects is not None:
                    if path.path == '/proposals':
                        from .proposal_web import view
                        self.send(view(app, int(one('project'))))
                    else:
                        import json
                        from .proposal_queue import ProposalQueue
                        report = ProposalQueue(app.library).list(int(one('project')))
                        self.send(json.dumps(report, ensure_ascii=False), kind='application/json; charset=utf-8', extra=(('Content-Disposition', 'attachment; filename="proposals.json"'),))
                elif path.path == '/settings':
                    from .settings_web import view
                    self.send(view(app))
                elif path.path == "/document":
                    self.send(app.document_view(one("id"), int(one("page", "1")), one("imported"), int(one("project")) if one("project") else None, one("saved"), tab=one('tab', 'read'), ref_page=int(one('ref_page', '1')),focus_start=int(one('focus_start')) if one('focus_start') else None,focus_end=int(one('focus_end')) if one('focus_end') else None,focus_sha=one('focus_sha')))
                elif path.path == '/study-template.json':
                    import json
                    from .studies import template
                    doc = one('id')
                    app.document(doc)
                    self.send(json.dumps(template(doc), ensure_ascii=False, indent=2), kind='application/json; charset=utf-8',
                        extra=(('Content-Disposition', 'attachment; filename="study-template.json"'),))
                elif path.path == "/pdf":
                    doc = one("id")
                    app.document(doc)
                    with app.library.pdf_path(doc).open("rb") as handle:
                        pdf = handle.read(MAX_PDF + 1)
                    if len(pdf) > MAX_PDF or not pdf.startswith(b"%PDF-") or hashlib.sha256(pdf).hexdigest() != doc:
                        raise ValueError("El original no es un PDF válido o no coincide con su huella SHA-256")
                    self.send(pdf, kind="application/pdf", extra=(("Content-Disposition", 'inline; filename="document.pdf"'),))
                elif path.path == "/metadata":
                    from .metadata_web import view
                    self.send(view(app, one("id"), one('history') == '1'))
                elif path.path in ("/explore", "/analyze"):
                    self.send(app.graph_view(path.path == "/analyze", one("doi") == "1", one("view", "overview")))
                elif path.path in ("/projects", "/project", "/project.json", "/project.ris") and app.projects is not None:
                    from .project_web import list_view, detail_view
                    if path.path == "/projects":
                        self.send(list_view(app, one('archived') == '1'))
                    elif path.path == "/project":
                        self.send(detail_view(app, int(one("id")), one('tab', 'articles')))
                    elif path.path == "/project.json":
                        import json
                        self.send(json.dumps(app.projects.read(int(one("id"))), ensure_ascii=False), kind="application/json; charset=utf-8", extra=(("Content-Disposition", 'attachment; filename="research.json"'),))
                    else:
                        self.send(app.projects.ris(int(one("id"))), kind="application/x-research-info-systems; charset=utf-8", extra=(("Content-Disposition", 'attachment; filename="references.ris"'),))
                elif path.path in ("/knowledge-analytics", "/knowledge-analytics.json", "/knowledge-compare", "/knowledge-mentions") and app.knowledge is not None:
                    from .analytics import KnowledgeAnalytics
                    from .analytics_web import summary_view, compare_view, mentions_view
                    project = int(one("project")) if one("project") else None
                    candidates = one("candidates") == "1"
                    domain = one("domain") or None
                    if path.path == "/knowledge-analytics":
                        self.send(summary_view(app, project, domain, candidates))
                    elif path.path == "/knowledge-analytics.json":
                        import json
                        report = KnowledgeAnalytics(app.library).summary(project, domain, candidates)
                        self.send(json.dumps(report, ensure_ascii=False), kind="application/json; charset=utf-8", extra=(("Content-Disposition", 'attachment; filename="knowledge-analytics.json"'),))
                    elif path.path == "/knowledge-compare":
                        self.send(compare_view(app, int(one("left")), int(one("right")), project, candidates))
                    else:
                        self.send(mentions_view(app, int(one("term")), project, int(one("after", "0")), int(one("page_limit", "250")), int(one("hit_limit", "100"))))
                elif path.path in ("/knowledge", "/knowledge.json") and app.knowledge is not None:
                    project = int(one("project")) if one("project") else None
                    if path.path == "/knowledge":
                        from .knowledge_web import view
                        self.send(view(app, one("q"), project, one('section', 'concepts'), int(one('term')) if one('term') else None))
                    else:
                        import json
                        self.send(json.dumps(app.knowledge.snapshot(project), ensure_ascii=False), kind="application/json; charset=utf-8", extra=(("Content-Disposition", 'attachment; filename="knowledge.json"'),))
                elif path.path == "/graph.json":
                    import json
                    self.send(json.dumps(app.network.graph(one("doi") == "1"), ensure_ascii=False), kind="application/json; charset=utf-8", extra=(("Content-Disposition", 'attachment; filename="network.json"'),))
                else:
                    self.error(404, "Página no encontrada")
        except FileNotFoundError:
            self.error(404, "Documento, archivo o página no encontrado")
        except (ValueError, RuntimeError) as exc:
            self.error(400, str(exc))
        except Exception:
            self.error(500, "Error interno. Comprueba la biblioteca local.")

    def read_body(self, maximum):
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            raise ValueError("Se requiere una longitud de contenido válida")
        size = int(self.headers["Content-Length"])
        if not 0 < size <= maximum:
            raise ValueError("Tamaño de solicitud no permitido")
        data = self.rfile.read(size)
        if len(data) != size:
            raise ValueError("Solicitud incompleta")
        return data

    def token_ok(self, value):
        return isinstance(value, str) and hmac.compare_digest(value.encode(), self.server.app.token.encode())

    def do_POST(self):
        if not self.guard():
            return
        app = self.server.app
        try:
            if self.path in ('/connections','/connections/save'):
                import json
                try:
                    if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                        raise ValueError('Formato de solicitud no permitido.')
                    fields = parse_qs(self.read_body(131072).decode('utf-8'),max_num_fields=20,keep_blank_values=True)
                    if any(len(values) != 1 for values in fields.values()):
                        raise ValueError('Campos duplicados.')
                    get = lambda key: fields.get(key,[''])[0]
                    if not self.token_ok(get('csrf')):
                        self.send(json.dumps({'error':'Actualiza la página antes de continuar.'}),403,kind='application/json; charset=utf-8')
                        return
                    from .connections_web import action
                    with app.lock:
                        report = action(app,self.path,get)
                    self.send(json.dumps(report,ensure_ascii=False),kind='application/json; charset=utf-8')
                except (ValueError,RuntimeError) as exc:
                    self.send(json.dumps({'error':str(exc)},ensure_ascii=False),400,kind='application/json; charset=utf-8')
                except Exception:
                    self.send(json.dumps({'error':'No se pudieron consultar las conexiones. Comprueba el índice en Configuración.'}),500,kind='application/json; charset=utf-8')
            elif self.path in ('/proposal-action', '/quality-repair'):
                if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    raise ValueError('Formato de formulario no permitido')
                fields = parse_qs(self.read_body(65536).decode('utf-8'), max_num_fields=24, keep_blank_values=True)
                if any(len(v) != 1 for k,v in fields.items() if k != 'evidence'):
                    raise ValueError('Campos duplicados')
                get = lambda key: fields.get(key, [''])[0]
                if not self.token_ok(get('csrf')):
                    self.error(403, 'Token de formulario no válido')
                    return
                with app.lock:
                    if self.path == '/quality-repair':
                        from .text_quality import TextQuality
                        doc = get('document')
                        app.document(doc)
                        TextQuality(app.library).apply(doc, get('expected_sha'), get('reviewer'), get('note'))
                        destination = url('/quality', id=doc)
                    else:
                        if app.projects is None:
                            raise ValueError('Proyectos no disponibles')
                        from .proposal_web import submit
                        project = submit(app, get, [int(i) for i in fields.get('evidence', [])])
                        destination = url('/proposals', project=project)
                self.send('', 303, extra=(('Location', destination),))
            elif self.path in ('/prepare-document', '/index-pending'):
                if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    raise ValueError('Formato de formulario no permitido')
                fields = parse_qs(self.read_body(32768).decode('utf-8'),max_num_fields=4,keep_blank_values=True)
                if any(len(v) != 1 for v in fields.values()):
                    raise ValueError('Campos duplicados')
                get = lambda key: fields.get(key,[''])[0]
                if not self.token_ok(get('csrf')):
                    self.error(403,'Token de formulario no válido')
                    return
                with app.lock:
                    if self.path == '/prepare-document':
                        from .grobid import extract_local
                        doc = get('document')
                        app.document(doc)
                        if app.bibliography.read(doc) is not None:
                            raise ValueError('Este artículo ya tiene una extracción. Puedes revisar sus datos sin volver a procesarlo.')
                        try:
                            data = extract_local(app.library,doc)
                        except RuntimeError as exc:
                            raise ValueError('No se pudo completar la extracción. Comprueba GROBID en Configuración y vuelve a intentarlo.') from exc
                        app.bibliography.ingest(doc,data,'local_grobid')
                        destination = url('/document',id=doc,tab='details')
                    else:
                        if app.semantic is None:
                            raise ValueError('La búsqueda por significado no está configurada.')
                        report = list(app.semantic.index())
                        if any(row.get('status') == 'error' for row in report):
                            raise ValueError('Algunas páginas no se pudieron indexar. Las páginas completadas se conservan; puedes volver a intentarlo.')
                        destination = '/settings'
                self.send('',303,extra=(('Location',destination),))
            elif self.path == '/study-action':
                from .study_web import preview, save
                if self.headers.get_content_type() != 'application/x-www-form-urlencoded':
                    raise ValueError('Formato de formulario no permitido')
                fields = parse_qs(self.read_body(262144).decode('utf-8'), max_num_fields=32, keep_blank_values=True)
                if any(len(values) != 1 for values in fields.values()):
                    raise ValueError('Campos duplicados')
                form = {key: values[0] for key, values in fields.items()}
                if not self.token_ok(form.get('csrf')):
                    self.error(403, 'Token de formulario no válido')
                    return
                doc = form.get('document', '')
                page = int(form.get('page', '1'))
                project = int(form['project']) if form.get('project') else None
                with app.lock:
                    record = app.document(doc)
                    if not 1 <= page <= record['page_count']:
                        raise ValueError('Página de lectura no válida')
                    if project is not None and app.projects is not None:
                        app.projects.read(project)
                    try:
                        if form.get('action') == 'preview':
                            draft = preview(app, doc, form.get('proposal', ''))
                            self.send(app.document_view(doc, page, project=project, tab='studies', draft=draft))
                            return
                        if form.get('action') != 'save':
                            raise ValueError('Acción de estudio no válida')
                        study = save(app, doc, form)
                    except ValueError as exc:
                        self.send(app.document_view(doc, page, project=project, tab='studies', draft=form, error=str(exc)), 400)
                        return
                context = {'project': project} if project is not None else {}
                destination = url('/document', id=doc, page=page, tab='studies', saved='study', **context)
                self.send('', 303, extra=(('Location', destination + f'#study-{study}'),))
            elif self.path == "/metadata-correct":
                from .metadata_web import submit
                if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                    raise ValueError("Formato de formulario no permitido")
                fields = parse_qs(self.read_body(262144).decode("utf-8"), max_num_fields=16, keep_blank_values=True)
                if any(len(v) != 1 for v in fields.values()):
                    raise ValueError("Campos duplicados")
                get = lambda key: fields.get(key, [""])[0]
                if not self.token_ok(get("csrf")):
                    self.error(403, "Token de formulario no válido")
                    return
                with app.lock:
                    try:
                        doc = submit(app, get)
                    except ValueError as exc:
                        from .metadata_web import view
                        doc = get('document')
                        app.document(doc)
                        draft = {key: get(key) for key in fields}
                        detail = str(exc)
                        if 'version changed' in detail:
                            detail = 'Los datos bibliográficos han cambiado. Recarga el editor antes de aplicar tus correcciones.'
                        elif detail == 'The correction does not change any metadata':
                            detail = 'Los datos no han cambiado. Modifica un campo antes de guardar.'
                        elif detail == 'Invalid DOI':
                            detail = 'El DOI no tiene un formato válido.'
                        self.send(view(app, doc, draft=draft, error=detail), 400)
                        return
                self.send("", 303, extra=(("Location", url("/metadata", id=doc)),))
            elif self.path == "/knowledge-action" and app.knowledge is not None:
                from .knowledge_web import submit
                if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                    raise ValueError("Formato de formulario no permitido")
                fields = parse_qs(self.read_body(262144).decode("utf-8"), max_num_fields=16, keep_blank_values=True)
                if any(len(v) != 1 for v in fields.values()):
                    raise ValueError("Campos duplicados")
                get = lambda key: fields.get(key, [""])[0]
                if not self.token_ok(get("csrf")):
                    self.error(403, "Token de formulario no válido")
                    return
                with app.lock:
                    context_project = int(get('context_project')) if get('context_project') else None
                    context_term = int(get('context_term')) if get('context_term') else None
                    context_section = get('context_section') or 'concepts'
                    if context_section not in ('concepts', 'statements'):
                        raise ValueError('Sección de conocimiento no válida')
                    if context_project is not None:
                        app.projects.read(context_project)
                    if context_term is not None and context_term not in {t['id'] for t in app.knowledge.snapshot()['terms']}:
                        raise ValueError('Concepto no encontrado')
                    submit(app,get)
                context = {'section': context_section, 'saved': get('action')}
                if context_project is not None:
                    context['project'] = context_project
                if context_term is not None:
                    context['term'] = context_term
                self.send("", 303, extra=(("Location", url('/knowledge', **context)),))
            elif self.path == "/project-action" and app.projects is not None:
                from .project_web import submit
                if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                    raise ValueError("Formato de formulario no permitido")
                fields = parse_qs(self.read_body(262144).decode("utf-8"), max_num_fields=16, keep_blank_values=True)
                if any(len(v) != 1 for v in fields.values()):
                    raise ValueError("Campos duplicados")
                get = lambda key: fields.get(key, [""])[0]
                if not self.token_ok(get("csrf")):
                    self.error(403, "Token de formulario no válido")
                    return
                with app.lock:
                    reader = get('return_reader') == '1' and get('action') in ('document', 'evidence', 'note', 'bookmark')
                    if reader:
                        doc, page, project = get('document'), int(get('page')), int(get('project'))
                        app.document(doc)
                        app.projects.read(project)
                        if app.library.page(doc, page) is None:
                            raise ValueError('Página no encontrada')
                    try:
                        project = submit(app, get)
                    except ValueError as exc:
                        if not reader or get('action') != 'evidence':
                            raise
                        messages = {
                            'This evidence is already saved': 'Este fragmento ya está guardado en el proyecto. Puedes consultarlo allí o elegir otro.',
                            'Page changed; reload before saving evidence': 'El texto de la página ha cambiado. Comprueba tu fragmento con el texto actual antes de volver a guardar.',
                            'Quote must occur exactly once; select more context or specify its offset': 'El fragmento no aparece o se repite en esta página. Copia texto de la página actual e incluye más contexto.',
                            'Provide an exact nonempty quote of at most 12000 characters': 'Elige un fragmento de entre 1 y 12.000 caracteres.',
                        }
                        draft = {key: get(key) for key in ('quote', 'interpretation', 'tag')}
                        self.send(app.document_view(doc, page, project=project, draft=draft,
                                  error=messages.get(str(exc), 'No se pudo guardar la evidencia. Revisa los campos e inténtalo de nuevo.')), 400)
                        return
                destination = (url('/document', id=doc, page=page, project=project, saved=get('action'))
                               if reader else url('/project', id=project, tab={'note':'notes','query':'queries','evidence':'fragments','edit':'settings'}.get(get('action'),'articles'), saved=get('action')))
                self.send("", 303, extra=(("Location", destination),))
            elif self.path == "/review":
                if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                    raise ValueError("Formato de formulario no permitido")
                fields = parse_qs(self.read_body(32768).decode("utf-8"), max_num_fields=12, keep_blank_values=True)
                if any(len(v) != 1 for v in fields.values()):
                    raise ValueError("Campos duplicados")
                get = lambda key: fields.get(key, [""])[0]
                if not self.token_ok(get("csrf")):
                    self.error(403, "Token de formulario no válido")
                    return
                doc, decision = get("document"), get("decision")
                target, target_run = None, None
                if decision == "accept":
                    target, sep, version = get("target").partition(":")
                    if not sep or not ID.fullmatch(target):
                        raise ValueError("Selecciona un destino")
                    target_run = int(version)
                with app.lock:
                    app.document(doc)
                    app.network.review(doc, get("reference"), decision, get("note"), target, expected_source_run=int(get("source_run")), expected_target_run=target_run)
                self.send("", 303, extra=(("Location", url("/document", id=doc, tab='references')),))
            elif self.path == "/import":
                if self.headers.get_content_type() != "multipart/form-data":
                    raise ValueError("Formato de importación no permitido")
                content_type = self.headers["Content-Type"]
                if '\r' in content_type or '\n' in content_type:
                    raise ValueError("Cabecera no válida")
                data = self.read_body(MAX_PDF + 65536)
                message = BytesParser(policy=policy.default).parsebytes(b"Content-Type: " + content_type.encode("ascii") + b"\r\nMIME-Version: 1.0\r\n\r\n" + data)
                if not message.is_multipart() or message.defects:
                    raise ValueError("Formulario de importación no válido")
                fields = {}
                for part in message.iter_parts():
                    name = part.get_param("name", header="content-disposition")
                    if name not in ("csrf", "pdf") or name in fields or part.is_multipart() or part.defects:
                        raise ValueError("Formulario de importación no válido")
                    fields[name] = part
                if set(fields) != {"csrf", "pdf"} or not self.token_ok(fields["csrf"].get_payload(decode=True).decode("utf-8")):
                    self.error(403, "Token de formulario no válido")
                    return
                filename = (fields["pdf"].get_filename() or "article.pdf").replace("\\", "/").split("/")[-1]
                if len(filename) > 160 or not filename.lower().endswith(".pdf") or not filename or any(ord(c)<32 for c in filename):
                    raise ValueError("Nombre de archivo PDF no válido")
                pdf = fields["pdf"].get_payload(decode=True)
                if not pdf or not pdf.startswith(b"%PDF-") or len(pdf) > MAX_PDF:
                    raise ValueError("El archivo no es un PDF permitido")
                # Never use the browser-supplied filename as a filesystem path.
                with tempfile.TemporaryDirectory() as temp:
                    source = Path(temp) / "article.pdf"
                    source.write_bytes(pdf)
                    with app.lock:
                        result = app.import_pdf(app.library, source, source_name=filename)
                self.send("", 303, extra=(("Location", url("/document", id=result["id"], imported=result["status"])),))
            else:
                self.error(404, "Acción no encontrada")
        except (ValueError, RuntimeError, OSError) as exc:
            self.error(400, str(exc))
        except Exception:
            self.error(400, "No se pudo procesar la solicitud. Comprueba el archivo o el formulario.")


def serve(library, bibliography, network, import_pdf, port=8765, semantic=None, proposal_engine=None):
    if not 1 <= port <= 65535:
        raise ValueError("Puerto fuera de rango")
    from .projects import Projects
    with LocalServer(WebApp(library, bibliography, network, import_pdf, semantic, Projects(library), proposal_engine), port) as server:
        print(f"Academic Knowledge: {server.origin}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
