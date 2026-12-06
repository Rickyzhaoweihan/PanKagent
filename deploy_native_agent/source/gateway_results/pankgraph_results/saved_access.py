"""Deny retained private result identities using a deployment-owned policy."""
import json
from pathlib import Path
from urllib.parse import unquote
from starlette.responses import JSONResponse


class SavedResultAccess:
    def __init__(self, app, policy_path, release):
        self.app = app
        policy = json.loads(Path(policy_path).read_text())
        assert policy['version'] == 'results-saved-access-v1'
        assert policy['release_id'] == release
        assert len(policy['input_manifest_sha256']) == 64
        self.identities = frozenset(policy['restricted_identities'])
        assert all(isinstance(value, str) and value for value in self.identities)

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        chunks = []
        while True:
            item = await receive()
            if item['type'] != 'http.request': return
            chunks.append(item.get('body', b''))
            if not item.get('more_body'): break
        body = b''.join(chunks)
        candidates = [unquote(part).split(':')[0] for part in scope['path'].split('/') if part]
        try: payload = json.loads(body) if body else {}
        except ValueError: payload = {}
        if isinstance(payload, dict):
            candidates += [value.split(':')[0] for key in ('result_id', 'run_id', 'parent_run_id', 'plan_id', 'request_id')
                if isinstance(value := payload.get(key), str)]
        used = False
        async def replay():
            nonlocal used
            if not used:
                used = True
                return {'type':'http.request', 'body':body, 'more_body':False}
            return await receive()
        if self.identities.intersection(candidates):
            return await JSONResponse({'detail':'This saved result contains restricted metadata and is unavailable in the public viewer. Start a new question to use the current public data.'},
                status_code=403, headers={'Cache-Control':'no-store'})(scope, replay, send)
        return await self.app(scope, replay, send)
