import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from kiara3.core import TZ
from kiara3.predictions import Predictions
from kiara3.storage import Store


class PredictionEligibilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'predictions.db')
        self.addCleanup(self.store.close)
        self.predictions = Predictions(self.store)
        self.prizes = ['0001', '0002', '0003', '0004', '0005']

    def event(self):
        return self.store.add_event('rio', datetime.now(TZ).isoformat(), 'PT')

    def confirm(self, event_id):
        for source in ('site-a', 'site-b'):
            self.store.add_observation(event_id, source, 'manual', self.prizes)
        self.store.sync_publications()

    def conflict(self, event_id):
        self.store.add_observation(event_id, 'site-b', 'manual', ['9999'] * 5)
        self.store.sync_publications()
        event = next(e for e in self.store.events() if e['id'] == event_id)
        self.assertIsNone(event['confirmed_at'])

    def batch(self, event_id, public=False):
        return next(b for b in self.predictions.status(public=public) if b['event_id'] == event_id)

    def test_registration_during_conflict_stays_late_after_any_prior_confirmation(self):
        for publishing in (True, False):
            for update_existing in (False, True):
                with self.subTest(publishing=publishing, update_existing=update_existing):
                    self.store.set_setting('publishing', publishing)
                    event_id = self.event()
                    if update_existing:
                        self.predictions.save(event_id, [{'kind': 'milhar', 'value': '9999'}])
                    self.confirm(event_id)
                    self.conflict(event_id)

                    result = self.predictions.save(event_id, [{'kind': 'milhar', 'value': '0001'}])
                    self.assertTrue(result['late'])

                    self.confirm(event_id)
                    self.store.set_setting('publishing', True)
                    self.store.sync_publications()
                    batch = self.batch(event_id, public=True)
                    self.assertTrue(batch['late'])
                    self.assertFalse(batch['bingo'])
                    self.assertEqual(batch['items'][0]['status'], 'Registrado após o resultado')
                    self.assertTrue(self.predictions.save(
                        event_id, [{'kind': 'milhar', 'value': '0001'}])['late'])

    def test_original_preconfirmation_bet_survives_conflict_and_visibility_changes(self):
        event_id = self.event()
        self.store.set_setting('publishing', True)
        self.predictions.save(event_id, [{'kind': 'milhar', 'value': '0001'}])
        self.confirm(event_id)
        self.assertTrue(self.batch(event_id, public=True)['bingo'])
        self.conflict(event_id)
        self.predictions.visibility(event_id, False)
        self.confirm(event_id)
        self.assertEqual(self.predictions.status(public=True), [])
        self.predictions.visibility(event_id, True)
        self.assertFalse(self.batch(event_id, public=True)['late'])
        self.assertTrue(self.batch(event_id, public=True)['bingo'])

    def test_conflict_before_first_confirmation_does_not_make_bet_late(self):
        event_id = self.event()
        self.store.set_setting('publishing', True)
        self.store.add_observation(event_id, 'site-a', 'manual', self.prizes)
        self.conflict(event_id)
        result = self.predictions.save(event_id, [{'kind': 'milhar', 'value': '0001'}])
        self.assertFalse(result['late'])
        self.confirm(event_id)
        self.assertTrue(self.batch(event_id, public=True)['bingo'])


if __name__ == '__main__':
    unittest.main()
