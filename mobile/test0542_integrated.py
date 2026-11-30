"""Compose previous lab modules with the original desktop fixture.
No production configuration, no external network, no real OBS.
"""
import http.client
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from controle_http import Lab, create_server
from test054_desktop import LocalFixture
from verificacao import avaliar_emergencia, avaliar_obs_auto

class FixtureBackend:
    def __init__(self, fixture):
        if type(fixture) is not LocalFixture:
            raise TypeError("fixture required")
        self.fx=fixture
        self.revision=0
        self.last=None
        self.calls=0
        self.fault=None
    def state(self):
        s=self.fx.state()
        # Narrow observed revision; cannot serve as a production atomic revision.
        fingerprint=json.dumps({k:s.get(k) for k in
            ("version","hold","publishing","obs_manual_scene","obs_sync","screen_mode","focus_game")},sort_keys=True)
        if self.last is not None and self.last!=fingerprint:
            self.revision+=1
        self.last=fingerprint
        return {"version":s["version"],"revision":self.revision,"hold":s["hold"],
                "obs":"automatico" if s["obs_manual_scene"] is None else "manual"}
    def apply(self,path,payload):
        self.calls+=1
        before=self.fx.state()
        if path=="/api/settings" and payload=={"key":"hold","value":True}:
            if before["hold"] is True:
                raise RuntimeError("already active; no mutation")
            code,r=self.fx.request("POST",path,payload,self.fx.server.token)
            after=self.fx.state()
            if self.fault=="lost_reply":
                raise RuntimeError("simulated lost response")
            if avaliar_emergencia(before,after,resposta_ok=code==200 and r.get("ok") is True,amostra_nova=True)!="estado_emergencia_observado":
                raise RuntimeError("not verified")
        elif path=="/api/obs/auto" and payload=={}:
            code,r=self.fx.request("POST",path,payload,self.fx.server.token)
            # A fixture-only hook represents the later OBS synchronization.
            if self.fault=="simulated_sync":
                self.fx.server.obs_sync_status={"status":"ok","phase":"espera","scene":"Ensaio"}
            a=self.fx.state()
            status,obs=self.fx.request("GET","/api/obs")
            b=self.fx.state()
            if avaliar_obs_auto(a,obs,b,resposta_ok=code==200 and r.get("ok") is True and status==200,amostras_novas=True)!="sincronizacao_observada":
                raise RuntimeError("not verified")
        else:
            raise RuntimeError("not allowed")

class IntegratedTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.fx.server.obs_manual_scene="Manual"
        self.lab=Lab(True)
        self.backend=FixtureBackend(self.fx)
        self.lab.backend=self.backend
        self.server=create_server(self.lab)
        t=threading.Thread(target=self.server.serve_forever,daemon=True)
        t.start()
        def close():
            self.server.shutdown();self.server.server_close();t.join(3)
        self.addCleanup(close)
    def call(self,path,body=None,auth=True):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=8)
        try:
            headers={}
            if auth:headers["Authorization"]="Bearer "+self.lab.secret
            if body is not None:headers["Content-Type"]="application/json"
            c.request("GET" if body is None else "POST","/ensaio/"+path,
                      body=None if body is None else json.dumps(body),headers=headers)
            r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()
    def prepare(self,action="ativar_emergencia"):
        status,data=self.call("preparar",{"action":action})
        self.assertEqual(status,200)
        return {"action":action,"confirmation":data["confirmation"]}
    def test_unauthenticated(self):
        self.assertEqual(self.call("estado",auth=False)[0],403)
        self.assertEqual(self.backend.calls,0)
    def test_disabled(self):
        self.lab.policy.enabled=False
        self.assertEqual(self.call("preparar",{"action":"ativar_emergencia"})[0],409)
        self.assertEqual(self.backend.calls,0)
    def test_prepare_no_mutation(self):
        self.prepare()
        self.assertFalse(self.fx.store.setting("hold"))
        self.assertEqual(self.backend.calls,0)
    def test_emergency_and_replay(self):
        p=self.prepare()
        self.assertEqual(self.call("confirmar",p)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,1)
    def test_stale_revision(self):
        p=self.prepare()
        self.fx.store.set_setting("publishing",not self.fx.store.setting("publishing"))
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,0)
    def test_concurrent_confirmations(self):
        p=self.prepare()
        with ThreadPoolExecutor(max_workers=6) as pool:
            statuses=list(pool.map(lambda _:self.call("confirmar",p)[0],range(6)))
        self.assertEqual(sorted(statuses),[200]+[409]*5)
        self.assertEqual(self.backend.calls,1)
    def test_lost_response(self):
        p=self.prepare()
        self.backend.fault="lost_reply"
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertFalse(data["retry_automatically"])
        self.assertTrue(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,1)
    def test_obs_ack_not_enough(self):
        p=self.prepare("obs_automatico")
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertEqual(data["status"],"incerto")
        self.assertIsNone(self.fx.server.obs_manual_scene)
        self.assertEqual(self.backend.calls,1)
    def test_obs_simulated_observation(self):
        p=self.prepare("obs_automatico")
        self.backend.fault="simulated_sync"
        self.assertEqual(self.call("confirmar",p)[0],200)
        self.assertEqual(self.backend.calls,1)
    def test_wrong_action(self):
        p=self.prepare()
        p["action"]="obs_automatico"
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,0)

if __name__=="__main__":
    unittest.main(verbosity=2)
