"""Explicit, evidence-grounded concept/argument maps; no inferred scientific edges."""

import json
from collections import Counter

from .knowledge import Knowledge, KINDS
from .projects import Projects
from .snapshots import read_snapshot

GRAPH_LIMIT = 13
GRAPH_EDGE_LIMIT = 30


def build_map(library, *, project=None, term=None, mode='concepts', candidates=False):
    if mode not in ('concepts', 'arguments') or type(candidates) is not bool:
        raise ValueError('Opciones de mapa no válidas')
    with read_snapshot(library) as frozen:
        k = Knowledge(frozen).snapshot(project=project)
        p = Projects(frozen).read(project) if project is not None else None
        terms = {t['id']: t for t in k['terms']}
        if term is not None and term not in terms:
            raise ValueError('Concepto no encontrado')
        raw = k['assertions']
        scoped_terms = {a[key] for a in raw if a['status'] != 'rejected' for key in ('term_id', 'object_term_id') if a[key] is not None}
        if project is not None and term is not None and term not in scoped_terms:
            raise ValueError('Este concepto no tiene afirmaciones en el proyecto seleccionado')
        eligible = {a['id']: a for a in raw if a['status'] != 'rejected' and (candidates or a['status'] == 'reviewed')}
        statements = {i: a for i,a in eligible.items() if a['kind'] in KINDS}
        relation_kind = 'term_relation' if mode == 'concepts' else 'argument_relation'
        relations = [a for a in eligible.values() if a['kind'] == relation_kind]
        if mode == 'arguments':
            relations = [a for a in relations if a['left_id'] in statements and a['right_id'] in statements]
            seeds = {i for i,a in statements.items() if term is None or a['term_id'] == term}
            if term is not None:
                relations = [a for a in relations if a['left_id'] in seeds or a['right_id'] in seeds]
            node_ids = seeds | {a[key] for a in relations for key in ('left_id','right_id')}
            nodes = [{'id': i, 'label': statements[i]['body'], 'term_id': statements[i]['term_id'],
                      'kind': statements[i]['kind'], 'status': statements[i]['status']} for i in node_ids]
            records = {i: statements[i] for i in node_ids}
            source_key, target_key = 'left_id', 'right_id'
        else:
            if term is not None:
                relations = [a for a in relations if term in (a['term_id'],a['object_term_id'])]
                node_ids = {term} | {a[key] for a in relations for key in ('term_id','object_term_id')}
            else:
                node_ids = {a['term_id'] for a in statements.values()} | {a[key] for a in relations for key in ('term_id','object_term_id')}
            nodes = [{'id': i, 'label': terms[i]['label'], 'term_id': i, 'kind': terms[i]['kind'], 'status': 'vocabulary'} for i in node_ids]
            records = {i:a for i,a in statements.items() if a['term_id'] in node_ids}
            source_key, target_key = 'term_id', 'object_term_id'
        records.update({a['id']:a for a in relations})
        titles = {}
        used_documents = {a['document_id'] for a in records.values()} | {s['document_id'] for a in records.values() for s in a['supporting_evidence']}
        for r in frozen.db.execute('''SELECT d.id,d.title,r.metadata_json FROM documents d
            LEFT JOIN bibliography_current c ON c.document_id=d.id
            LEFT JOIN bibliography_runs r ON r.id=c.run_id'''):
            if r['id'] in used_documents:
                meta = json.loads(r['metadata_json'] or '{}')
                titles[r['id']] = meta.get('title') or r['title']
        rendered_records = {}
        for i,a in records.items():
            primary = {key:a[key] for key in ('document_id','page_number','quote','page_sha','start_char','end_char')}
            primary.update({'evidence_id':a['evidence_id'], 'role':'primary', 'title':titles[a['document_id']], 'source_status':a['primary_source_status']})
            sources = [primary]
            for s in a['supporting_evidence']:
                sources.append({**{key:s[key] for key in ('evidence_id','document_id','page_number','quote','page_sha','start_char','end_char','source_status')},
                                'role':'supplementary','title':titles[s['document_id']]})
            rendered_records[i] = {key:a[key] for key in ('id','kind','status','body','term_id','object_term_id','left_id','right_id','predicate','project_id','review_note','attribution')}
            rendered_records[i]['sources'] = sources

    edges = [{'id':a['id'], 'source':a[source_key], 'target':a[target_key], 'predicate':a['predicate'],
              'directed':mode == 'arguments' or a['predicate'] not in ('related_to','distinct_from'),
              'status':a['status']} for a in relations]
    degree = Counter(n for edge in edges for n in (edge['source'],edge['target']))
    nodes.sort(key=lambda n:(-degree[n['id']], n['label'].casefold(),n['id']))
    if mode == 'concepts' and term is not None:
        nodes.sort(key=lambda n:n['id'] != term)
    elif mode == 'arguments' and term is not None:
        nodes.sort(key=lambda n:n['term_id'] != term)
    visible = nodes[:GRAPH_LIMIT]
    visible_ids = {n['id'] for n in visible}
    graph_edges = [a for a in edges if a['source'] in visible_ids and a['target'] in visible_ids][:GRAPH_EDGE_LIMIT]
    choices = [t for t in k['terms'] if project is None or t['id'] in scoped_terms]
    focus_records = [a for a in rendered_records.values() if a['kind'] in KINDS and term is not None and a['term_id'] == term]
    return {'format':'knowledge-map/1', 'scope':{'project':project,'term':term,'mode':mode,'candidates':candidates},
            'project': {'id':p['id'],'title':p['title'],'archived':p['archived']} if p else None,
            'concept_choices':choices,'focus':terms[term] if term is not None else None,
            'focus_records':focus_records, 'nodes':nodes, 'edges':edges,
            'graph_nodes':visible,'graph_edges':graph_edges,'records':rendered_records,
            'coverage':{'nodes':len(nodes),'relationships':len(edges),'graph_nodes':len(visible),'graph_relationships':len(graph_edges),
                        'reviewed_relationships':sum(a['status']=='reviewed' for a in edges),
                        'pending_relationships':sum(a['status']!='reviewed' for a in edges)},
            'note':'Solo relaciones explícitas registradas con evidencias. No se crean enlaces por similitud o coocurrencia. Los conceptos son vocabulario; el estado de revisión corresponde a las afirmaciones y relaciones. Los tamaños y posiciones de los nodos no miden importancia científica.'}
