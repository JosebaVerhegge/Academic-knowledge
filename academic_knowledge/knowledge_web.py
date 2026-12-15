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


def view(app, query="", project=None, section="concepts", term=None):
    from .concepts_web import view as render
    return render(app, query, project, section, term)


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
