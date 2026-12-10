import asyncio
import httpx
from pankgraph_health.collector import Collector
from pankgraph_health.settings import Settings
from pankgraph_health.store import History

def test_ec2_mode_never_probes_local_legacy_services(tmp_path):
 async def run():
  calls=[]
  def handle(req):
   calls.append(req)
   assert req.url.port not in {8794,8795,33917,33918}
   if req.url.path.endswith('/components'):
    return httpx.Response(200,json={'version':1,'components':{},'budget':{'spent_usd':33,'secret':'redact'}})
   if req.url.path.endswith('/ready'):return httpx.Response(200,json={'version':1,'ready':True,'state':'healthy'})
   if req.url.path.endswith('/live'):return httpx.Response(200,json={'version':1,'state':'healthy'})
   if req.url.path.endswith('/metrics'):return httpx.Response(200,text='pank_results_active 0')
   return httpx.Response(200,json={'status':'live'})
  cfg=Settings(tmp_path,'operator','hash',ec2_native_url='http://127.0.0.1:18894',results_url='http://127.0.0.1:18895')
  assert cfg.basic_auth
  c=Collector(cfg,History(tmp_path),httpx.MockTransport(handle))
  try:
   await c.collect();s=c.snapshot()
   assert s['budget']['spent_usd']==33 and 'secret' not in str(s)
   assert any(v['id']=='agent.native' and v['state']=='healthy' for v in s['components'])
   assert not any(v['id'].startswith('cypher.') for v in s['components'])
   assert all(r.method=='GET' for r in calls)
  finally:await c.close()
 asyncio.run(run())
