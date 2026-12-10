import tempfile, unittest
from simple_agent.workflow import Workflow

class ViewerRoles(unittest.TestCase):
 def test_primary_nodes_win_over_cached_layout_focus(self):
  def graph(ids): return {'nodes':[{'id':i,'labels':['Gene'],'properties':{}} for i in ids], 'edges':[]}
  result={'graph':graph(['a','b','c']),'status':'complete'}
  run={'run_id':'r','plan_id':'p','question':'q','status':'completed','_confirmed':True,'_result':result,
       '_approved_result':{'graph':graph(['a','b'])},'_committed_result':result,
       'plan':{'interpreted_question':'q'},'preview':{'confirmation_eligible':True,'evidence':{}},
       '_presentation':{'final':{'presentation':{'xy_json':{i:{'x':0,'y':0,'Level':'Neighbor'} for i in ['a','b','c']}}}}}
  with tempfile.TemporaryDirectory() as d:
   w=Workflow(None,d,graph_release='test');w.runs['r']=run
   out=w.projection('r','final')
  self.assertEqual(out['core_nodes'],['a','b'])
  self.assertEqual([out['xy_json'][i]['Level'] for i in ['a','b','c']],['Core','Core','Neighbor'])
  self.assertEqual(run['_presentation']['final']['presentation']['xy_json']['a']['Level'],'Neighbor')
