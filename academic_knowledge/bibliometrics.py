"""Corpus-scoped citation networks and append-only human review."""

import json
from collections import Counter, defaultdict
from itertools import combinations

from .bibliography import Bibliography

SCHEMA = """
CREATE TABLE IF NOT EXISTS citation_reviews (
    id INTEGER PRIMARY KEY,
    source_run_id INTEGER NOT NULL,
    ref_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK(decision IN ('accept','reject','reset')),
    target_run_id INTEGER REFERENCES bibliography_runs(id),
    note TEXT NOT NULL CHECK(length(trim(note)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(source_run_id,ref_id) REFERENCES bibliography_refs(run_id,ref_id),
    CHECK((decision='accept' AND target_run_id IS NOT NULL) OR
          (decision IN ('reject','reset') AND target_run_id IS NULL))
);
CREATE INDEX IF NOT EXISTS citation_review_ref ON citation_reviews(source_run_id,ref_id,id);
"""


class CitationNetwork:
    def __init__(self, library):
        self.library = library

    def review(self, document_id, ref_id, decision, note, target=None, *,
               expected_source_run=None, expected_target_run=None):
        if decision not in ('accept', 'reject', 'reset') or not isinstance(note, str) or not note.strip() or len(note) > 4000:
            raise ValueError('Provide a valid decision and a note of 1–4000 characters')
        if (decision == 'accept') != (target is not None) or target == document_id:
            raise ValueError('Accept requires a different target document; reject/reset require no target')
        with self.library.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            source = db.execute('''SELECT c.run_id FROM bibliography_current c JOIN bibliography_refs r
                ON r.run_id=c.run_id WHERE c.document_id=? AND r.ref_id=?''', (document_id, ref_id)).fetchone()
            if source is None:
                raise ValueError('Reference not found in current extraction')
            if expected_source_run is not None and source[0] != expected_source_run:
                raise ValueError('Source extraction has changed; reload before reviewing')
            target_run = None
            if target is not None:
                row = db.execute('SELECT run_id FROM bibliography_current WHERE document_id=?', (target,)).fetchone()
                if row is None:
                    raise ValueError('Target needs an active bibliography extraction')
                target_run = row[0]
                if expected_target_run is not None and target_run != expected_target_run:
                    raise ValueError('Target extraction has changed; reload before reviewing')
            rid = db.execute('INSERT INTO citation_reviews(source_run_id,ref_id,decision,target_run_id,note) VALUES (?,?,?,?,?)',
                             (source[0], ref_id, decision, target_run, note.strip())).lastrowid
            result = dict(db.execute('SELECT * FROM citation_reviews WHERE id=?', (rid,)).fetchone())
        return result

    def history(self, document_id):
        with self.library.connect() as db:
            return [dict(row) for row in db.execute('''SELECT v.*, t.document_id AS target_document_id,
                CASE WHEN c.run_id=v.source_run_id THEN 1 ELSE 0 END AS source_active,
                CASE WHEN v.target_run_id IS NULL THEN NULL WHEN ct.run_id=v.target_run_id THEN 1 ELSE 0 END AS target_active
                FROM citation_reviews v JOIN bibliography_runs s ON s.id=v.source_run_id
                LEFT JOIN bibliography_runs t ON t.id=v.target_run_id
                LEFT JOIN bibliography_current c ON c.document_id=s.document_id
                LEFT JOIN bibliography_current ct ON ct.document_id=t.document_id
                WHERE s.document_id=? ORDER BY v.id''', (document_id,))]

    def _snapshot(self):
        # Single local researcher; concurrent re-enrichment is not supported by this pilot.
        links = Bibliography(self.library).links()
        with self.library.connect() as db:
            db.execute('BEGIN')
            documents = [dict(r) for r in db.execute('''SELECT d.id, d.title, c.run_id, r.metadata_json
                FROM documents d LEFT JOIN bibliography_current c ON c.document_id=d.id
                LEFT JOIN bibliography_runs r ON r.id=c.run_id ORDER BY d.id''')]
            reviews = {(r['source_run_id'], r['ref_id']): dict(r) for r in db.execute('''SELECT v.*, t.document_id AS target_document_id
                FROM citation_reviews v LEFT JOIN bibliography_runs t ON t.id=v.target_run_id
                WHERE v.id IN (SELECT max(id) FROM citation_reviews GROUP BY source_run_id,ref_id)''')}
        active = {d['id']: d['run_id'] for d in documents if d['run_id'] is not None}
        for link in links:
            if active.get(link['source_document_id']) != link['source_run_id']:
                raise RuntimeError('Bibliography changed during analysis; retry')
            review = reviews.get((link['source_run_id'], link['ref_id']))
            link['review'] = review
            link['effective_status'] = link['status']
            link['effective_target'] = link['target_document_ids'][0] if link['status'] == 'doi_match' else None
            if review and review['decision'] != 'reset':
                if review['decision'] == 'reject':
                    link['effective_status'], link['effective_target'] = 'rejected', None
                elif active.get(review['target_document_id']) == review['target_run_id']:
                    link['effective_status'], link['effective_target'] = 'reviewed', review['target_document_id']
                else:
                    link['effective_status'], link['effective_target'] = 'stale_review', None
            link['human_verified'] = link['effective_status'] == 'reviewed'
        return documents, links

    def links(self):
        return self._snapshot()[1]

    def graph(self, include_doi=False):
        documents, links = self._snapshot()
        nodes = []
        years = Counter()
        for doc in documents:
            meta = json.loads(doc['metadata_json']) if doc['metadata_json'] is not None else {}
            year = meta.get('year')
            years[year] += 1
            nodes.append({'document_id': doc['id'], 'title': meta.get('title') or doc['title'],
                          'year': year, 'bibliography_run_id': doc['run_id'], 'incoming': 0, 'outgoing': 0})
        allowed = {'reviewed', 'doi_match'} if include_doi else {'reviewed'}
        grouped = defaultdict(list)
        for link in links:
            if link['effective_status'] in allowed:
                grouped[(link['source_document_id'], link['effective_target'])].append({
                    'source_run_id': link['source_run_id'], 'ref_id': link['ref_id'],
                    'status': link['effective_status'], 'review_id': link['review']['id'] if link['human_verified'] else None})
        outgoing, incoming = defaultdict(set), defaultdict(set)
        edges = []
        for (source, target), evidence in sorted(grouped.items()):
            outgoing[source].add(target)
            incoming[target].add(source)
            edges.append({'source': source, 'target': target, 'reference_count': len(evidence), 'evidence': evidence})
        for node in nodes:
            node['incoming'] = len(incoming[node['document_id']])
            node['outgoing'] = len(outgoing[node['document_id']])
        return {'scope': 'local_corpus_only', 'policy': 'reviewed_or_unique_doi' if include_doi else 'reviewed_only',
                'coverage': {'documents': len(nodes), 'enriched': sum(n['bibliography_run_id'] is not None for n in nodes),
                             'references': len(links), 'reference_statuses': dict(Counter(l['effective_status'] for l in links))},
                'publications_by_year': [{'year': y, 'documents': years[y]} for y in sorted(years, key=lambda x: (x is None, x or 0))],
                'nodes': nodes, 'citation_edges': edges,
                'cocitation': self._pairs(outgoing), 'bibliographic_coupling': self._pairs(incoming),
                'note': 'Co-citation and coupling use only included internal edges; external works are not counted. Degree is not scientific quality.'}

    @staticmethod
    def _pairs(groups):
        shared = defaultdict(list)
        for witness, members in sorted(groups.items()):
            for a, b in combinations(sorted(members), 2):
                shared[(a,b)].append(witness)
        return [{'source': a, 'target': b, 'weight': len(witnesses), 'shared_documents': witnesses}
                for (a,b), witnesses in sorted(shared.items(), key=lambda item: (-len(item[1]), item[0]))]
