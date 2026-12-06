"""Read-only research analytics views for the private local application."""

from .analytics import KnowledgeAnalytics
from .web import e, hidden, link, metric, table, url


def name(term):
    return ' · '.join(part for part in (term['label'],term['domain_id'],term['scope'],term['language']) if part)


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
    body='<p>'+link('/analyze','← Analítica bibliográfica')+' · '+link(url('/knowledge-analytics.json',**scope,**({'domain':domain} if domain else {})),'Exportar análisis JSON')+'</p>'
    body+='<p class="muted">Las métricas describen el corpus y el conocimiento codificado. No miden la validez de una teoría ni la cobertura de toda la literatura.</p><form action="/knowledge-analytics">'+select('project','Proyecto',[(p['id'],p['title']) for p in app.projects.list()],project,'Toda la biblioteca')+select('domain','Disciplina',[(d['id'],d['label']) for d in domains],domain)+'<label><input type="checkbox" name="candidates" value="1"'+(' checked' if candidates else '')+'> Incluir también afirmaciones candidatas</label><button>Aplicar filtros</button></form>'
    body+='<div class="grid">'+metric('Publicaciones del corpus',report['corpus_documents'])+metric('Publicaciones con afirmaciones incluidas',report['covered_documents'])+metric('Términos del vocabulario',len(terms))+'</div>'
    body+='<section class="panel"><h2>Estados de revisión</h2>'+table(['Estado','Afirmaciones'],[(e(k),e(v)) for k,v in sorted(report['statement_statuses'].items())])+'</section>'
    years=report['corpus_by_year']
    rows=[]
    for r in report['terms']:
        t=r['term'];term_link=link(url('/knowledge-mentions',term=t['id'],**params(project)),name(t))
        rows.append((term_link,e(r['documents']),e(r['assertions']),e(r['evidence']),e(r['supplementary_documents']),*(e(y['documents']) for y in r['by_year'])))
    body+='<section class="panel"><h2>Conceptos por año de publicación</h2><p class="muted">Las publicaciones se cuentan por fuente primaria; las evidencias incluyen las complementarias. los años no identificados se conservan como desconocidos. Pulsa un término para buscar menciones literales.</p>'+table(['Año','Publicaciones del corpus'],[(e(y['year'] if y['year'] is not None else 'Desconocido'),e(y['documents'])) for y in years])+table(['Término','Publicaciones','Afirmaciones','Evidencias','Publicaciones complementarias',*(str(y['year']) if y['year'] is not None else 'Desconocido' for y in years)],rows)+'</section>'
    pairs=report['cooccurrence'];coverage=report['cooccurrence_coverage']
    body+='<section class="panel"><h2>Coocurrencia documental</h2><p class="muted">Coincidencia de conceptos codificados en una publicación, no acuerdo entre autores. Se incluyen '+e(coverage['included_terms'])+' de '+e(coverage['observed_terms'])+' términos observados; se muestran hasta 100 pares.</p>'+table(['Concepto A','Concepto B','Publicaciones compartidas','Comparar'],[(e(name(terms[r['left']])),e(name(terms[r['right']])),e(r['count']),link(url('/knowledge-compare',left=r['left'],right=r['right'],**scope),'Comparar evidencias')) for r in pairs[:100]])
    choices=[(key,name(t)) for key,t in terms.items()]
    if len(choices)>=2:
        body+='<form action="/knowledge-compare">'+''.join(hidden(k,v) for k,v in scope.items())+select('left','Concepto A',choices,empty='Seleccionar')+select('right','Concepto B',choices,empty='Seleccionar')+'<button>Comparar conceptos</button></form>'
    body+='</section>'
    return app.layout('Analítica del conocimiento',body,'/analyze')


def compare_view(app,left,right,project=None,candidates=False):
    report=KnowledgeAnalytics(app.library).compare(left,right,project,candidates)
    scope=params(project,candidates)
    body='<p>'+link(url('/knowledge-analytics',**scope),'← Analítica del conocimiento')+'</p><p class="muted">'+e(report['note'])+'</p><div class="grid">'+metric('Publicaciones del corpus',report['corpus_documents'])+metric('Publicaciones compartidas',len(report['shared_documents']))+'</div>'
    body+='<section class="panel"><h2>Publicaciones compartidas</h2>'+table(['Publicación','Año'],[(link(url('/document',id=d['document_id']),d['title']),e(d['year'] if d['year'] is not None else 'Desconocido')) for d in report['shared_documents']])+'</section>'
    for side in ('left','right'):
        s=report[side]
        body+='<section class="panel"><h2>'+e(name(s['term']))+'</h2><p class="muted">'+e(len(s['documents']))+' publicaciones · '+e(len(s['statements']))+' afirmaciones incluidas</p>'
        for row in s['statements']:
            body+='<article class="reference"><p class="muted">'+e(row['kind'])+' · '+e(row['status'])+'</p><p class="text">'+e(row['body'])+'</p><p>'+e(row['attribution'])+'</p><blockquote class="text">'+e(row['quote'])+'</blockquote><p>'+link(url('/document',id=row['document_id'],page=row['page_number']),row['document_title']+' · p. '+str(row['page_number']))+'</p>'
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
    body+='<div class="grid">'+metric('Páginas del corpus',report['total_pages'])+metric('Páginas exploradas en este lote',report['scanned_pages'])+metric('Menciones en el lote',report['matches_in_batch'])+'</div>'
    if report['results_truncated']:
        body+='<p class="notice">Resultados limitados: reduce las páginas por lote o aumenta el máximo de menciones para explorar más coincidencias del mismo lote.</p>'
    body+='<form action="/knowledge-mentions">'+hidden('term',term)+hidden('after',after)+''.join(hidden(k,v) for k,v in scope.items())+'<label>Páginas por lote<input type="number" name="page_limit" min="1" max="1000" value="'+e(page_limit)+'"></label><label>Máximo de menciones mostradas<input type="number" name="hit_limit" min="1" max="500" value="'+e(hit_limit)+'"></label><button>Volver a explorar lote</button></form>'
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
