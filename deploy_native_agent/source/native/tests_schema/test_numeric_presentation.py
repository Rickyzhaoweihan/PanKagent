import copy,json,unittest
from pankagent_query.formatting import prepare

class NumericPresentation(unittest.TestCase):
 def test_style_does_not_round_or_mutate_evidence(self):
  source={'schema_context':{'release':'test'},'graph':{'nodes':[], 'edges':[{'p_adj':1.09741666546831e-5,'p_value':0.0,'log2fc':-2.86302033862833,'donors':35}]}}
  before=copy.deepcopy(source)
  prepared=prepare('SKAP2',source,'test')
  self.assertEqual(json.loads(prepared.body)['graph'],source['graph'])
  self.assertEqual(source,before)
  self.assertIn('1.097 × 10⁻⁵',prepared.system[0]['text'])
  self.assertIn('<0.01',prepared.system[0]['text'])
  self.assertEqual(prepared.profile['numeric_presentation_version'],'scientific-times-ten-v2')
