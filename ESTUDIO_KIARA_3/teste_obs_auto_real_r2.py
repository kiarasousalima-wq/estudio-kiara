"""Use actual Windows BAT against authenticated real OBS. No publishing or external feeds."""
import os,sys,tempfile,zipfile,subprocess,time,json,re,hashlib
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parent
archive=ROOT/"saida_r2/ESTUDIO_KIARA_RECUPERACAO_R2.zip"
assert os.environ.get("GITHUB_ACTIONS")=="true"
with tempfile.TemporaryDirectory(prefix="Kiara OBS Auto R2 ") as d:
    d=Path(d)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(d)
    root=d/"ESTUDIO_KIARA_RECUPERACAO_R2"
    assert not (root/"dados").exists()
    obsroot=Path(os.environ["KIARA_OBS_TEST_CONFIG_ROOT"])
    password=os.environ["KIARA_TEST_OBS_PASSWORD"]
    # Real portable OBS uses this INI. Supply the same standard user layout to R2.
    env={**os.environ,"APPDATA":str(obsroot),"PATH":str(Path(os.environ["SystemRoot"])/"System32"),"PYTHONHOME":"invalid","PYTHONPATH":"invalid"}
    env.pop("KIARA_OBS_PASSWORD",None)
    cmd=str(Path(os.environ["SystemRoot"])/"System32/cmd.exe")
    log=d/"run.log"
    with log.open("wb") as stream:
        p=subprocess.Popen([cmd,"/d","/c","ABRIR_KIARA_R2.bat","--offline","--obs-auto-only","--no-browser"],cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            def get(path,body=None,token=None):
                req=Request("http://127.0.0.1:8815"+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json",**({"X-Kiara-Token":token} if token else {})})
                with urlopen(req,timeout=12) as r:return json.load(r)
            deadline=time.monotonic()+100
            while time.monotonic()<deadline:
                if p.poll() is not None:raise RuntimeError(log.read_text(encoding="utf-8",errors="replace"))
                try:
                    st=get("/api/obs")
                    if st["connected"] and st["automatic"]["source"]=="pronta":break
                except OSError:pass
                time.sleep(1)
            else:raise RuntimeError("Automatic authenticated connection/scene not confirmed: "+str(st if 'st' in locals() else {}))
            assert st["config"]["port"]==4465 and st["streaming"] is False
            assert password not in json.dumps(st)
            with urlopen("http://127.0.0.1:8815/painel",timeout=3) as r:html=r.read().decode()
            token=re.search(r'window\.KIARA_TOKEN\s*=\s*["\']([^"\']+)["\']',html).group(1)
            state=get("/api/state")
            assert state["hold"] and not state["publishing"]
            assert get("/healthz")["release"]=="KIARA-PC-RECUPERACAO-R2"
            # Verify actual OBS browser input independently through the authenticated client.
            sys.path.insert(0,str(root))
            from kiara3.obs import OBS
            from kiara3.obs_setup import idle
            client=OBS({"port":4465});client.configure({"password":password})
            idle(client.request)
            scene=st["scene"]
            rows=client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
            assert len(rows)==1
            source=rows[0]["sourceName"]
            assert client.request("GetInputSettings",{"inputName":source})["inputSettings"]["url"]=="http://127.0.0.1:8815/live"
            # Force stale local configuration via manual config, then let the worker
            # authenticate anew from the actual OBS INI without a password request.
            get("/api/obs/config",{"port":4466},token)
            deadline=time.monotonic()+50
            while time.monotonic()<deadline:
                st=get("/api/obs")
                if st["connected"] and st["config"]["port"]==4465:break
                time.sleep(1)
            else:raise AssertionError("automatic recovery did not restore correct port")
            get("/api/obs/disconnect",{},token)
            time.sleep(14)
            st=get("/api/obs")
            assert st["enabled"] is False and st["connected"] is False
            assert get("/api/state")["hold"]
            assert password not in (root/"config.json").read_text()
            idle(client.request)
            print("PASS: actual BAT, authenticated real OBS auto-discovery, verified source URL, automatic recovery, manual disconnect respected, safety pause retained, no password persisted.")
        finally:
            subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait(timeout=15)
