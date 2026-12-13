import json
import tempfile
import unittest
from simple_agent.workflow import Workflow


class AnswerCacheTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.calls = []
        self.status = 'complete'
        self.source = 'complete'

        async def runner(*args, **kwargs):
            self.calls.append('runner')
            return dict(status=self.status, retrieval_status='complete',
                        metapath={'nodes': [], 'edges': []}, graph={'nodes': [], 'edges': []})

        async def formatter(*args):
            self.calls.append('formatter')
            return dict(answer='Answer', model='fixture')

        async def literature(*args):
            self.calls.append('literature')
            return dict(status='complete', sources={'hirn':dict(status=self.source),
                                                    'glkb':dict(status='no_evidence')})

        self.w = Workflow(runner, tmp.name, formatter, literature, graph_release='release')
        self.w.cache_questions = {'example'}

    async def ask(self, question='example', **kwargs):
        w = self.w
        rid = w.create(question, **kwargs)['run_id']
        await w.tasks[rid]
        run = w.get(rid)
        self.assertEqual(run['status'], 'awaiting_confirmation')
        self.assertNotIn('graph_answer', run)
        w.confirm(rid)
        await w.tasks[rid]
        return run

    async def test_replay(self):
        first = await self.ask(session_id='private-one')
        second = await self.ask(session_id='private-two')
        self.assertTrue(second['answer_cache_hit'])
        self.assertEqual(self.calls, ['runner','runner','formatter','literature'])
        self.assertEqual(second['_events'][-1]['type'], 'terminal')
        public = json.dumps([self.w.snapshot(second['run_id']), second['_events']])
        for field in ['session_id','run_id','plan_id']:
            self.assertNotIn(first[field], public)
        self.assertEqual(second['result_id'], second['run_id'] + ':final')

    async def test_bypass(self):
        await self.ask()
        for options in [dict(history=[{'question':'old'}]), dict(intent={'revision_of':'x'}),
                        dict(include_literature=False), dict(intent={'parent_run_id':'x'}),
                        dict(question='other'), dict(question='other')]:
            self.assertFalse((await self.ask(**options)).get('answer_cache_hit'))
        self.w.graph_release = 'other'
        self.w.cache_ttl = 0
        for _ in range(2):
            self.assertFalse((await self.ask()).get('answer_cache_hit'))

    async def test_no_partial_or_unavailable(self):
        self.status = 'partial'
        await self.ask()
        self.assertFalse(self.w.answer_cache)
        self.status = 'complete'
        self.source = 'unavailable'
        await self.ask()
        self.assertFalse(self.w.answer_cache)
