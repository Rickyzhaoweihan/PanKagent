import copy
import importlib.util
from pathlib import Path

p = Path(__file__).resolve().parents[1] / 'simple_agent/ccc_viewer.py'
s = importlib.util.spec_from_file_location('ccc', p)
m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
ref = {'kind':'edge','type_id':'CELL_CELL_COMMUNICATION__Gene__Gene','id':'x'}
vocab = [dict(id='CL_1',source_label='Active Stellate',name='active stellate cell'),
         dict(id='CL_2',source_label='Endothelial',name='endothelial cell'),
         dict(id='CL_3',source_label='Quiescent Stellate',name='quiescent stellate cell')]
rows = [dict(object_id='x',source=source,target='Endothelial',selection_status='below_threshold')
        for source in ['Active Stellate','Endothelial','Quiescent Stellate']]
result = {'linked_evidence':[{'ref':ref,'pages':{'ccc_contexts':{'state':'available','has_more':False,'records':rows}}}]}
question = 'What supports TIMP3 signaling from active stellate cells to endothelial cells through KDR?'

def project(r=result, q=question):
    graph = {'edges':[{'~id':'x','~type':'CELL_CELL_COMMUNICATION','ref':ref}]}
    m.annotate_contexts(graph,r,q,vocab)
    return graph

g = project()
assert g['ccc_cell_type_scope']
context = g['edges'][0]['ccc_contexts'][0]
assert (context['sender_cell_id'],context['receiver_cell_id']) == ('CL_1','CL_2')
assert context['selection_status'] == 'below_threshold'
assert 'sender_cell_id' not in rows[0]  # original evidence remains untouched
for q in ['TIMP3 to KDR signaling?', 'TIMP3 from stellate to endothelial cells',
          'TIMP3 from active stellate cells', 'TIMP3 from active stellate to endothelial and quiescent stellate cells']:
    assert not project(q=q)['ccc_cell_type_scope'], q
for mutation in ['foreign','partial','missing','conflict']:
    r=copy.deepcopy(result);page=r['linked_evidence'][0]['pages']['ccc_contexts']
    if mutation=='foreign': page['records'][0]['object_id']='other'
    if mutation=='partial': page['has_more']=True
    if mutation=='missing': page['records']=[]
    if mutation=='conflict': page['records'][0]['sender_cell_id']='CL_3'
    assert not project(r)['ccc_cell_type_scope'], mutation
r={'evidence_reads':[{'ref':ref,'table_id':'ccc_contexts','request':{'filters':{'sender_cell_id':'WRONG'}},'response':result['linked_evidence'][0]['pages']['ccc_contexts']}]}
assert project(r)['ccc_cell_type_scope']  # query parameters never choose the cell
print('CCC recorded-evidence projection: unique, unscoped, ambiguous, partial, ownership and immutable-input checks passed')

assert m.public_ccc_names({'answer': 'PanKbase’s M5 LIANA+ analysis', 'data_version':'M5'}) == {'answer':'PanKbase CCC LIANA+ analysis','data_version':'CCC'}
