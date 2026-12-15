"""Measure the local connection API; pending judgments never become relevance metrics."""

import argparse
import http.client
import json
import math
import sqlite3
import statistics
import sys
import time
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from evaluation.connections.prepare import fingerprint
from academic_knowledge.sources import capture


class TokenParser(HTMLParser):
    token=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='input' and attrs.get('name')=='csrf':
            self.token=attrs.get('value')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--cases',type=Path,default=ROOT/'evaluation/private/connections/cases.json')
    parser.add_argument('--output',type=Path,default=ROOT/'evaluation/private/connections/diagnostic.json')
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--diagnostic',action='store_true')
    args=parser.parse_args()
    if not 1<=args.port<=65535:
        parser.error('Invalid local port')
    frozen=json.loads(args.cases.read_text(encoding='utf-8'))
    if not frozen['cases']:
        parser.error('No evaluation cases')
    if not args.diagnostic and any(c['judgment']['status']!='reviewed' or type(c['judgment']['has_known_connection']) is not bool for c in frozen['cases']):
        parser.error('Complete the independent judgments first, or use --diagnostic for technical measurements only.')
    library=args.library.resolve()
    with closing(sqlite3.connect((library/'library.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        if fingerprint(db)!=frozen['corpus_sha']:
            parser.error('The corpus changed; create a new evaluation revision.')
        for case in frozen['cases']:
            for s in [case['source'],*case['judgment']['relevant_sources']]:
                capture(db,s['document_id'],s['page_number'],s['quote'],s['start_char'],s['page_sha'])
    connection=http.client.HTTPConnection('127.0.0.1',args.port,timeout=30)
    try:
        connection.request('GET','/')
        response=connection.getresponse();html=response.read().decode('utf-8')
        if response.status!=200:
            parser.error('Local interface is not ready')
        tokens=TokenParser();tokens.feed(html)
        if not tokens.token:
            parser.error('Local CSRF token unavailable')
        measurements=[]
        for case in frozen['cases']:
            source=case['source']
            fields={'csrf':tokens.token,'document':source['document_id'],'page':source['page_number'],
                'quote':source['quote'],'start':source['start_char'],'page_sha':source['page_sha'],'scope':'library'}
            began=time.perf_counter()
            connection.request('POST','/connections',urlencode(fields).encode('utf-8'),{'Content-Type':'application/x-www-form-urlencoded','Origin':'http://127.0.0.1:'+str(args.port)})
            response=connection.getresponse();report=json.loads(response.read())
            elapsed=time.perf_counter()-began
            if response.status!=200 or report['library_key']!=frozen['library_key']:
                raise ValueError('Connection failed or the server is using another library: '+str(report.get('error','')))
            with closing(sqlite3.connect((library/'library.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
                for hit in report['results']:
                    capture(db,hit['document_id'],hit['page_number'],hit['quote'],hit['start_char'],hit['page_sha'])
            if len({h['publication_key'] for h in report['results']})!=len(report['results']):
                raise ValueError('Duplicate publications in results')
            measurements.append({'case':case['id'],'seconds':elapsed,'report':report})
    finally:
        connection.close()
    with closing(sqlite3.connect((library/'library.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
        if fingerprint(db)!=frozen['corpus_sha']:
            raise ValueError('The corpus changed during measurement.')
    times=sorted(r['seconds'] for r in measurements)
    output={'mode':'technical_diagnostic' if args.diagnostic else 'annotated_evaluation','cases':len(measurements),
        'median_seconds':statistics.median(times),'p95_seconds':times[max(0,math.ceil(.95*len(times))-1)],
        'all_sources_checked':True,'corpus_sha':frozen['corpus_sha'],'results':measurements,'relevance_metrics':None}
    if not args.diagnostic:
        positives=hits=negative_suggestions=0
        for case,result in zip(frozen['cases'],measurements):
            judgment=case['judgment']
            if judgment['has_known_connection']:
                if not judgment['relevant_sources']:
                    raise ValueError('Positive cases need independently annotated sources.')
                positives+=1
                match=any(h['document_id']==r['document_id'] and h['page_number']==r['page_number'] and h['page_sha']==r['page_sha'] and
                    max(0,min(h['end_char'],r['end_char'])-max(h['start_char'],r['start_char'])) >= .8*(r['end_char']-r['start_char'])
                    for h in result['report']['results'] for r in judgment['relevant_sources'])
                hits+=int(match)
            elif result['report']['results']:
                negative_suggestions+=1
        output['relevance_metrics']={'positive_cases':positives,'positive_hits_at_5':hits,'hit_at_5':hits/positives if positives else None,'negative_cases_with_suggestions':negative_suggestions}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as handle:
        json.dump(output,handle,ensure_ascii=False,indent=2)
    print(json.dumps({key:value for key,value in output.items() if key!='results'}))


if __name__=='__main__':
    main()
