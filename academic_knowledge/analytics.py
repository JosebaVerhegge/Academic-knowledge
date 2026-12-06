"""Corpus-scoped knowledge analytics and literal mention candidates, without a model."""

import json
import re
from collections import Counter, defaultdict
from itertools import combinations

from .knowledge import KINDS, Knowledge, normalized
from .projects import digest

PAIR_TERM_LIMIT = 50


class KnowledgeAnalytics:
    def __init__(self, library):
        self.library = library
        self.knowledge = Knowledge(library)

    def _corpus(self, project):
        with self.library.connect() as db:
            if project is not None and db.execute('SELECT 1 FROM projects WHERE id=?', (project,)).fetchone() is None:
                raise ValueError('Unknown research project')
            rows = db.execute('''SELECT d.id,d.title,r.metadata_json FROM documents d
                LEFT JOIN bibliography_current c ON c.document_id=d.id
                LEFT JOIN bibliography_runs r ON r.id=c.run_id
                WHERE (? IS NULL OR EXISTS (SELECT 1 FROM project_documents pd WHERE pd.project_id=? AND pd.document_id=d.id))
                ORDER BY d.id''', (project,project))
            return {r['id']: {'document_id':r['id'], 'title':m.get('title') or r['title'],
                'year':m.get('year') if type(m.get('year')) is int else None}
                for r in rows for m in [json.loads(r['metadata_json'] or '{}')]}

    @staticmethod
    def _eligible(row, include_candidates):
        return row['kind'] in KINDS and (row['status']=='reviewed' or
            (include_candidates and row['status']=='candidate'))

    def summary(self, project=None, domain=None, include_candidates=False):
        data = self.knowledge.snapshot(project)
        corpus = self._corpus(project)
        if domain is not None and domain not in {d['id'] for d in data['domains']}:
            raise ValueError('Unknown domain')
        terms = {t['id']:t for t in data['terms'] if domain is None or t['domain_id']==domain}
        grouped = defaultdict(list)
        statuses = Counter()
        for row in data['assertions']:
            if row['kind'] not in KINDS or row['term_id'] not in terms:
                continue
            statuses[row['status']] += 1
            if self._eligible(row,include_candidates):
                if row['document_id'] not in corpus:
                    raise RuntimeError('Corpus changed during analysis; retry')
                grouped[row['term_id']].append(row)
        years = sorted({d['year'] for d in corpus.values()},key=lambda y:(y is None,y or 0))
        year_totals = Counter(d['year'] for d in corpus.values())
        stats, docs_by_term = [], {}
        for key,term in terms.items():
            rows = grouped[key]
            docs = {r['document_id'] for r in rows}
            docs_by_term[key] = docs
            by_year = Counter(corpus[doc]['year'] for doc in docs)
            stats.append({'term':term,'documents':len(docs),'assertions':len(rows),
                'evidence':len({r['evidence_id'] for r in rows}|{s['evidence_id'] for r in rows for s in r['supporting_evidence']}),
                'supplementary_documents':len({s['document_id'] for r in rows for s in r['supporting_evidence']}),
                'by_year':[{'year':year,'documents':by_year[year]} for year in years]})
        stats.sort(key=lambda r:(-r['documents'],normalized(r['term']['label']),r['term']['id']))
        observed = [r['term']['id'] for r in stats if r['documents']]
        pair_terms = observed[:PAIR_TERM_LIMIT]
        pairs = []
        for a,b in combinations(pair_terms,2):
            common = sorted(docs_by_term[a]&docs_by_term[b])
            if common:
                union = docs_by_term[a]|docs_by_term[b]
                pairs.append({'left':a,'right':b,'shared_documents':common,'count':len(common),
                    'jaccard':len(common)/len(union)})
        pairs.sort(key=lambda r:(-r['count'],r['left'],r['right']))
        covered = set().union(*docs_by_term.values())
        return {'scope':{'project':project,'domain':domain},
            'policy':'reviewed_and_candidates' if include_candidates else 'reviewed_only',
            'corpus_documents':len(corpus),'covered_documents':len(covered),
            'corpus_by_year':[{'year':y,'documents':year_totals[y]} for y in years],
            'statement_statuses':dict(statuses),'terms':stats,'cooccurrence':pairs,
            'cooccurrence_coverage':{'observed_terms':len(observed),'included_terms':len(pair_terms)},
            'note':'Document counts use primary sources only; evidence counts include supplementary sources. Counts do not measure term frequency or scientific agreement. Years come from active bibliographic extraction; unknown years stay unknown. Co-occurrence uses the top 50 observed terms.'}

    def compare(self, left, right, project=None, include_candidates=False):
        if left==right:
            raise ValueError('Select two distinct terms')
        data = self.knowledge.snapshot(project)
        terms = {t['id']:t for t in data['terms']}
        if left not in terms or right not in terms:
            raise ValueError('Unknown term')
        corpus = self._corpus(project)
        sides = []
        for term in (left,right):
            rows = [r for r in data['assertions'] if r['term_id']==term and self._eligible(r,include_candidates)]
            docs = sorted({r['document_id'] for r in rows})
            if not set(docs)<=corpus.keys():
                raise RuntimeError('Corpus changed during comparison; retry')
            sides.append({'term':terms[term],'statements':rows,'documents':[corpus[d] for d in docs]})
        a,b = ({d['document_id'] for d in s['documents']} for s in sides)
        return {'project':project,'policy':'reviewed_and_candidates' if include_candidates else 'reviewed_only',
            'corpus_documents':len(corpus),'left':sides[0],'right':sides[1],
            'shared_documents':[corpus[d] for d in sorted(a&b)],
            'note':'A shared document or differing formulation does not establish support or contradiction.'}

    def mentions(self, term, project=None, after=0, page_limit=250, hit_limit=100):
        if type(after) is not int or after<0 or type(page_limit) is not int or not 1<=page_limit<=1000 or type(hit_limit) is not int or not 1<=hit_limit<=500:
            raise ValueError('Invalid page cursor or limits')
        with self.library.connect() as db:
            db.execute('BEGIN')
            if project is not None and db.execute('SELECT 1 FROM projects WHERE id=?',(project,)).fetchone() is None:
                raise ValueError('Unknown research project')
            terms = {r['id']:dict(r) for r in db.execute('SELECT id,domain_id,kind,language,label,scope FROM knowledge_terms')}
            if term not in terms:
                raise ValueError('Unknown term')
            forms = defaultdict(set)
            for key,record in terms.items():
                forms[normalized(record['label'])].add(key)
            for row in db.execute('SELECT term_id,label FROM knowledge_aliases'):
                forms[normalized(row['label'])].add(row['term_id'])
            patterns = [(re.compile(r'(?<!\w)'+r'\s+'.join(re.escape(part) for part in label.split())+r'(?!\w)',re.IGNORECASE),ids)
                        for label,ids in sorted(forms.items()) if label and term in ids]
            condition = '''(? IS NULL OR EXISTS (SELECT 1 FROM project_documents pd
                WHERE pd.project_id=? AND pd.document_id=p.document_id))'''
            total, pending = db.execute('SELECT count(*),coalesce(sum(p.id>?),0) FROM pages p WHERE '+condition,(after,project,project)).fetchone()
            rows = db.execute('''SELECT p.id,p.document_id,p.page_number,p.text,d.title FROM pages p
                JOIN documents d ON d.id=p.document_id WHERE p.id>? AND '''+condition+' ORDER BY p.id LIMIT ?',
                (after,project,project,page_limit)).fetchall()
        results, count, blank, touched, candidate_ids = [],0,0,set(),set()
        for row in rows:
            text = row['text']
            if not text.strip():
                blank += 1
            found = defaultdict(set)
            for pattern,ids in patterns:
                for match in pattern.finditer(text):
                    found[match.span()].update(ids)
            if found:
                touched.add(row['document_id'])
            count += len(found)
            sha = digest(text) if found and len(results)<hit_limit else ''
            for (start,end),ids in sorted(found.items()):
                if len(results)>=hit_limit:
                    break
                candidate_ids.update(ids)
                results.append({'document_id':row['document_id'],'title':row['title'],'page_number':row['page_number'],
                    'start_char':start,'end_char':end,'page_sha':sha,'quote':text[start:end],
                    'context':text[max(0,start-80):min(len(text),end+80)],'candidate_term_ids':sorted(ids),
                    'status':'ambiguous_label' if len(ids)>1 else 'literal_mention'})
        return {'term':terms[term],'project':project,'after_page_id':after,'total_pages':total,
            'scanned_pages':len(rows),'blank_pages':blank,'matched_documents_in_batch':len(touched),
            'next_after_page_id':rows[-1]['id'] if rows and pending>len(rows) else None,
            'matches_in_batch':count,'results_truncated':count>len(results),'results':results,
            'candidate_terms':[terms[k] for k in sorted(candidate_ids)],
            'note':'Literal case-insensitive label/alias matches in extracted text; accents preserved, whitespace flexible. Labels shared by multiple terms remain ambiguous. Not evidence of conceptual use or scientific agreement. Nothing is written to the knowledge base.'}
