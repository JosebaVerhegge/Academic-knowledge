"""Read-only research analytics views for the private local application."""

from .analytics import KnowledgeAnalytics
from .web import e, hidden, link, metric, table, url
from .interface import empty, heading


def name(term):
    return term['label'] + (' · ' + term['scope'] if term['scope'] else '')


def params(project, candidates=False):
    return {**({'project':project} if project is not None else {}),**({'candidates':1} if candidates else {})}


def select(name_, label, items, selected=None, empty='Todos'):
    return '<label>'+e(label)+'<select name="'+e(name_)+'"><option value="">'+e(empty)+'</option>'+''.join(
        '<option value="'+e(key)+'"'+(' selected' if str(key)==str(selected) else '')+'>'+e(value)+'</option>'
        for key,value in items)+'</select></label>'


def summary_view(app, project=None, domain=None, candidates=False):
    report=KnowledgeAnalytics(app.library).summary(project,domain,candidates)
    terms={r['term']['id']:r['term'] for r in report['terms']}
    scope=params(project,candidates)
    domains=app.knowledge.snapshot()['domains']
    from .analysis_web import navigation
    from .knowledge_web import LABELS
    body=navigation('concepts') + '<div class="actions" style="margin-bottom:20px">' + link(url('/knowledge-map',**({'project':project} if project is not None else {})),'Explorar mapa de conceptos y argumentos →') + '</div>'
    body+='<details class="panel"><summary>Filtrar análisis</summary><form action="/knowledge-analytics">'+select('project','Proyecto',[(p['id'],p['title']) for p in app.projects.list()],project,'Toda la biblioteca')+select('domain','Disciplina',[(d['id'],d['label']) for d in domains],domain)+'<label><input type="checkbox" name="candidates" value="1"'+(' checked' if candidates else '')+'> Incluir afirmaciones pendientes de revisión</label><button class="secondary">Aplicar filtros</button></form></details>'
    observed=[r for r in report['terms'] if r['documents'] or r['assertions']]
    if not observed:
        body+='<section class="panel">'+empty('Todavía no hay afirmaciones para analizar','Guarda fragmentos y formula afirmaciones en un proyecto. Aquí podrás comparar los conceptos a partir de sus fuentes.',link('/projects','Abrir proyectos →'))+'</section>'
        if not candidates and report['statement_statuses'].get('candidate'):
            body+='<p>'+link(url('/knowledge-analytics',**params(project,True),**({'domain':domain} if domain else {})),'Incluir propuestas pendientes')+'</p>'
        return app.layout('Análisis de conceptos',body,'/analyze')
    body+='<p class="muted">'+e(report['covered_documents'])+' de '+e(report['corpus_documents'])+' artículos tienen afirmaciones incluidas en este análisis.</p>'
    if report['statement_statuses']:
        body+='<details class="panel"><summary>Estados de revisión</summary><div class="detail-body">'+table(['Estado','Afirmaciones'],[(e(LABELS.get(k,k)),e(v)) for k,v in sorted(report['statement_statuses'].items())])+'</div></details>'
    years=report['corpus_by_year']
    rows=[]
    for r in observed:
        t=r['term'];term_link=link(url('/knowledge-mentions',term=t['id'],**params(project)),name(t))
        rows.append((term_link,e(r['documents']),e(r['assertions']),e(r['evidence']),e(r['supplementary_documents']),*(e(y['documents']) for y in r['by_year'])))
    body+='<section class="panel"><h2>Conceptos por año de publicación</h2>'+table(['Concepto','Artículos','Afirmaciones','Fragmentos','Fuentes complementarias',*(str(y['year']) if y['year'] is not None else 'Sin año' for y in years)],rows)+'</section>'
    pairs=report['cooccurrence'];coverage=report['cooccurrence_coverage']
    body+='<section class="panel"><h2>Coocurrencia documental</h2><p class="muted">Conceptos presentes en los mismos artículos.</p>'+table(['Concepto A','Concepto B','Artículos compartidos',''],[(e(name(terms[r['left']])),e(name(terms[r['right']])),e(r['count']),link(url('/knowledge-compare',left=r['left'],right=r['right'],**scope),'Comparar')) for r in pairs[:100]],'Todavía no hay pares de conceptos con artículos compartidos.')
    choices=[(key,name(t)) for key,t in terms.items()]
    if len(choices)>=2:
        body+='<form action="/knowledge-compare">'+''.join(hidden(k,v) for k,v in scope.items())+select('left','Concepto A',choices,empty='Seleccionar')+select('right','Concepto B',choices,empty='Seleccionar')+'<button>Comparar conceptos</button></form>'
    body+='</section><details class="panel"><summary>Sobre este análisis y exportación</summary><div class="detail-body"><p>Se incluyen '+e(coverage['included_terms'])+' de '+e(coverage['observed_terms'])+' conceptos observados. Las coincidencias no demuestran acuerdo entre autores ni cobertura de toda la literatura.</p>'+link(url('/knowledge-analytics.json',**scope,**({'domain':domain} if domain else {})),'Exportar análisis (.json)')+'</div></details>'
    return app.layout('Analítica del conocimiento',body,'/analyze')


def compare_view(app,left,right,project=None,candidates=False):
    report=KnowledgeAnalytics(app.library).compare(left,right,project,candidates)
    scope=params(project,candidates)
    from .knowledge_web import LABELS
    body='<p class="breadcrumb">'+link(url('/knowledge-analytics',**scope),'← Análisis de conceptos')+'</p><p class="muted">Compara las afirmaciones y consulta sus fuentes.</p>'
    body+='<section class="panel"><h2>Publicaciones compartidas</h2>'+table(['Publicación','Año'],[(link(url('/document',id=d['document_id']),d['title']),e(d['year'] if d['year'] is not None else 'Desconocido')) for d in report['shared_documents']])+'</section>'
    for side in ('left','right'):
        s=report[side]
        body+='<section class="panel"><h2>'+e(name(s['term']))+'</h2><p class="muted">'+e(len(s['documents']))+' publicaciones · '+e(len(s['statements']))+' afirmaciones incluidas</p>'
        for row in s['statements']:
            body+='<article class="reference"><p class="muted">'+e(LABELS.get(row['kind'],row['kind']))+' · '+e(LABELS.get(row['status'],row['status']))+'</p><p class="text">'+e(row['body'])+'</p><p>'+e(row['attribution'])+'</p><blockquote class="text">'+e(row['quote'])+'</blockquote><p>'+link(url('/document',id=row['document_id'],page=row['page_number'],**({'project':project} if project is not None else {})),row['document_title']+' · p. '+str(row['page_number']))+'</p>'
            for source in row['supporting_evidence']:
                body+='<p class="muted">Evidencia complementaria</p><blockquote class="text">'+e(source['quote'])+'</blockquote><p>'+link(url('/document',id=source['document_id'],page=source['page_number']),source['document_title']+' · p. '+str(source['page_number']))+'</p>'
            body+='</article>'
        if not s['statements']:
            body+='<p class="muted">No hay afirmaciones incluidas para este término.</p>'
        body+='</section>'
    return app.layout('Comparar conceptos',body,'/analyze')


def mentions_view(app,term,project=None,after=0,page_limit=250,hit_limit=100):
    report=KnowledgeAnalytics(app.library).mentions(term,project,after,page_limit,hit_limit)
    scope=params(project)
    body='<p>'+link(url('/knowledge-analytics',**scope),'← Analítica del conocimiento')+'</p><p>'+e(name(report['term']))+'</p><p class="muted">Candidatos por coincidencia literal de términos o variantes. No constituyen afirmaciones ni se guardan automáticamente. Comprueba el contexto y el original antes de capturar evidencias.</p>'
    body+='<p class="muted">'+e(report['matches_in_batch'])+' menciones en '+e(report['scanned_pages'])+' páginas exploradas.</p>'
    if report['results_truncated']:
        body+='<p class="notice">Resultados limitados: reduce las páginas por lote o aumenta el máximo de menciones para explorar más coincidencias del mismo lote.</p>'
    body+='<details class="panel"><summary>Opciones de exploración</summary><form action="/knowledge-mentions">'+hidden('term',term)+hidden('after',after)+''.join(hidden(k,v) for k,v in scope.items())+'<label>Páginas por lote<input type="number" name="page_limit" min="1" max="1000" value="'+e(page_limit)+'"></label><label>Máximo de menciones mostradas<input type="number" name="hit_limit" min="1" max="500" value="'+e(hit_limit)+'"></label><button>Volver a explorar lote</button></form></details>'
    body+='<section class="panel"><h2>Fragmentos encontrados</h2>'
    candidates={t['id']:name(t) for t in report['candidate_terms']}
    for hit in report['results']:
        body+='<article class="hit"><p>'+link(url('/document',id=hit['document_id'],page=hit['page_number']),hit['title']+' · p. '+str(hit['page_number']))+'</p><p><strong>'+e(hit['quote'])+'</strong> <span class="tag">'+('Etiqueta ambigua' if hit['status']=='ambiguous_label' else 'Mención literal')+'</span></p><p class="text">'+e(hit['context'])+'</p><p class="muted">Candidatos: '+e('; '.join(candidates[k] for k in hit['candidate_term_ids']))+'</p></article>'
    if not report['results']:
        body+='<p class="muted">No hay menciones en este lote. Esto no demuestra ausencia del concepto en el corpus.</p>'
    body+='</section>'
    if report['next_after_page_id'] is not None:
        body+='<p>'+link(url('/knowledge-mentions',term=term,after=report['next_after_page_id'],page_limit=page_limit,hit_limit=hit_limit,**scope),'Siguiente lote de páginas →')+'</p>'
    return app.layout('Menciones de conceptos',body,'/analyze')
