"""Explicit relations with linked sources, an accessible list, and a compact SVG."""

import math
import textwrap

from .interface import empty, heading
from .knowledge_web import LABELS
from .concepts_web import KINDS as TERM_LABELS
from .map_ui import MAP_CSS
from .web import e, hidden, link, table, url

COLORS = {'reviewed':'#34765c','candidate':'#b88635','stale_source':'#a95b48','stale_dependency':'#a95b48','vocabulary':'#34765c'}


def params(data):
    s = data['scope']
    return {k:v for k,v in {'project':s['project'],'term':s['term'],'mode':s['mode'],'candidates':int(s['candidates'])}.items() if v is not None}


def graph_svg(data, *, download=False):
    nodes, edges = data['graph_nodes'], data['graph_edges']
    positions = {}
    for i,n in enumerate(nodes):
        angle = -math.pi/2 + 2*math.pi*(i-1)/max(1,len(nodes)-1)
        positions[n['id']] = (550,400) if i == 0 else (550+410*math.cos(angle),400+270*math.sin(angle))
    scope = params(data)
    cov = data['coverage']
    description = 'Imagen estática de relaciones explícitas. Las fuentes y estados completos se conservan en la exportación JSON.' if download else 'Relaciones explícitas con fuentes. Los nodos y relaciones tienen enlaces; también hay una lista equivalente. Flechas para desplazar, más y menos para ampliar, Escape para restablecer.'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" id="knowledge-map" class="knowledge-map" viewBox="0 0 1100 800" role="group" tabindex="0" aria-labelledby="map-title map-desc"><title id="map-title">Mapa de ' + ('conceptos' if data['scope']['mode']=='concepts' else 'argumentos') + '</title><desc id="map-desc">'+e(description)+'</desc><defs>']
    for status,color in COLORS.items():
        parts.append('<marker id="arrow-' + status + '" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0 0L10 5L0 10Z" fill="' + color + '"/></marker>')
    parts.append('</defs>')
    for edge in edges:
        x,y = positions[edge['source']]; a,b = positions[edge['target']]
        dx,dy = a-x,b-y
        size = math.hypot(dx,dy)
        if not size:
            continue
        t = min(91/max(abs(dx),.001),39/max(abs(dy),.001))
        start = (x+dx*t,y+dy*t)
        end = (a-dx*t,b-dy*t)
        # Opposing directions bend apart, retaining access to each stored relation.
        bend = 28 + (edge['id'] % 3)*10
        cx,cy = (x+a)/2-dy/size*bend,(y+b)/2+dx/size*bend
        status = edge['status']; color = COLORS[status]
        label = LABELS[edge['predicate']] + ' · ' + LABELS[status] + ' · A' + str(edge['id'])
        if not download:
            parts.append('<a href="' + e(url('/knowledge-map',**{**scope,'detail':edge['id']})+'#map-sources') + '" aria-label="' + e(label) + '">')
        dash = '' if status == 'reviewed' else ' stroke-dasharray="7 6"' if status == 'candidate' else ' stroke-dasharray="2 6"'
        arrow = ' marker-end="url(#arrow-' + status + ')"' if edge['directed'] else ''
        path = f'M{start[0]:.1f} {start[1]:.1f} Q{cx:.1f} {cy:.1f} {end[0]:.1f} {end[1]:.1f}'
        parts.append('<path d="' + path + '" fill="none" stroke="' + color + '" stroke-width="2.5"' + dash + arrow + '><title>' + e(label) + '</title></path>')
        mx,my = .25*start[0]+.5*cx+.25*end[0],.25*start[1]+.5*cy+.25*end[1]
        parts.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="16" fill="#fffefb" stroke="{color}"/><text x="{mx:.1f}" y="{my+4:.1f}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="11" fill="{color}">A{edge["id"]}</text>')
        if not download:
            parts.append('</a>')
    for n in nodes:
        x,y = positions[n['id']]
        is_focus = n['term_id'] == data['scope']['term']
        color = COLORS[n['status']]
        label = n['label']
        target = {**scope,'term':n['id']} if data['scope']['mode']=='concepts' else {**scope,'detail':n['id']}
        if not download:
            parts.append('<a href="' + e(url('/knowledge-map',**target)+('#map-sources' if data['scope']['mode']=='arguments' else '')) + '" aria-label="' + e(('Explorar concepto: ' if data['scope']['mode']=='concepts' else 'Fuentes de afirmación A'+str(n['id'])+': ')+label) + '">')
        else:
            parts.append('<g>')
        parts.append(f'<rect x="{x-91:.1f}" y="{y-39:.1f}" width="182" height="78" rx="13" fill="'+('#eaf3e9' if is_focus else '#fffefb')+'" stroke="'+color+'" stroke-width="'+('3' if is_focus else '1.4')+'"/><title>'+e(label)+'</title>')
        lines = textwrap.wrap(label,23)[:3]
        if len(textwrap.wrap(label,23)) > 3:
            lines[-1] = lines[-1][:20]+'…'
        for j,line in enumerate(lines):
            parts.append(f'<text x="{x:.1f}" y="{y-10*(len(lines)-1)+j*20:.1f}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="15" fill="#284a38">'+e(line)+'</text>')
        parts.append('</a>' if not download else '</g>')
    for x,label,color,dash in [(250,'Revisada','#34765c',''),(445,'Pendiente','#b88635','7 6'),(650,'Fuente o revisión modificada','#a95b48','2 6')]:
        parts.append(f'<line x1="{x}" y1="742" x2="{x+25}" y2="742" stroke="{color}" stroke-width="2" stroke-dasharray="{dash}"/><text x="{x+35}" y="746" font-family="Segoe UI, sans-serif" font-size="13" fill="#667b6a">'+label+'</text>')
    footer = ('Solo revisadas' if not data['scope']['candidates'] else 'Revisadas y pendientes') + ' · ' + str(cov['graph_nodes'])+'/'+str(cov['nodes'])+' nodos · ' + str(cov['graph_relationships'])+'/'+str(cov['relationships'])+' relaciones'
    parts.append('<text x="550" y="780" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="13" fill="#667b6a">'+e(footer)+'</text></svg>')
    return ''.join(parts)


def view(app, data, *, detail=None, page=1):
    if page < 1:
        raise ValueError('Página de relaciones no válida')
    if detail is not None and detail not in data['records']:
        raise ValueError('Este registro no está disponible en el mapa seleccionado')
    scope = params(data)
    project = data['scope']['project']
    mode = data['scope']['mode']
    candidates = data['scope']['candidates']
    term = data['scope']['term']
    terms = {t['id']:t for t in data['concept_choices']}
    nodes = {n['id']:n for n in data['nodes']}
    actions = link(url('/knowledge-map.json',**scope),'Exportar datos (.json)') + ' ' + link(url('/knowledge-map.svg',**scope),'Guardar mapa (.svg)')
    body = '<style>'+MAP_CSS+'</style><script src="/knowledge-map.js" defer></script>'
    if data['project']:
        body += '<p class="breadcrumb">' + link(url('/project',id=project),data['project']['title']) + '</p>'
    body += heading('Mapa de conceptos y argumentos','Explora las relaciones que has documentado y abre sus fuentes.',actions)
    projects = app.projects.list(include_archived=True)
    body += '<section class="panel"><form action="/knowledge-map" class="map-toolbar"><label>Ámbito<select name="project"><option value="">Toda la biblioteca</option>'+''.join('<option value="'+e(p['id'])+'"'+(' selected' if project==p['id'] else '')+'>'+e(p['title'])+'</option>' for p in projects)+'</select></label>'
    body += '<label>Concepto central<select name="term"><option value="">Resumen del ámbito</option>'+''.join('<option value="'+e(t['id'])+'"'+(' selected' if term==t['id'] else '')+'>'+e(t['label'])+'</option>' for t in data['concept_choices'])+'</select></label><label>Tipo de mapa<select name="mode"><option value="concepts"'+(' selected' if mode=='concepts' else '')+'>Conceptos</option><option value="arguments"'+(' selected' if mode=='arguments' else '')+'>Argumentos</option></select></label><div class="map-filter-actions"><label><input type="checkbox" name="candidates" value="1"'+(' checked' if candidates else '')+'> Mostrar también pendientes y fuentes modificadas</label><button>Actualizar mapa</button></div></form></section>'
    cov = data['coverage']
    body += '<div class="map-stats">'+''.join('<div class="map-stat"><strong>'+e(cov[k])+'</strong><span>'+label+'</span></div>' for k,label in [('nodes','nodos en esta selección'),('reviewed_relationships','relaciones revisadas'),('pending_relationships','relaciones pendientes visibles')])+'</div><p class="map-scope">'+('Conceptos unidos por relaciones explícitas.' if mode=='concepts' else 'Afirmaciones unidas por relaciones argumentativas explícitas.')+' El vocabulario no tiene un estado de revisión propio.</p>'
    body += '<p class="map-mobile-note">Explora las conexiones en una lista con sus fuentes. '+link('#map-list','Ir a relaciones y fuentes →')+'</p>'
    body += '<div class="map-layout"><section class="panel map-panel" aria-label="Representación gráfica"><div class="map-controls"><h2>'+('Conexiones inmediatas' if term is not None else 'Vista del ámbito')+'</h2><div class="zoom-controls"><button class="secondary" type="button" data-map-zoom="in" aria-label="Acercar mapa">＋</button><button class="secondary" type="button" data-map-zoom="out" aria-label="Alejar mapa">−</button><button class="secondary" type="button" data-map-zoom="reset">Restablecer</button></div></div>'
    if data['graph_edges']:
        body += graph_svg(data)
    else:
        body += '<div class="map-empty"><h3>No hay relaciones '+('en esta selección' if candidates else 'revisadas en esta selección')+'</h3><p>El mapa utiliza relaciones registradas con fragmentos de origen. Puedes consultar la ficha del concepto y la lista de afirmaciones, o incluir los registros pendientes.</p>'+link(url('/knowledge',section='statements',**({'project':project} if project is not None else {})),'Abrir afirmaciones y relacionarlas →')+'</div>'
    body += '<div class="map-legend"><span><i></i> Revisada</span><span class="pending"><i></i> Pendiente</span><span class="stale"><i></i> Fuente o revisión modificada</span><p>A# identifica el registro de la relación. Las flechas expresan el predicado guardado. Arrastra el fondo o usa zoom; con el mapa enfocado, usa flechas, +/− y Escape.</p></div><p><small>Mapa: '+e(cov['graph_nodes'])+' de '+e(cov['nodes'])+' nodos y '+e(cov['graph_relationships'])+' de '+e(cov['relationships'])+' relaciones. La lista inferior conserva todas las relaciones de la selección.</small></p></section>'
    body += '<aside class="panel map-detail" id="map-sources" aria-label="Ficha y fuentes">'
    if detail is not None:
        row = data['records'][detail]
        body += '<h2>A'+e(row['id'])+' · '+e(LABELS[row['kind']])+'</h2><p><span class="tag'+(' warning' if row['status']!='reviewed' else '')+'">'+e(LABELS[row['status']])+'</span></p><p class="text">'+e(row['body'])+'</p>'
        if row['predicate']:
            body += '<p class="map-scope">'+e(LABELS[row['predicate']])+'</p>'
        if row['attribution']:
            body += '<p class="map-scope">Atribución declarada: '+e(row['attribution'])+'</p>'
        for s in row['sources']:
            body += '<div class="map-source"><span class="source-role">'+('Evidencia primaria' if s['role']=='primary' else 'Evidencia complementaria')+'</span><blockquote>'+e(s['quote'])+'</blockquote><p>'+link(url('/document',id=s['document_id'],page=s['page_number'],project=row['project_id']),s['title']+' · página '+str(s['page_number']))+'</p>'
            if s['source_status']!='exact_in_extracted_text':
                body += '<p class="notice error">La fuente ha cambiado. El fragmento conserva su versión anterior.</p>'
            body += '</div>'
        if row['review_note']:
            body += '<p class="map-scope">Nota de revisión: '+e(row['review_note'])+'</p>'
        body += '<p>'+link(url('/knowledge',section='statements',project=row['project_id']),'Revisar en el proyecto →')+'</p>'
    elif data['focus']:
        focus = data['focus']
        body += '<h2>'+e(focus['label'])+'</h2><p class="map-scope">'+e(focus['language'].upper())+' · '+e(TERM_LABELS.get(focus['kind'],focus['kind']))+'</p><p class="text">'+e(focus['scope'])+'</p>'
        if focus['aliases']:
            body += '<p class="map-scope">Variantes: '+e(', '.join(a['label'] for a in focus['aliases']))+'</p>'
        body += '<p>'+link(url('/knowledge',term=focus['id'],**({'project':project} if project is not None else {})),'Abrir concepto →')+'</p><h3>Afirmaciones del concepto</h3>'
        for r in data['focus_records']:
            body += '<div class="map-record"><span class="tag">'+e(LABELS[r['status']])+'</span><p class="text">'+e(r['body'])+'</p>'+link(url('/knowledge-map',**{**scope,'detail':r['id']})+'#map-sources','Consultar fuentes de A'+str(r['id']))+'</div>'
        if not data['focus_records']:
            body += '<p class="muted">Sin afirmaciones incluidas con los filtros actuales.</p>'
    else:
        body += empty('Abre una conexión','Selecciona un concepto, una afirmación o una relación para consultar su contexto y sus evidencias.')
    body += '</aside></div>'
    rows=[]; mobile_rows=[]
    size=20; total=len(data['edges']); pages=max(1,(total+size-1)//size)
    if page>pages:
        raise ValueError('Esta página de relaciones no existe')
    for edge in data['edges'][(page-1)*size:page*size]:
        left,right=nodes[edge['source']],nodes[edge['target']]
        left_url=url('/knowledge-map',**({**scope,'term':left['id']} if mode=='concepts' else {**scope,'detail':left['id']}))
        right_url=url('/knowledge-map',**({**scope,'term':right['id']} if mode=='concepts' else {**scope,'detail':right['id']}))
        rows.append((link(left_url,left['label']),e(LABELS[edge['predicate']])+'<span class="map-relation-name">A'+e(edge['id'])+'</span>',link(right_url,right['label']),'<span class="tag'+(' warning' if edge['status']!='reviewed' else '')+'">'+e(LABELS[edge['status']])+'</span>',link(url('/knowledge-map',**{**scope,'detail':edge['id']})+'#map-sources','Ver fuentes')))
        mobile_rows.append('<article class="map-mobile-relation"><p>'+link(left_url,left['label'])+'</p><p class="map-predicate">'+e(LABELS[edge['predicate']])+'</p><p>'+link(right_url,right['label'])+'</p><div class="actions"><span class="tag'+(' warning' if edge['status']!='reviewed' else '')+'">'+e(LABELS[edge['status']])+'</span>'+link(url('/knowledge-map',**{**scope,'detail':edge['id']})+'#map-sources','Ver fuentes')+'</div><small>A'+e(edge['id'])+'</small></article>')
    body += '<section class="panel map-list" id="map-list"><h2>Relaciones y fuentes</h2>'+table(['Origen','Relación','Destino','Estado','Evidencias'],rows,'No hay relaciones explícitas con los filtros actuales.')
    body += '<div class="map-mobile-relations">'+''.join(mobile_rows)+'</div>'
    body += '<div class="map-pagination"><span>Página '+e(page)+' de '+e(pages)+' · '+e(total)+' relaciones</span>'
    if page>1:
        body += link(url('/knowledge-map',**{**scope,'page':page-1})+'#map-list','← Anterior')
    if page<pages:
        body += link(url('/knowledge-map',**{**scope,'page':page+1})+'#map-list','Siguiente →')
    body += '</div></section>'
    if mode=='arguments' and data['nodes']:
        body += '<section class="panel"><h2>Afirmaciones de esta selección</h2><ul class="map-details-list">'+''.join('<li><span class="tag">'+e(LABELS[n['status']])+'</span><p>'+e(n['label'])+'</p>'+link(url('/knowledge-map',**{**scope,'detail':n['id']})+'#map-sources','Consultar A'+str(n['id']))+'</li>' for n in data['nodes'])+'</ul></section>'
    body += '<p class="muted"><small>'+e(data['note'])+'</small></p>'
    return app.layout('Mapa de conocimiento',body,'/knowledge',heading_visible=False)
