import importlib.util
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'simple_agent/ccc_viewer.py'
s=importlib.util.spec_from_file_location('ccc',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
ref={'kind':'edge','type_id':'CELL_CELL_COMMUNICATION__Gene__Gene','id':'x'}
g={'edges':[{'~id':'x','~type':'CELL_CELL_COMMUNICATION','ref':ref}]}
r={'evidence_reads':[{'ref':ref,'table_id':'ccc_contexts','request':{'filters':{'sender_cell_id':'CL_1','receiver_cell_id':'CL_2'}},'response':{'records':[{'object_id':'x','source':'Beta','target':'Immune','selection_status':'below_threshold'}]}}]}
m.annotate_contexts(g,r);assert g['edges'][0]['ccc_contexts'][0]['selection_status']=='below_threshold'
g['edges'][0].pop('ccc_contexts');r['evidence_reads'][0]['response']['records'][0]['object_id']='other';m.annotate_contexts(g,r);assert 'ccc_contexts' not in g['edges'][0]
print('Context ownership and threshold preservation passed')

r['evidence_reads'][0]['response']['records']=[{'object_id':'x','sender_cell_id':'CL_1','receiver_cell_id':'CL_2'}]
m.cell_vocabulary=lambda: {'CL_1':'Endothelial cell','CL_2':'Active stellate cell'}
m.annotate_contexts(g,r)
assert g['edges'][0]['ccc_contexts'][0]['sender_cell_name']=='Endothelial cell'
assert g['edges'][0]['ccc_contexts'][0]['receiver_cell_name']=='Active stellate cell'
print('ID-only evidence resolves cell labels from schema')

r['evidence_reads'][0]['request']['filters']={'selection_status':'supporting'}
g['edges'][0].pop('ccc_contexts')
m.annotate_contexts(g,r)
assert g['ccc_cell_type_scope'] is False
assert 'ccc_contexts' not in g['edges'][0]
print('Unrestricted query does not enable cell mode')

r['evidence_reads'][0]['request']['filters']={'sender_cell_id':'CL_1'}
m.annotate_contexts(g,r)
assert not g['ccc_cell_type_scope']
r['evidence_reads'][0]['request']['filters']={'sender_cell_id':'CL_1','receiver_cell_id':'CL_9'}
m.annotate_contexts(g,r)
assert 'ccc_contexts' not in g['edges'][0]
print('Sender-only and mismatched receiver contexts cannot produce cell placement')
