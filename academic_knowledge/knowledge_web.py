"""Manual knowledge curation views, using the existing local server."""

from .web import e, hidden, link, table, url

LABELS = {
    "definition":"Definición", "argument":"Argumento", "hypothesis":"Hipótesis",
    "result":"Resultado", "critique":"Crítica", "method":"Método",
    "term_relation":"Relación conceptual", "argument_relation":"Relación argumentativa",
    "related_to":"Relacionado con", "broader_than":"Más amplio que", "distinct_from":"Distinto de",
    "applies_to":"Se aplica a", "supports":"Respalda", "questions":"Cuestiona",
    "contradicts":"Contradice", "extends":"Amplía",
    "candidate":"Propuesta", "reviewed":"Revisada por investigador", "rejected":"Descartada",
    "stale_source":"Fuente modificada", "stale_dependency":"Revisión de argumentos pendiente",
}


def options(items, prompt="Seleccionar"):
    return '<option value="">'+e(prompt)+'</option>'+''.join(
        '<option value="'+e(key)+'">'+e(label)+'</option>' for key,label in items)


def select(name, label, items):
    return '<label>'+e(label)+'<select name="'+e(name)+'" required>'+options(items)+'</select></label>'


def form(app, action, contents, **fields):
    return '<form method="post" action="/knowledge-action">'+hidden("csrf",app.token)+hidden("action",action)+''.join(
        hidden(k,v) for k,v in fields.items())+contents+'</form>'


def field(name,label,limit=200,required=True):
    return '<label>'+e(label)+'<input name="'+e(name)+'" maxlength="'+str(limit)+'"'+(' required' if required else '')+'></label>'


def textarea(name,label,limit=12000):
    return '<label>'+e(label)+'<textarea name="'+e(name)+'" maxlength="'+str(limit)+'" required rows="3"></textarea></label>'


def view(app, query="", project=None):
    data = app.knowledge.snapshot(project,query)
    complete = data if not query else app.knowledge.snapshot(project)
    terms = {t["id"]:t for t in complete["terms"]}
    assertions = {a["id"]:a for a in complete["assertions"]}
    def term_name(key):
        t = terms[key]
        return t["label"]+" · "+t["domain_id"]+" · "+t["language"]+(" · "+t["scope"] if t["scope"] else "")
    def assertion_name(key):
        a = assertions.get(key)
        return ("#"+str(key)+" · "+a["body"][:100]) if a else "#"+str(key)
    body = '<p class="muted">Vocabulario y conocimiento elaborado por el investigador. Una revisión no demuestra que una afirmación sea verdadera.</p><p>'+link('/explore','← Red bibliográfica')+' · '+link(url('/knowledge-analytics',**({'project':project} if project is not None else {})),'Analizar conocimiento')+' · '+link(url('/knowledge.json',**({"project":project} if project is not None else {})),'Exportar conocimiento JSON')+'</p>'
    if project is not None:
        body += '<p>'+link(url('/project',id=project),'Volver al proyecto')+' · '+link('/knowledge','Ver todos los proyectos')+'</p>'
    body += '<form action="/knowledge">'+(hidden("project",project) if project is not None else '')+'<label>Buscar término o variante<input name="q" value="'+e(query)+'" maxlength="200"></label><button>Buscar</button></form>'
    body += '<section class="panel"><h2>Vocabulario</h2>'+table(["Término","Categoría","Ámbito","Variantes"],[
        (e(term_name(t["id"])),e(t["kind"]),e(t["scope"]),e(", ".join(a["label"]+" ("+a["language"]+")" for a in t["aliases"]))) for t in data["terms"]])
    body += '<details><summary>Añadir disciplina o término</summary>'+form(app,"domain",field("domain","Identificador (ej. sociology)",64)+field("label","Nombre de la disciplina")+'<button>Crear disciplina</button>')
    if data["domains"]:
        body += form(app,"term",select("domain","Disciplina",[(d["id"],d["label"]) for d in data["domains"]])+field("kind","Categoría (ej. concept)",64)+field("language","Idioma (ej. es)",32)+field("label","Término")+field("scope","Contexto distintivo (opcional)",500,False)+'<button>Añadir término</button>')
    choices=[(key,term_name(key)) for key in terms]
    if choices:
        body += form(app,"alias",select("term","Término",choices)+field("language","Idioma",32)+field("label","Variante o traducción")+'<button>Añadir variante</button>')
    body += '</details></section><section class="panel"><h2>Afirmaciones y relaciones</h2>'
    project_sources = {}
    for p in app.projects.list():
        if project is None or p["id"]==project:
            project_sources[p["id"]] = app.projects.read(p["id"])["evidence"]
    for a in data["assertions"]:
        if a["kind"]=="argument_relation":
            subject=assertion_name(a["left_id"])+" → "+LABELS[a["predicate"]]+" → "+assertion_name(a["right_id"])
        else:
            subject=term_name(a["term_id"])
            if a["kind"]=="term_relation":
                subject+=" → "+LABELS[a["predicate"]]+" → "+term_name(a["object_term_id"])
        body += '<article class="reference"><h3>'+e(subject)+'</h3><p class="muted">'+e(LABELS[a["kind"]])+' · '+e(LABELS[a["status"]])+'</p><p class="text">'+e(a["body"])+'</p>'
        if a["attribution"]:
            body += '<p>Autoría indicada por investigador: '+e(a["attribution"])+'</p>'
        body += '<blockquote class="text">'+e(a["quote"])+'</blockquote><p>'+link(url('/document',id=a["document_id"],page=a["page_number"]),a["document_title"]+' · página '+str(a["page_number"]))+' · '+link(url('/project',id=a["project_id"]),'Proyecto de origen')+'</p>'
        for source in a["supporting_evidence"]:
            state = "Coincide con texto extraído" if source["source_status"]=="exact_in_extracted_text" else "Fuente modificada"
            body += '<p class="muted">Evidencia complementaria · '+e(state)+'</p><blockquote class="text">'+e(source["quote"])+'</blockquote><p>'+link(url('/document',id=source["document_id"],page=source["page_number"]),source["document_title"]+' · página '+str(source["page_number"]))+'</p>'
            body += '<details><summary>Retirar evidencia complementaria</summary>'+form(app,"evidence_change",textarea("note","Justificación",4000)+'<button>Retirar y reabrir revisión</button>',assertion=a["id"],evidence=source["evidence_id"],operation="detach")+'</details>'
        used = {a["evidence_id"]}|{source["evidence_id"] for source in a["supporting_evidence"]}
        available = [(x["id"],"p. "+str(x["page_number"])+" · "+x["quote"][:100])
                     for x in project_sources.get(a["project_id"],[]) if x["id"] not in used and x["source_status"]=="exact_in_extracted_text"]
        if available:
            body += '<details><summary>Añadir evidencia complementaria</summary>'+form(app,"evidence_change",select("evidence","Evidencia del mismo proyecto",available)+textarea("note","Justificación",4000)+'<button>Añadir y reabrir revisión</button>',assertion=a["id"],operation="attach")+'</details>'
        if a["review_note"]:
            body += '<p class="muted">Última revisión: '+e(a["review_note"])+'</p>'
        body += '<details><summary>Revisar afirmación</summary>'+form(app,"review",select("decision","Decisión",[("accept","Aceptar"),("reject","Descartar"),("reset","Reabrir")])+textarea("note","Justificación",4000)+'<button>Guardar revisión</button>',assertion=a["id"])+'</details></article>'
    if not data["assertions"]:
        body += '<p class="muted">No hay afirmaciones para esta selección. Captura evidencias en un proyecto de investigación.</p>'
    body += '</section>'
    sources=[]
    for p in app.projects.list():
        if project is not None and p["id"]!=project:
            continue
        for item in app.projects.read(p["id"])["evidence"]:
            if item["source_status"]=="exact_in_extracted_text":
                sources.append((item["id"],p["title"]+" · p. "+str(item["page_number"])+" · "+item["quote"][:100]))
    if choices and sources:
        from .knowledge import KINDS, TERM_PREDICATES, ARGUMENT_PREDICATES
        body += '<section class="panel"><h2>Construir conocimiento</h2><details open><summary>Nueva afirmación</summary>'+form(app,"statement",
            select("term","Término",choices)+select("kind","Tipo",[(k,LABELS[k]) for k in sorted(KINDS)])+
            textarea("body","Afirmación formulada por el investigador")+field("attribution","Autoría indicada (opcional)",500,False)+
            select("evidence","Evidencia textual",sources)+'<button>Guardar propuesta</button>')+'</details>'
        body += '<details><summary>Relacionar conceptos</summary>'+form(app,"term_relation",
            select("term","Concepto de origen",choices)+select("predicate","Relación",[(k,LABELS[k]) for k in sorted(TERM_PREDICATES)])+
            select("other","Concepto de destino",choices)+textarea("body","Justificación")+select("evidence","Evidencia textual",sources)+'<button>Guardar propuesta</button>')+'</details>'
        arguments=[(key,assertion_name(key)) for key,a in assertions.items() if a["kind"] in KINDS]
        if len(arguments)>=2:
            body += '<details><summary>Relacionar argumentos</summary>'+form(app,"argument_relation",
                select("left","Afirmación de origen",arguments)+select("predicate","Relación",[(k,LABELS[k]) for k in sorted(ARGUMENT_PREDICATES)])+
                select("right","Afirmación de destino",arguments)+textarea("body","Justificación")+select("evidence","Evidencia textual del mismo proyecto",sources)+'<button>Guardar propuesta</button>')+'</details>'
        body += '</section>'
    return app.layout("Conocimiento",body,"/explore")


def submit(app,get):
    k=app.knowledge
    action=get("action")
    if action=="domain":
        k.add_domain(get("domain"),get("label"))
    elif action=="term":
        k.add_term(get("domain"),get("kind"),get("language"),get("label"),get("scope"))
    elif action=="alias":
        k.add_alias(int(get("term")),get("language"),get("label"))
    elif action=="statement":
        k.add_statement(int(get("term")),get("kind"),get("body"),int(get("evidence")),get("attribution"))
    elif action=="term_relation":
        k.add_term_relation(int(get("term")),get("predicate"),int(get("other")),get("body"),int(get("evidence")))
    elif action=="argument_relation":
        k.add_argument_relation(int(get("left")),get("predicate"),int(get("right")),get("body"),int(get("evidence")))
    elif action=="evidence_change":
        k.change_evidence(int(get("assertion")),int(get("evidence")),get("operation"),get("note"))
    elif action=="review":
        k.review(int(get("assertion")),get("decision"),get("note"))
    else:
        raise ValueError("Unknown knowledge action")
