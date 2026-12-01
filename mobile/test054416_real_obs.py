"""CI-only real OBS smoke test. No installed operator desktop or Tailscale.
Run exclusively in the disposable OBS instance launched by the workflow.
"""
import os
import time
import unittest
from kiara3.obs import OBS
import test054412_combined_session as combined

PORT=4465
COLLECTION="KIARA-HOMOLOGACAO"
MANUAL="KIARA-TESTE-MANUAL"
AUTO="KIARA-TESTE-AUTO"

def new_client():
    if os.environ.get("KIARA_OBS_ISOLATED_CI")!="1" or os.environ.get("GITHUB_ACTIONS")!="true":
        raise RuntimeError("isolated CI only")
    obs=OBS({"host":"127.0.0.1","port":PORT})
    obs.configure({"password":os.environ["KIARA_TEST_OBS_PASSWORD"]})
    return obs

def prepare_isolated_obs():
    client=new_client()
    deadline=time.monotonic()+75
    while time.monotonic()<deadline:
        try:
            version=client.request("GetVersion")
            print("OBS real:",version.get("obsVersion"),"WebSocket:",version.get("obsWebSocketVersion"),flush=True)
            break
        except Exception:
            time.sleep(1)
    else:raise RuntimeError("OBS isolated instance unavailable")
    if client.request("GetStreamStatus").get("outputActive") is not False:
        raise RuntimeError("stream active")
    if client.request("GetRecordStatus").get("outputActive") is not False:
        raise RuntimeError("record active")
    names=client.request("GetSceneCollectionList").get("sceneCollections",[])
    if COLLECTION not in names:
        client.request("CreateSceneCollection",{"sceneCollectionName":COLLECTION})
    else:client.request("SetCurrentSceneCollection",{"sceneCollectionName":COLLECTION})
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        try:
            if client.request("GetSceneCollectionList").get("currentSceneCollectionName")==COLLECTION:break
        except Exception:pass
        time.sleep(.25)
    else:raise RuntimeError("collection not ready")
    scenes=client.request("GetSceneList")["scenes"]
    for name in (MANUAL,AUTO):
        if name not in [s["sceneName"] for s in scenes]:
            client.request("CreateScene",{"sceneName":name})
    client.scene(MANUAL)
    return client

def require_inactive(client, ws):
    # Only the isolated OBS/WebSocket version used by this CI is permitted
    # to classify code 604 for the two optional output types as unavailable.
    version=client._exchange(ws,"GetVersion").get("obsWebSocketVersion")
    for name in ("GetStreamStatus","GetRecordStatus","GetReplayBufferStatus","GetVirtualCamStatus"):
        try:
            reply=client._exchange(ws,name)
        except RuntimeError as exc:
            if (version=="5.3.4" and name in ("GetReplayBufferStatus","GetVirtualCamStatus")
                    and str(exc)==f"OBS recusou o comando {name} (código 604). Confira a cena e as permissões no OBS."):
                seen=getattr(client,"_optional_output_notices",set())
                if name not in seen:
                    seen.add(name)
                    client._optional_output_notices=seen
                    print("OBS de ensaio: recurso opcional indisponivel:",name,flush=True)
                continue
            raise
        if reply.get("outputActive") is not False:
            raise RuntimeError("active or unknown output: "+name)
    outputs=client._exchange(ws,"GetOutputList").get("outputs")
    if not isinstance(outputs,list):
        raise RuntimeError("output list invalid")
    for output in outputs:
        if not isinstance(output,dict) or not isinstance(output.get("outputName"),str):
            raise RuntimeError("invalid output")
        if client._exchange(ws,"GetOutputStatus",{"outputName":output["outputName"]}).get("outputActive") is not False:
            raise RuntimeError("listed output active or unknown")

class GuardedOBS(OBS):
    """Only permitted scenes in a fixed isolated CI collection. No output control."""
    def __init__(self):
        original=new_client()
        super().__init__({"host":"127.0.0.1","port":PORT,"scene_map":{
            phase:AUTO for phase in ("espera","resultados","emergencia","encerrada")}})
        self.configure({"password":os.environ["KIARA_TEST_OBS_PASSWORD"]})
    def check(self,ws):
        if self.config["url"]!=f"ws://127.0.0.1:{PORT}":
            raise RuntimeError("wrong OBS port")
        if self._exchange(ws,"GetSceneCollectionList").get("currentSceneCollectionName")!=COLLECTION:
            raise RuntimeError("wrong OBS collection")
        require_inactive(self,ws)
        scenes=self._exchange(ws,"GetSceneList")
        if not {MANUAL,AUTO}.issubset({x.get("sceneName") for x in scenes.get("scenes",[])}):
            raise RuntimeError("test scenes absent")
        if scenes.get("currentProgramSceneName") not in (MANUAL,AUTO):
            raise RuntimeError("unexpected program scene")
        return scenes
    def status(self):
        with self._lock:
            ws=None
            try:
                if self.config["url"]!=f"ws://127.0.0.1:{PORT}":raise RuntimeError("wrong port")
                ws=self._connect()
                scenes=self.check(ws)
                return {"connected":True,"scene":scenes["currentProgramSceneName"],"streaming":False}
            except Exception as exc:
                print("Guard rejected:",self._safe_error(exc),flush=True)
                return {"connected":False,"scene":None,"streaming":False}
            finally:self._close(ws)
    def scene(self,name):
        if name not in (MANUAL,AUTO):raise RuntimeError("scene outside test")
        with self._lock:
            ws=None
            try:
                if self.config["url"]!=f"ws://127.0.0.1:{PORT}":raise RuntimeError("wrong port")
                ws=self._connect()
                self.check(ws)
                self._exchange(ws,"SetCurrentProgramScene",{"sceneName":name})
                if self.check(ws).get("currentProgramSceneName")!=name:raise RuntimeError("not observed")
            finally:self._close(ws)

class RealObsSmoke(unittest.TestCase):
    # Reuse the previously verified fixture HTTP/session helpers, not its tests.
    setUp=combined.CombinedTests.setUp
    call=combined.CombinedTests.call
    prepare=combined.CombinedTests.prepare
    panel=combined.CombinedTests.panel
    post=combined.CombinedTests.post
    def start_worker(self):
        import threading
        t=threading.Thread(target=self.fx.server._sync_scenes,daemon=True)
        t.start()
        def stop():
            self.fx.server.stop_event.set()
            t.join(8)
            if t.is_alive():raise RuntimeError("worker did not stop")
        self.addCleanup(stop)
    def test_real_obs_remote_control(self):
        raw=prepare_isolated_obs()
        self.fx.server.obs=GuardedOBS()
        self.assertTrue(self.fx.server.obs.status()["connected"])
        self.assertEqual(self.post("scene",{"name":MANUAL})[0],200)
        emergency=self.prepare()
        self.assertEqual(self.call("confirmar",emergency)[0],200)
        self.assertTrue(self.fx.store.setting("hold"))
        self.start_worker()
        ticket=self.prepare("obs_automatico")
        code,reply=self.call("confirmar",ticket)
        self.assertEqual(code,200,reply)
        self.assertEqual(raw.request("GetSceneList")["currentProgramSceneName"],AUTO)
        self.assertEqual(self.call("confirmar",ticket)[0],409)
        ws=raw._connect()
        try:require_inactive(raw,ws)
        finally:raw._close(ws)
        self.assertEqual(self.post("scene",{"name":MANUAL})[0],200)
        self.assertEqual(raw.request("GetSceneList")["currentProgramSceneName"],MANUAL)
        with self.assertRaises(RuntimeError):
            self.fx.server.obs.scene("Outside")
        print("PASS: original OBS WebSocket client changed real isolated scene; no outputs active",flush=True)

if __name__=="__main__":
    unittest.main(verbosity=2)
