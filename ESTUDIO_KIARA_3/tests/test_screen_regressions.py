import unittest
from datetime import datetime, timedelta
from kiara3.core import TZ, presentation
from kiara3.storage import Store
from tempfile import TemporaryDirectory
from pathlib import Path

class ScreenRegressions(unittest.TestCase):
    def test_opens_ten_minutes_before_and_waits_after_twenty_confirmed(self):
        draw=datetime(2026,11,28,9,20,tzinfo=TZ)
        e={'game':'look','draw_at':draw.isoformat(),'verification':{'status':'aguardando'}}
        self.assertEqual(presentation([e],draw-timedelta(minutes=11),True,False)['phase'],'espera')
        self.assertEqual(presentation([e],draw-timedelta(minutes=10),True,False)['phase'],'resultados')
        e.update(confirmed_at=(draw+timedelta(minutes=80)).isoformat(),verification={'status':'confirmado_manual','prizes':['1234']*5})
        self.assertEqual(presentation([e],draw+timedelta(minutes=99),True,False)['phase'],'resultados')
        self.assertEqual(presentation([e],draw+timedelta(minutes=100),True,False)['phase'],'espera')
    def test_closed_mode_persists(self):
        with TemporaryDirectory() as d:
            s=Store(Path(d)/'test.db')
            try:
                s.set_screen_mode('closed')
                self.assertEqual(s.screen_mode(),'closed')
            finally:s.close()
