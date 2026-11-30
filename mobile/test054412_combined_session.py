"""Combined emergency/OBS session integration, disposable 4.2.1 checkout only."""
import copy
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from test05448_atomic_session import IntegratedRevisionTests, HOST, LOGIN, BASE
from test054_desktop import LocalFixture
from test05447_revision import SettingsRevision
from test054410_obs_coordinator import ObsCoordinator
from test054411_obs_wiring import ConfigurableOBS, WiringTests
from rota_sessao import RouteSession
from api_nativa import create_native_lab
from proxy_ensaio import create_proxy
from verificacao import avaliar_emergencia, avaliar_obs_auto

class CombinedBackend:
    def __init__(self,fx,coordinator):
        self.fx=fx
        self.c=coordinator
        self.gate=SettingsRevision(fx)
        self.expected=None
        self.calls=0
        self.before_apply=None
    def snapshot(self):
        # Consistent lock order: OBS first, then Store. No HTTP while holding Store.lock.
        with self.c.lock,self.fx.store.lock:
            sr,hold,_=self.gate.snapshot()
            orev,manual=self.c.snapshot()
            return (sr,orev),hold,manual
    def state(self):
        pair,hold,manual=self.snapshot()
        self.expected=pair
        return {"version":"4.2.1","revision":sum(pair),"hold":hold,
                "obs":"automatico" if manual is None else "manual"}
    def apply(self,path,payload):
        expected=self.expected
        self.calls+=1
        before=self.fx.state()
        if self.before_apply:self.before_apply()
        emergency=path=="/api/settings" and payload=={"key":"hold","value":True}
        resume=path=="/api/obs/auto" and payload=={}
        if not emergency and not resume:raise RuntimeError("not allowed")
        with self.c.lock,self.fx.store.lock:
            if self.snapshot()[0]!=expected:raise RuntimeError("stale")
            if emergency:
                if self.gate.emergency_if_current(expected[0])!="observed":
                    raise RuntimeError("emergency not observed")
            else:
                if self.c.resume(expected[1])!="pending":raise RuntimeError("not admitted")
        target=(expected[0]+int(emergency),expected[1]+int(resume))
        if emergency:
            after=self.fx.state()
            if self.snapshot()[0]!=target or avaliar_emergencia(before,after,resposta_ok=True,amostra_nova=True)!="estado_emergencia_observado":
                raise RuntimeError("emergency not verified")
            return
        # Never repeat resume. Observe the regular worker, bounded by proxy timeout.
        deadline=time.monotonic()+2.8
        while time.monotonic()<deadline:
            if self.snapshot()[0]!=target:raise RuntimeError("superseded")
            a=self.fx.state()
            code,obs=self.fx.request("GET","/api/obs")
            b=self.fx.state()
            if self.snapshot()[0]!=target:raise RuntimeError("superseded")
            if avaliar_obs_auto(a,obs,b,resposta_ok=code==200,amostras_novas=True)=="sincronizacao_observada":
                return
            if b.get("obs_sync",{}).get("status") in ("falha","desconectado","desativado"):
                raise RuntimeError("not observed")
            time.sleep(.04)
        raise RuntimeError("not observed within budget")

class CombinedTests(unittest.TestCase):
    call=IntegratedRevisionTests.call
    prepare=IntegratedRevisionTests.prepare
    panel=IntegratedRevisionTests.panel
    post=WiringTests.post
    worker=WiringTests.worker
    def setUp(self):
        self.fx=LocalFixture()
        self.addCleanup(self.fx.close)
        self.obs=ConfigurableOBS()
        self.fx.server.obs=self.obs
        self.c=ObsCoordinator(self.fx)
        self.fx.server.obs_coordinator=self.c
        self.backend=CombinedBackend(self.fx,self.c)
        self.cfg=copy.deepcopy(BASE)
        self.route=RouteSession(LOGIN,HOST,lambda:self.cfg,enabled=True)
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
    def manual_setup(self):
        self.fx.store.set_setting("hold",True)
        self.assertEqual(self.post("scene",{"name":"Manual"})[0],200)
    def test_emergency(self):
        p=self.prepare()
        self.assertEqual(self.call("confirmar",p)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_obs_resume_observed(self):
        self.manual_setup()
        self.worker()
        p=self.prepare("obs_automatico")
        self.assertEqual(self.call("confirmar",p)[0],200)
        self.assertEqual(self.obs.scene_name,"Auto")
        self.assertEqual(self.obs.calls,["Manual","Auto"])
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_stale_obs_after_panel_change(self):
        self.manual_setup()
        p=self.prepare("obs_automatico")
        self.assertEqual(self.post("scene",{"name":"Outra"})[0],200)
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertEqual(self.obs.scene_name,"Outra")
        self.assertEqual(self.backend.calls,0)
    def test_stale_emergency_after_obs_change(self):
        p=self.prepare()
        self.assertEqual(self.post("scene",{"name":"Manual"})[0],200)
        self.assertEqual(self.call("confirmar",p)[0],409)
        self.assertFalse(self.fx.store.setting("hold"))
    def test_interposition_after_admission(self):
        self.manual_setup()
        p=self.prepare("obs_automatico")
        self.backend.before_apply=lambda:self.post("scene",{"name":"Outra"})
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertFalse(data["retry_automatically"])
        self.assertEqual(self.fx.server.obs_manual_scene,"Outra")
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_ack_without_worker_is_uncertain(self):
        self.manual_setup()
        p=self.prepare("obs_automatico")
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertFalse(data["retry_automatically"])
        self.assertEqual(self.obs.calls,["Manual"])
        self.assertEqual(self.call("confirmar",p)[0],409)
    def test_obs_without_effect(self):
        self.manual_setup()
        self.obs.ignore=True
        self.worker()
        p=self.prepare("obs_automatico")
        code,data=self.call("confirmar",p)
        self.assertEqual(code,503)
        self.assertFalse(data["retry_automatically"])
        self.assertEqual(self.obs.scene_name,"Manual")
    def test_route_revoked(self):
        self.manual_setup()
        p=self.prepare("obs_automatico")
        self.cfg["AllowFunnel"]={HOST+":8444":True}
        self.assertEqual(self.call("confirmar",p)[0],403)
        self.assertEqual(self.fx.server.obs_manual_scene,"Manual")
        self.assertEqual(self.backend.calls,0)
    def test_concurrent_distinct_commands(self):
        self.assertEqual(self.post("scene",{"name":"Manual"})[0],200)
        p=self.prepare()
        q=self.prepare("obs_automatico")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda b:self.call("confirmar",b)[0],(p,q)))
        # Either emergency succeeds first or OBS resume is admitted without a
        # worker and becomes uncertain. No second command can use old revision.
        self.assertIn(sorted(results),([200,409],[409,503]))
        self.assertEqual(self.backend.calls,1)
if __name__=="__main__":
    unittest.main(verbosity=2)
