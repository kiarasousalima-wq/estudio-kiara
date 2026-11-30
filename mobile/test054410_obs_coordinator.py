"""OBS coordination candidate, restricted to temporary fixture.
Not wired into production routes or automatic worker.
"""
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from test054_desktop import LocalFixture

class ObsCoordinator:
    def __init__(self, fx):
        if type(fx) is not LocalFixture:
            raise TypeError("fixture required")
        self.s=fx.server
        self.lock=threading.RLock()
        self.revision=0
    def snapshot(self):
        with self.lock:
            return self.revision,self.s.obs_manual_scene
    def manual(self,name):
        if not isinstance(name,str) or not name.strip():
            return "rejected"
        with self.lock:
            self.revision+=1
            # Claim ownership before I/O, even on uncertain effect.
            self.s.obs_manual_scene=name
            self.s.obs_sync_status={"status":"manual_pendente"}
            try:
                self.s.obs.scene(name)
                status=self.s.obs.status()
                if status.get("connected") is True and status.get("scene")==name:
                    self.s.obs_sync_status={"status":"manual","scene":name}
                    return "observed"
            except Exception:
                pass
            self.s.obs_sync_status={"status":"falha_manual"}
            return "uncertain"
    def resume(self,expected):
        with self.lock:
            if type(expected) is not int or expected!=self.revision:
                return "stale"
            self.revision+=1
            self.s.obs_manual_scene=None
            self.s.obs_sync_status={"status":"retomando"}
            return "pending"
    def step(self,expected,phase,name):
        with self.lock:
            if type(expected) is not int or expected!=self.revision or self.s.obs_manual_scene is not None:
                return "stale"
            if phase not in ("espera","resultados","encerrada","emergencia") or not isinstance(name,str) or not name.strip():
                return "rejected"
            try:
                status=self.s.obs.status()
                if status.get("connected") is not True:
                    raise RuntimeError("disconnected")
                if status.get("scene")!=name:
                    self.s.obs.scene(name)
                status=self.s.obs.status()
                if status.get("connected") is not True or status.get("scene")!=name:
                    raise RuntimeError("scene not observed")
                self.s.obs_sync_status={"status":"ok","phase":phase,"scene":name}
                return "observed"
            except Exception:
                self.s.obs_sync_status={"status":"falha","phase":phase}
                return "uncertain"

class FakeOBS:
    def __init__(self):
        self.scene_name="Inicial"
        self.connected=True
        self.calls=[]
        self.ignore=False
        self.fail=False
        self.block=False
        self.entered=threading.Event()
        self.release=threading.Event()
    def status(self):
        return {"connected":self.connected,"scene":self.scene_name}
    def scene(self,name):
        self.calls.append(name)
        if self.block and name=="Auto":
            self.entered.set()
            if not self.release.wait(3):
                raise RuntimeError("timeout")
        if self.fail:raise RuntimeError("failed")
        if not self.ignore:self.scene_name=name

class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.obs=FakeOBS()
        self.fx.server.obs=self.obs
        self.c=ObsCoordinator(self.fx)
    def test_manual_rejects_stale_auto(self):
        rev,_=self.c.snapshot()
        self.assertEqual(self.c.manual("Manual"),"observed")
        self.assertEqual(self.c.step(rev,"espera","Auto"),"stale")
        self.assertEqual(self.obs.calls,["Manual"])
    def test_auto_already_in_flight_manual_last(self):
        rev,_=self.c.snapshot()
        self.obs.block=True
        with ThreadPoolExecutor(max_workers=2) as pool:
            a=pool.submit(self.c.step,rev,"espera","Auto")
            try:
                self.assertTrue(self.obs.entered.wait(2))
                b=pool.submit(self.c.manual,"Manual")
            finally:self.obs.release.set()
            self.assertEqual(a.result(timeout=4),"observed")
            self.assertEqual(b.result(timeout=4),"observed")
        self.assertEqual(self.obs.calls,["Auto","Manual"])
        self.assertEqual(self.obs.scene_name,"Manual")
        self.assertEqual(self.fx.server.obs_sync_status["status"],"manual")
    def test_ack_without_effect(self):
        self.obs.ignore=True
        self.assertEqual(self.c.step(0,"espera","Auto"),"uncertain")
        self.assertEqual(self.fx.server.obs_sync_status["status"],"falha")
    def test_disconnected(self):
        self.obs.connected=False
        self.assertEqual(self.c.step(0,"espera","Auto"),"uncertain")
        self.assertEqual(self.obs.calls,[])
    def test_failed_manual_keeps_ownership(self):
        self.obs.fail=True
        self.assertEqual(self.c.manual("Manual"),"uncertain")
        rev,owner=self.c.snapshot()
        self.assertEqual(owner,"Manual")
        self.assertEqual(self.c.step(rev,"espera","Auto"),"stale")
    def test_resume_is_pending_not_success(self):
        self.c.manual("Manual")
        rev,_=self.c.snapshot()
        self.assertEqual(self.c.resume(rev),"pending")
        self.assertEqual(self.fx.server.obs_sync_status["status"],"retomando")
        self.assertEqual(self.obs.calls,["Manual"])
        new,_=self.c.snapshot()
        self.assertEqual(self.c.step(new,"espera","Auto"),"observed")
    def test_stale_resume_after_manual_restore(self):
        self.c.manual("Manual")
        rev,_=self.c.snapshot()
        self.c.manual("Outra");self.c.manual("Manual")
        self.assertEqual(self.c.resume(rev),"stale")
        self.assertEqual(self.fx.server.obs_manual_scene,"Manual")
    def test_observed_without_duplicate_scene(self):
        self.obs.scene_name="Auto"
        self.assertEqual(self.c.step(0,"espera","Auto"),"observed")
        self.assertEqual(self.obs.calls,[])

if __name__=="__main__":
    unittest.main(verbosity=2)
