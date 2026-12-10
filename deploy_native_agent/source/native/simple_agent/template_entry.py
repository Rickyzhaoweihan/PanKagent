"""Fixed retrieval entry into the same formatter, persistence and presentation workflow."""
import asyncio, copy, hashlib, json, re, time
from urllib.parse import urlencode
from fastapi import HTTPException

async def admit_template(workflow, body):
    template=body.get('template_id'); params=body.get('parameters') or {}
    if template not in ('qtl_by_gene','qtl_by_variant','qtl_by_variant_gene','gwas_by_variant','functional_traces'):
        raise HTTPException(422,'Unsupported template')
    edge=params.get('edge_id',''); variant=params.get('variant_id','')
    if template != 'functional_traces' and (not re.fullmatch('[0-9a-f]{16,64}',edge) or not isinstance(variant,str) or len(variant)>200):
        raise HTTPException(422,'Invalid selected signal')
    if not getattr(workflow,'template_transport',None):raise HTTPException(503,'Template retrieval unavailable')
    key=hashlib.sha256(json.dumps({'workflow':'conversation-v2','release':workflow.graph_release,'template':template,'parameters':params,'question':body.get('question','')},sort_keys=True).encode()).hexdigest()[:32]
    rid='simple-template-'+key
    if rid in workflow.runs:
        value=workflow.request_presentation(rid,'final')
        return {'result_id':value['result_id'],'status':value['status']}
    if sum(r['status'] in ('queued','running') for r in workflow.runs.values())>=8:raise HTTPException(429,'Result queue is full')
    if template == 'functional_traces':
        from .features import call
        retrieved = await call('functional_evidence', parameters=params, question=body.get('question'), release_id=workflow.graph_release)
        graph = retrieved['evidence']; question = retrieved['question']
        result = {'status':'complete' if graph['rows'] else 'empty', 'retrieval_status':'complete' if graph['rows'] else 'empty',
                  'graph':{'nodes':[], 'edges':[]}, 'metapath':{'nodes':[], 'edges':[]},
                  'condition_audit':[], 'unfulfilled_conditions':[], 'template_rows':graph['rows'],
                  'functional_evidence':graph, 'context_identity':{'prompt_version':'model-owned-v2'},
                  'schema_context':{'release':workflow.graph_release, 'functional_definitions':retrieved['definitions']},
                  'evidence_reads':graph['steps']}
        recorded = {'answer':'AI interpretation is unavailable. The selected cohort measurements and functional plot remain available.'}
    else:
        recorded=await workflow.template_transport.get('/api/conventional/result?'+urlencode({'result_id':'ec2-202612-'+edge+('~'+variant if variant else '')}))
        if recorded.get('release_id')!=workflow.graph_release:raise HTTPException(409,'Template release mismatch')
        graph=recorded['evidence']; edges=graph['edges']
        expected='PART_OF_GWAS_SIGNAL' if template.startswith('gwas_') else 'PART_OF_QTL_SIGNAL'
        if len(edges)!=1 or edges[0]['id']!=edge or edges[0]['type']!=expected:raise HTTPException(409,'Selected template does not match signal')
        question=body.get('question') or recorded['question']
        if not isinstance(question,str) or len(question)>4000:raise HTTPException(422,'Invalid question')
        result={'status':'complete','retrieval_status':'complete','graph':{'nodes':graph['nodes'],'edges':edges},
            'metapath':{'nodes':[],'edges':[]},'cypher':'MATCH (v)-[r:'+expected+' {id:$edge_id}]->(t) RETURN v,r,t',
            'parameters':{'edge_id':edge},'condition_audit':[], 'unfulfilled_conditions':[],
            'template_rows':recorded.get('template_rows',[]),'context_identity':{'prompt_version':'model-owned-v2'}}
        result['schema_context'] = workflow.template_schema.view(relations=[expected], linked_evidence=True)
        result['selected_queries'] = [{'cypher':result['cypher'],'parameters':result['parameters'],'rows':result['template_rows'],'purpose':'Selected signal and exact searched-variant membership'}]
    run={'run_id':rid,'plan_id':'plan-'+rid,'session_id':rid,'question':question,'plan':{'interpreted_question':question,'answer_mode':'skill_only' if template == 'functional_traces' else 'graph','steps':[]},'graph_complete':True,
        'status':'running','stage':'Formatting','event_sequence':0,'elapsed_ms':0,'_elapsed_before':0,'_active_since':time.time(),
        '_queued_at':time.time(),'queue_elapsed_ms':0,'_events':[],'_history':[],'_include_literature':workflow.literature is not None,
        '_confirmed':True,'_result':result,'_approved_result':copy.deepcopy(result),'_committed_result':copy.deepcopy(result),
        '_template_source':{'kind':'template','template_id':template,'parameters':params},'_template_fallback':recorded['answer'],
        'preview':{'confirmation_eligible':True,'evidence':graph},'evidence':graph}
    # A concurrent identical request shares one persisted formatter run.
    if rid not in workflow.runs:
        workflow.runs[rid]=run
        workflow.commit_graph(run,result,'final');workflow.save(run)
        workflow.tasks[rid]=asyncio.create_task(workflow.format(run))
    value=workflow.request_presentation(rid,'final')
    return {'result_id':value['result_id'],'status':value['status']}
