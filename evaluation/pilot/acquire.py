"""Acquire explicitly selected public PDFs; keep documents and reports private."""

import argparse
import hashlib
import io
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pypdf import PdfReader

MAX_BYTES = 64 * 1024 * 1024
HOSTS = {'www.frontiersin.org', 'frontiersin.org', 'seer.ufrgs.br', 'www.seer.ufrgs.br', 'recyt.fecyt.es', 'www.scielo.br', 'scielo.br'}


def words(text, minimum=4):
    text = re.sub(r'-\s*\n\s*', '', text)
    text = unicodedata.normalize('NFKD', text.casefold())
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return set(re.findall(r'[^\W_]{' + str(minimum) + ',}', text))


def catalog_digest(article):
    return hashlib.sha256(json.dumps(article, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def assess(data, article):
    if not data.startswith(b'%PDF-') or len(data) > MAX_BYTES or b'%%EOF' not in data[-2048:]:
        raise ValueError('Not a complete PDF, or exceeds size limit')
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= 100:
        raise ValueError('Encrypted PDF or unexpected page count')
    first = '\n'.join(page.extract_text() or '' for page in list(reader.pages)[:2])
    expected = words(article['title'])
    coverage = len(expected & words(first)) / len(expected) if expected else 0
    doi_match = article['doi'].casefold() in re.sub(r'\s+', '', first).casefold()
    if coverage < 0.65 or (not doi_match and coverage < 0.85):
        raise ValueError(f'PDF identity not established: title coverage {coverage:.3f}, DOI match {doi_match}')
    families = [words(a.get('family', ''), 2) for a in article.get('authors', [])]
    return {'pages': len(reader.pages), 'sha256': hashlib.sha256(data).hexdigest(),
            'catalog_sha256': catalog_digest(article),
            'bytes': len(data), 'title_word_coverage': round(coverage, 3), 'doi_in_first_pages': doi_match,
            'identity_check': 'doi_and_title' if doi_match else 'title_only_pending_human_check',
            'registry_author_count': len(families),
            'author_families_found': sum(bool(w) and w <= words(first, 2) for w in families),
            'registry_year_in_first_pages': str(article.get('year')) in first,
            'first_pages_excerpt': first[:3000], 'human_reviewed': False}


def acquire(article, dest):
    ident = article['id']
    if not re.fullmatch('[a-z0-9-]+', ident):
        raise ValueError('Unsafe catalogue identifier')
    target = dest / (ident + '.pdf')
    if target.exists():
        return {'id': ident, 'status': 'existing', 'path': str(target), **assess(target.read_bytes(), article)}
    errors = []
    for url in article.get('pdf_urls', []):
        try:
            parsed = urlsplit(url)
            if parsed.scheme != 'https' or parsed.hostname not in HOSTS or parsed.username or parsed.password:
                raise ValueError('Use a catalogued HTTPS publisher URL without credentials')
            request = Request(url, headers={'User-Agent': 'AcademicKnowledge-Pilot/0.9 (local academic research)', 'Accept': 'application/pdf'})
            with urlopen(request, timeout=30) as response:
                final = urlsplit(response.geturl())
                if final.scheme != 'https' or final.hostname not in HOSTS:
                    raise ValueError('Unexpected final publisher URL')
                data = response.read(MAX_BYTES + 1)
                final_url = response.geturl()
            assessment = assess(data, article)
            # Exclusive creation prevents accidental replacement of existing originals.
            with target.open('xb') as handle:
                handle.write(data)
            return {'id': ident, 'status': 'downloaded', 'path': str(target),
                    'requested_url': url, 'final_url': final_url, **assessment}
        except Exception as exc:
            errors.append({'url': url, 'error': str(exc)})
    return {'id': ident, 'status': 'failed', 'errors': errors}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalog', type=Path)
    parser.add_argument('--dest', type=Path, default=Path('corpus/pilot'))
    parser.add_argument('--manifest', type=Path, default=Path('artifacts/corpus-expansion/acquisition.json'))
    args = parser.parse_args(argv)
    articles = json.loads(args.catalog.read_text(encoding='utf-8'))['articles']
    if len({a['id'] for a in articles}) != len(articles) or len({a['doi'].casefold() for a in articles}) != len(articles):
        raise ValueError('Duplicate catalogue IDs or DOIs')
    args.dest.mkdir(parents=True, exist_ok=True)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    previous = {r['id']: r for r in json.loads(args.manifest.read_text(encoding='utf-8'))} if args.manifest.exists() else {}
    records = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(acquire, a, args.dest): a['id'] for a in articles}
        for future in as_completed(futures):
            try:
                record = future.result()
                old = previous.get(record['id'], {})
                if record['status'] == 'existing' and old.get('sha256') == record.get('sha256'):
                    record = {**old, **record}
            except Exception as exc:
                record = {'id': futures[future], 'status': 'failed', 'errors': [{'error': str(exc)}]}
            records.append(record)
            args.manifest.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
            print(json.dumps({key: record[key] for key in ('id', 'status', 'pages', 'identity_check', 'errors') if key in record}), flush=True)
    duplicates = len([r for r in records if r.get('sha256')]) - len({r['sha256'] for r in records if r.get('sha256')})
    print(json.dumps({'selected': len(articles), 'successful': sum(r['status'] != 'failed' for r in records), 'duplicate_files': duplicates}), flush=True)
    return int(duplicates > 0 or any(r['status'] == 'failed' for r in records))


if __name__ == '__main__':
    raise SystemExit(main())
