"""Freeze a multilingual selection set without consulting semantic rankings."""

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import unicodedata
from contextlib import closing
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from academic_knowledge.bibliography import normalize_doi
from academic_knowledge.projects import digest


def key(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold()) if c.isalnum())


def fingerprint(db):
    h=hashlib.sha256()
    for row in db.execute('SELECT document_id,page_number,text FROM pages ORDER BY document_id,page_number'):
        h.update(json.dumps([row[0],row[1],digest(row[2])],ensure_ascii=False).encode('utf-8'))
    for row in db.execute('SELECT document_id,run_id FROM bibliography_current ORDER BY document_id'):
        h.update(json.dumps(list(row)).encode())
    return h.hexdigest()


def prepare(library):
    titles,dois,names={},{},{}
    for catalog in ['evaluation/pilot/sports_sociology.json','evaluation/pilot/expansion.json']:
        for article in json.loads((ROOT/catalog).read_text(encoding='utf-8'))['articles']:
            language=article.get('language')
            titles[key(article['title'])]=language
            names[article['id']+'.pdf']=language
            if article.get('doi'):
                dois[normalize_doi(article['doi'])]=language
    cases=[]
    with closing(sqlite3.connect((library/'library.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('BEGIN')
        documents=[]
        for doc,name,title,raw in db.execute('''SELECT d.id,d.source_name,d.title,r.metadata_json FROM documents d
            LEFT JOIN bibliography_current c ON c.document_id=d.id
            LEFT JOIN bibliography_runs r ON r.id=c.run_id ORDER BY d.id'''):
            meta=json.loads(raw or '{}')
            language=dois.get(normalize_doi(meta.get('doi',''))) or titles.get(key(meta.get('title') or title)) or names.get(name)
            documents.append((doc,language))
        for language,count in [('es',12),('en',4),('pt',4)]:
            available=[d for d,lang in documents if lang==language]
            if len(available)<count:
                raise ValueError('Not enough catalog-matched documents for '+language)
            for doc in available[:count]:
                pages=list(db.execute('SELECT page_number,text FROM pages WHERE document_id=? AND length(text)>=200 ORDER BY CASE WHEN page_number BETWEEN 2 AND 5 THEN 0 ELSE 1 END,page_number',(doc,)))
                if not pages:
                    raise ValueError('No readable source page for '+doc)
                page,text=pages[0]
                for candidate_page,candidate in pages:
                    match=re.search(r'identidad|identity|identidade|capital social|gender|género|gênero|inclusion|inclusión|participa|desigual|inequal|belong',candidate,re.IGNORECASE)
                    if match:
                        page,text=candidate_page,candidate
                        start=max(0,match.start()-120)
                        break
                else:
                    start=0
                end=min(len(text),start+600)
                quote=text[start:end]
                cases.append({'id':'selection-'+str(len(cases)+1).zfill(2),'catalog_language':language,'case_type':None,
                    'source':{'document_id':doc,'page_number':page,'start_char':start,'end_char':end,'page_sha':digest(text),'quote':quote},
                    'judgment':{'status':'pending','has_known_connection':None,'relevant_sources':[],'note':''}})
        return {'version':1,'library_key':digest(str(library).casefold()),'corpus_sha':fingerprint(db),
                'selection_method':'Catalog-stratified draft; no rankings consulted. Requires human curation.','cases':cases}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=ROOT/'evaluation/private/connections/cases.json')
    args=parser.parse_args()
    report=prepare(args.library.resolve())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as output:
        json.dump(report,output,ensure_ascii=False,indent=2)
    print(json.dumps({'prepared':len(report['cases']),'judgments':'pending','output':str(args.output)}))


if __name__=='__main__':
    main()
