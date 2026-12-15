"""Selection-grounded retrieval. No generation, inferred relationships or writes."""

import unicodedata
import hashlib

from .sources import assert_current, capture

POLICY_VERSION = 'connections/2'


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC',text).casefold().split())


def eligible(db, document, scope, project):
    import json
    from .bibliography import normalize_doi
    if scope not in ('library','project'):
        raise ValueError('Elige biblioteca completa o proyecto.')
    if scope == 'project':
        from .projects import Projects
        if project is None:
            raise ValueError('Selecciona un proyecto para buscar en su colección.')
        Projects._require(db,project)
        ids = sorted(r[0] for r in db.execute('SELECT document_id FROM project_documents WHERE project_id=? AND document_id<>?',(project,document)))
    else:
        ids = sorted(r[0] for r in db.execute('SELECT id FROM documents WHERE id<>?',(document,)))
    metadata = {r[0]:json.loads(r[1]) for r in db.execute('''SELECT c.document_id,r.metadata_json
        FROM bibliography_current c JOIN bibliography_runs r ON r.id=c.run_id''')}
    origin_doi = normalize_doi(metadata.get(document,{}).get('doi',''))
    return [doc for doc in ids if not origin_doi or normalize_doi(metadata.get(doc,{}).get('doi','')) != origin_doi]


def search(library, semantic, document, page, quote, start, page_sha, *, scope='library', project=None):
    if semantic is None:
        raise ValueError('Activa la búsqueda por significado para encontrar conexiones. Puedes comprobarla en Configuración.')
    with library.connect() as db:
        db.execute('BEGIN')
        source = capture(db,document,page,quote,start,page_sha,max_chars=4000)
        ids = eligible(db,document,scope,project)
    report = semantic.passage_candidates(quote,document_ids=ids)
    selected, seen_documents, seen_publications, seen_text = [], set(), set(), {normalized(quote)}
    with library.connect() as db:
        db.execute('BEGIN')
        assert_current(db,source)
        if ids != eligible(db,document,scope,project):
            raise ValueError('La colección ha cambiado. Vuelve a buscar las conexiones.')
        for hit in report['results']:
            publication = hit['publication_key']
            if hit['document_id'] not in ids or hit['document_id'] in seen_documents or publication in seen_publications:
                continue
            key = normalized(hit['quote'])
            if key in seen_text:
                continue
            target = capture(db,hit['document_id'],hit['page_number'],hit['quote'],hit['start_char'],hit['page_sha'])
            bibliographic = db.execute('SELECT run_id FROM bibliography_current WHERE document_id=?',(hit['document_id'],)).fetchone()
            if (bibliographic[0] if bibliographic else None) != hit['bibliography_run_id']:
                raise ValueError('Los datos de un artículo han cambiado. Vuelve a buscar las conexiones.')
            if target.end_char != hit['end_char']:
                raise ValueError('Una fuente ha cambiado. Vuelve a buscar las conexiones.')
            selected.append(hit)
            seen_documents.add(hit['document_id'])
            seen_publications.add(publication)
            seen_text.add(key)
            if len(selected) == 5:
                break
    return {'policy_version':POLICY_VERSION,'source':source.as_dict(),'scope':scope,'project':project,
            'library_key':hashlib.sha256(str(library.root.resolve()).casefold().encode('utf-8')).hexdigest(),
            'coverage':report['coverage'],'query_segments':report['query_segments'],'results':selected,
            'excluded_reference_chunks':report.get('excluded_reference_chunks',0),
            'relation':'semantic_similarity_only','relevance':'unreviewed',
            'state':'no_other_documents' if not ids else 'needs_index' if not report['coverage']['indexed_pages'] else 'results' if selected else 'no_distinct_passages'}


def save(library, projects, *, origin, target, project):
    if projects is None:
        raise ValueError('Crea un proyecto para guardar los fragmentos relacionados.')
    # Validate all browser-supplied values, then recheck the origin while the
    # existing evidence engine holds its write transaction.
    with library.connect() as db:
        db.execute('BEGIN')
        source = capture(db,*origin,max_chars=4000)
        passage = capture(db,*target)
    already_saved = False
    try:
        evidence = projects.add_evidence(project,passage.document_id,passage.page_number,passage.quote,
            expected_sha=passage.page_sha,start=passage.start_char,expected_sources=(source,))
    except ValueError as exc:
        if str(exc) == 'This evidence is already saved':
            with library.connect() as db:
                row = db.execute('''SELECT id FROM research_evidence WHERE project_id=? AND document_id=?
                    AND page_number=? AND start_char=? AND end_char=? AND page_sha=?''',
                    (project,passage.document_id,passage.page_number,passage.start_char,passage.end_char,passage.page_sha)).fetchone()
            if row is None:
                raise ValueError('El fragmento ha cambiado. Vuelve a buscar las conexiones.') from exc
            evidence, already_saved = row[0], True
        else:
            raise
    return {'evidence_id':evidence,'project':project,'source':passage.as_dict(),'already_saved':already_saved}
