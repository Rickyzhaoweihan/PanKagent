import os
import tempfile
import unittest
from unittest.mock import patch
from simple_agent import formatter_budget

class CombinedApiBudget(unittest.TestCase):
 def test_formatter_respects_prior_query_spending(self):
  with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'PANK_SHARED_API_BUDGET':'1','PANK_VNEXT_BUDGET_DIR':root,'PANK_VNEXT_BUDGET_USD':'200'}):
   with formatter_budget.db() as db:
    db.execute('INSERT INTO usage VALUES(?,?,?,?,?,?,NULL)',('query','haiku','query',199.99,199.99,0))
   with self.assertRaisesRegex(RuntimeError,'development_budget_exhausted'):
    formatter_budget.reserve({'model':'gpt','max_output_tokens':10000})
   with formatter_budget.db() as db:db.execute('UPDATE usage SET actual=100 WHERE id="query"')
   rid=formatter_budget.reserve({'model':'gpt','max_output_tokens':1000})
   formatter_budget.settle(rid,{'input_tokens':100,'output_tokens':20})
   with formatter_budget.db() as db:
    self.assertAlmostEqual(db.execute('SELECT sum(actual) FROM usage').fetchone()[0],100.0008)
 def test_unknown_usage_keeps_reservation(self):
  with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {'PANK_SHARED_API_BUDGET':'1','PANK_VNEXT_BUDGET_DIR':root,'PANK_VNEXT_BUDGET_USD':'200'}):
   rid=formatter_budget.reserve({'model':'gpt','max_output_tokens':1000})
   formatter_budget.settle(rid,None)
   with formatter_budget.db() as db:
    reserved,actual=db.execute('SELECT reserved,actual FROM usage WHERE id=?',(rid,)).fetchone()
    self.assertGreater(reserved,0);self.assertIsNone(actual)
