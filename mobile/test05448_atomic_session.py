"""Emergency-only integration of the existing route/session and settings revision.
Temporary original desktop fixture. No production target, real OBS or external network.
"""
import copy
import http.client
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from rota_sessao import RouteSession
from api_nativa import create_native_lab
from proxy_ensaio import create_proxy
from test054_desktop import LocalFixture
from test05447_revision import SettingsRevision
from verificacao import avaliar_emergencia

HOST="ensaio.example.ts.net"
LOGIN="operator@example.invalid"
BASE={"TCP":{"8444":{"HTTPS":True}},"Web":{HOST+":8444":{"Handlers":{"/":{"Proxy":"http://127.0.0.1:18793"}}}}}

class AtomicBackend:
    def __init__(self, fx):
        self.fx=fx
        self.gate=SettingsRevision(fx)
        self.expected=None
        self.calls=0
        self.before_apply=None
    def state(self):
        rev,hold,publishing=self.gate.snapshot()
        self.expected=rev
        return {"version":"4.2.1","revision":rev,"hold":hold,"obs":"manual"}
    def apply(self,path,payload):
        # Lab serializes calls to state/apply. CAS below rechecks the captured
        # revision while holding Store.lock; panel writes use the same lock.
        expected=self.expected
        self.calls+=1
        if path!="/api/settings" or payload!={"key":"hold","value":True}:
            raise RuntimeError("only emergency is enabled in this fixture")
        before=self.fx.state()
        if self.before_apply:
            self.before_apply()
        result=self.gate.emergency_if_current(expected)
        if result!="observed":
            raise RuntimeError("not applied or not verified")
        after=self.fx.state()
        if avaliar_emergencia(before,after,resposta_ok=True,amostra_nova=True)!="estado_emergencia_observado":
            raise RuntimeError("presentation not verified")

class IntegratedRevisionTests(unittest.TestCase):
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.cfg=copy.deepcopy(BASE)
        self.route=RouteSession(LOGIN,HOST,lambda:self.cfg,enabled=True)
        self.backend=AtomicBackend(self.fx)
        self.route._session._lab.backend=self.backend
        self.secret=self.route.issue()
        self.native=create_native_lab(self.route)
        self.proxy=create_proxy(self.native,lambda:LOGIN,0)
        for server in (self.native,self.proxy):
            t=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
            t.start()
            def close(s=server,thread=t):
                s.shutdown();s.server_close();thread.join(3)
            self.addCleanup(close)
    def call(self,action,body=None,secret=None):
        c=http.client.HTTPConnection("127.0.0.1",self.proxy.server_port,timeout=8)
        try:
            headers={"Authorization":"Bearer "+(self.secret if secret is None else secret)}
            if body is not None:headers["Content-Type"]="application/json"
            c.request("GET" if body is None else "POST","/ensaio/"+action,
                      body=None if body is None else json.dumps(body),headers=headers)
            r=c.getresponse()
            return r.status,json.loads(r.read())
        finally:c.close()
    def prepare(self,action="ativar_emergencia"):
        s,b=self.call("preparar",{"action":action})
        self.assertEqual(s,200)
        return {"action":action,"confirmation":b["confirmation"]}
    def panel(self,value):
        s,b=self.fx.request("POST","/api/settings",{"key":"publishing","value":value},self.fx.server.token)
        self.assertEqual(s,200)
        self.assertTrue(b["ok"])
    def test_valid(self):
        p=self.prepare()
        self.assertFalse(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_panel_restoration(self):
        p=self.prepare()
        old=self.fx.store.setting("publishing")
        self.panel(not old);self.panel(old)
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,0)
        self.assertFalse(self.fx.store.setting("hold"))
    def test_race_after_admission(self):
        p=self.prepare()
        self.backend.before_apply=lambda:self.panel(not self.fx.store.setting("publishing"))
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertFalse(data["retry_automatically"])
        self.assertFalse(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.backend.calls,1)
    def test_partial_failure(self):
        p=self.prepare()
        original=self.fx.store.sync_publications
        def fail():raise RuntimeError("injected failure after settings commit")
        self.fx.store.sync_publications=fail
        try:
            code,data=self.call("confirmar",p)
            self.assertEqual(code,503)
            self.assertFalse(data["retry_automatically"])
            self.assertTrue(self.fx.store.setting("hold"))
            self.assertEqual(self.call("confirmar",p)[0],409)
            self.assertEqual(self.backend.calls,1)
        finally:self.fx.store.sync_publications=original
    def test_parallel(self):
        p=self.prepare()
        with ThreadPoolExecutor(max_workers=6) as ex:
            results=list(ex.map(lambda _:self.call("confirmar",p)[0],range(6)))
        self.assertEqual(sorted(results),[200]+[409]*5)
        self.assertEqual(self.backend.calls,1)
    def test_rotation(self):
        p=self.prepare()
        old=self.secret
        self.secret=self.route.issue()
        self.assertEqual(self.call("confirmar",p,secret=old)[0],403)
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertFalse(self.fx.store.setting("hold"))
    def test_route_revocation(self):
        p=self.prepare()
        self.cfg["AllowFunnel"]={HOST+":8444":True}
        self.assertEqual(self.call("confirmar",p)[0],403)
        self.assertEqual(self.backend.calls,0)
        self.assertFalse(self.fx.store.setting("hold"))
    def test_obs_not_enabled(self):
        p=self.prepare("obs_automatico")
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertEqual(data["status"],"incerto")
        self.assertFalse(data["retry_automatically"])
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_invalid_credential(self):
        self.assertEqual(self.call("estado",secret="incorrect")[0],403)
        self.assertEqual(self.backend.calls,0)

if __name__=="__main__":
    unittest.main(verbosity=2)
