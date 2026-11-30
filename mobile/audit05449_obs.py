"""Reproduce OBS ownership race and unverified acknowledgement in 4.2.1.
Uses original server loop, local temporary DB and fake OBS; no real stream.
"""
import http.client
import json
import threading
import unittest
from test054_desktop import LocalFixture

class ControlledOBS:
    def __init__(self, server, pause=False, ignore=False):
        self.server=server
        self._enabled=True
        self.config={"scene_map":{p:"Auto" for p in ("espera","resultados","encerrada","emergencia","aguardando")}}
        self.scene_name="Inicial"
        self.entered=threading.Event()
        self.release=threading.Event()
        self.pause=pause
        self.ignore=ignore
        self.calls=[]
    def status(self):
        if self.pause and threading.current_thread().name=="obs-audit-worker":
            self.entered.set()
            if not self.release.wait(5):
                raise RuntimeError("test timeout")
        return {"connected":True,"scene":self.scene_name,"streaming":False}
    def scene(self,name):
        self.calls.append(name)
        if not self.ignore:
            self.scene_name=name
        if name=="Auto":
            self.server.stop_event.set()

class ObsAudit(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.fx.store.set_setting("hold",True)
    def start(self,obs):
        self.fx.server.obs=obs
        t=threading.Thread(target=self.fx.server._sync_scenes,name="obs-audit-worker",daemon=True)
        t.start()
        def cleanup():
            self.fx.server.stop_event.set()
            obs.release.set()
            t.join(6)
        self.addCleanup(cleanup)
        return t
    def manual(self,name):
        c=http.client.HTTPConnection("127.0.0.1",self.fx.server.server_port,timeout=4)
        try:
            c.request("POST","/api/obs/scene",json.dumps({"name":name}),{
                "Content-Type":"application/json","X-Kiara-Token":self.fx.server.token})
            r=c.getresponse()
            self.assertEqual(r.status,200)
            self.assertTrue(json.loads(r.read())["ok"])
        finally:c.close()
    def test_original_manual_race(self):
        obs=ControlledOBS(self.fx.server,pause=True)
        t=self.start(obs)
        self.assertTrue(obs.entered.wait(4))
        self.manual("Manual")
        self.assertEqual(obs.scene_name,"Manual")
        obs.release.set()
        t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(obs.calls,["Manual","Auto"])
        self.assertEqual(self.fx.server.obs_manual_scene,"Manual")
        self.assertEqual(obs.scene_name,"Auto")
        print("REPRODUZIDO: sincronizacao automatica sobrescreveu a cena manual",flush=True)
    def test_original_ack_without_effect(self):
        obs=ControlledOBS(self.fx.server,ignore=True)
        t=self.start(obs)
        t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(obs.calls,["Auto"])
        self.assertEqual(obs.scene_name,"Inicial")
        self.assertEqual(self.fx.server.obs_sync_status["status"],"ok")
        print("REPRODUZIDO: status ok sem confirmar a cena observada",flush=True)

if __name__=="__main__":
    unittest.main(verbosity=2)
