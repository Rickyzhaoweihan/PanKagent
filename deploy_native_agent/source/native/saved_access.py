"""Restrict historical evidence using a deployment-owned metadata policy."""
import json
from urllib.parse import unquote
from starlette.responses import JSONResponse


def contains_restricted_record(value, policy):
    if isinstance(value, dict):
        props=value.get('properties',value.get('~properties',value.get('evidence_properties',value)))
        if isinstance(props,dict):
            labels=value.get('labels',value.get('~labels',[]))
            if isinstance(labels,str):labels=labels.split(';')
            identity=props.get('id',value.get('id',value.get('~id','')))
            # Schema/planning label inventories are not saved sample records.
            if isinstance(identity,str) and identity and set(labels or []) & set(policy.get('removed_node_labels',[])):return True
            matches=bool(set(labels or []) & set(policy['node_labels'])) or (
                isinstance(identity,str) and any(identity.startswith(p) for p in policy['id_prefixes']))
            if matches and set(props) & set(policy['restricted_fields']):return True
        return any(contains_restricted_record(item,policy) for item in value.values())
    if isinstance(value,list):return any(contains_restricted_record(item,policy) for item in value)
    return False


class SavedEvidenceAccess:
    def __init__(self, app, workflows, policy):
        self.app=app
        assert policy['version']=='saved-evidence-access-v1'
        assert all(isinstance(policy[k],list) and policy[k] for k in ('node_labels','id_prefixes','restricted_fields'))
        runs={rid:run for workflow in workflows for rid,run in workflow.runs.items()}
        restricted={rid for rid,run in runs.items() if contains_restricted_record(run,policy)}
        # Later saved answers in the same chat may contain earlier answer text.
        sessions={runs[rid].get('session_id') for rid in restricted}-{None,''}
        restricted.update(rid for rid,run in runs.items() if run.get('session_id') in sessions)
        self.restricted_runs=restricted
        self.identities=set(restricted)
        self.identities.update(run.get('plan_id') for rid,run in runs.items() if rid in restricted)
        self.identities.update(key for workflow in workflows for key,request in workflow.requests.items()
                               if request.get('run_id') in restricted)
        self.identities.discard(None)

    async def __call__(self, scope, receive, send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        chunks=[]
        while True:
            item=await receive()
            if item['type']!='http.request':return
            chunks.append(item.get('body',b''))
            if not item.get('more_body'):break
        body=b''.join(chunks)
        candidates=[unquote(part).split(':')[0] for part in scope['path'].split('/') if part]
        try:payload=json.loads(body) if body else {}
        except ValueError:payload={}
        if isinstance(payload,dict):
            candidates += [value.split(':')[0] for key in ('run_id','plan_id','request_id','parent_run_id','result_id')
                           if isinstance(value:=payload.get(key),str)]
        used=False
        async def replay():
            nonlocal used
            if not used:
                used=True
                return {'type':'http.request','body':body,'more_body':False}
            return await receive()
        if any(value in self.identities for value in candidates):
            return await JSONResponse({'detail':'This saved result contains restricted metadata and is unavailable in the public viewer. Start a new question to use the current public data.'},status_code=403)(scope,replay,send)
        return await self.app(scope,replay,send)
