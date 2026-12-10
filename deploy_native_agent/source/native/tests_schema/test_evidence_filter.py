import asyncio,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pankagent_query.evidence_filter import filter_evidence
class Checks(unittest.IsolatedAsyncioTestCase):
 async def test_exact_owners_and_filters(self):
  refs=[{'kind':'edge','type_id':'Link__A__B','id':str(i)} for i in range(3)]
  parent={'graph':{'nodes':[{'id':str(i)} for i in range(4)],'edges':[{'id':str(i),'ref':refs[i],'type':'Link','source':str(i),'target':str(i+1)} for i in range(3)]},'status':'partial','standardized_question':'scope','pattern':{'nodes':[],'edges':[{}]}}
  class T:
   async def call(self,action,args):
    assert args['ref'] in refs and args['filters']=={'role':'supporting'}
    return {'records':[{'score':1}] if args['ref']['id']=='1' else [],'has_more':False}
  r,o=await filter_evidence(T(),parent,{'query_id':'q1','edge_type':'Link','table_id':'contexts','filter_alternatives':[{'role':'supporting'}]})
  self.assertEqual([e['id'] for e in r['graph']['edges']],['1']);self.assertEqual([n['id'] for n in r['graph']['nodes']],['1','2']);self.assertEqual(r['status'],'partial');self.assertEqual(len(r['evidence_reads']),1)
 async def test_failed_evidence_not_empty(self):
  class T:
   async def call(self,*a):raise RuntimeError('unavailable')
  p={'pattern':{'edges':[{}]},'graph':{'edges':[{'type':'Link','ref':{}}]}}
  with self.assertRaises(RuntimeError):await filter_evidence(T(),p,{'edge_type':'Link','table_id':'t','filter_alternatives':[{}]})
if __name__ == '__main__': unittest.main()
