import unittest
from release_dispatch import ReleaseDispatch

class StandaloneDispatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_legacy_does_not_consume_body_or_initialize_retired_runtime(self):
        seen = []
        async def current(scope, receive, send):
            seen.append(await receive())
            await send({'type':'http.response.start','status':200,'headers':[]})
        async def retired(*args):
            raise AssertionError('Retired runtime must not be used')
        async def receive():
            return {'type':'http.request','body':b'{"question":"test"}','more_body':False}
        sent=[]
        async def send(message): sent.append(message)
        await ReleaseDispatch(retired,current,None)({'type':'http','path':'/agent/v2/plans','method':'POST'},receive,send)
        self.assertEqual(seen[0]['body'], b'{"question":"test"}')
        self.assertEqual(sent[0]['status'],200)
