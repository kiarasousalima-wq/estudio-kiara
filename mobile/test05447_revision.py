"""Candidate for atomic settings-only coordination. Test fixture, not production patch."""
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from test054_desktop import LocalFixture

class SettingsRevision:
    """Shares Store.lock with local panel settings. Process-local revision only."""
    def __init__(self, fixture):
        if type(fixture) is not LocalFixture:
            raise TypeError("temporary fixture required")
        self.store=fixture.store
        self.original=self.store.set_setting
        self.revision=0
        # Only patch the isolated instance. No desktop files are modified.
        self.store.set_setting=self.panel_set
    def snapshot(self):
        with self.store.lock:
            return self.revision,self.store.setting("hold"),self.store.setting("publishing")
    def panel_set(self,key,value):
        with self.store.lock:
            # Advance before attempting a mutation, even if it later fails.
            self.revision+=1
            return self.original(key,value)
    def emergency_if_current(self,expected):
        if type(expected) is not int or expected<0:
            return "rejected"
        with self.store.lock:
            if self.revision!=expected:
                return "stale"
            if self.store.setting("hold"):
                return "already_active"
            self.revision+=1
            self.original("hold",True)
            self.store.sync_publications()
            return "observed" if self.store.setting("hold") else "uncertain"

class RevisionTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.gate=SettingsRevision(self.fx)
    def panel(self,value):
        code,data=self.fx.request("POST","/api/settings",{"key":"publishing","value":value},self.fx.server.token)
        self.assertEqual(code,200)
        self.assertTrue(data["ok"])
    def test_unchanged(self):
        rev,_,_=self.gate.snapshot()
        self.assertEqual(self.gate.emergency_if_current(rev),"observed")
        self.assertTrue(self.fx.store.setting("hold"))
    def test_panel_after_preparation(self):
        rev,_,pub=self.gate.snapshot()
        self.panel(not pub)
        self.assertEqual(self.gate.emergency_if_current(rev),"stale")
        self.assertFalse(self.fx.store.setting("hold"))
    def test_panel_restore(self):
        rev,_,pub=self.gate.snapshot()
        self.panel(not pub)
        self.panel(pub)
        self.assertEqual(self.gate.snapshot()[0],rev+2)
        self.assertEqual(self.gate.emergency_if_current(rev),"stale")
        self.assertFalse(self.fx.store.setting("hold"))
    def test_same_value_conservative(self):
        rev,_,pub=self.gate.snapshot()
        self.panel(pub)
        self.assertEqual(self.gate.emergency_if_current(rev),"stale")
    def test_competing_emergency(self):
        rev,_,_=self.gate.snapshot()
        with ThreadPoolExecutor(max_workers=6) as pool:
            result=list(pool.map(lambda _:self.gate.emergency_if_current(rev),range(6)))
        self.assertEqual(result.count("observed"),1)
        self.assertEqual(result.count("stale"),5)
        self.assertTrue(self.fx.store.setting("hold"))
    def test_local_emergency_already_active(self):
        self.fx.store.set_setting("hold",True)
        rev,_,_=self.gate.snapshot()
        self.assertEqual(self.gate.emergency_if_current(rev),"already_active")
        self.assertEqual(self.gate.snapshot()[0],rev)
    def test_invalid_revision(self):
        for bad in (True,-1,None,"0"):
            self.assertEqual(self.gate.emergency_if_current(bad),"rejected")
        self.assertFalse(self.fx.store.setting("hold"))
    def test_lock_serialization(self):
        rev,_,pub=self.gate.snapshot()
        entered=threading.Event()
        def panel_worker():
            entered.set()
            self.panel(not pub)
        with ThreadPoolExecutor(max_workers=1) as pool:
            with self.fx.store.lock:
                future=pool.submit(panel_worker)
                self.assertTrue(entered.wait(2))
                # This critical section prevents the panel mutation from interleaving.
                self.assertEqual(self.gate.emergency_if_current(rev),"observed")
                self.assertEqual(self.fx.store.setting("publishing"),pub)
            future.result(timeout=5)
        self.assertEqual(self.gate.snapshot()[0],rev+2)

if __name__=="__main__":
    unittest.main(verbosity=2)
