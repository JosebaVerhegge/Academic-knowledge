"""Read-only, project-scoped research snapshots. No generated synthesis."""

import hashlib
import json
from datetime import datetime, timezone

from .knowledge import Knowledge
from .projects import Projects
from .snapshots import read_snapshot

FORMAT = 'project-report/1'


def build_report(library, project):
    """Use one consistent SQLite copy even if another local writer commits."""
    with read_snapshot(library) as frozen:
        snapshot = frozen.db
        p = Projects(frozen).read(project)
        k = Knowledge(frozen).snapshot(project=project)
        proposal_counts = {r[0]: r[1] for r in snapshot.execute('''SELECT i.state,count(*)
            FROM proposal_items i JOIN proposal_batches b ON b.id=i.batch_id
            WHERE b.project_id=? GROUP BY i.state''', (project,))}
        schema = snapshot.execute('PRAGMA user_version').fetchone()[0]

    bibliography = []
    for n, d in enumerate(sorted(p['documents'], key=lambda d: ((d['metadata'].get('title') or d['title']).casefold(), d['id'])), 1):
        meta = d['metadata']
        bibliography.append({'label': 'R' + str(n), 'document_id': d['id'],
            'title': meta.get('title') or d['title'], 'authors': meta.get('authors', []),
            'pdf_author_text': d['author_text'], 'year': meta.get('year'),
            'venue': meta.get('venue') or '', 'doi': meta.get('doi') or '',
            'bibliography_run_id': d['run_id'], 'metadata_correction': meta.get('correction'),
            'page_count': d['page_count']})
    references = {d['document_id']: d['label'] for d in bibliography}
    evidence = [{**s, 'label': 'E' + str(n), 'reference': references[s['document_id']]}
                for n, s in enumerate(p['evidence'], 1)]
    evidence_ids = {s['id'] for s in evidence}
    assertions = k['assertions']
    used_terms = {a[key] for a in assertions for key in ('term_id', 'object_term_id') if a[key] is not None}
    terms = [t for t in k['terms'] if t['id'] in used_terms]
    groups = {'reviewed': [], 'pending': [], 'rejected': []}
    for a in assertions:
        source_ids = [a['evidence_id']] + [s['evidence_id'] for s in a['supporting_evidence']]
        if not set(source_ids) <= evidence_ids:
            raise ValueError('Una afirmación contiene evidencias ajenas al proyecto')
        groups['reviewed' if a['status'] == 'reviewed' else 'rejected' if a['status'] == 'rejected' else 'pending'].append(a)
    payload = {'format': FORMAT, 'schema_version': schema,
        'project': {key: p[key] for key in ('id', 'title', 'question', 'description', 'created_at', 'revision', 'archived')},
        'summary': {'articles': len(bibliography), 'evidence': len(evidence),
            'reviewed': len(groups['reviewed']), 'pending': len(groups['pending']),
            'rejected': len(groups['rejected']),
            'stale_evidence': sum(s['source_status'] != 'exact_in_extracted_text' for s in evidence)},
        'concepts': terms, 'assertions': groups, 'evidence': evidence, 'bibliography': bibliography,
        'notes': p['notes'], 'queries': p['queries'], 'review_history': k['review_history'],
        'evidence_history': k['evidence_history'], 'project_history': p['history'],
        'proposal_counts': proposal_counts,
        'scope_note': 'Instantánea de los registros del proyecto. Revisada significa aceptación declarada por el investigador, no verdad científica. Las citas proceden del texto extraído; las interpretaciones y notas son aportaciones independientes. No se genera una síntesis ni se incluyen PDF o páginas completas.'}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')
    now = datetime.now(timezone.utc)
    return {**payload, 'snapshot_sha256': hashlib.sha256(encoded).hexdigest(),
            'generated_at': now.isoformat(),
            'display_generated_at': now.astimezone().strftime('%d/%m/%Y · %H:%M %z')}
