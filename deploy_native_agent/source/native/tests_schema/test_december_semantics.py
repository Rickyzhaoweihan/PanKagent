import hashlib
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]

class DecemberSemantics(unittest.TestCase):
    def test_canonical_fields_keep_the_interpretation_and_source_pin(self):
        data=json.loads((ROOT/'schema_semantics.json').read_text())
        manifest=data['provenance']['bundle_manifest']
        self.assertEqual(manifest['bundle_version'],'1.10.4')
        self.assertEqual(manifest['source']['commit'],'40cb7f5b08a2082a4f67ae7198591d92fa0c175d')
        rule=next(r for r in data['interpretation']['rules'] if r['id']=='edge.part_of_qtl_signal')
        for field in ('credible_set_id','credible_set_size','credible_set_purity'):self.assertIn(field,rule['text'])
        self.assertIn('not statistically independent signals',rule['text'])
        self.assertIn('not the number of variants in the underlying credible set',rule['text'])
        self.assertIn('saved evidence from older releases',rule['text'])

if __name__=='__main__':unittest.main()
