"""Project recorded CCC contexts without new inference or evidence queries."""
import json
from functools import lru_cache
from pathlib import Path

@lru_cache(maxsize=1)
def cell_vocabulary():
    try:
        pack = json.loads((Path(__file__).resolve().parents[1] / 'schema_pack.json').read_text())
        return {v['id']: v['name'] for v in pack['relations']['CELL_CELL_COMMUNICATION']['evidence_query']['cell_vocabulary']}
    except (OSError, KeyError, ValueError):
        return {}

def annotate_contexts(delivered, result):
    edges = {e.get('~id'): e for e in delivered.get('edges', [])
             if e.get('~type') == 'CELL_CELL_COMMUNICATION'}
    if not edges:
        return
    delivered['ccc_cell_type_scope'] = False
    contexts = {}
    for read in result.get('evidence_reads', []):
        ref = read.get('ref', {})
        edge = edges.get(ref.get('id'))
        if read.get('table_id') != 'ccc_contexts' or not edge or ref != edge.get('ref'):
            continue
        filters = read.get('request', {}).get('filters', {})
        if not (filters.get('sender_cell_id') and filters.get('receiver_cell_id')):
            continue
        delivered['ccc_cell_type_scope'] = True
        for row in read.get('response', {}).get('records', []):
            if row.get('object_id', ref['id']) != ref['id']:
                continue
            if any(k in row and row[k] != filters[k] for k in ('sender_cell_id', 'receiver_cell_id')):
                continue
            context = {**filters, **row}
            if not all(context.get(k) for k in ('sender_cell_id', 'receiver_cell_id')):
                continue
            for role, field in (('sender', 'source'), ('receiver', 'target')):
                identity = context[role + '_cell_id']
                context[role + '_cell_name'] = cell_vocabulary().get(identity) or context.get(role + '_cell_name') or context.get(field) or identity
            key = (context['sender_cell_id'], context['receiver_cell_id'])
            contexts.setdefault(ref['id'], {})[key] = context
    for identity, values in contexts.items():
        edges[identity]['ccc_contexts'] = list(values.values())
