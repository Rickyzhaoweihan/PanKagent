"""Current results queries use canonical graph fields and source-owned set IDs."""
import importlib
import importlib.util
from pathlib import Path
import sys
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


if __name__=='__main__':unittest.main()
