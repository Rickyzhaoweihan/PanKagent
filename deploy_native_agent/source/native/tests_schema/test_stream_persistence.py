"""Stream checkpoints preserve replay and durable completion without per-token I/O."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from simple_agent.workflow import Workflow, router


class StreamPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workflow = Workflow(None, self.directory.name)
        self.run = dict(run_id='offline-stream', plan_id='offline-plan',
                        status='running', stage='writing_answer', graph_answer='',
                        _events=[], _active_since=None, _elapsed_before=0)
        self.workflow.runs[self.run['run_id']] = self.run
        self.path = Path(self.directory.name) / 'offline-stream.json'
        self.timer = patch('simple_agent.workflow.time.monotonic', return_value=100.0)
        self.monotonic = self.timer.start()
        self.addCleanup(self.timer.stop)
        self.workflow.save(self.run)

    def delta(self, text='fragment '):
        self.run['graph_answer'] += text
        self.workflow.event(self.run, 'graph_answer', {'text': text, 'delta': True})

    def disk(self):
        return json.loads(self.path.read_text())

    def test_burst_is_visible_and_replayable_before_checkpoint(self):
        for _ in range(295):
            self.delta()
        self.assertEqual(self.disk()['graph_answer'], '')
        self.assertEqual(self.workflow.snapshot('offline-stream')['graph_answer'], 'fragment ' * 295)
        self.assertEqual([event['seq'] for event in self.run['_events']], list(range(1, 296)))

        async def replay():
            endpoint = next(route.endpoint for route in router(self.workflow).routes
                            if route.path.endswith('/events'))
            class Request:
                headers = {'last-event-id': '290'}
                async def is_disconnected(self):
                    return False
            response = await endpoint('offline-stream', Request(), after=289)
            frames = [await anext(response.body_iterator) for _ in range(5)]
            await response.body_iterator.aclose()
            return frames
        frames = asyncio.run(replay())
        self.assertEqual([int(frame.splitlines()[0][4:]) for frame in frames], list(range(291, 296)))

    def test_checkpoint_interval_and_heartbeat_flush_quiet_stream(self):
        self.delta('first')
        self.monotonic.return_value = 101.99
        self.workflow.event(self.run, 'heartbeat', {})
        self.assertEqual(self.disk()['graph_answer'], '')
        self.monotonic.return_value = 102.0
        self.workflow.event(self.run, 'heartbeat', {})
        self.assertEqual(self.disk()['graph_answer'], 'first')
        self.delta('second')
        self.monotonic.return_value = 103.0
        self.workflow.event(self.run, 'heartbeat', {})
        self.assertEqual(self.disk()['graph_answer'], 'first')
        self.monotonic.return_value = 104.0
        self.delta('third')
        self.assertEqual(self.disk()['graph_answer'], 'firstsecondthird')

    def test_each_run_has_its_own_checkpoint(self):
        second = {**self.run, 'run_id': 'other-run', '_events': []}
        self.workflow.event(second, 'heartbeat', {})
        self.assertTrue((Path(self.directory.name) / 'other-run.json').exists())
        self.delta()
        self.assertEqual(self.disk()['graph_answer'], '')

    def test_final_answer_and_progress_are_immediately_durable(self):
        self.delta('answer')
        self.workflow.event(self.run, 'graph_answer', {'answer': 'answer', 'delta': False})
        self.assertEqual(self.disk(), self.run)
        self.delta('more')
        self.workflow.progress(self.run, 'literature')
        self.assertEqual(self.disk(), self.run)

    def test_cancel_and_terminal_outcomes_flush_pending_answer(self):
        self.delta('cancelled answer')
        self.workflow.cancel('offline-stream')
        self.assertEqual(self.disk(), self.run)
        for status in ('completed', 'partial', 'failed', 'superseded', 'interrupted'):
            with self.subTest(status=status):
                self.run.update(status='running')
                self.delta(status)
                self.run.update(status=status)
                self.workflow.event(self.run, 'terminal', {'status': status})
                self.assertEqual(self.disk(), self.run)
                restored = Workflow(None, self.directory.name)
                self.assertEqual(restored.runs['offline-stream'], self.run)

    def test_restart_recovers_checkpoint_and_marks_inflight_interrupted(self):
        self.delta('checkpoint')
        self.monotonic.return_value = 102.0
        self.workflow.event(self.run, 'heartbeat', {})
        self.delta('not yet durable')
        restored = Workflow(None, self.directory.name)
        self.assertEqual(restored.runs['offline-stream']['status'], 'interrupted')
        self.assertEqual(restored.runs['offline-stream']['graph_answer'], 'checkpoint')
        self.assertEqual(self.disk()['status'], 'interrupted')

    def test_failed_write_does_not_advance_checkpoint(self):
        self.monotonic.return_value = 102.0
        with patch('simple_agent.workflow.os.fsync', side_effect=OSError('offline disk failure')):
            with self.assertRaises(OSError):
                self.delta('recoverable')
        self.assertEqual(self.workflow._last_saved['offline-stream'], 100.0)
        self.assertEqual(self.disk()['graph_answer'], '')
        self.workflow.event(self.run, 'heartbeat', {})
        self.assertEqual(self.disk()['graph_answer'], 'recoverable')
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
