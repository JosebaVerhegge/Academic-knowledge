"""Document registry-assisted metadata changes, retaining original GROBID versions."""

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

from academic_knowledge.bibliography import Bibliography, _key
from academic_knowledge.metadata import corrected_tei
from academic_knowledge.store import Library


def registry_changes(meta, article, record):
    """Propose initial enrichment while preserving every existing correction."""
    if meta.get('correction'):
        return {}
    changes = {}
    for field in ('title', 'venue'):
        if _key(meta[field]) != _key(article[field]):
            changes[field] = article[field]
    if meta['doi'] != article['doi']:
        changes['doi'] = article['doi']
    if meta['year'] != article['year'] and record['registry_year_in_first_pages']:
        changes['year'] = article['year']
    names = [(_key(a['name']), _key(a['family'])) for a in meta['authors']]
    registry_names = [(_key((a['given'] + ' ' + a['family']).strip()), _key(a['family'])) for a in article['authors']]
    if names != registry_names and record['author_families_found'] == record['registry_author_count']:
        changes['authors'] = article['authors']
    return changes


def main():
    catalog = json.loads(Path('evaluation/pilot/expansion.json').read_text(encoding='utf-8'))['articles']
    acquisition = {r['id']: r for r in json.loads(Path('artifacts/corpus-expansion/acquisition.json').read_text(encoding='utf-8'))}
    library = Library(Path('data/pilot'))
    bib = Bibliography(library)
    prepared = []
    reviewer = 'Codex (asistente; registro editorial; revisión humana pendiente)'
    for article in catalog:
        record = acquisition[article['id']]
        digest = hashlib.sha256(json.dumps(article, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
        if digest != record['catalog_sha256']:
            raise ValueError('Catalogue changed since PDF identity check')
        before = bib.read(record['sha256'])
        if before is None:
            raise ValueError('Process the article with GROBID first')
        meta = before['metadata']
        changes = registry_changes(meta, article, record)
        note = ('Metadatos propuestos por registro editorial Crossref: ' + article['registry_url'] +
                '. PDF oficial con comprobación mecánica de identidad ' + record['identity_check'] +
                '. Los apellidos del registro y el año se buscaron en las primeras páginas; no constituye revisión humana ni evaluación de precisión del extractor. ' +
                ('El DOI no se reconoció en las primeras páginas y requiere confirmación humana. ' if not record['doi_in_first_pages'] else '') +
                'Se conservan los resultados originales de GROBID. Fecha y año proceden del registro bibliográfico, no del número del DOI.')
        if changes:
            with library.connect() as db:
                xml = db.execute('SELECT tei_xml FROM bibliography_runs WHERE id=?', (before['id'],)).fetchone()[0]
            corrected_tei(xml, changes, document_id=record['sha256'], base_run=before['id'], reviewer=reviewer, note=note)
        prepared.append({'article': article['id'], 'document_id': record['sha256'], 'before': before,
                         'changes': changes, 'note': note})
    backup = Path('artifacts/backups') / ('pilot-before-registry-curation-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f'))
    shutil.copytree(library.root, backup)
    with library.connect() as db:
        pages = [tuple(r) for r in db.execute('SELECT * FROM pages ORDER BY id')]
        vectors = [tuple(r) for r in db.execute('SELECT * FROM semantic_chunks ORDER BY model_key,page_id,start_char')]
    report = {'backup': str(backup), 'reviewer': reviewer, 'human_review_complete': False, 'records': []}
    for item in prepared:
        if item['changes']:
            result = bib.correct_metadata(item['document_id'], item['changes'], expected_run_id=item['before']['id'], reviewer=reviewer, note=item['note'])
            after = bib.read(item['document_id'])
            assert after['references'] == item['before']['references']
            assert after['citation_mentions'] == item['before']['citation_mentions']
            assert bib.read(item['document_id'], item['before']['id']) == item['before']
            item['after_run'] = result['run_id']
        else:
            item['after_run'] = item['before']['id']
        report['records'].append(item)
        Path('artifacts/corpus-expansion/registry-curation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print(item['article'], sorted(item['changes']), 'run', item['after_run'], flush=True)
    with library.connect() as db:
        assert [tuple(r) for r in db.execute('SELECT * FROM pages ORDER BY id')] == pages
        assert [tuple(r) for r in db.execute('SELECT * FROM semantic_chunks ORDER BY model_key,page_id,start_char')] == vectors
    print('REGISTRY_CURATION_COMPLETE', sum(bool(r['changes']) for r in prepared), 'new versions; no human approvals', flush=True)


if __name__ == '__main__':
    main()
