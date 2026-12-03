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
            # The OBS process was absent before the BAT. Check its real PID.
            exe=Path(os.environ["KIARA_TEST_OBS_EXE"])
            powershell=str(Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe")
            def obs_pids():
                r=subprocess.run([powershell,"-NoProfile","-Command","Get-Process obs64 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],capture_output=True,text=True,timeout=15)
                return [int(x) for x in r.stdout.split() if x.isdigit()]
            pids=obs_pids()
            assert len(pids)==1,pids
            print("PASS: OBS opened by the unchanged R2 BAT, PID",pids[0],flush=True)
            # The hosted desktop can have no MainWindowHandle. Model an actual
            # OBS interruption by stopping ONLY the exact isolated fixture PID.
            # Wait until OBS has persisted the scene collection before interruption.
            time.sleep(12)
            assert obs_pids()==pids
            r=subprocess.run([powershell,"-NoProfile","-Command",f"$p=Get-Process -Id {pids[0]}; if ($p.Path -ne $env:KIARA_TEST_OBS_EXE) {{ exit 3 }}; Stop-Process -Id $p.Id -Force -ErrorAction Stop; if (-not $p.WaitForExit(15000)) {{ exit 2 }}"],capture_output=True,text=True,timeout=25)
            assert r.returncode==0,"Isolated OBS interruption failed"
            assert not obs_pids()
            deadline=time.monotonic()+30
            while time.monotonic()<deadline:
                if not get("/api/obs")["connected"]:break
                time.sleep(1)
            else:raise AssertionError("disconnect not detected")
            # Reopen normally; R2 deliberately does not reopen an intentionally closed OBS.
            reopened=subprocess.Popen([str(exe),"--portable","--disable-shutdown-check"],cwd=str(exe.parent),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            deadline=time.monotonic()+80
            while time.monotonic()<deadline:
                if reopened.poll() is not None:raise AssertionError("OBS exited during reopen")
                st=get("/api/obs")
                if st["connected"] and st["config"]["port"]==4465:break
                time.sleep(1)
            else:raise AssertionError("R2 did not reconnect to reopened OBS")
            assert reopened.pid!=pids[0]
            assert st["automatic"]["source"]=="pronta"
            rows=client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
            assert len(rows)==1 and rows[0]["sourceName"]==source
            assert client.request("GetInputSettings",{"inputName":source})["inputSettings"]["url"]=="http://127.0.0.1:8815/live"
            print("PASS: OBS closed and reopened; automatic authentication restored without duplicate source",flush=True)
            get("/api/obs/disconnect",{},token)
            time.sleep(14)
            st=get("/api/obs")
            assert st["enabled"] is False and st["connected"] is False
            assert get("/api/state")["hold"]
            assert password not in (root/"config.json").read_text()
            idle(client.request)
            print("PASS: cold launch, actual OBS restart, manual disconnect respected, safety pause retained, no password persisted.")
        finally:
            subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait(timeout=15)
