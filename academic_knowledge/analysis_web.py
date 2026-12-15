"""Analysis starts with a question and only draws networks when links exist."""

from .interface import empty, heading, tabs
from .web import e, link, table, url


def navigation(active):
    return tabs([('overview','Resumen','/analyze'),('years','Publicaciones por año','/analyze?view=years'),
                 ('citations','Red de citas','/explore'),('concepts','Conceptos','/knowledge-analytics'),('map','Mapa conceptual','/knowledge-map')], active)


def view(app, analyze, include_doi, kind='overview'):
    from .web import graph_svg, STATES
    if kind not in ('overview','years'):
        raise ValueError('Análisis no válido')
    graph = app.network.graph(include_doi)
    cov = graph['coverage']
    body = heading('Análisis', 'Explora los artículos y las fuentes de tu biblioteca.') + navigation(kind if analyze else 'citations')
    if analyze and kind == 'overview':
        body += '<div class="project-grid">'
        for path, title, description in [('/analyze?view=years','Publicaciones por año','Observa cómo se distribuyen en el tiempo los artículos de tu biblioteca.'),('/explore','Relaciones entre artículos','Consulta quién cita a quién y revisa los enlaces que faltan.'),('/knowledge-analytics','Conceptos y evidencias','Compara conceptos a partir de las afirmaciones y fuentes que has guardado.')]:
            body += '<a class="project-card" href="' + path + '"><h2>' + title + '</h2><p>' + description + '</p><small>Abrir análisis →</small></a>'
        body += '</div><p class="muted" style="margin-top:24px"><small>Los análisis describen tu biblioteca, no la totalidad de la literatura.</small></p>'
    elif analyze:
        body += '<section class="panel"><h2>Publicaciones por año</h2>' + table(['Año','Artículos'], [(e(r['year'] if r['year'] is not None else 'Sin año identificado'), e(r['documents'])) for r in graph['publications_by_year']], 'Añade artículos para ver su distribución temporal.') + '</section>'
    else:
        body += '<details class="panel"><summary>Opciones de la red</summary><form action="/explore"><label><input type="checkbox" name="doi" value="1"' + (' checked' if include_doi else '') + '> Incluir coincidencias DOI sin revisión humana</label><button class="secondary">Aplicar</button></form></details>'
        if graph['citation_edges']:
            nodes = {n['document_id']:n for n in graph['nodes']}
            def doclink(key):
                return link(url('/document',id=key), nodes[key]['title'])
            selected = sorted(nodes.values(),key=lambda n:(-n['incoming']-n['outgoing'],n['document_id']))[:30]
            body += '<section class="panel"><h2>Red de citas</h2>' + graph_svg(selected,graph['citation_edges']) + '<p><small>La flecha apunta al artículo citado. Se representan hasta 30 artículos.</small></p></section>'
            body += '<details class="panel"><summary>Consultar enlaces</summary><div class="detail-body">' + table(['Artículo','Cita a','Estado'],[(doclink(r['source']),doclink(r['target']),e(', '.join(sorted({STATES.get(x['status'],x['status']) for x in r['evidence']})))) for r in graph['citation_edges']]) + '</div></details>'
            for key, title in [('cocitation','Cocitación'),('bibliographic_coupling','Acoplamiento bibliográfico')]:
                if graph[key]:
                    body += '<details class="panel"><summary>' + title + '</summary><div class="detail-body">' + table(['Artículo A','Artículo B','Fuentes compartidas'],[(doclink(r['source']),doclink(r['target']),e(r['weight'])) for r in graph[key]]) + '</div></details>'
        else:
            body += '<section class="panel">' + empty('Todavía no hay enlaces en esta vista', 'Revisa las referencias de un artículo para confirmar relaciones. También puedes incluir las coincidencias por DOI desde las opciones.', link('/', 'Elegir un artículo →')) + '</section>'
        body += '<details class="panel"><summary>Datos y exportación</summary><div class="detail-body"><p>' + e(cov['documents']) + ' artículos · ' + e(cov['references']) + ' referencias extraídas</p><p><small>Las citas describen relaciones bibliográficas; no miden la calidad de un artículo.</small></p>' + link(url('/graph.json',doi=int(include_doi)),'Exportar red y métricas (.json)') + '</div></details>'
    return app.layout('Análisis',body,'/analyze',heading_visible=False)
