"""Production candidate regression: real server and local HTTP, simulated OBS.
No live connection and no installed data.
"""
import http.client,json,tempfile,threading,time,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from kiara3.server import KiaraServer
from kiara3.storage import Store

class FakeOBS:
    def __init__(self):
        self.config={"url":"ws://127.0.0.1:4455",
                     "scene_map":{k:"Auto" for k in ("espera","resultados","emergencia","encerrada")}}
        self._enabled=True
        self.current="Inicial"
        self.calls=[]
        self.ignore=False
        self.block=False
        self.enter=threading.Event()
        self.release=threading.Event()
    def status(self):
        return {"connected":self._enabled,"scene":self.current}
    def scene(self,name):
        self.calls.append(name)
        if self.block and name=="Auto":
            self.enter.set()
            if not self.release.wait(5):raise RuntimeError("timeout")
        if not self.ignore:self.current=name
    def configure(self,data):
        self.config.update({k:v for k,v in data.items() if k!="password"})
        return dict(self.config)
    def disconnect(self):
        self._enabled=False
        return self.status()

class NativeCoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store=Store(Path(self.tmp.name)/"test.sqlite3")
        self.addCleanup(self.store.close)
        self.server=KiaraServer(("127.0.0.1",0),self.store,{"sources":[]})
        self.obs=FakeOBS()
        self.server.obs=self.obs
        self.c=self.server.obs_coordinator
        self.http=threading.Thread(target=self.server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
        self.http.start()
        def close():
            self.server.stop_event.set()
            self.obs.release.set()
            self.server.shutdown()
            self.server.server_close()
            self.http.join(5)
        self.addCleanup(close)
    def post(self,path,data,auth=True):
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=10)
        try:
            conn.request("POST",path,json.dumps(data),{"Content-Type":"application/json","X-Kiara-Token":self.server.token if auth else "bad"})
            r=conn.getresponse()
            return r.status,json.loads(r.read())
        finally:conn.close()
    def worker(self):
        t=threading.Thread(target=self.server._sync_scenes,daemon=True)
        t.start()
        def stop():
            self.server.stop_event.set()
            self.obs.release.set()
            t.join(8)
            self.assertFalse(t.is_alive())
        self.addCleanup(stop)
    def wait_for(self,predicate):
        until=time.monotonic()+5
        while time.monotonic()<until:
            if predicate():return
            time.sleep(.02)
        self.fail("state not observed")
    def test_default_server_has_coordinator_and_no_new_listener(self):
        self.assertIs(self.c.s,self.server)
        self.assertEqual(self.server.control_revision(),(0,0))
        self.assertEqual(self.server.server_address[0],"127.0.0.1")
        self.assertEqual(self.post("/api/obs/auto",{},False)[0],403)
        self.assertEqual(self.server.control_revision(),(0,0))
    def test_manual_priority_under_actual_http_concurrency(self):
        self.obs.block=True
        with ThreadPoolExecutor(max_workers=2) as pool:
            auto=pool.submit(self.c.step,0,"espera","Auto")
            try:
                self.assertTrue(self.obs.enter.wait(3))
                manual=pool.submit(self.post,"/api/obs/scene",{"name":"Manual"})
            finally:self.obs.release.set()
            self.assertEqual(auto.result(8),"observed")
            self.assertEqual(manual.result(8)[0],200)
        self.assertEqual(self.obs.calls,["Auto","Manual"])
        self.assertEqual(self.c.step(0,"espera","Auto"),"stale")
        self.assertEqual(self.obs.current,"Manual")
    def test_manual_readback_failure_is_not_success(self):
        self.obs.ignore=True
        self.assertEqual(self.post("/api/obs/scene",{"name":"Manual"})[0],503)
        self.assertEqual(self.server.obs_manual_scene,"Manual")
        self.assertEqual(self.server.obs_sync_status["status"],"falha_manual")
        self.assertEqual(self.c.step(self.c.revision,"espera","Auto"),"stale")
    def test_resume_is_pending_until_worker_observes(self):
        self.assertEqual(self.post("/api/obs/scene",{"name":"Manual"})[0],200)
        self.assertEqual(self.post("/api/obs/auto",{})[0],200)
        self.assertEqual(self.server.obs_sync_status["status"],"retomando")
        self.assertEqual(self.obs.current,"Manual")
        self.worker()
        self.wait_for(lambda:self.server.obs_sync_status.get("status")=="ok")
        self.assertEqual(self.obs.current,"Auto")
    def test_false_ack_automatic_is_uncertain(self):
        self.obs.ignore=True
        self.assertEqual(self.c.step(0,"espera","Auto"),"uncertain")
        self.assertEqual(self.server.obs_sync_status["status"],"falha")
    def test_panel_revisions_include_same_value_and_restore(self):
        for path,body in [
            ("/api/settings",{"key":"publishing","value":False}),
            ("/api/settings",{"key":"publishing","value":True}),
            ("/api/settings",{"key":"publishing","value":False}),
            ("/api/focus",{"game":"auto"}),
            ("/api/screen",{"mode":"waiting"}),
            ("/api/screen",{"mode":"auto"})]:
            self.assertEqual(self.post(path,body)[0],200)
        self.assertEqual(self.server.control_revision(),(6,0))
        self.assertFalse(self.store.setting("publishing"))
    def test_configuration_and_disconnect_invalidate_old_revision(self):
        old=self.c.revision
        self.assertEqual(self.post("/api/obs/config",{"scene_map":{"espera":"Auto"}})[0],200)
        self.assertEqual(self.c.resume(old),"stale")
        old=self.c.revision
        self.assertEqual(self.post("/api/obs/disconnect",{})[0],200)
        self.assertEqual(self.c.resume(old),"stale")
        self.assertEqual(self.server.obs_sync_status["status"],"desconectado")
    def test_emergency_preserves_manual_scene(self):
        self.assertEqual(self.post("/api/obs/scene",{"name":"Manual"})[0],200)
        self.assertEqual(self.post("/api/settings",{"key":"hold","value":True})[0],200)
        self.worker()
        time.sleep(.15)
        self.assertEqual(self.obs.current,"Manual")
        self.assertTrue(self.store.setting("hold"))
        self.assertEqual(self.post("/api/obs/auto",{})[0],200)
        self.wait_for(lambda:self.obs.current=="Auto")
        self.assertTrue(self.store.setting("hold"))

if __name__=="__main__":unittest.main(verbosity=2)
