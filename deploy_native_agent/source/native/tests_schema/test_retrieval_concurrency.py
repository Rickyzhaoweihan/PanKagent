import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

from simple_agent.workflow import Workflow


class RetrievalConcurrencyTests(unittest.IsolatedAsyncioTestCase):
    async def test_default_and_five_slots_release_on_cancel(self):
        for setting, slots in [(None, 1), ('5', 5)]:
            with self.subTest(setting=setting), tempfile.TemporaryDirectory() as directory:
                entered = asyncio.Queue()
                hold = asyncio.Event()

                async def runner(question, *args, **kwargs):
                    entered.put_nowait(question)
                    await hold.wait()

                with patch.dict(os.environ):
                    os.environ.pop('PANK_NATIVE_RETRIEVAL_CONCURRENCY', None)
                    if setting:
                        os.environ['PANK_NATIVE_RETRIEVAL_CONCURRENCY'] = setting
                    workflow = Workflow(runner, directory)
                ids = [workflow.create(str(i))['run_id'] for i in range(slots + 1)]
                try:
                    for i in range(slots):
                        self.assertEqual(await asyncio.wait_for(entered.get(), 2), str(i))
                    self.assertEqual(workflow.get(ids[-1])['status'], 'queued')
                    workflow.cancel(ids[0])
                    self.assertEqual(await asyncio.wait_for(entered.get(), 2), str(slots))
                finally:
                    for rid in ids:
                        workflow.cancel(rid)
                    await asyncio.gather(*workflow.tasks.values(), return_exceptions=True)

    def test_invalid_capacity_fails_at_startup(self):
        for setting in ('0', '-1', '9', 'invalid'):
            with patch.dict(os.environ, PANK_NATIVE_RETRIEVAL_CONCURRENCY=setting):
                with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
                    Workflow(None, directory)
