import unittest
from pathlib import Path
from kiara3.live_channels import LIVE_CHANNELS
class CaptureCorrectionTests(unittest.TestCase):
 def test_marked_duplicate_removed_and_manual_fallback_kept(self):
  html=(Path(__file__).resolve().parents[1]/'kiara3/static/painel.html').read_text(encoding="utf-8")
  self.assertNotIn('id="mesa-event"',html)
  self.assertNotIn('/static/mesa.js',html)
  self.assertIn('id="provisional-form"',html)
  self.assertIn('id="observation-form"',html)
 def test_four_operator_channels_use_streams_links(self):
  self.assertEqual(len(LIVE_CHANNELS),4)
  for item in LIVE_CHANNELS:
   self.assertTrue(item['url'].startswith('https://www.youtube.com/@'))
   self.assertTrue(item['url'].endswith('/streams'))
  self.assertTrue(any('@CanalFelicidadeJB' in i['url'] for i in LIVE_CHANNELS))
