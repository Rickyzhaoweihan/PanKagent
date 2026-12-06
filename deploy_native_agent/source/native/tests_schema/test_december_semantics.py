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



class RetainedFormatter(unittest.IsolatedAsyncioTestCase):
    async def test_saved_formatter_keeps_original_release_and_evidence(self):
        import sys
        import tempfile
        from types import SimpleNamespace
        from unittest.mock import patch, AsyncMock
        sys.path.insert(0,str(ROOT))
        import query_release
        from fastapi import FastAPI
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('older1104','older1024'):(root/name).mkdir()
            (root/'token').write_text('offline-test')
            (root/'config.json').write_text(json.dumps(dict(
                schema_path='offline',release_id='PanKgraph_202612_symposium',
                model='offline',model_url='http://unused',model_token_file=str(root/'token'),
                query_token_file=str(root/'token'),retained_releases=[
                    {'release_id':'PanKgraph_1104','workflow_state_directory':'older1104'},
                    {'release_id':'PanKgraph_1024','workflow_state_directory':'older1024'}])))
            pack=SimpleNamespace(data={'release':'PanKgraph_202612_symposium','semantics_version':'schema-semantics-v1'})
            instances=[]
            original=query_release.Workflow
            def capture(*args,**kwargs):
                instance=original(*args,**kwargs);instances.append(instance);return instance
            with patch.object(query_release.core,'SchemaPack',return_value=pack), \
                 patch.object(query_release.core,'context_identity',return_value={}), \
                 patch.object(query_release.native_client,'Client'), \
                 patch.object(query_release,'IntegratedTransport'), \
                 patch.object(query_release,'Workflow',side_effect=capture), \
                 patch.object(query_release,'format_final',new_callable=AsyncMock) as formatter:
                query_release.install(FastAPI(),None,root,root/'config.json')
                self.assertEqual(len(instances),3)
                evidence={'graph':{'nodes':[]},'source_version':'saved-only'}
                for archived,release in zip(instances[1:],('PanKgraph_1104','PanKgraph_1024')):
                    await archived.formatter('saved question',evidence)
                    formatter.assert_awaited_with('saved question',evidence,release,None)
                    self.assertIs(archived.presentation,query_release.presentation)
                    self.assertIs(archived.literature,query_release.literature)
                    with self.assertRaisesRegex(RuntimeError,'cannot run new queries'):
                        await archived.runner('new question')


if __name__=='__main__':unittest.main()
