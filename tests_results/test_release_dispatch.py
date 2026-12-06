import asyncio
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).parents[1]/'deploy_native_agent/source/native'
spec = importlib.util.spec_from_file_location('release_dispatch', ROOT/'release_dispatch.py')
module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)

def route(path, method='GET', payload=None):
    selected=[]
    async def old(scope, receive, send):
        selected.append(('old', (await receive())['body']))
    async def new(scope, receive, send):
        selected.append(('new', (await receive())['body']))
    legacy=SimpleNamespace(runs={'simple-qwen-old':{'plan_id':'plan-qwen-old'}},requests={'old-request':{}})
    app=module.ReleaseDispatch(old,new,legacy)
    body=json.dumps(payload).encode() if payload is not None else b''
    async def receive():return {'type':'http.request','body':body,'more_body':False}
    asyncio.run(app({'type':'http','path':path,'method':method},receive,None))
    assert selected[0][1]==body
    return selected[0][0]

def test_old_saved_result_and_pending_confirmation_remain_old():
    assert route('/results/simple-qwen-old:final')=='old'
    assert route('/results','POST',{'run_id':'simple-qwen-old'})=='old'

def test_old_request_replay_and_cancellation_remain_old():
    assert route('/agent/v2/requests/old-request/cancel','POST')=='old'
    assert route('/agent/v2/plans','POST',{'request_id':'old-request'})=='old'

def test_new_question_and_results_use_new_release():
    assert route('/agent/v2/plans','POST',{'question':'INS'})=='new'
    assert route('/results/simple-qwen-new:final')=='new'
    assert route('/agent/v2/requests/new-request')=='new'

def test_historical_confirmation_cannot_query_retired_release():
    sent=[]
    async def forbidden(*args): raise AssertionError('Retired workflow executed')
    legacy=SimpleNamespace(runs={'simple-qwen-old':{'plan_id':'plan-qwen-old'}},requests={})
    async def receive():return {'type':'http.request','body':b'{}','more_body':False}
    async def send(message):sent.append(message)
    asyncio.run(module.ReleaseDispatch(forbidden,forbidden,legacy)(
        {'type':'http','method':'POST','path':'/agent/v2/plans/plan-qwen-old/confirm'},receive,send))
    assert sent[0]['status']==409


def test_multiple_prior_releases_keep_their_own_read_routes():
    selected=[]
    def app(name):
        async def endpoint(scope,receive,send):selected.append(name)
        return endpoint
    current=app('December')
    old=SimpleNamespace(runs={'run1104':{'plan_id':'plan1104'}},requests={})
    earlier=SimpleNamespace(runs={'run1024':{'plan_id':'plan1024'}},requests={})
    selected_app=module.ReleaseDispatch(app('1104'),current,old,current_release='PanKgraph_202612_symposium')
    dispatch=module.ReleaseDispatch(app('1024'),selected_app,earlier,current_release='PanKgraph_202612_symposium')
    async def receive():return {'type':'http.request','body':b'','more_body':False}
    for path in ('/results/run1024:final','/results/run1104:final','/results/runDecember:final'):
        asyncio.run(dispatch({'type':'http','method':'GET','path':path},receive,None))
    assert selected==['1024','1104','December']


def test_state_directories_are_release_bound_and_cannot_escape(tmp_path):
    import pytest
    old=module.release_directory(tmp_path,{'release_id':'PanKgraph_1104'})
    new=module.release_directory(tmp_path,{'release_id':'PanKgraph_202612_symposium'})
    assert old != new and old.parent == new.parent == tmp_path
    assert old.name == 'workflow-state-1104'
    for name in ('../live-state','/db/other','child/nested'):
        with pytest.raises(ValueError):
            module.release_directory(tmp_path,{'release_id':'PanKgraph_202612_symposium','workflow_state_directory':name})
