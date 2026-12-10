"""Release-bound retrieval, with saved runs retained under their original release."""
import asyncio
import json
from pathlib import Path
from fastapi import FastAPI
from pankagent_query import core, native_client
from pankagent_query.transport import IntegratedTransport
from simple_agent.workflow import Workflow, router
from simple_agent.features import literature, presentation
from simple_agent.openai_formatter import format_final
from release_dispatch import ReleaseDispatch, release_directory


def install(app, legacy, root, config_path):
    from contextlib import asynccontextmanager
    config = json.loads(Path(config_path).read_text())
    pack = core.SchemaPack(config['schema_path'])
    if pack.data.get('semantics_version') != 'schema-semantics-v1':
        raise RuntimeError('Current query core requires the versioned schema semantics pack')
    assert pack.data['release'] == config['release_id']
    if config.get('model_provider', 'local') == 'anthropic':
        from haiku_client import HaikuClient
        client = HaikuClient(config['model'])
    elif config.get('model_provider', 'local') == 'local':
        native_client.BASE, native_client.MODEL = config['model_url'], config['model']
        client = native_client.Client(root/('calls-'+config['release_id']), Path(config['model_token_file']).read_text().strip())
    else:
        raise ValueError('Unsupported query model provider')
    transport = IntegratedTransport(config, Path(config['query_token_file']).read_text().strip(), client)
    async def runner(question, history=None, on_progress=None, **kwargs):
        await transport.verify_release(pack)
        kwargs.setdefault('deadline_s', config.get('agent_deadline_s', 300))
        return await core.Agent(pack, transport, model=config['model'], max_turns=config.get('agent_max_model_calls', 48)).run(question, history, on_progress, **kwargs)
    async def render(question, result, on_delta=None):
        return await format_final(question, result, config['release_id'], on_delta)
    state_directory = release_directory(root, config)
    workflow = Workflow(runner, state_directory, render,
                        literature=literature, presentation=presentation, graph_release=config['release_id'])
    workflow.template_transport = transport
    workflow.template_schema = pack
    workflow.context_identity = core.context_identity(pack)
    current = FastAPI()
    current.include_router(router(workflow))
    @current.get('/health')
    async def health():
        await transport.verify_release(pack)
        return {'status':'live','release_id':config['release_id'],'model':config['model'],
                'formatter':'gpt-6.1-sol','two_loops':True,'schema_pack_sha256':pack.sha256,
                'prompt_version':core.PROMPT_VERSION,'semantics_version':pack.data.get('semantics_version'),
                'literature_sources':['hirn','glkb']}
    workflows = [workflow]
    previous = app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(parent):
        async with previous(parent):
            await transport.verify_release(pack)
            await transport.initialize()
            try: yield
            finally:
                tasks = [task for saved in workflows for tasks in (saved.tasks, saved.clocks, saved.presentations) for task in tasks.values()]
                for task in tasks: task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
    app.router.lifespan_context = lifespan
    selected = current
    retained_ids = {config['release_id']}
    state_directories = {state_directory.resolve()}
    async def retired_runner(*args, **kwargs):
        raise RuntimeError('Saved plans from a prior graph release cannot run new queries')
    for retained in config.get('retained_releases', []):
        if retained['release_id'] in retained_ids:
            raise ValueError('Duplicate retained release')
        retained_ids.add(retained['release_id'])
        directory = release_directory(root, retained)
        if directory.resolve() in state_directories or not directory.is_dir() or directory.resolve().parent != Path(root).resolve():
            raise ValueError('Retained state must exist separately from the new release')
        state_directories.add(directory.resolve())
        async def retained_render(question, result, on_delta=None, saved_release=retained['release_id']):
            return await format_final(question, result, saved_release, on_delta)
        archive = Workflow(retired_runner, directory, retained_render, literature=literature,
                           presentation=presentation, graph_release=retained['release_id'])
        workflows.append(archive)
        historical = FastAPI()
        historical.include_router(router(archive))
        selected = ReleaseDispatch(historical, selected, archive, current_release=config['release_id'])
    app.add_middleware(ReleaseDispatch, current=selected, legacy_workflow=legacy, current_release=config['release_id'])
    if config.get('saved_evidence_access_policy'):
        from saved_access import SavedEvidenceAccess
        app.add_middleware(SavedEvidenceAccess, workflows=([legacy] if legacy is not None else [])+workflows,
                           policy=config['saved_evidence_access_policy'])
    app.state.current_workflow = workflow
    return app
