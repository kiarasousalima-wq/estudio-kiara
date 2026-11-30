"""Tests against patched disposable original server routes and loop."""
import http.client
import json
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from test054_desktop import LocalFixture
from test054410_obs_coordinator import ObsCoordinator, FakeOBS

class ConfigurableOBS(FakeOBS):
    def __init__(self):
        super().__init__()
        self._enabled=True
        self.config={"scene_map":{"emergencia":"Auto"}}
    def configure(self,data):
        self.config={"scene_map":dict(data["scene_map"])}
        return self.config
    def connect(self):
        self._enabled=True
        self.connected=True
        return {"connected":True}
    def disconnect(self):
        self._enabled=False
        self.connected=False
        return {"connected":False}

class WiringTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.fx.store.set_setting("hold",True)
        self.obs=ConfigurableOBS()
        self.fx.server.obs=self.obs
        self.c=ObsCoordinator(self.fx)
        self.fx.server.obs_coordinator=self.c
    def post(self,path,data=None,auth=True):
        c=http.client.HTTPConnection("127.0.0.1",self.fx.server.server_port,timeout=6)
        try:
            headers={"Content-Type":"application/json"}
            if auth:headers["X-Kiara-Token"]=self.fx.server.token
            c.request("POST","/api/obs/"+path,json.dumps(data or {}),headers)
            r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()
    def worker(self):
        t=threading.Thread(target=self.fx.server._sync_scenes,daemon=True)
        t.start()
        def close():
            self.obs.release.set()
            self.fx.server.stop_event.set()
            t.join(5)
        self.addCleanup(close)
        return t
    def wait(self,predicate):
        end=time.monotonic()+5
        while time.monotonic()<end:
            if predicate():return
            time.sleep(.025)
        self.fail("expected observable state not reached")
    def test_auth_original(self):
        self.assertEqual(self.post("scene",{"name":"Manual"},False)[0],403)
        self.assertEqual(self.c.revision,0)
    def test_manual_route_and_loop(self):
        self.assertEqual(self.post("scene",{"name":"Manual"})[0],200)
        self.worker()
        self.assertEqual(self.post("auto")[0],200)
        self.wait(lambda:self.fx.server.obs_sync_status.get("status")=="ok")
        self.assertEqual(self.obs.scene_name,"Auto")
        self.assertEqual(self.obs.calls,["Manual","Auto"])
    def test_manual_during_auto_io(self):
        self.obs.block=True
        self.worker()
        self.assertTrue(self.obs.entered.wait(3))
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.post,"scene",{"name":"Manual"})
            self.obs.release.set()
            self.assertEqual(pending.result(timeout=5)[0],200)
        self.assertEqual(self.obs.calls,["Auto","Manual"])
        self.assertEqual(self.fx.server.obs_manual_scene,"Manual")
        self.assertEqual(self.obs.scene_name,"Manual")
    def test_false_ack(self):
        self.obs.ignore=True
        self.worker()
        self.wait(lambda:self.fx.server.obs_sync_status.get("status")=="falha")
        self.assertEqual(self.obs.scene_name,"Inicial")
    def test_manual_failed(self):
        self.obs.ignore=True
        self.assertEqual(self.post("scene",{"name":"Manual"})[0],503)
        self.assertEqual(self.fx.server.obs_manual_scene,"Manual")
        self.assertEqual(self.c.step(self.c.revision,"emergencia","Auto"),"stale")
    def test_config_invalidates(self):
        rev=self.c.revision
        self.assertEqual(self.post("config",{"scene_map":{"emergencia":"Nova"}})[0],200)
        self.assertEqual(self.c.step(rev,"emergencia","Auto"),"stale")
        self.worker()
        self.wait(lambda:self.fx.server.obs_sync_status.get("status")=="ok")
        self.assertEqual(self.obs.scene_name,"Nova")
    def test_disconnect_invalidates(self):
        rev=self.c.revision
        self.assertEqual(self.post("disconnect")[0],200)
        self.assertEqual(self.c.step(rev,"emergencia","Auto"),"stale")
        self.worker()
        self.wait(lambda:self.fx.server.obs_sync_status.get("status")=="desconectado")
        self.assertEqual(self.obs.calls,[])
    def test_reconnect(self):
        self.assertEqual(self.post("disconnect")[0],200)
        self.assertEqual(self.post("connect",{"scene_map":{"emergencia":"Nova"}})[0],200)
        self.worker()
        self.wait(lambda:self.fx.server.obs_sync_status.get("status")=="ok")
        self.assertEqual(self.obs.scene_name,"Nova")
    def test_config_during_auto_io(self):
        self.obs.block=True
        self.worker()
        self.assertTrue(self.obs.entered.wait(3))
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(self.post,"config",{"scene_map":{"emergencia":"Nova"}})
            self.obs.release.set()
            self.assertEqual(pending.result(timeout=5)[0],200)
        self.wait(lambda:self.obs.scene_name=="Nova" and self.fx.server.obs_sync_status.get("status")=="ok")
        self.assertEqual(self.obs.calls,["Auto","Nova"])

if __name__=="__main__":
    unittest.main(verbosity=2)
