"""Same-loop follow-ups retain grounding without expanding delivered graphs."""
import asyncio
import copy
import tempfile
import unittest
import test_contract
from test_contract import query, select, finish, pattern, call
from pankagent_query.core import validate_followups, Feedback
from simple_agent.workflow import Workflow, router

CANDIDATE = {'question': 'Which recorded contexts distinguish these objects?', 'query_ids': ['q1'], 'rationale': 'Observed records have comparable context.'}

class Followups(unittest.IsolatedAsyncioTestCase):
    setUp = test_contract.Contract.setUp
    tearDown = test_contract.Contract.tearDown
    run_steps = test_contract.Contract.run_steps

    async def test_same_second_loop_and_unselected_probe(self):
        seed, _ = await self.run_steps([query(), select(), finish('complete')], True)
        done = finish('complete')
        candidate = {**CANDIDATE, 'query_ids': ['q2']}
        done[0]['input']['follow_up_candidates'] = [candidate]
        result, _ = await self.run_steps([query('diagnostic', pattern('LINK_B')), done, call('review_followups', {'decisions':[{'index':0,'supported':True,'reason':'Observed relationship supports this extension.'}]})], True, seed)
        self.assertEqual(result['follow_up_questions'], [candidate['question']])
        self.assertEqual(result['follow_up_candidates'], [candidate])
        self.assertEqual(result['selected_queries'], seed['selected_queries'])
        self.assertEqual(result['graph'], seed['graph'])
        self.assertEqual(result['_query_results']['q2']['purpose'], 'diagnostic')

    async def test_second_loop_receives_original_condition_bindings(self):
        seed, _ = await self.run_steps([query(), select(), finish('complete')], True)
        seed['condition_audit'] = [{'condition': 'requested context only', 'binding': 'record.context = selected-context'}]
        seed['unfulfilled_conditions'] = ['unverified secondary constraint']
        before = copy.deepcopy(seed)
        done = finish('complete'); done[0]['input']['follow_up_candidates'] = []
        result, transport = await self.run_steps([done], True, seed)
        import json
        messages = next(args['messages'] for action, args in transport.calls if action == 'model')
        task = next(json.loads(m['content']) for m in messages if m['role'] == 'user' and isinstance(m['content'], str) and '"extension_task"' in m['content'])
        self.assertEqual(task['condition_audit'], before['condition_audit'])
        self.assertEqual(task['unfulfilled_conditions'], before['unfulfilled_conditions'])
        self.assertEqual(seed, before)
        self.assertEqual(result['graph'], before['graph'])

    def test_rejects_unknown_empty_failed_and_duplicate_basis(self):
        for queries in [{}, {'q1': {'status':'empty','graph': {'nodes':[],'edges':[]}}}, {'q1': {'status':'failed','graph': {'nodes':[{}]}}}]:
            with self.assertRaises(Feedback): validate_followups([CANDIDATE], queries)
        queries = {'q1': {'status':'complete','graph': {'nodes':[{}]}}}
        with self.assertRaises(Feedback): validate_followups([CANDIDATE]*2, queries)
        with self.assertRaises(Feedback): validate_followups([{**CANDIDATE,'query_ids':[]}], queries)
        self.assertEqual(validate_followups([], queries), [])

    async def test_existing_events_snapshot_projection_and_followup_session(self):
        result, _ = await self.run_steps([query(), select(), finish('complete')], True)
        seen_history=[]
        async def runner(question, history, *args, phase='prepare', **kwargs):
            seen_history.append(copy.deepcopy(history))
            value=copy.deepcopy(result)
            if phase == 'enrich': value['follow_up_questions']=[CANDIDATE['question']]
            return value
        async def formatter(*args, **kwargs): return {'answer':'Observed answer. [G1]'}
        with tempfile.TemporaryDirectory() as directory:
            w=Workflow(runner,directory,formatter=formatter,graph_release='fixture')
            try:
                admitted=w.create('Original question',include_literature=False)
                rid=admitted['run_id'];await w.tasks[rid]
                w.confirm(rid);await w.tasks[rid]
                snap=w.snapshot(rid)
                self.assertEqual(snap['evidence']['follow_up_questions'],[CANDIDATE['question']])
                self.assertTrue(snap['followup_ready'])
                final=next(e for e in w.runs[rid]['_events'] if e['type']=='graph_answer' and not e['payload'].get('delta'))
                self.assertEqual(final['payload']['evidence'],snap['evidence'])
                self.assertEqual(w.projection(rid,'final')['evidence'],snap['evidence'])
                restored=Workflow(runner,directory,formatter=formatter,graph_release='fixture')
                self.assertEqual(restored.snapshot(rid)['evidence'],snap['evidence'])
                create=next(r.endpoint for r in router(w).routes if r.path=='/agent/v2/plans' and 'POST' in r.methods)
                child=await create({'question': CANDIDATE['question'],'session_id':snap['session_id'],'include_literature':False})
                await w.tasks[child['run_id']]
                self.assertEqual(child['session_id'],snap['session_id'])
                self.assertEqual(seen_history[-1][0]['answer'],'Observed answer. [G1]')
            finally:
                for task in w.clocks.values(): task.cancel()
                await asyncio.gather(*w.clocks.values(),return_exceptions=True)

    async def test_unverified_suggestion_does_not_change_answer_or_graph(self):
        seed, _ = await self.run_steps([query(), select(), finish('complete')], True)
        done = finish('complete'); done[0]['input']['follow_up_candidates'] = [CANDIDATE]
        result, transport = await self.run_steps([done, call('review_followups', {'decisions':[
            {'index':0,'supported':False,'reason':'Requested second relationship and comparison are not observed.'}]})], True, seed)
        self.assertEqual(result['follow_up_questions'], [])
        self.assertEqual(result['graph'], seed['graph'])
        self.assertEqual(result['follow_up_review']['status'], 'reviewed')
        import json
        review = next(args for action,args in transport.calls if action == 'model' and args['tools'][0]['name'] == 'review_followups')
        body = json.loads(review['messages'][0]['content'])
        self.assertEqual(body['original_question'], 'original scope')
        self.assertEqual(body['executed_evidence']['q1']['graph'], seed['_query_results']['q1']['graph'])

    async def test_malformed_review_fails_closed(self):
        seed, _ = await self.run_steps([query(), select(), finish('complete')], True)
        done=finish('complete');done[0]['input']['follow_up_candidates']=[CANDIDATE]
        for decisions in [[], [{'index':4,'supported':True,'reason':'bad index'}],
                          [{'index':0,'supported':'false','reason':'wrong type'}]]:
            result,_=await self.run_steps([done,call('review_followups',{'decisions':decisions})],True,seed)
            self.assertEqual(result['follow_up_questions'],[])
            self.assertEqual(result['follow_up_review']['status'],'unavailable')
