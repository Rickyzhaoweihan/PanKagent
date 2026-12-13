import unittest
from pankagent_query import core, formatting


class ColocPromptTest(unittest.TestCase):
    def test_membership_checks_apply_to_general_and_variant_questions(self):
        for term in ('SIGNAL_COLOC_WITH', 'PART_OF_GWAS_SIGNAL', 'molecular quantitative trait locus membership',
                     'gwas_lead_vars', 'gwas_signal_id', 'nonlead'):
            self.assertIn(term, core.SYSTEM)
        self.assertNotIn('rs13393590', core.SYSTEM)
        self.assertIn("PART_OF_GWAS_SIGNAL", core.ENRICHMENT)

    def test_formatter_does_not_infer_membership(self):
        self.assertIn('verified GWAS membership edge', formatting.SYSTEM)
        self.assertIn('nonlead membership', formatting.SYSTEM)
