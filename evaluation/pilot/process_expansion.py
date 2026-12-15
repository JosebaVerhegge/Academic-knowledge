"""Sequential, resumable processing of the explicitly acquired pilot expansion."""

import argparse
import hashlib
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path

from academic_knowledge.bibliography import Bibliography
from academic_knowledge.grobid import extract_local
from academic_knowledge.ingest import import_pdf
from academic_knowledge.store import Library


def catalog_digest(article):
    return hashlib.sha256(json.dumps(article, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library', type=Path, default=Path('data/pilot'))
    parser.add_argument('--catalog', type=Path, default=Path('evaluation/pilot/expansion.json'))
    parser.add_argument('--manifest', type=Path, default=Path('artifacts/corpus-expansion/acquisition.json'))
    parser.add_argument('--model', type=Path, default=Path('models/multilingual-e5-small'))
    parser.add_argument('--stage', choices=('all', 'import', 'bibliography', 'index'), default='all')
    parser.add_argument('--output', type=Path, default=Path('artifacts/corpus-expansion'))
    parser.add_argument('--backup-root', type=Path, default=Path('artifacts/backups'))
    args = parser.parse_args(argv)
    catalog = json.loads(args.catalog.read_text(encoding='utf-8'))['articles']
    acquisitions = {r['id']: r for r in json.loads(args.manifest.read_text(encoding='utf-8'))}
    for article in catalog:
        record = acquisitions.get(article['id'], {})
        if record.get('status') not in ('downloaded', 'existing'):
            raise ValueError('Complete acquisition before processing: ' + article['id'])
        if record.get('catalog_sha256') != catalog_digest(article):
            raise ValueError('Catalogue changed since acquisition; rerun acquire.py: ' + article['id'])
        path = Path(record['path'])
        if hashlib.sha256(path.read_bytes()).hexdigest() != record['sha256']:
            raise ValueError('Acquired PDF changed: ' + str(path))
    if len({acquisitions[a['id']]['sha256'] for a in catalog}) != len(catalog):
        raise ValueError('Acquisition contains duplicate PDFs')
    library = Library(args.library)
    output = args.output
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    report = {'stage': args.stage, 'before_documents': len(library.documents()), 'imports': [], 'bibliography': [], 'index': [], 'errors': []}

    def save():
        report['elapsed_seconds'] = round(time.perf_counter() - started, 3)
        (output / ('processing-' + args.stage + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')

    if args.stage in ('all', 'import'):
        backup = args.backup_root / ('pilot-before-expansion-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
        shutil.copytree(library.root, backup)
        report['backup'] = str(backup)
        print('BACKUP', backup, flush=True)
        for article in catalog:
            entry = acquisitions[article['id']]
            tick = time.perf_counter()
            try:
                result = import_pdf(library, Path(entry['path']))
                report['imports'].append({'catalog_id': article['id'], 'elapsed_seconds': round(time.perf_counter() - tick, 3), **result})
                print('IMPORT', len(report['imports']), article['id'], result['status'], result['page_count'], flush=True)
            except Exception as exc:
                report['errors'].append({'stage': 'import', 'id': article['id'], 'error': str(exc)})
            save()
        if report['errors']:
            return 1

    bib = Bibliography(library)
    if args.stage in ('all', 'bibliography'):
        for article in catalog:
            document_id = acquisitions[article['id']]['sha256']
            if bib.read(document_id) is not None:
                continue  # Never replace an active extraction or a curated version.
            tick = time.perf_counter()
            try:
                result = bib.ingest(document_id, extract_local(library, document_id, timeout=180), 'local_grobid')
                report['bibliography'].append({'catalog_id': article['id'], 'elapsed_seconds': round(time.perf_counter() - tick, 3), **result})
                print('BIBLIOGRAPHY', len(report['bibliography']), article['id'], result['references'], flush=True)
            except Exception as exc:
                report['errors'].append({'stage': 'bibliography', 'id': article['id'], 'error': str(exc)})
                print('BIBLIOGRAPHY_ERROR', article['id'], str(exc), flush=True)
            save()

    if args.stage in ('all', 'index'):
        os.environ['OMP_NUM_THREADS'] = '4'
        from academic_knowledge.semantic import LocalE5, SemanticIndex
        index = SemanticIndex(library, LocalE5(args.model))
        report['index_coverage_before'] = index.coverage()
        for result in index.index():
            report['index'].append(result)
            if result['status'] == 'error':
                report['errors'].append({'stage': 'index', **result})
            if len(report['index']) % 25 == 0:
                print('INDEX_PAGES', len(report['index']), flush=True)
            save()
        report['index_coverage_after'] = index.coverage()
    with library.connect() as db:
        report['after_documents'] = db.execute('SELECT count(*) FROM documents').fetchone()[0]
        report['pages'] = db.execute('SELECT count(*) FROM pages').fetchone()[0]
        report['pages_with_text'] = db.execute("SELECT count(*) FROM pages WHERE trim(text)<>''").fetchone()[0]
        report['enriched_documents'] = db.execute('SELECT count(*) FROM bibliography_current').fetchone()[0]
        report['integrity'] = db.execute('PRAGMA integrity_check').fetchone()[0]
        report['foreign_key_errors'] = len(db.execute('PRAGMA foreign_key_check').fetchall())
    save()
    print('FINISHED', json.dumps({k: report[k] for k in ('after_documents', 'pages', 'pages_with_text', 'enriched_documents', 'elapsed_seconds')}), 'errors', len(report['errors']), flush=True)
    return int(bool(report['errors']) or report['integrity'] != 'ok' or report['foreign_key_errors'] != 0)


if __name__ == '__main__':
    raise SystemExit(main())
