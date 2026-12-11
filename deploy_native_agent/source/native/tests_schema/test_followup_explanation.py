import asyncio
import copy
import json
import tempfile
import unittest
import test_contract
from test_contract import Transport, call, query, select, finish
from pankagent_query.core import Agent
from pankagent_query.formatting import prepare
from simple_agent.workflow import Workflow, router
from fastapi import HTTPException

HISTORY = [{"question": "Which variants support this signal?", "answer": "The variant has PIP 0.2545.",
            "metapath": {"obsolete": True}, "context_identity": {"schema_hash": "older"}}]

def explanation():
    return call('finish', {'status':'complete', 'answer_mode':'explanation',
        'standardized_question':'Explain the metric in the previous result.',
        'answer':'Explain the recorded metric using its schema definition.', 'follow_up_candidates':[]})

class Explanation(unittest.IsolatedAsyncioTestCase):
    setUp = test_contract.Contract.setUp
    tearDown = test_contract.Contract.tearDown

    async def test_schema_explanation_without_graph_and_formatter_context(self):
        t=Transport([call('schema', {'relations':['MEMBER']}), explanation()])
        result=await Agent(self.pack,t).run('What does that metric mean?', HISTORY)
        initial = next(args['messages'] for action, args in t.calls if action == 'model')
        self.assertIn('PIP 0.2545', initial[-1]['content'])
        self.assertIn('Current follow-up:', initial[-1]['content'])
        self.assertEqual(result['answer_mode'],'explanation')
        self.assertEqual(result['graph'],{'nodes':[], 'edges':[]})
        self.assertFalse(any(action=='query' for action,_ in t.calls))
        body=json.loads(prepare('What does that metric mean?',result,'fixture').body)
        self.assertIn('PIP 0.2545',body['conversation_context'][0]['answer'])
        self.assertNotIn('metapath',body['conversation_context'][0])
        self.assertIn('MEMBER',body['schema_context']['relations'])
        self.assertNotIn('evidence_id',body)

    async def test_explanation_requires_history_and_targeted_schema(self):
        for history,steps in [([], [call('schema',{'relations':['MEMBER']}),explanation()]),
                              (HISTORY,[explanation()])]:
            t=Transport(steps+[call('finish',{'status':'needs_clarification',
                'standardized_question':'Clarify term','answer':'Please clarify the term.'})])
            result=await Agent(self.pack,t).run('What is it?',history)
            self.assertEqual(result['status'],'needs_clarification')
            self.assertIn('explanation',result['error_records'][0]['message'])

    async def test_explicit_entity_query_remains_graph(self):
        t=Transport([query(),select(),finish('complete')],nonempty=True)
        result=await Agent(self.pack,t).run('Tell me about the gene PIP',HISTORY)
        self.assertNotEqual(result.get('answer_mode'),'explanation')
        self.assertTrue(any(action=='query' for action,_ in t.calls))

    async def test_workflow_confirmation_projection_and_parent_scope(self):
        t=Transport([call('schema',{'relations':['MEMBER']}),explanation()])
        result=await Agent(self.pack,t).run('What is PIP?',HISTORY)
        seen=[]
        async def runner(question,history,*args,**kwargs):
            seen.append((copy.deepcopy(history),kwargs.get('phase','prepare')))
            return copy.deepcopy(result)
        async def formatter(*args,**kwargs):return {'answer':'The metric definition.'}
        with tempfile.TemporaryDirectory() as directory:
            w=Workflow(runner,directory,formatter=formatter,graph_release='fixture')
            try:
                first=w.create('First question',history=HISTORY,include_literature=False)
                await w.tasks[first['run_id']]
                self.assertEqual(w.snapshot(first['run_id'])['plan']['answer_mode'],'explanation')
                w.confirm(first['run_id']);await w.tasks[first['run_id']]
                self.assertEqual(w.snapshot(first['run_id'])['status'],'completed')
                self.assertEqual([phase for _,phase in seen],['prepare'])
                self.assertEqual(w.request_presentation(first['run_id'],'final')['component_status']['resources'],'not_requested')
                later=w.create('Later unrelated question',first['session_id'],HISTORY,False)
                await w.tasks[later['run_id']];w.confirm(later['run_id']);await w.tasks[later['run_id']]
                create=next(r.endpoint for r in router(w).routes if r.path=='/agent/v2/plans' and 'POST' in r.methods)
                child=await create({'question':'What does it mean?','session_id':first['session_id'],
                    'parent_run_id':first['run_id'],'include_literature':False})
                await w.tasks[child['run_id']]
                self.assertEqual([h['question'] for h in seen[-1][0]],['First question'])
                isolated=await create({'question':'New question','session_id':first['session_id'],
                    'parent_run_id':first['run_id'],'include_context':False,'include_literature':False})
                await w.tasks[isolated['run_id']]
                self.assertEqual(seen[-1][0],[])
                with self.assertRaises(HTTPException):
                    await create({'question':'What?','session_id':'wrong-session','parent_run_id':first['run_id']})
            finally:
                for task in w.clocks.values():task.cancel()
                await asyncio.gather(*w.clocks.values(),return_exceptions=True)
