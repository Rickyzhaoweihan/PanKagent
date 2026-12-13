import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from pankagent_query import core


class RelatedEdges(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.agent = SimpleNamespace(pack=core.SchemaPack(Path(__file__).resolve().parents[1] / 'schema_pack.json'),
                                     row_cap=20, transport=SimpleNamespace(call=AsyncMock()))
        edges = [dict(id=v, type='SIGNAL_COLOC_WITH', source='g', target='d', properties=dict(
            qtl_type=t, tissue_name='Islet', qtl_signal_id=s, qtl_lead_vars=v,
            gwas_lead_vars='rs3', gwas_signal_id='w__selected'))
            for t,s,v in [('eQTL','a','rs1'), ('exonQTL','b','rs2')]]
        self.graph = dict(nodes=[dict(id='g'),dict(id='d')],edges=edges)
        self.queries = {'q1':dict(graph=self.graph, pattern=dict(nodes=[],edges=[]), cypher='RETURN 1',
                                  parameters={},status='complete')}
        self.sel = [dict(query_id='q1',purpose='requested')]
        self.result = core.handoff(self.queries,self.sel,dict(status='complete', answer='original'))
        self.events = []

    async def check_links(self):
        return await core.complete_links(self.agent,self.result,self.queries,self.sel,self.events,1)

    def response(self, link):
        rel,v,t,_,signal,sub,tissue = link
        props = dict(credible_set_id='PanKbase:test:'+signal, qtl_type=sub,tissue_name=tissue)
        e = dict(id='hit'+v,type=rel,source=v,target=t,properties=props)
        return dict(status='complete',graph=dict(nodes=[dict(id=v),dict(id=t)],edges=[e]))

    async def test_shared_lead_and_exact_match(self):
        links = list(dict.fromkeys(core.coloc_links(self.graph['edges'])))
        data = [self.response(link) for link in links]
        self.agent.transport.call.side_effect = data
        r = await self.check_links()
        self.assertEqual(len(r['graph']['edges']), 5)
        self.assertEqual(r['answer'],'original')
        self.assertEqual(self.agent.transport.call.await_count,3)
        self.assertEqual([s['purpose'] for s in r['selected_queries']],['requested']+['context']*3)
        self.result = r
        self.assertIs(await self.check_links(),r)
        self.assertEqual(self.agent.transport.call.await_count,3)

    async def test_wrong_set_timeout_and_error_preserve_answer(self):
        row = self.response(next(core.coloc_links(self.graph['edges'])))
        row['graph']['edges'][0]['properties']['credible_set_id'] = 'db:wrong'
        self.agent.transport.call.side_effect = [row,TimeoutError(),ValueError()]
        self.assertIs(await self.check_links(),self.result)
        self.assertEqual(len(self.queries),1)
        self.assertEqual([e['status'] for e in self.events],['unverified','skipped','skipped'])

    async def test_unannotated_noop(self):
        for e in self.graph['edges']:
            e['properties'] = {}
        self.assertIs(await self.check_links(),self.result)
        self.agent.transport.call.assert_not_called()

    async def test_splice_id_with_internal_colons(self):
        link = ('PART_OF_QTL_SIGNAL','rs1','g','Gene','g__chr7:123:456:clu_5__credibleSet2','sQTL','Pancreas')
        e = self.response(link)['graph']['edges'][0]
        self.assertTrue(core.matches_link(e, link))
        e['properties']['credible_set_id'] = e['properties']['credible_set_id'].replace('123:', '999:')
        self.assertFalse(core.matches_link(e, link))
