"""Configured native service without initializing a retired query/model runtime."""
import os
from pathlib import Path
from fastapi import FastAPI
from query_release import install

os.umask(0o077)
os.environ['SIMPLE_AGENT_NATIVE'] = '1'
config = Path(os.environ['PANK_NATIVE_CONFIG'])
root = Path(os.environ['PANK_NATIVE_STATE_DIR'])
root.mkdir(parents=True, mode=0o700, exist_ok=True)
native_app = install(FastAPI(title='PanKgraph agent'), None, root, config)

class FacadePaths:
    def __init__(self, app):
        self.app = app
    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http':
            path = scope['path']
            if path.startswith('/v2/'):
                path = '/agent' + path
            elif path.startswith('/simple-api/'):
                path = path[len('/simple-api'):]
            elif path == '/health/ready':
                path = '/health'
            scope = {**scope, 'path': path, 'raw_path': path.encode()}
        await self.app(scope, receive, send)

app = FacadePaths(native_app)
