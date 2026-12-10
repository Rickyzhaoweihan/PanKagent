import asyncio, tempfile, unittest
from simple_agent.workflow import Workflow
class Transport:
 async def get(self,path):
  return {'release_id':'test','question':'Which signal?','answer':'Recorded fallback','template_rows':[{'searched_variant_pip':0.2}],
   'evidence':{'graph_version':'test','nodes':[{'id':'rs1','labels':['Variant'],'properties':{}},{'id':'g','labels':['Gene'],'properties':{}}],
   'edges':[{'id':'a'*32,'type':'PART_OF_QTL_SIGNAL','source':'rs1','target':'g','properties':{}}]}}
class Pack:
 def view(self,**kwargs):return {'release':'test','relations':kwargs['relations']}
class TemplateTests(unittest.IsolatedAsyncioTestCase):
 async def check_case(self,fail):
  calls=[]
  async def formatter(q,result,on_delta=None):
   calls.append(result)
   if fail:raise RuntimeError('AI down')
   return {'answer':'Formatted result','model':'test'}
  with tempfile.TemporaryDirectory() as d:
   w=Workflow(None,d,formatter,graph_release='test');w.template_transport=Transport();w.template_schema=Pack()
   body={'template_id':'qtl_by_gene','parameters':{'edge_id':'a'*32}}
   created=await w.create_template(body);rid=created['result_id'].split(':')[0]
   await w.tasks[rid]
   again=await w.create_template(body);self.assertEqual(created['result_id'],again['result_id'])
   self.assertEqual(len(calls),1);self.assertEqual(calls[0]['schema_context']['release'],'test')
   value=w.projection(rid,'final')
   self.assertEqual(value['answer'],'Recorded fallback' if fail else 'Formatted result')
   self.assertEqual(value['source']['kind'],'template');self.assertEqual(len(value['combined_query_result']['edges']),1)
   self.assertEqual(value['component_status']['answer'],'available')
   self.assertEqual(bool(value.get('answer_fallback')),fail)
 async def test_formatter(self):await self.check_case(False)
 async def test_ai_down_fallback(self):await self.check_case(True)

 async def test_functional_without_graph(self):
  from unittest.mock import patch, AsyncMock
  received=[]
  evidence={'nodes':[],'edges':[],'rows':[{'time_minutes':0,'mean_response':1.2,'unit':'ng/100 IEQs/min'}],
    'steps':[{'rows':[{'time_minutes':0,'mean_response':1.2}], 'functional_metadata':{'unique_donors':3}}],
    'functional_filters':{'trace_type':'ins_ieq'},'graph_version':'test','completeness':'complete'}
  async def formatter(q,result,on_delta=None):
   from pankagent_query.formatting import prepare
   import json
   body=json.loads(prepare(q,result,'test').body)
   self.assertEqual(body['graph'],{'nodes':[],'edges':[]})
   self.assertEqual(body['selected_object_evidence']['evidence_reads'][0]['functional_metadata']['unique_donors'],3)
   return {'answer':'Functional interpretation','model':'test'}
  async def presentation(e,focus,emit):
   received.append(e)
   return {'status':'available','resources_tabs':{'empirical_evidence':{'image_url':'/plot.png'}}}
  with tempfile.TemporaryDirectory() as d, patch('simple_agent.features.call',new=AsyncMock(return_value={'evidence':evidence,'question':'Interpret secretion','definitions':{}})):
   w=Workflow(None,d,formatter,presentation=presentation,graph_release='test');w.template_transport=Transport()
   made=await w.create_template({'template_id':'functional_traces','parameters':{'trace_type':'ins_ieq'}})
   rid=made['result_id'].split(':')[0]
   await w.tasks[rid]
   await asyncio.gather(*w.presentations.values())
   value=w.projection(rid,'final')
   self.assertEqual(value['answer'],'Functional interpretation')
   self.assertEqual(value['visual_material_kind'],'functional_traces')
   self.assertEqual(value['evidence']['functional_filters'],{'trace_type':'ins_ieq'})
   self.assertEqual(received[0]['rows'],evidence['rows'])
   self.assertEqual(value['resources_tabs']['empirical_evidence']['image_url'],'/plot.png')
