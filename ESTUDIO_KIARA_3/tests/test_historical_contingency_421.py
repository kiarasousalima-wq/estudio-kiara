"""Local history must never count withdrawn/canceled records."""
import tempfile
import unittest
from datetime import datetime,timedelta
from pathlib import Path

from kiara3.core import TZ
from kiara3.storage import Store


class HistoricalContingencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/"kiara.sqlite3")
        self.addCleanup(lambda:self.store.close())
        self.start=datetime(2025,1,1,10,20,tzinfo=TZ)

    def confirmed(self,event_id):
        values=["0001","0005","0009","0013","0017","0021","025"]
        self.store.add_observation(event_id,"origem-a","automatico",values)
        self.store.add_observation(event_id,"origem-b","automatico",values)
        return event_id

    def create(self,game,index):
        at=(self.start+timedelta(hours=index)).isoformat()
        return self.confirmed(self.store.add_event(game,at,"Fixture"))

    def test_cancel_reactivate_refreshes_only_eligible_history(self):
        ids=[self.create("rio",i) for i in range(25)]
        for i in range(25):self.create("look",i)
        self.assertEqual(self.store.top5("rio")["draws"],25)
        self.assertEqual(self.store.top5("look")["draws"],25)
        self.store.set_event_canceled(ids[-1],True,"Teste cancelado")
        self.assertEqual(self.store.top5("rio")["status"],"base_insuficiente")
        self.assertEqual(self.store.top5("rio")["draws"],24)
        self.assertEqual(self.store.top5("look")["draws"],25)
        self.store.set_event_canceled(ids[-1],False)
        self.assertEqual(self.store.top5("rio")["status"],"historico_local")
        self.assertEqual(self.store.top5("rio")["draws"],25)

    def test_canceled_is_excluded_after_restart(self):
        ids=[self.create("rio",i) for i in range(25)]
        self.store.set_event_canceled(ids[-1],True,"Teste cancelado")
        path=self.store.path
        self.store.close()
        self.store=Store(path)
        self.assertEqual(self.store.top5("rio")["draws"],24)
        self.assertEqual(self.store.top5("rio")["items"],[])

    def test_calendar_removal_and_reactivation(self):
        for i in range(24):self.create("rio",i)
        day=self.start.date()+timedelta(days=3)
        draw=datetime(2025,1,4,10,20,tzinfo=TZ).isoformat(timespec="seconds")
        desired=[{"id":"test-calendar-rio","game":"rio","draw_at":draw,"label":"Fixture agenda"}]
        self.store.sync_calendar(desired,day,days=1)
        self.confirmed(desired[0]["id"])
        self.assertEqual(self.store.top5("rio")["draws"],25)
        self.store.sync_calendar([],day,days=1)
        self.assertEqual(self.store.top5("rio")["draws"],24)
        self.store.sync_calendar(desired,day,days=1)
        self.assertEqual(self.store.top5("rio")["draws"],25)

    def test_conflicting_observation_invalidates_history(self):
        ids=[self.create("rio",i) for i in range(25)]
        self.assertEqual(self.store.top5("rio")["draws"],25)
        self.store.add_observation(ids[-1],"origem-b","automatico",
                                   ["9999","0005","0009","0013","0017","0021","025"])
        self.assertEqual(self.store.top5("rio")["draws"],24)
        self.assertEqual(self.store.top5("rio")["items"],[])
