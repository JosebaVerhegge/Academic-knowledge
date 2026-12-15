"""Browse the bibliography first; creation and technical details stay secondary."""

import re
import unicodedata

from .corpora import list_corpora
from .interface import empty, heading
from .search_filters import resolve_scope, validate
from .web import e, hidden, link, table, url


def documents(app):
    active = {r['document_id']: r for r in app.bibliography.active_documents()}
    rows = []
    for doc in app.library.documents():
        meta = active.get(doc['id'], {}).get('metadata', {})
        rows.append({**doc, 'title': meta.get('title') or doc['title'], 'metadata': meta,
                     'authors': '; '.join(a['name'] for a in meta.get('authors', [])) if meta else doc['author_text'],
                     'year': meta.get('year')})
    return rows


def normalize(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if not unicodedata.combining(c))


def import_menu(app):
    return '<details class="popover"><summary class="button">＋ Añadir PDF</summary><div class="popover-content"><h2>Añadir un artículo</h2><p class="muted">El archivo se guardará en tu biblioteca privada.</p><form action="/import" method="post" enctype="multipart/form-data">' + hidden('csrf', app.token) + '<label>Archivo PDF<input type="file" name="pdf" accept=".pdf,application/pdf" required></label><p class="muted"><small>PDF de confianza, hasta 64 MB.</small></p><button>Importar documento</button></form></div></details>'


def view(app, query='', year='', sort='recent'):
    if len(query) > 2000 or sort not in ('recent', 'title', 'year') or (year and not year.isdigit()):
        raise ValueError('Filtros no válidos')
    all_docs = documents(app)
    docs = [d for d in all_docs if normalize(query) in normalize(d['title'] + ' ' + d['authors'])
            and (not year or str(d['year']) == year)]
    if sort == 'title':
        docs.sort(key=lambda d: (normalize(d['title']), d['id']))
    elif sort == 'year':
        docs.sort(key=lambda d: (-(d['year'] or 0), normalize(d['title']), d['id']))
    else:
        docs.sort(key=lambda d: (d.get('imported_at', ''), d['id']), reverse=True)
    actions = import_menu(app)
    corpora = list_corpora(app.library)
    if corpora:
        target = url('/search', corpus=corpora[0]) if len(corpora) == 1 else '/search'
        actions = '<a class="button secondary" href="' + e(target) + '">Buscar en corpus</a>' + actions
    body = heading('Biblioteca', str(len(all_docs)) + (' artículo' if len(all_docs) == 1 else ' artículos'), actions)
    years = sorted({d['year'] for d in all_docs if d['year'] is not None}, reverse=True)
    body += '<form class="toolbar" action="/"><label class="wide">Filtrar biblioteca<input name="filter" value="' + e(query) + '" placeholder="Título o autor" maxlength="2000"></label><label>Año<select name="year"><option value="">Todos los años</option>' + ''.join('<option value="' + e(y) + '"' + (' selected' if str(y) == year else '') + '>' + e(y) + '</option>' for y in years) + '</select></label><label>Orden<select name="sort">' + ''.join('<option value="' + key + '"' + (' selected' if key == sort else '') + '>' + label + '</option>' for key, label in [('recent', 'Añadidos recientemente'), ('title', 'Título'), ('year', 'Año de publicación')]) + '</select></label><button class="secondary">Filtrar</button></form>'
    rows = []
    for doc in docs:
        title = link(url('/document', id=doc['id']), doc['title'])
        title += '<p class="byline">' + e(doc['authors'] or 'Autoría sin identificar') + '</p>'
        status = ('<span class="tag warning">Sin texto extraíble</span>' if not doc['text_pages'] else
                  '<span class="tag warning">Texto parcial</span>' if doc['text_pages'] < doc['page_count'] else '')
        rows.append((title, '<span class="year">' + e(doc['year'] or '—') + '</span>', e(doc['page_count']), status))
    if docs:
        body += '<section class="panel library-panel" aria-label="Artículos">' + table(['Artículo', 'Año', 'Páginas', ''], rows) + '</section>'
    elif all_docs:
        body += '<section class="panel">' + empty('Sin coincidencias', 'Prueba otro título o autor, o elimina los filtros.', link('/', 'Limpiar filtros')) + '</section>'
    else:
        body += '<section class="panel">' + empty('Tu biblioteca empieza aquí', 'Añade tu primer PDF para buscar en él, leerlo y guardar fragmentos en un proyecto.') + '</section>'
    return app.layout('Biblioteca', body, '/', heading_visible=False)


def _corpus_fields(corpora, filters):
    options = '<option value="">Toda la biblioteca</option>'
    options += ''.join(
        '<option value="' + e(name) + '"' + (' selected' if name == filters.get('corpus') else '') + '>' + e(name) + '</option>'
        for name in corpora
    )
    dates = ''.join(
        f'<label>{label}<input type="number" name="{key}" min="1000" max="2999" value="{e(filters.get(key, ""))}"></label>'
        for key, label in [('year_from', 'Año de publicación desde'), ('year_to', 'Año de publicación hasta')]
    )
    return ('<div class="toolbar"><label class="wide"><span id="search-corpus-label">Corpus</span>'
            '<select name="corpus" aria-labelledby="search-corpus-label">' + options + '</select></label>' + dates + '</div>')


def _publication_count(count):
    return f'{count} ' + ('publicación' if count == 1 else 'publicaciones')


def _corpus_coverage(scope, corpus):
    pdfs = len(scope.document_ids)
    return (
        '<section class="notice" aria-label="Cobertura del corpus"><strong>' + e(corpus) + '</strong>'
        ' · ' + _publication_count(scope.corpus_publications) + ' en el corpus y periodo seleccionados.'
        '<br>' + _publication_count(scope.publications_with_text) + ' con texto disponible para buscar'
        ' · ' + e(pdfs) + ' PDF en el ámbito de búsqueda.</section>'
    )


def search_view(app, query, mode, project=None, year='', author='', venue='', *, corpus='', year_from='', year_to=''):
    filters = validate({'year': year, 'author': author, 'venue': venue, 'corpus': corpus,
                        'year_from': year_from, 'year_to': year_to})
    corpus = filters.get('corpus', '')
    if mode not in ('text', 'semantic', 'hybrid') or len(query) > 2000:
        raise ValueError('Consulta o modo no válido')
    if mode != 'text' and app.semantic is None:
        raise ValueError('La búsqueda por significado no está disponible. Prueba la búsqueda textual.')
    if project is not None:
        if app.projects is None:
            raise ValueError('Proyecto no disponible')
        app.projects.read(project)
    context = {'project': project} if project is not None else {}
    body = heading('Buscar artículos')
    body += '<section class="panel"><form action="/search" aria-label="Buscar artículos"><label>¿Qué estás buscando?<input name="q" value="' + e(query) + '" placeholder="Por ejemplo: educación antidopaje" maxlength="2000" required></label>'
    corpora = list_corpora(app.library)
    if corpora or year_from or year_to:
        body += _corpus_fields(corpora, filters)
    body += '<label>Proyecto<select name="project"><option value="">Cualquier proyecto</option>'
    if app.projects is not None:
        for p in app.projects.list(include_archived=True):
            body += '<option value="' + e(p['id']) + '"' + (' selected' if project == p['id'] else '') + '>' + e(p['title']) + '</option>'
    body += '</select></label>'
    options_open = ' open' if mode != 'text' or any(filters.get(key) for key in ('year', 'author', 'venue')) else ''
    body += '<div class="actions"><button>Buscar</button><details' + options_open + '><summary>Opciones de búsqueda</summary><div class="detail-body"><label>Cómo buscar<select name="mode">'
    for key, label in [('text', 'Palabras del texto'), ('semantic', 'Por significado'), ('hybrid', 'Palabras y significado')]:
        body += '<option value="' + key + '"' + (' selected' if mode == key else '') + (' disabled' if key != 'text' and app.semantic is None else '') + '>' + label + '</option>'
    body += '</select></label><label>Año exacto de publicación<input name="year" inputmode="numeric" maxlength="4" value="' + e(year) + '"></label><label>Autor o autora<input name="author" maxlength="200" value="' + e(author) + '"></label><label>Revista<input name="venue" maxlength="200" value="' + e(venue) + '"></label><small>Los filtros usan los metadatos bibliográficos disponibles. La búsqueda por significado puede encontrar textos con otras palabras.</small></div></details></div></form></section>'
    scope = resolve_scope(app.library, project, **filters)
    ids = scope.document_ids
    if corpus:
        body += _corpus_coverage(scope, corpus)
    if not query.strip():
        body += empty('Encuentra un pasaje para tu investigación', 'Busca una idea o una expresión. Cada resultado te llevará a la página del artículo.')
    else:
        if not corpus and (project is not None or filters):
            body += '<p class="notice">Búsqueda restringida a ' + e(len(ids)) + ' artículos que cumplen los filtros.' + (' ' + link(url('/project', id=project), 'Ver proyecto') if project is not None else '') + '</p>'
        if ids == []:
            results, coverage = [], None
        elif mode == 'text':
            results = app.library.search(query, 50, **({'document_ids':ids} if ids is not None else {}))
            coverage = None
        else:
            report = app.semantic.search(query, 50, mode == 'hybrid', **({'document_ids':ids} if ids is not None else {}))
            results, coverage = report['results'], report['coverage']
        if coverage and coverage['indexed_pages'] < coverage['total_pages']:
            body += '<p class="notice">La búsqueda por significado cubre ' + e(coverage['indexed_pages']) + ' de ' + e(coverage['total_pages']) + ' páginas.</p>'
        if results:
            counts = str(len(results)) + (' resultado' if len(results) == 1 else ' resultados')
            if corpus:
                works = {scope.publication_by_document[hit['document_id']]['id'] for hit in results}
                counts += ' · ' + _publication_count(len(works)) + ' entre los resultados mostrados'
            body += '<div class="page-heading"><p class="muted">' + e(counts) + (' · Se muestran los primeros 50' if len(results) == 50 else '') + '</p>'
            if app.projects is not None:
                from .project_web import query_form
                body += query_form(app, query, mode, project, filters)
            body += '</div><section class="panel">'
            for hit in results:
                doc, page = hit['document_id'], hit['page_number']
                passage = e(hit.get('passage') or hit.get('snippet', ''))
                if mode == 'text':
                    passage = re.sub(r'\[([^\[\]]+)\]', r'<mark>\1</mark>', passage)
                reader_url = url('/document', id=doc, page=page, **context)
                publication = scope.publication_by_document.get(doc)
                details = 'Página ' + str(page)
                actions = link(reader_url, 'Leer en contexto →')
                if publication is not None:
                    filename = next(item['source_name'] for item in publication['documents'] if item['id'] == doc)
                    details = f"{publication['year'] or 'Año sin identificar'} · {filename} · {details}"
                    actions += ' ' + link(url('/pdf', id=doc) + '#page=' + str(page), 'Abrir página en el PDF')
                body += '<article class="hit"><h2>' + link(reader_url, publication['title'] if publication is not None else hit['title']) + '</h2><small>' + e(details) + '</small><p class="text">' + passage + '</p><div class="actions">' + actions + '</div></article>'
            body += '</section>'
        elif corpus and not scope.publications_with_text:
            body += '<section class="panel">' + empty('Sin texto para buscar en esta selección', 'Prueba otro corpus, cambia el periodo o revisa los demás filtros.') + '</section>'
        else:
            body += '<section class="panel">' + empty('No hemos encontrado resultados', 'Prueba una expresión más breve o cambia las opciones de búsqueda.') + '</section>'
    return app.layout('Buscar', body, '/', heading_visible=False)
