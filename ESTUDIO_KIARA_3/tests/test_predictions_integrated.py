import unittest,tempfile
from pathlib import Path
from datetime import datetime,timedelta
from kiara3.storage import Store
from kiara3.predictions import Predictions,parse_text
from kiara3.core import TZ
class PredictionsTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/'p.db');self.p=Predictions(self.s);self.s.set_setting('publishing',True);self.e=self.s.add_event('rio',datetime.now(TZ).isoformat(),'PT')
 def tearDown(self):self.s.close();self.tmp.cleanup()
 def test_match_requires_published_confirmation_and_registration(self):
  self.p.save(self.e,[{'kind':'milhar','value':'0001'},{'kind':'dezena','value':'01'}])
  self.assertFalse(self.p.status()[0]['bingo'])
  self.s.add_observation(self.e,'site-a','manual',['0001']*5);self.assertFalse(self.p.status()[0]['bingo'])
  self.s.add_observation(self.e,'site-b','manual',['0001']*5);self.s.sync_publications()
  with self.s.lock,self.s.db:self.s.db.execute('UPDATE prediction_batches SET created_at=?',((datetime.now(TZ)-timedelta(minutes=1)).isoformat(),))
  self.assertTrue(self.p.status(public=True)[0]['bingo'])
  self.s.add_observation(self.e,'site-b','manual',['1234']*5);self.s.sync_publications();self.assertFalse(self.p.status()[0]['bingo'])
 def test_late_registration_not_bingo_and_visibility(self):
  for src in ('site-a','site-b'):self.s.add_observation(self.e,src,'manual',['0001']*5)
  self.s.sync_publications();self.p.save(self.e,[{'kind':'milhar','value':'0001'}]);self.assertFalse(self.p.status()[0]['bingo']);self.assertTrue(self.p.status()[0]['late'])
  self.p.visibility(self.e,False);self.assertEqual(self.p.status(public=True),[])
 def test_parse_preserves_zeros_and_ignores_date_heading(self):
  r=parse_text('Data: 28/11/2026\nMilhares: 0001\nCentenas: 001\nDezenas: 01\nDuplas: 01-45')
  self.assertIn({'kind':'milhar','value':'0001'},r);self.assertNotIn({'kind':'milhar','value':'2026'},r)
