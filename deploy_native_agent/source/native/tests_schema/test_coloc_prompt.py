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

    def test_paired_leads_required_even_for_shared_gwas(self):
        for prompt in (core.SYSTEM, core.ENRICHMENT):
            for field in ('qtl_lead_vars', 'gwas_lead_vars'):
                self.assertIn(field, prompt)
        for field in ('qtl_signal_id', 'qtl_type', 'qtl_locus_name'):
            self.assertIn(field, core.SYSTEM)
        self.assertIn('verified molecular membership', formatting.SYSTEM)

    def test_shared_gwas_does_not_mask_second_molecular_lead(self):
        edges = [dict(type='SIGNAL_COLOC_WITH', source='g', target='d', properties=dict(
            qtl_type=t, qtl_signal_id=s, qtl_lead_vars=v, gwas_lead_vars='rs3', gwas_signal_id='w__selected'))
            for t,s,v in [('eQTL','a','rs1'), ('exonQTL','b','rs2')]]
        queries = {'q': {'graph': {'edges': edges}}}
        def hint():
            return core.missing_coloc_leads(queries, [{'query_id':'q'}])
        self.assertEqual(len(hint()['missing_from_selection']), 3)
        edges.extend([dict(type='PART_OF_GWAS_SIGNAL', source='rs3', target='d', properties=dict(credible_set_id='x:w')),
                      dict(type='PART_OF_QTL_SIGNAL', source='rs2', target='g', properties=dict(credible_set_id='x:b', qtl_type='exonQTL'))])
        self.assertEqual([m['variant'] for m in hint()['missing_from_selection']], ['rs1'])
        edges.append(dict(type='PART_OF_QTL_SIGNAL', source='rs1', target='g', properties=dict(credible_set_id='x:a', qtl_type='eQTL')))
        self.assertIsNone(hint())
