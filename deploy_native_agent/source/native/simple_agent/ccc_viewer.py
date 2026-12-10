"""Display-only CCC projection from the run's already returned, owned evidence."""
import json
import os
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=4)
def cell_vocabulary(config_path):
    try:
        config = json.loads(Path(config_path).read_text())
        pack = json.loads(Path(config['schema_path']).read_text())
        return pack['relations']['CELL_CELL_COMMUNICATION']['evidence_query']['cell_vocabulary']
    except (OSError, KeyError, ValueError):
        return []


def normalized(text):
    return re.sub(r'\s+', ' ', re.sub(r'\bcells?\b', '', str(text).casefold())).strip()


def requested_pair(question, vocabulary):
    """Conservatively accept explicit sender-to-receiver wording, not query params."""
    text = normalized(question)
    directions = re.findall(r'\bfrom\s+(.+?)\s+to\s+(.+)', text)
    if len(directions) != 1:
        return None
    matches = []
    for clause in directions[0]:
        ids = set()
        for entry in vocabulary:
            aliases = [entry.get('source_label'), entry.get('name'), entry.get('id')]
            for alias in filter(None, aliases):
                if re.search(r'(?<!\w)' + re.escape(normalized(alias)) + r'(?!\w)', clause):
                    ids.add(entry['id'])
        matches.append(ids)
    return tuple(next(iter(ids)) for ids in matches) if all(len(ids) == 1 for ids in matches) else None


def annotate_contexts(delivered, result, question='', vocabulary=None):
    edges = {e.get('~id'): e for e in delivered.get('edges', [])
             if e.get('~type') == 'CELL_CELL_COMMUNICATION'}
    if not edges:
        return
    delivered['ccc_cell_type_scope'] = False
    # Never retain stale annotations from an older saved layout/model selection.
    for edge in edges.values():
        edge.pop('ccc_context', None)
        edge.pop('ccc_contexts', None)
    vocabulary = vocabulary if vocabulary is not None else cell_vocabulary(os.environ.get('PANK_NATIVE_CONFIG', ''))
    pair = requested_pair(question, vocabulary)
    if not pair:
        return
    by_id = {entry['id']: entry for entry in vocabulary}
    by_label = {}
    for entry in vocabulary:
        for label in (entry.get('source_label'), entry.get('name')):
            if label:
                by_label.setdefault(normalized(label), set()).add(entry['id'])
    pages = []
    for item in result.get('linked_evidence', []):
        page = item.get('pages', {}).get('ccc_contexts')
        if page:
            pages.append((item.get('ref', {}), page))
    for read in result.get('evidence_reads', []):
        if read.get('table_id') == 'ccc_contexts':
            pages.append((read.get('ref', {}), read.get('response', {})))
    contexts = {}
    for ref, page in pages:
        edge = edges.get(ref.get('id'))
        if not edge or ref != edge.get('ref') or page.get('state', 'available') != 'available' or page.get('has_more'):
            continue
        for row in page.get('records', []):
            if row.get('object_id') != ref['id']:
                continue
            context = dict(row)
            valid = True
            for role, field in (('sender', 'source'), ('receiver', 'target')):
                identity = row.get(role + '_cell_id')
                candidates = by_label.get(normalized(row.get(field, '')), set())
                if not identity and len(candidates) == 1:
                    identity = next(iter(candidates))
                if identity not in by_id or (candidates and candidates != {identity}):
                    valid = False
                    break
                context[role + '_cell_id'] = identity
                context[role + '_cell_name'] = by_id[identity]['name']
            if valid and (context['sender_cell_id'], context['receiver_cell_id']) == pair:
                contexts.setdefault(ref['id'], []).append(context)
    # All CCC edges must have owned evidence for the explicitly requested pair.
    if set(contexts) != set(edges):
        return
    for identity, values in contexts.items():
        edges[identity]['ccc_contexts'] = values
    delivered['ccc_cell_type_scope'] = True


def public_ccc_names(value, key=''):
    """Read-time compatibility for saved results predating the source rename."""
    if isinstance(value, dict):
        return {k: public_ccc_names(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [public_ccc_names(v, key) for v in value]
    if not isinstance(value, str) or key in ('question', 'original_question'):
        return value
    if key == 'data_version' and value == 'M5':
        return 'CCC'
    for old, new in [('PanKbase M5', 'PanKbase CCC'), ('PanKbase’s M5', 'PanKbase CCC'), ("PanKbase's M5", 'PanKbase CCC'), ('JP_CCC:M5:', 'PanKbase_CCC:'),
                     ('ccc_m5_', 'pankbase_ccc_'), ('ccc_M5_', 'pankbase_ccc_'),
                     ('HPAP_M5_ND', 'HPAP_ND'), ('CCC_M5', 'PanKbase_CCC')]:
        value = value.replace(old, new)
    if key in ('map_id', 'description', 'note', 'scope_note'):
        value = re.sub(r'\bM5\b', 'PanKbase CCC', value)
    return value
