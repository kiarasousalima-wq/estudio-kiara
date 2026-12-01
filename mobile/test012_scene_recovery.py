"""Regression for the operator's actual scene rejection, Windows portable only."""
import contextlib,io,json,os,sys,time,tempfile
from pathlib import Path
from isolated_candidate import Candidate
from lan_homologation012 import run_server,recover_local_manual,disposable_root,close_owned_candidate
from test011_windows_obs import call,host_ip
from test054416_real_obs import MANUAL,AUTO,COLLECTION,require_inactive
from native_tls_lab import PREP,CONF

def wait_collection(obs,name):
    end=time.monotonic()+10
    while time.monotonic()<end:
        if obs.request("GetSceneCollectionList").get("currentSceneCollectionName")==name:return
        time.sleep(.25)
    raise AssertionError("collection not observed")

def main():
    assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
    checks=[]
    def passed(name):checks.append(name);print("PASS:",name,flush=True)
    try:
        with disposable_root() as root:
            c=Candidate(root,Path(sys.argv[1]).resolve())
            try:
                with tempfile.TemporaryDirectory() as identity,run_server(Path(identity),c,host_ip()) as s:
                    obs=c.obs
                    code,reply=call(s,"/ensaio/parear",{"pairing":s.new_payload().split("|")[-1]})
                    assert code==200
                    token=reply["token"]
                    s.set_control(True)
                    code,reply=call(s,PREP,{"action":"obs_automatico"},token)
                    assert code==200
                    ticket={"action":"obs_automatico","confirmation":reply["confirmation"]}
                    # Reproduce clicking an unrelated scene in the owned test collection.
                    name="KIARA-CENA-FORA-DO-TESTE"
                    obs.request("CreateScene",{"sceneName":name})
                    obs.request("SetCurrentProgramScene",{"sceneName":name})
                    captured=io.StringIO()
                    with contextlib.redirect_stdout(captured):
                        for _ in range(6):assert obs.status()["connected"] is False
                    assert captured.getvalue().count("cena fora do teste")<=1
                    assert obs.request("GetSceneList")["currentProgramSceneName"]==name
                    try:obs.scene(AUTO)
                    except RuntimeError:pass
                    else:raise AssertionError("normal remote path permitted unexpected scene")
                    passed("unexpected scene reproduced; normal guard still denies, no log flood")
                    assert recover_local_manual(s,c)
                    assert obs.status()["scene"]==MANUAL
                    assert not s.control_enabled
                    assert call(s,CONF,ticket,token)[0]==404
                    s.set_control(True)
                    assert call(s,CONF,ticket,token)[0]==409
                    passed("local recovery verified; old tickets invalidated")
                    code,reply=call(s,PREP,{"action":"obs_automatico"},token)
                    assert code==200
                    assert call(s,CONF,{"action":"obs_automatico","confirmation":reply["confirmation"]},token)==(200,{"status":"verificado"})
                    assert obs.status()["scene"]==AUTO
                    passed("fresh authorized automatic command observed")
                    other="KIARA-COLECAO-FORA-DO-TESTE"
                    obs.request("CreateSceneCollection",{"sceneCollectionName":other})
                    wait_collection(obs,other)
                    try:recover_local_manual(s,c)
                    except RuntimeError:pass
                    else:raise AssertionError("wrong collection accepted")
                    assert not s.control_enabled
                    assert obs.request("GetSceneCollectionList")["currentSceneCollectionName"]==other
                    obs.request("SetCurrentSceneCollection",{"sceneCollectionName":COLLECTION})
                    wait_collection(obs,COLLECTION)
                    assert recover_local_manual(s,c)
                    ws=obs._connect()
                    try:require_inactive(obs,ws)
                    finally:obs._close(ws)
                    passed("wrong collection denied, recovery only within test collection, outputs inactive")
            finally:close_owned_candidate(c,root)
            assert c.process.poll() is not None
            passed("owned OBS closed")
    finally:
        Path("scene-recovery-report.json").write_text(json.dumps({"checks_passed":checks,"total_expected":5,"windows_ci":True,"physical_pc":False,"apk_changed":False},indent=2))
if __name__=="__main__":main()
