"""Current results queries use canonical graph fields and source-owned set IDs."""
import importlib
import importlib.util
from pathlib import Path
import sys
import json
import tempfile
import unittest
from unittest.mock import AsyncMock

ROOT=Path(__file__).resolve().parents[1]/'deploy_native_agent/source/gateway_results/pankgraph_results'
spec=importlib.util.spec_from_file_location('december_gateway',ROOT/'__init__.py',submodule_search_locations=[str(ROOT)])
package=importlib.util.module_from_spec(spec);sys.modules[spec.name]=package;spec.loader.exec_module(package)
query=importlib.import_module('december_gateway.query')
coloc=importlib.import_module('december_gateway.coloc')


def row():
    return {'gene_id':'ENSG00000000001','gene_name':'Fixture','disease_id':'MONDO_0005147',
        'properties':{'qtl_signal_id':'ENSG00000000001__Fixture__credibleSet1',
            'gwas_signal_id':'GWAS__credibleSet1__selected','coloc_dataset':'t1d_eQTL-inspire_coloc',
            'data_source':'PanKbase','data_version':'1.0','qtl_lead_vars':['rs1'],'gwas_lead_vars':['rs2'],
            **{'pp_h'+str(i)+'_abf':1.0 if i==4 else 0.0 for i in range(5)}}}


class DecemberGatewayTests(unittest.IsolatedAsyncioTestCase):
    def test_qtl_selector_uses_the_canonical_property(self):
        statement,parameters=query.compile_template('qtl_by_gene',
            {'gene_id':'ENSG00000000001','credible_set_id':'PanKbase:eqtl_islet:native'})
        self.assertIn('r.credible_set_id=$credible_set_id',statement)
        self.assertNotIn('r.credible_set=',statement)
        self.assertEqual(parameters['credible_set_id'],'PanKbase:eqtl_islet:native')

    def test_coloc_source_ids_stay_native_and_role_queries_are_canonical(self):
        source=row();props=source['properties'];params={'gene_id':source['gene_id'],'disease_id':source['disease_id']}
        signals,issues=query._coloc_signals({'edges':[{'type':'SIGNAL_COLOC_WITH',
            'start_id':params['gene_id'],'end_id':params['disease_id'],'properties':props}]},params)
        self.assertEqual(issues,[]);signal=signals[0]
        self.assertEqual(signal['qtl_signal_id'],props['qtl_signal_id'])
        self.assertEqual(signal['qtl_credible_set_id'],'PanKbase:eqtl_islet:'+props['qtl_signal_id'])
        self.assertEqual(signal['gwas_credible_set_id'],'PanKbase:gwas:GWAS__credibleSet1')
        self.assertEqual(signal['qtl_data_source'],'PanKbase')
        statement,_=query.compile_coloc_expansion(params,signals,'qtl')
        self.assertIn('r.credible_set_id=signal.qtl_credible_set_id',statement)
        with self.assertRaises(ValueError):query.canonical_coloc_sets('unregistered',props['qtl_signal_id'],props['gwas_signal_id'])

    async def test_coloc_catalog_members_use_the_verified_source_role_identifiers(self):
        record=coloc.record_from_row(row(),'PanKgraph_202612_symposium')
        explorer=coloc.ColocExplorer.__new__(coloc.ColocExplorer)
        explorer._paged=AsyncMock(return_value=([],{'complete':True}))
        await explorer._members(record,'qtl')
        args=explorer._paged.call_args.args
        self.assertIn('r.credible_set_id=$signal_id',args[0])
        self.assertEqual(args[2]['signal_id'],record['qtl_credible_set_id'])
        self.assertEqual(args[2]['data_source'],'PanKbase')
        await explorer._members(record,'gwas')
        self.assertEqual(explorer._paged.call_args.args[2]['signal_id'],record['gwas_credible_set_id'])


    async def test_saved_results_block_every_route_before_dispatch_and_keep_public_reads(self):
        guard=importlib.import_module('december_gateway.saved_access').SavedResultAccess
        policy={'version':'results-saved-access-v1','release_id':'PanKgraph_202612_symposium',
            'input_manifest_sha256':'a'*64,'restricted_identities':['private-result','private-run','private-asset']}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'policy.json';path.write_text(json.dumps(policy))
            with self.assertRaises(AssertionError):guard(None,path,'wrong-release')
            for route,body,denied in [('/api/results/private-result',{},True),
                    ('/pankgraph-vnext/api/results/private-run:final',{},True),
                    ('/api/resources/private-asset',{},True),
                    ('/api/results',{'run_id':'private-run'},True),
                    ('/api/results/public-result',{},False),
                    ('/api/results',{'question':'new public query'},False)]:
                forwarded=[];sent=[];raw=json.dumps(body).encode()
                async def downstream(scope,receive,send):forwarded.append((await receive())['body'])
                async def receive():return {'type':'http.request','body':raw,'more_body':False}
                async def send(message):sent.append(message)
                await guard(downstream,path,policy['release_id'])({'type':'http','path':route},receive,send)
                if denied:
                    self.assertFalse(forwarded);self.assertEqual(sent[0]['status'],403)
                    self.assertNotIn(b'private-result',sent[1]['body'])
                else:self.assertEqual(forwarded,[raw]);self.assertFalse(sent)

    def test_canonical_set_maps_only_to_its_registered_native_artifact(self):
        resources=importlib.import_module('december_gateway.resources')
        for namespace, expected in {'eqtl_pancreas':'gtex_eqtl','eqtl_islet':'inspire_eqtl',
                'sqtl_pancreas':'gtex_sqtl','exonqtl_islet':'inspire_exonqtl','gwas':'t1d_gwas'}.items():
            props={'data_source':'PanKbase','data_version':'1.0',
                   'credible_set_id':'PanKbase:'+namespace+':native:with_colon__credibleSet1'}
            source,native=resources.source_record(props)
            self.assertEqual(source.id,expected)
            self.assertEqual(native,'native:with_colon__credibleSet1')
            self.assertTrue(props['credible_set_id'].startswith('PanKbase:'))
            props['data_version']='unverified'
            self.assertIsNone(resources.source_record(props)[0])
        with self.assertRaises(ValueError):
            resources.source_record({'data_source':'PanKbase','data_version':'1.0',
                'credible_set_id':'PanKbase:eqtl_islet:../wrong'})

    async def test_paired_rows_require_edge_role_canonical_id_and_native_source_id(self):
        paired=importlib.import_module('december_gateway.coloc_paired')
        record=coloc.record_from_row(row(),'PanKgraph_202612_symposium')
        for role in ('qtl','gwas'):
            owner=record['gene_id' if role=='qtl' else 'disease_id']
            canonical=record[role+'_credible_set_id']
            native=record['qtl_signal_id'] if role=='qtl' else query._gwas_credible_set(record['gwas_signal_id'])
            info={'source_set':native,'object_id':owner,'n_members':1,'description':'fixture',
                  'data_source_url':'https://data.pankbase.org/','completeness':'complete'}
            value={'state':'available','release_id':'PanKgraph_202612_symposium','object_id':'coloc-edge',
                   'snapshot_id':'association-v4','has_more':False,'credible_sets':{canonical:info},
                   'records':[{'signal_role':role,'snapshot_id':'association-v4','object_id':owner,
                       'credible_set_id':canonical,'variant_id':'rs1','beta':0.2}]}
            page=AsyncMock(return_value=value)
            rows,source,_=await paired.read_members(page,'PanKgraph_202612_symposium',record,
                {'id':'coloc-edge','snapshot_id':'association-v4'},role,100)
            self.assertEqual(len(rows),1);self.assertTrue(source['coverage']['complete'])
            info['source_set']='wrong-native-source'
            with self.assertRaisesRegex(ValueError,'Mismatched credible set'):
                await paired.read_members(page,'PanKgraph_202612_symposium',record,
                    {'id':'coloc-edge','snapshot_id':'association-v4'},role,100)
            info['source_set']=native
            value['object_id']='another-edge'
            with self.assertRaisesRegex(ValueError,'Mismatched paired evidence'):
                await paired.read_members(page,'PanKgraph_202612_symposium',record,
                    {'id':'coloc-edge','snapshot_id':'association-v4'},role,100)


if __name__=='__main__':unittest.main()
