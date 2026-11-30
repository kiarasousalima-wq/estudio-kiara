"""Integration against exact desktop 4.2.1 code in temporary directory.
Never points at an installed server; no polling, no real OBS, no remote access.
"""
import http.client
import json
import pathlib
import tempfile
import threading
import unittest

from kiara3.server import KiaraServer
from kiara3.storage import Store

class SimulatedOBS:
    def __init__(self):
        self.scene_name = "Ensaio"
        self.connected = True
        self._enabled = False
    def status(self):
        return {"connected": self.connected, "scene": self.scene_name,
                "streaming": False}

class LocalFixture:
    def __init__(self):
        self.temp = tempfile.TemporaryDirectory(prefix="kiara-integration-")
        self.store = Store(pathlib.Path(self.temp.name)/"test.sqlite3")
        self.server = KiaraServer(("127.0.0.1",0), self.store, {"sources":[]})
        self.server.obs = SimulatedOBS()
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)
        self.store.close()
        self.temp.cleanup()
    def request(self, method, path, data=None, token=None):
        # Destination derived solely from an instance constructed by this fixture.
        if path not in ("/healthz","/api/state","/api/obs","/api/settings","/api/obs/auto"):
            raise ValueError("route not allowed in fixture")
        c = http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=3)
        try:
            headers={"Cache-Control":"no-store"}
            if token is not None: headers["X-Kiara-Token"]=token
            body=None
            if data is not None:
                body=json.dumps(data).encode()
                headers["Content-Type"]="application/json"
            c.request(method,path,body=body,headers=headers)
            r=c.getresponse()
            raw=r.read(4*1024*1024+1)
            if len(raw)>4*1024*1024: raise ValueError("response too large")
            return r.status,json.loads(raw)
        finally:
            c.close()
    def state(self):
        status,obj=self.request("GET","/api/state")
        if status!=200 or obj.get("version")!="4.2.1":
            raise RuntimeError("desktop version/state mismatch")
        return obj

class Adapter:
    """Fixture-only adapter; has no configuration for existing server or token."""
    def __init__(self, fixture):
        if type(fixture) is not LocalFixture:
            raise TypeError("fixture required")
        self.fixture=fixture
    def emergency(self):
        before=self.fixture.state()
        if before.get("hold") is True:
            return "already_active"
        code, reply=self.fixture.request("POST","/api/settings",{"key":"hold","value":True},self.fixture.server.token)
        if code!=200 or reply.get("ok") is not True:
            return "uncertain"
        after=self.fixture.state()
        p=after.get("presentation",{})
        air=after.get("on_air",{})
        return "observed" if (
            after.get("hold") is True and p.get("phase")=="emergencia"
            and p.get("events")==[] and "next" in p and p["next"] is None
            and air.get("events")==[] and "game" in air and air["game"] is None
            and after.get("historical_results")==[]
        ) else "uncertain"
    def resume_obs(self):
        code,reply=self.fixture.request("POST","/api/obs/auto",{},self.fixture.server.token)
        if code!=200 or reply.get("ok") is not True:
            return "uncertain"
        # Acknowledgement alone is deliberately never called synchronized.
        return self.verify_obs()
    def verify_obs(self):
        a=self.fixture.state()
        code,obs=self.fixture.request("GET","/api/obs")
        b=self.fixture.state()
        if code!=200 or obs.get("connected") is not True:
            return "uncertain"
        for s in (a,b):
            if "obs_manual_scene" not in s or s["obs_manual_scene"] is not None:
                return "uncertain"
            sync=s.get("obs_sync",{})
            if sync.get("status")!="ok" or sync.get("phase") not in ("espera","resultados","emergencia","encerrada"):
                return "uncertain"
            if not isinstance(sync.get("scene"),str) or not sync["scene"] or sync["scene"]!=obs.get("scene"):
                return "uncertain"
        if a["obs_sync"]["phase"]!=b["obs_sync"]["phase"]: return "uncertain"
        return "observed_simulation"

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.adapter=Adapter(self.fx)
    def test_version(self):
        self.assertEqual(self.fx.state()["version"],"4.2.1")
    def test_no_token(self):
        self.assertEqual(self.fx.request("POST","/api/settings",{"key":"hold","value":True})[0],403)
        self.assertFalse(self.fx.state()["hold"])
    def test_wrong_token(self):
        self.assertEqual(self.fx.request("POST","/api/settings",{"key":"hold","value":True},"wrong")[0],403)
        self.assertFalse(self.fx.state()["hold"])
    def test_emergency(self):
        self.assertEqual(self.adapter.emergency(),"observed")
        self.assertTrue(self.fx.store.setting("hold"))
    def test_already_active(self):
        self.fx.store.set_setting("hold",True)
        before=len(self.fx.store.audit())
        self.assertEqual(self.adapter.emergency(),"already_active")
        self.assertEqual(len(self.fx.store.audit()),before)
    def test_resume_not_scene_confirmation(self):
        self.fx.server.obs_manual_scene="Manual"
        self.assertEqual(self.adapter.resume_obs(),"uncertain")
        self.assertIsNone(self.fx.server.obs_manual_scene)
        self.assertEqual(self.fx.server.obs_sync_status["status"],"retomando")
    def test_obs_matching_simulated(self):
        self.fx.server.obs_sync_status={"status":"ok","phase":"espera","scene":"Ensaio"}
        self.assertEqual(self.adapter.verify_obs(),"observed_simulation")
    def test_obs_mismatch(self):
        self.fx.server.obs_sync_status={"status":"ok","phase":"espera","scene":"Other"}
        self.assertEqual(self.adapter.verify_obs(),"uncertain")
    def test_obs_disconnected(self):
        self.fx.server.obs.connected=False
        self.fx.server.obs_sync_status={"status":"ok","phase":"espera","scene":"Ensaio"}
        self.assertEqual(self.adapter.verify_obs(),"uncertain")
    def test_obs_manual(self):
        self.fx.server.obs_manual_scene="Manual"
        self.fx.server.obs_sync_status={"status":"ok","phase":"espera","scene":"Ensaio"}
        self.assertEqual(self.adapter.verify_obs(),"uncertain")
    def test_non_fixture_rejected(self):
        with self.assertRaises(TypeError): Adapter("http://127.0.0.1:8790")
    def test_arbitrary_path_rejected(self):
        with self.assertRaises(ValueError): self.fx.request("POST","/api/events",{})

if __name__=="__main__":
    unittest.main(verbosity=2)
