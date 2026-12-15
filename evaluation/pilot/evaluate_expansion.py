"""Run frozen known-item probes; never present these as independent relevance gold."""

import hashlib
import json
import os
import statistics
import time
from pathlib import Path

from academic_knowledge.evaluation import evaluate, load_questions
from academic_knowledge.semantic import LocalE5, SemanticIndex
from academic_knowledge.store import Library


def main():
    os.environ['OMP_NUM_THREADS'] = '4'
    library = Library(Path('data/pilot'))
    labels = Path('evaluation/private/expansion-known-items.json')
    questions = load_questions(labels)
    protocol = json.loads(Path('artifacts/corpus-expansion/query-protocol.json').read_text(encoding='utf-8'))
    if hashlib.sha256(labels.read_bytes()).hexdigest() != protocol['input_sha256']:
        raise ValueError('Frozen query labels changed; preserve the protocol before evaluating')
    for q in questions:
        source = q['relevant_pages'][0]
        page = library.page(source['document_id'], source['page_number'])
        if hashlib.sha256(page['text'].encode('utf-8')).hexdigest() != q['source_page_sha256']:
            raise ValueError('Labelled source page changed')
    started = time.perf_counter()
    index = SemanticIndex(library, LocalE5('models/multilingual-e5-small'))
    report = {'protocol': protocol, 'use_for_v1_acceptance': False, 'model_key': index.key,
              'load_seconds': round(time.perf_counter() - started, 3), 'coverage': index.coverage(), 'modes': {}}
    pool = []
    for mode in ('text', 'semantic', 'hybrid'):
        timings = []

        def retrieve(query, limit):
            tick = time.perf_counter()
            hits = library.search(query, limit) if mode == 'text' else index.search(query, limit, mode == 'hybrid')['results']
            elapsed = time.perf_counter() - tick
            timings.append(elapsed)
            pool.append({'mode': mode, 'query': query, 'elapsed_seconds': round(elapsed, 4),
                         'results': [{'document_id': h['document_id'], 'page_number': h['page_number'],
                                      'title': h['title'], 'excerpt': (h.get('passage') or h.get('snippet', ''))[:500]} for h in hits]})
            return hits

        result = evaluate(library, questions, retrieve, 10)
        result['median_seconds'] = round(statistics.median(timings), 4)
        result['max_seconds'] = round(max(timings), 4)
        report['modes'][mode] = result
        print(mode, json.dumps({k: result[k] for k in ('queries', 'hit_rate', 'mean_reciprocal_rank', 'median_seconds')}), flush=True)
    Path('artifacts/corpus-expansion/known-item-results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    Path('evaluation/private/expansion-retrieval-pool.json').write_text(json.dumps(pool, ensure_ascii=False, indent=2), encoding='utf-8')
    print('DIAGNOSTIC_ONLY: independent researcher relevance evaluation remains pending.', flush=True)


if __name__ == '__main__':
    main()
