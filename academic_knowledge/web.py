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
CSS = """
:root{font:15px/1.55 system-ui,sans-serif;color:#20312e;background:#f5f7f6;--ink:#20312e;--accent:#176b60;--line:#dce4e0}*{box-sizing:border-box}body{margin:0}header{background:#fff;border-bottom:1px solid var(--line);position:sticky;top:0;z-index:1}.bar{max-width:1180px;margin:auto;padding:14px 24px;display:flex;align-items:center;gap:26px;flex-wrap:wrap}.brand{font-weight:750;color:var(--ink);font-size:18px}nav{display:flex;gap:16px;flex-wrap:wrap}nav a{color:#465953}nav a[aria-current]{color:var(--accent);font-weight:700;border-bottom:2px solid var(--accent)}a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}main{max-width:1180px;margin:auto;padding:28px 24px 60px}h1{font-size:30px;line-height:1.2;margin:0 0 8px}h2{font-size:18px;margin:0 0 12px}p{margin:0 0 12px}.muted,small{color:#61716b}.panel{background:#fff;border:1px solid var(--line);border-radius:10px;padding:20px;margin:18px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:18px 0}.metric{background:#fff;border:1px solid var(--line);border-radius:10px;padding:16px}.metric strong{display:block;font-size:26px}form{margin:12px 0}label{display:block;font-weight:600;margin:8px 0 4px}input,select,textarea,button{font:inherit}input:not([type=file]):not([type=checkbox]):not([type=hidden]),select,textarea{width:100%;padding:10px;border:1px solid #aebeb8;border-radius:6px;background:#fff;color:var(--ink)}button,.button{background:var(--accent);color:white;padding:9px 14px;border:0;border-radius:6px;cursor:pointer;display:inline-block;font-weight:600}button:hover,.button:hover{background:#12574e;text-decoration:none}.secondary{background:#edf3f0;color:#24564e}.secondary:hover{background:#dce9e3}.actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:12px 0}.search{display:grid;grid-template-columns:minmax(0,1fr) 160px auto;gap:8px;align-items:end}.search label{margin:0 0 4px}.tablewrap{overflow:auto}table{width:100%;border-collapse:collapse;text-align:left}th,td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}th{font-size:12px;color:#61716b;text-transform:uppercase;letter-spacing:.04em}.hit{padding:16px 0;border-bottom:1px solid var(--line)}.hit:last-child{border:0}.tag{display:inline-block;border:1px solid var(--line);border-radius:4px;padding:2px 6px;font-size:12px;color:#465953}.text{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7}.reference{padding:15px 0;border-bottom:1px solid var(--line)}.reference details{margin-top:8px}summary{cursor:pointer;color:var(--accent)}svg{display:block;width:100%;height:auto;max-height:460px}footer{margin-top:30px;color:#61716b;font-size:12px}.notice{border-left:3px solid #aab9b2;padding:8px 12px;margin:12px 0;background:#f0f3f1}.error{border-color:#b44b40}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid #176b60;outline-offset:3px}@media(max-width:640px){.bar,main{padding-left:14px;padding-right:14px}.search{grid-template-columns:1fr}h1{font-size:25px}.panel{padding:14px}}
"""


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
    def __init__(self, library, bibliography, network, import_pdf, semantic=None, projects=None):
        self.library, self.bibliography, self.network = library, bibliography, network
        self.import_pdf, self.semantic = import_pdf, semantic
        self.projects = projects
        from .knowledge import Knowledge
        self.knowledge = Knowledge(library) if projects is not None else None
        self.token = secrets.token_urlsafe(32)
        self.lock = RLock()

    def layout(self, title, body, active=""):
        nav = ''.join(f'<a href="{path}"' + (' aria-current="page"' if active == path else '') + f'>{label}</a>' for path, label in (("/", "Biblioteca"), ("/search", "Buscar"), ("/explore", "Explorar"), ("/analyze", "Analizar")))
        if self.projects is not None:
            nav += '<a href="/projects"' + (' aria-current="page"' if active == '/projects' else '') + '>Investigar</a>'
        return f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(title)} · Academic Knowledge</title><style>{CSS}</style></head><body><header><div class="bar"><a class="brand" href="/">Academic Knowledge</a><nav aria-label="Navegación principal">{nav}</nav><small>Local · 0 APIs de pago</small></div></header><main><h1>{e(title)}</h1>{body}<footer>Academic Knowledge · corpus privado · prototipo de investigación</footer></main></body></html>'

    def document(self, doc):
        if not ID.fullmatch(doc):
            raise ValueError("Identificador no válido")
        record = self.library.get(doc)
        if record is None:
            raise FileNotFoundError("Documento no encontrado")
        return record

    def library_view(self):
        docs = self.library.documents()
        rows = [(link(url("/document", id=d["id"]), d["title"]), e(d["author_text"] or "—"), e(d["page_count"]), e(d["text_pages"])) for d in docs]
        body = '<p class="muted">Biblioteca de investigación. Los metadatos iniciales proceden del PDF y pueden requerir corrección.</p><div class="grid">' + metric("Documentos", len(docs)) + metric("Páginas", sum(d["page_count"] for d in docs)) + metric("Páginas con texto", sum(d["text_pages"] for d in docs)) + '</div>'
        body += '<section class="panel"><h2>Importar PDF</h2><p class="muted">Solo archivos locales de confianza, hasta 64 MiB. No se envían a terceros.</p><form action="/import" method="post" enctype="multipart/form-data">' + hidden("csrf", self.token) + '<label for="pdf">Archivo PDF</label><input id="pdf" type="file" name="pdf" accept=".pdf,application/pdf" required><div class="actions"><button>Importar documento</button></div></form></section>'
        body += '<section class="panel"><h2>Publicaciones</h2>' + table(["Título", "Autor (PDF)", "Páginas", "Con texto"], rows, "Importa tu primer artículo para empezar.") + '</section>'
        return self.layout("Biblioteca", body, "/")

    def search_view(self, query, mode):
        if mode not in ("text", "semantic", "hybrid") or len(query) > 2000:
            raise ValueError("Consulta o modo no válido")
        if mode != "text" and self.semantic is None:
            raise ValueError("El modelo local no está configurado")
        options = ''.join(f'<option value="{key}"' + (' selected' if mode == key else '') + (' disabled' if key != "text" and self.semantic is None else '') + f'>{label}</option>' for key, label in (("text", "Textual"), ("semantic", "Semántica"), ("hybrid", "Híbrida")))
        body = '<p class="muted">Busca en el texto completo y abre la página original de cada resultado.</p><form class="search" action="/search"><div><label for="q">Consulta</label><input id="q" name="q" value="' + e(query) + '" placeholder="Capital social, identidad colectiva…" maxlength="2000" required></div><div><label for="mode">Modo</label><select id="mode" name="mode">' + options + '</select></div><button>Buscar</button></form>'
        if self.semantic is None:
            body += '<p class="muted">Búsqueda semántica e híbrida disponibles al iniciar con un modelo E5 local.</p>'
        if query.strip():
            if self.projects is not None:
                from .project_web import query_form
                body += query_form(self, query, mode)
            if mode == "text":
                results = self.library.search(query, 50)
            else:
                report = self.semantic.search(query, 50, mode == "hybrid")
                results = report["results"]
                c = report["coverage"]
                body += f'<p class="notice">Cobertura del índice: {c["indexed_pages"]} de {c["total_pages"]} páginas procesadas. Las similitudes no son evidencias científicas.</p>'
            body += f'<section class="panel"><h2>{len(results)} resultados (máximo 50)</h2>'
            for hit in results:
                doc, page = hit["document_id"], hit["page_number"]
                body += '<article class="hit"><strong>' + link(url("/document", id=doc, page=page), hit["title"]) + '</strong> <span class="tag">Página ' + e(page) + '</span><p class="text">' + e(hit.get("passage") or hit.get("snippet", "")) + '</p>' + link(url("/pdf", id=doc) + f'#page={page}', "Abrir PDF original") + '</article>'
            if not results:
                body += '<p class="muted">Sin resultados. Prueba con menos términos o revisa la cobertura del corpus.</p>'
            body += '</section>'
        return self.layout("Buscar", body, "/search")

    def document_view(self, doc, page, imported=""):
        record = self.document(doc)
        result = self.library.page(doc, page)
        if result is None:
            raise FileNotFoundError("Página no encontrada")
        bib = self.bibliography.read(doc)
        meta = bib["metadata"] if bib else {}
        title = meta.get("title") or record["title"]
        authors = ', '.join(a["name"] for a in meta.get("authors", [])) or record["author_text"] or "Sin autor identificado"
        notices = {"imported": "Documento importado.", "duplicate": "El documento ya estaba en la biblioteca; no se ha duplicado.", "no_text": "Documento importado sin texto extraíble.", "partial_text": "Documento importado; algunas páginas no tienen texto extraíble."}
        body = f'<p class="muted">{e(authors)} · {e(meta.get("year") or "Año sin verificar")} · {e(record["page_count"])} páginas</p>'
        if imported in notices:
            body += '<p class="notice">' + e(notices[imported]) + '</p>'
        if meta.get("doi"):
            body += f'<p>DOI extraído: {e(meta["doi"])}</p>'
        body += '<div class="actions"><a class="button" href="' + e(url("/pdf", id=doc) + f'#page={page}') + '" target="_blank" rel="noopener">Abrir PDF · página ' + e(page) + '</a>'
        if page > 1:
            body += link(url("/document", id=doc, page=page-1), "← Anterior")
        if page < record["page_count"]:
            body += link(url("/document", id=doc, page=page+1), "Siguiente →")
        body += '</div><section class="panel"><h2>Texto extraído · página ' + e(page) + '</h2><p class="text">' + e(result["text"] or "No hay texto extraíble en esta página.") + '</p></section>'
        if self.projects is not None:
            from .project_web import document_form
            body += document_form(self, doc, page, result["text"])
        body += '<section class="panel"><h2>Referencias bibliográficas</h2>'
        if not bib:
            body += '<p class="muted">Sin extracción bibliográfica. Ejecuta ak enrich ID en la terminal con GROBID local.</p><p><code>' + e(doc) + '</code></p>'
        else:
            body += f'<p class="muted">Extracción {e(bib["id"])} · {e(bib["source"])} · {len(bib["references"])} referencias</p>'
            links = {r["ref_id"]: r for r in self.network.links() if r["source_document_id"] == doc and r["source_run_id"] == bib["id"]}
            targets = [(other["document_id"], other["run_id"], other["title"]) for other in self.bibliography.active_documents() if other["document_id"] != doc]
            for ref in bib["references"]:
                ref_id = ref["ref_id"]
                state = links.get(ref_id, {})
                body += '<article class="reference"><strong>' + e(ref.get("title") or ref.get("raw_reference") or ref_id) + '</strong> <span class="tag">' + e(STATES.get(state.get("effective_status"), "Sin resolver")) + '</span><p class="muted">' + e(ref.get("doi") or ref.get("raw_reference") or ref.get("parsed_text")) + '</p>'
                for target in state.get("target_document_ids", []):
                    body += '<p>Candidato: ' + link(url("/document", id=target), next((t[2] for t in targets if t[0] == target), target)) + '</p>'
                if state.get("human_verified"):
                    target = state["effective_target"]
                    body += '<p>Destino revisado: ' + link(url("/document", id=target), next((t[2] for t in targets if t[0] == target), target)) + '</p>'
                for mention in bib["citation_mentions"]:
                    if ref_id in mention.get("reference_ids", []):
                        body += '<p class="text">' + e(mention.get("context") or mention.get("label")) + '</p>'
                        for n in mention.get("pdf_pages_reported", []):
                            body += link(url("/document", id=doc, page=n), f"Contexto · página {n}") + ' '
                body += '<details><summary>Revisar enlace interno</summary><form action="/review" method="post">' + hidden("csrf", self.token) + hidden("document", doc) + hidden("reference", ref_id) + hidden("source_run", bib["id"]) + '<label>Destino (obligatorio al aceptar)<select name="target"><option value="">Seleccionar publicación</option>'
                body += ''.join(f'<option value="{e(t[0]+":"+str(t[1]))}">{e(t[2])}</option>' for t in targets)
                body += '</select></label><label>Motivo de la revisión<textarea name="note" required maxlength="4000" rows="2"></textarea></label><div class="actions"><button name="decision" value="accept">Aceptar enlace</button><button class="secondary" name="decision" value="reject">Rechazar enlace</button><button class="secondary" name="decision" value="reset">Reabrir</button></div></form></details></article>'
            if not bib["references"]:
                body += '<p class="muted">No se han extraído referencias.</p>'
            history = self.network.history(doc)
            body += '<h2>Historial de revisión</h2>' + table(["Referencia", "Decisión", "Motivo", "Fecha"], [(e(h["ref_id"]), e(h["decision"]), e(h["note"]), e(h["created_at"])) for h in history])
        body += '</section>'
        return self.layout(title, body, "/")

    def graph_view(self, analyze, include_doi):
        graph = self.network.graph(include_doi)
        cov = graph["coverage"]
        nodes = {n["document_id"]: n for n in graph["nodes"]}
        def doclink(key):
            return link(url("/document", id=key), nodes[key]["title"])
        body = '<p class="muted">Solo relaciones dentro del corpus. Los grados de citación no miden calidad científica.</p><form action="' + ('/analyze' if analyze else '/explore') + '"><label><input type="checkbox" name="doi" value="1"' + (' checked' if include_doi else '') + '> Incluir coincidencias DOI únicas no revisadas</label><button>Aplicar</button></form><div class="grid">' + metric("Publicaciones", cov["documents"]) + metric("Con bibliografía", cov["enriched"]) + metric("Referencias extraídas", cov["references"]) + metric("Enlaces internos incluidos", len(graph["citation_edges"])) + '</div>'
        if self.knowledge is not None:
            body = '<p>' + link("/knowledge", "Explorar conceptos, teorías y argumentos") + '</p>' + body
        if analyze and self.knowledge is not None:
            body = '<p>' + link("/knowledge-analytics", "Analítica del conocimiento y comparación de conceptos") + '</p>' + body
        if analyze:
            body += '<section class="panel"><h2>Publicaciones por año</h2>' + table(["Año", "Documentos"], [(e(r["year"] if r["year"] is not None else "Desconocido"), e(r["documents"])) for r in graph["publications_by_year"]]) + '<h2>Estado de referencias</h2>' + table(["Estado", "Referencias"], [(e(STATES.get(k, k)), e(v)) for k,v in sorted(cov["reference_statuses"].items())]) + '</section>'
            for key, heading in (("cocitation", "Cocitación"), ("bibliographic_coupling", "Acoplamiento bibliográfico")):
                body += '<section class="panel"><h2>' + heading + '</h2>' + table(["Publicación A", "Publicación B", "Documentos compartidos"], [(doclink(r["source"]), doclink(r["target"]), e(r["weight"])) for r in graph[key]]) + '</section>'
        else:
            selected = sorted(nodes.values(), key=lambda n: (-n["incoming"]-n["outgoing"], n["document_id"]))[:30]
            body += '<section class="panel"><h2>Red de citas</h2><p class="muted">Hasta 30 publicaciones, ordenadas por conexiones; la tabla contiene todos los enlaces.</p>' + graph_svg(selected, graph["citation_edges"]) + '<h2>Publicaciones</h2>' + table(["Publicación", "Recibidas", "Emitidas"], [(doclink(n["document_id"]), e(n["incoming"]), e(n["outgoing"])) for n in sorted(nodes.values(), key=lambda n: (-n["incoming"], n["title"]))]) + '<h2>Enlaces</h2>' + table(["Origen", "Destino", "Estado"], [(doclink(r["source"]), doclink(r["target"]), e(', '.join(sorted({STATES.get(x["status"], x["status"]) for x in r["evidence"]})))) for r in graph["citation_edges"]]) + '</section>'
        body += '<p>' + link(url("/graph.json", doi=int(include_doi)), "Exportar red y métricas JSON") + '</p>'
        return self.layout("Analizar" if analyze else "Explorar", body, "/analyze" if analyze else "/explore")


def graph_svg(nodes, edges):
    if not nodes:
        return '<p class="muted">Importa documentos para construir una red.</p>'
    positions = {n["document_id"]: (260+190*math.cos(2*math.pi*i/len(nodes)), 235+190*math.sin(2*math.pi*i/len(nodes))) for i,n in enumerate(nodes)}
    parts = ['<svg viewBox="0 0 520 470" role="img" aria-label="Red dirigida de citas"><defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10Z" fill="#718d83"/></marker></defs>']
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
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        for key,value in extra:
            self.send_header(key,value)
        self.end_headers()
        self.wfile.write(data)

    def error(self, status, message):
        self.send(self.server.app.layout("No se pudo completar", '<p class="notice error">' + e(message) + '</p>' + link("/", "Volver a la biblioteca")), status)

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
                    self.send(app.library_view())
                elif path.path == "/search":
                    self.send(app.search_view(one("q"), one("mode", "text")))
                elif path.path == "/document":
                    self.send(app.document_view(one("id"), int(one("page", "1")), one("imported")))
                elif path.path == "/pdf":
                    doc = one("id")
                    app.document(doc)
                    with app.library.pdf_path(doc).open("rb") as handle:
                        pdf = handle.read(MAX_PDF + 1)
                    if len(pdf) > MAX_PDF or not pdf.startswith(b"%PDF-") or hashlib.sha256(pdf).hexdigest() != doc:
                        raise ValueError("El original no es un PDF válido o no coincide con su huella SHA-256")
                    self.send(pdf, kind="application/pdf", extra=(("Content-Disposition", 'inline; filename="document.pdf"'),))
                elif path.path in ("/explore", "/analyze"):
                    self.send(app.graph_view(path.path == "/analyze", one("doi") == "1"))
                elif path.path in ("/projects", "/project", "/project.json", "/project.ris") and app.projects is not None:
                    from .project_web import list_view, detail_view
                    if path.path == "/projects":
                        self.send(list_view(app))
                    elif path.path == "/project":
                        self.send(detail_view(app, int(one("id"))))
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
                        self.send(view(app, one("q"), project))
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
            if self.path == "/knowledge-action" and app.knowledge is not None:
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
                    submit(app,get)
                self.send("", 303, extra=(("Location", "/knowledge"),))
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
                    project = submit(app, get)
                self.send("", 303, extra=(("Location", url("/project", id=project)),))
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
                self.send("", 303, extra=(("Location", url("/document", id=doc)),))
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


def serve(library, bibliography, network, import_pdf, port=8765, semantic=None):
    if not 1 <= port <= 65535:
        raise ValueError("Puerto fuera de rango")
    from .projects import Projects
    with LocalServer(WebApp(library, bibliography, network, import_pdf, semantic, Projects(library)), port) as server:
        print(f"Academic Knowledge: {server.origin}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
