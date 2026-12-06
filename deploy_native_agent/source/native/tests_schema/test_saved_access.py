import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from saved_access import SavedEvidenceAccess,contains_restricted_record

POLICY={'version':'saved-evidence-access-v1','node_labels':['donor'],'id_prefixes':['HPAP-'],
        'restricted_fields':['bmi','race']}

class SavedAccessTests(unittest.IsolatedAsyncioTestCase):
    async def exercise(self,path,body=None):
        forwarded=[];sent=[]
        async def downstream(scope,receive,send):forwarded.append((await receive())['body'])
        runs={'private-run':{'plan_id':'private-plan','session_id':'private-chat',
            '_result':{'graph':{'nodes':[{'labels':['donor'],'properties':{'id':'HPAP-fixture','bmi':24}}]}}},
            'later-run':{'plan_id':'later-plan','session_id':'private-chat','_history':[{'answer':'earlier text'}]},
            'public-run':{'plan_id':'public-plan','session_id':'public-chat'}}
        original=json.dumps(runs,sort_keys=True)
        workflow=SimpleNamespace(runs=runs,requests={'private-request':{'run_id':'private-run'}})
        gate=SavedEvidenceAccess(downstream,[workflow],POLICY)
        raw=json.dumps(body).encode() if body is not None else b''
        async def receive():return {'type':'http.request','body':raw,'more_body':False}
        async def send(message):sent.append(message)
        await gate({'type':'http','path':path},receive,send)
        self.assertEqual(json.dumps(runs,sort_keys=True),original)
        return forwarded,sent,raw

    async def test_record_plan_request_stream_result_and_retry_routes_are_denied(self):
        for path in ('/results/private-run:final','/agent/v2/runs/private-run',
            '/agent/v2/runs/private-run/events','/agent/v2/plans/private-plan',
            '/agent/v2/requests/private-request','/agent/v2/runs/private-run/retry-format',
            '/results/later-run:final'):
            forwarded,sent,_=await self.exercise(path)
            self.assertFalse(forwarded);self.assertEqual(sent[0]['status'],403)
            self.assertNotIn(b'24',sent[1]['body'])

    async def test_body_routes_and_parent_context_are_denied(self):
        for body in ({'run_id':'private-run'},{'request_id':'private-request'},
                     {'parent_run_id':'private-run'},{'result_id':'private-run:final'}):
            forwarded,sent,_=await self.exercise('/results',body)
            self.assertFalse(forwarded);self.assertEqual(sent[0]['status'],403)

    async def test_unrelated_history_and_new_queries_are_preserved(self):
        for path,body in (('/results/public-run:final',None),('/agent/v2/plans',{'question':'public question'})):
            forwarded,sent,raw=await self.exercise(path,body)
            self.assertEqual(forwarded,[raw]);self.assertFalse(sent)

    def test_removed_samples_are_private_even_without_a_donor_record(self):
        policy={**POLICY,'removed_node_labels':['Sample_node','sample']}
        self.assertTrue(contains_restricted_record({'~id':'sample-fixture','~labels':['Sample_node'], '~properties':{'data_modality':'scRNA-seq'}},policy))
        self.assertFalse(contains_restricted_record({'labels':['Gene'],'properties':{'id':'gene'}},policy))
        self.assertFalse(contains_restricted_record({'labels':['Sample_node'],'relations':['HAS_SAMPLE']},policy))

    def test_public_donor_fields_and_unrelated_entities_do_not_trigger_policy(self):
        self.assertFalse(contains_restricted_record({'labels':['donor'],'properties':{'id':'HPAP-fixture','sex':'Female','age':30}},POLICY))
        self.assertFalse(contains_restricted_record({'labels':['Gene'],'properties':{'id':'gene','race':'a recorded unrelated field'}},POLICY))
        self.assertTrue(contains_restricted_record({'id':'HPAP-fixture','bmi':None},POLICY))
        self.assertTrue(contains_restricted_record({'~id':'HPAP-fixture','~labels':['donor'], '~properties':{'bmi':None}},POLICY))
        self.assertTrue(contains_restricted_record({'labels':'donor;Metadata','properties':{'id':'x','race':'recorded'}},POLICY))

if __name__=='__main__':unittest.main()
