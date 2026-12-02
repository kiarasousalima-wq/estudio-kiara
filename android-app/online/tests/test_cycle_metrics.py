"""Offline tests of the server cycle. No external requests or database writes."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
from datetime import timezone


class CycleMetricsTests(unittest.TestCase):
    def setUp(self):
        core = types.ModuleType('kiara3.core')
        core.TZ = timezone.utc
        feed = types.ModuleType('feed')
        feed.collect = Mock(return_value={'history': []})
        feed.empty_state = lambda now: {'history': [], 'live': [], 'feed_status': 'consultando'}
        archive = types.ModuleType('archive')
        archive.Archive = Mock()
        archive.Archive.return_value.sync.return_value = {'history': [], 'archive_status': 'persistente'}
        path = Path(__file__).resolve().parent / 'server.py'
        if not path.exists():
            path = path.parent.parent / 'server.py'
        spec = importlib.util.spec_from_file_location('_kiara_test_server', path)
        self.s = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {'kiara3.core': core, 'feed': feed, 'archive': archive}):
            spec.loader.exec_module(self.s)

    def run_metric(self):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            self.s.run_cycle()
        lines = stream.getvalue().splitlines()
        return json.loads(lines[-1]), stream.getvalue()

    def test_normal(self):
        with patch.object(self.s.time, 'monotonic', side_effect=[10, 11, 13, 13, 13]):
            metric, _ = self.run_metric()
        self.assertEqual((metric['collect_ms'], metric['archive_ms'], metric['cycle_ms']), (1000, 2000, 3000))
        self.assertEqual(metric['outcome'], 'state_updated')
        self.s.collect.assert_called_once()
        self.s.ARCHIVE.sync.assert_called_once()
        self.assertEqual(self.s.LAST_SUCCESS, 13)

    def test_collection_failure(self):
        self.s.collect.side_effect = ValueError('SECRET')
        metric, logs = self.run_metric()
        self.assertEqual(metric['outcome'], 'error')
        self.assertIsNone(metric['collect_ms'])
        self.assertNotIn('SECRET', logs)
        self.assertEqual(self.s.LAST_SUCCESS, 0)
        self.assertEqual(self.s.STATE['live'], [])
        self.s.ARCHIVE.sync.assert_not_called()

    def test_archive_exception(self):
        self.s.ARCHIVE.sync.side_effect = RuntimeError('SECRET')
        metric, logs = self.run_metric()
        self.assertEqual(metric['outcome'], 'error')
        self.assertIsNotNone(metric['collect_ms'])
        self.assertIsNone(metric['archive_ms'])
        self.assertNotIn('SECRET', logs)
        self.assertEqual(self.s.LAST_SUCCESS, 0)

    def test_archive_handled_failure(self):
        self.s.ARCHIVE.sync.return_value = {'archive_status': 'temporariamente indisponível', 'live': []}
        metric, _ = self.run_metric()
        self.assertEqual(metric['archive_status'], 'temporariamente indisponível')
        self.assertEqual(metric['outcome'], 'state_updated')

    def test_unknown_status_is_redacted(self):
        self.s.ARCHIVE.sync.return_value = {'archive_status': 'SECRET', 'prizes': ['SECRET2']}
        metric, logs = self.run_metric()
        self.assertEqual(metric['archive_status'], 'unknown')
        self.assertNotIn('SECRET', logs)

    def test_diagnostics_failure_nonfatal(self):
        with patch.object(self.s, 'cycle_metric', side_effect=RuntimeError('diagnostic')):
            self.s.run_cycle()
        self.assertGreater(self.s.LAST_SUCCESS, 0)
        self.assertEqual(self.s.STATE['archive_status'], 'persistente')

    def test_worker_keeps_interval(self):
        with patch.object(self.s, 'run_cycle') as cycle, patch.object(self.s.time, 'sleep', side_effect=StopIteration) as sleep:
            with self.assertRaises(StopIteration):
                self.s.worker()
            cycle.assert_called_once()
            sleep.assert_called_once_with(120)

    def test_stale_state(self):
        self.s.STATE = {'live': ['old']}
        self.s.LAST_SUCCESS = 100
        with patch.object(self.s.time, 'monotonic', return_value=401):
            state = self.s.snapshot()
        self.assertEqual(state['live'], [])
        self.assertEqual(state['feed_status'], 'coleta desatualizada')
        self.assertEqual(state['instance_id'], self.s.INSTANCE_ID)


if __name__ == '__main__':
    unittest.main()
