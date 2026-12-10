"""EC2 results gateway using the same native API and frontend contract."""
import os
from urllib.parse import urlsplit
import qwen_dispatch
from pankgraph_results.app import create_app as results_app

native = os.environ.get('PANK_RESULTS_AGENT_URL', 'http://127.0.0.1:18864')
url = urlsplit(native)
if url.scheme != 'http' or url.hostname != '127.0.0.1' or url.username or url.password:
    raise ValueError('Native agent must be local to this backend')
qwen_dispatch.QWEN = native
qwen_dispatch.HAIKU = native

def create_app():
    return results_app()
