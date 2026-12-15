"""Resolve metadata and collection restrictions before retrieving/ranking pages."""

import json
import unicodedata
from dataclasses import dataclass, field

from .corpora import _read_corpus


FILTER_FIELDS = ('year', 'author', 'venue', 'corpus', 'year_from', 'year_to')
YEAR_FIELDS = {'year', 'year_from', 'year_to'}


@dataclass(frozen=True)
class SearchScope:
    document_ids: list[str] | None = None
    corpus_publications: int = 0
    publications_with_text: int = 0
    publication_by_document: dict = field(default_factory=dict)


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def validate(filters):
    if not isinstance(filters, dict) or set(filters) - set(FILTER_FIELDS):
        raise ValueError('Filtros de búsqueda no válidos')
    result = {}
    for key, value in filters.items():
        if not isinstance(value, str) or len(value) > 200:
            raise ValueError('Filtro demasiado largo')
        value = value.strip()
        if key in YEAR_FIELDS and value and (len(value) != 4 or not value.isascii()
                                               or not value.isdigit() or not 1000 <= int(value) <= 2999):
            raise ValueError('Indica un año válido de cuatro cifras')
        if value:
            result[key] = value
    if result.get('year_from', '1000') > result.get('year_to', '2999'):
        raise ValueError('El año inicial debe ser anterior o igual al final')
    return result


def _matches_year(year, filters):
    if not YEAR_FIELDS.intersection(filters):
        return True
    value = str(year)
    if len(value) != 4 or not value.isascii() or not value.isdigit():
        return False
    return filters.get('year', value) == value and filters.get('year_from', '1000') <= value <= filters.get('year_to', '2999')


def resolve_scope(library, project=None, **filters):
    filters = validate(filters)
    if project is None and not filters:
        return SearchScope()
    corpus = filters.get('corpus')
    with library.connect() as db:
        db.execute('BEGIN')
        publications = []
        by_document = {}
        if corpus:
            report = _read_corpus(db, corpus, int(filters['year_from']) if 'year_from' in filters else None,
                                  int(filters['year_to']) if 'year_to' in filters else None)
            publications = [p for p in report['publications'] if _matches_year(p['year'], filters)]
            by_document = {doc['id']: publication for publication in publications for doc in publication['documents']}
        if project is not None:
            from .projects import Projects
            Projects._require(db, project)
        members = None if project is None else {r[0] for r in db.execute('SELECT document_id FROM project_documents WHERE project_id=?', (project,))}
        ids = []
        works_with_text = set()
        for r in db.execute('''SELECT d.id,d.author_text,d.text_pages,r.metadata_json FROM documents d
            LEFT JOIN bibliography_current c ON c.document_id=d.id
            LEFT JOIN bibliography_runs r ON r.id=c.run_id'''):
            doc = r['id']
            if (members is not None and doc not in members) or (corpus and doc not in by_document):
                continue
            meta = json.loads(r['metadata_json'] or '{}')
            authors = '; '.join(a.get('name', '') for a in meta.get('authors', [])) or r['author_text']
            if not corpus and not _matches_year(meta.get('year'), filters):
                continue
            if normalized(filters.get('author', '')) not in normalized(authors):
                continue
            if normalized(filters.get('venue', '')) not in normalized(meta.get('venue', '')):
                continue
            ids.append(doc)
            if corpus and r['text_pages']:
                works_with_text.add(by_document[doc]['id'])
        return SearchScope(document_ids=ids, corpus_publications=len(publications),
                           publications_with_text=len(works_with_text),
                           publication_by_document={doc: by_document[doc] for doc in ids if corpus})


def resolve(library, project=None, **filters):
    return resolve_scope(library, project, **filters).document_ids
