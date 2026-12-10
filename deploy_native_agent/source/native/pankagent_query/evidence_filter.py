"""Bounded evidence filtering over already-owned edges, independent of dataset semantics."""
import asyncio
import copy
from .evidence import merge_owned

async def filter_evidence(transport, parent, args):
    if len(parent.get('pattern', {}).get('edges', [])) != 1:
        raise ValueError('Evidence filtering requires a single-edge candidate pattern; it does not preserve multi-edge path conjunctions.')
    edges = [e for e in parent['graph']['edges'] if e['type'] == args['edge_type']]
    offset, limit = args.get('offset', 0), args.get('limit', 50)
    batch = edges[offset:offset+limit]
    gate = asyncio.Semaphore(4)
    async def read(edge):
        reads = []
        async with gate:
            for filters in args['filter_alternatives']:
                request = {'ref': edge['ref'], 'table_id': args['table_id'], 'filters': filters, 'limit': 20}
                if args.get('fields'): request['fields'] = args['fields']
                response = await transport.call('evidence', request)
                if response.get('state') in ('temporarily_unavailable', 'no_record') or 'records' not in response:
                    raise ValueError('Evidence read did not return a valid record page')
                reads.append({'ref': edge['ref'], 'table_id': args['table_id'], 'request': request, 'response': response})
        return edge, reads
    # Any failed owner aborts this batch. It is never silently counted as empty.
    items = await asyncio.gather(*(read(e) for e in batch))
    matched = [(e, rs) for e, rs in items if any(r['response']['records'] for r in rs)]
    kept = [e for e, _ in matched]
    ids = {e[k] for e in kept for k in ('source', 'target')}
    graph = {'nodes': [n for n in parent['graph']['nodes'] if n['id'] in ids], 'edges': kept}
    next_offset = offset+len(batch) if offset+len(batch) < len(edges) else None
    reads = [r for _, rs in matched for r in rs if r['response']['records']]
    partial = parent['status'] == 'partial' or offset > 0 or next_offset is not None or any(r['response'].get('has_more') for r in reads)
    coverage = {'parent_query_id': args['query_id'], 'parent_status': parent['status'],
                'retained_owners': len(edges), 'examined_owners': len(batch), 'owner_offset': offset,
                'next_owner_offset': next_offset, 'matched_owners': len(kept),
                'table_id': args['table_id'], 'filter_alternatives': copy.deepcopy(args['filter_alternatives'])}
    result = {**copy.deepcopy(parent), 'graph': graph, 'purpose': 'requested',
              'status': 'partial' if partial else ('complete' if kept else 'empty'),
              'truncated': partial, 'row_count': len(kept), 'next_offset': None,
              'evidence_reads': reads, 'linked_evidence': merge_owned(parent.get('linked_evidence', []), graph),
              'condition_contract': {'graph_scope': 'Retained matching edges and endpoints only; not the full parent pattern.', 'evidence_filter': coverage},
              'provenance': {'parent': parent.get('provenance'), 'evidence_filter': coverage},
              'standardized_question': parent['standardized_question']}
    output = {'status': result['status'], 'coverage': coverage, 'node_count': len(graph['nodes']),
              'edge_count': len(kept), 'graph_sample': {k:v[:6] for k,v in graph.items()},
              'matching_evidence': reads[:8], 'delivery': 'All matching records retained; select this query for output. Parent Cypher describes candidate retrieval; evidence_filter supplies the additional row constraints.'}
    return result, output
