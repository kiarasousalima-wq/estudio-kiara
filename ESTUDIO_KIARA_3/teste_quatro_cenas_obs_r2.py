"""Real Windows BAT, local panel, pinned TLS Mobile and real OBS, isolated CI.
No private assets, real operator data or live output."""
import base64,io,hashlib,http.client,json,os,re,ssl,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
ROOT=Path(__file__).resolve().parent
archive=ROOT/"saida_r2/ESTUDIO_KIARA_RECUPERACAO_R2.zip"
password=os.environ["KIARA_TEST_OBS_PASSWORD"]
with tempfile.TemporaryDirectory(prefix="Kiara R2 final BAT ") as d:
    d=Path(d)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(d)
    root=d/"ESTUDIO_KIARA_RECUPERACAO_R2"
    assert not (root/"dados").exists()
    sys.path.insert(0,str(root))
    from kiara3.build_identity import verify_package
    from kiara3.obs import OBS
    from kiara3.obs_setup import idle
    verify_package(root)
    from kiara3.obs_four import SCENES,SOURCE
    cfg=json.loads((root/"config.json").read_text(encoding="utf-8"))
    cfg["obs"]["scene_map"]=dict.fromkeys(SCENES,"Cena 2")
    (root/"config.json").write_text(json.dumps(cfg),encoding="utf-8")
    client=OBS({"port":4465});client.configure({"password":password})
    deadline=time.monotonic()+90
    while time.monotonic()<deadline:
        if client.status().get("connected"):break
        time.sleep(1)
    else:raise RuntimeError("OBS fixture not available")
    idle(client.request)
    client.request("CreateScene",{"sceneName":"Cena 2"})
    client.request("CreateScene",{"sceneName":"KIARA - AO VIVO"})
    client.request("CreateInput",{"sceneName":"KIARA - AO VIVO","inputName":"KIARA - Navegador","inputKind":"browser_source","inputSettings":{"url":"http://127.0.0.1:8815/live","width":1920,"height":1080},"sceneItemEnabled":True})
    client.request("SetInputMute",{"inputName":"KIARA - Navegador","inputMuted":True})
    client.request("SetCurrentProgramScene",{"sceneName":"Cena 2"})
    def stable_items(rows):
        # OBS browser sources acquire sourceWidth/Height and calculated width/height
        # asynchronously. Compare every configured property and item identity.
        stable=[]
        for row in rows:
            item=dict(row)
            transform=dict(item.get("sceneItemTransform",{}))
            for key in ("sourceWidth","sourceHeight","width","height"):
                transform.pop(key,None)
            item["sceneItemTransform"]=transform
            stable.append(item)
        return stable
    legacy=stable_items(client.request("GetSceneItemList",{"sceneName":"KIARA - AO VIVO"})["sceneItems"])
    legacy_settings=client.request("GetInputSettings",{"inputName":"KIARA - Navegador"})
    env={**os.environ,"APPDATA":os.environ["KIARA_OBS_TEST_CONFIG_ROOT"],
         "PATH":str(Path(os.environ["SystemRoot"])/"System32"),"PYTHONHOME":"invalid","PYTHONPATH":"invalid"}
    env.pop("KIARA_OBS_PASSWORD",None)
    cmd=str(Path(os.environ["SystemRoot"])/"System32/cmd.exe")
    log=d/"launcher.log"
    with log.open("wb") as stream:
        p=subprocess.Popen([cmd,"/d","/c","ABRIR_KIARA_R2.bat","--offline","--obs-auto-only","--no-browser"],cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
        try:
            base="http://127.0.0.1:8815"
            def local(path,body=None,token=None):
                req=Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json",**({"X-Kiara-Token":token} if token else {})})
                try:
                    with urlopen(req,timeout=30) as r:return r.status,json.load(r)
                except HTTPError as e:return e.code,json.load(e)
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                if p.poll() is not None:raise RuntimeError("BAT exited before readiness")
                try:
                    status=local("/api/obs")[1]
                    if status["connected"] and status["automatic"]["source"]=="pronta":break
                except (OSError,ValueError,KeyError):pass
                time.sleep(1)
            else:raise RuntimeError("BAT/OBS preparation not confirmed")
            assert local("/healthz")[1]["release"]=="KIARA-PC-RECUPERACAO-R2"
            with urlopen(base+"/painel",timeout=5) as r:html=r.read().decode()
            admin=re.search(r'window\.KIARA_TOKEN\s*=\s*["\']([^"\']+)["\']',html).group(1)
            with urlopen(base+"/live",timeout=5) as r:assert r.status==200
            state=local("/api/state")[1]
            assert state["hold"] and not state["publishing"]
            client=OBS({"port":4465});client.configure({"password":password})
            idle(client.request)
            assert status["config"]["scene_map"]==SCENES,status
            assert set(SCENES.values()).issubset(status["scenes"])
            assert status["scene"]==SCENES["emergencia"]
            scene=status["scene"]
            assert "Cena 2" in status["scenes"]
            def check_composition():
                for name in SCENES.values():
                    items=client.request("GetSceneItemList",{"sceneName":name})["sceneItems"]
                    assert len(items)==1 and items[0]["sourceName"]==SOURCE and items[0]["sceneItemEnabled"] is True
                assert stable_items(client.request("GetSceneItemList",{"sceneName":"KIARA - AO VIVO"})["sceneItems"])==legacy
                assert client.request("GetInputSettings",{"inputName":"KIARA - Navegador"})==legacy_settings
                assert len([i for i in client.request("GetInputList")["inputs"] if i["inputName"]==SOURCE])==1
            check_composition()
            assert local("/api/obs/prepare-output",{"confirm":"PREPARAR KIARA","use_local_config":True},admin)[0]==200
            check_composition()
            assert local("/api/obs/config",{"scene_map":dict.fromkeys(SCENES,"Cena 2")},admin)[0]==400
            original=stable_items(client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"])
            assert len(original)==1
            source=original[0]["sourceName"]
            assert client.request("GetInputSettings",{"inputName":source})["inputSettings"]["url"]==base+"/live"
            assert local("/api/mobile/start",{},admin)[1]["active"]
            payload=local("/api/mobile/pair",{},admin)[1]["pairing"]
            kind,host,port,fingerprint,code=payload.split("|")
            assert kind=="KIARA2" and int(port)==18796
            def https(path,body=None,token=None):
                ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ctx.check_hostname=False;ctx.verify_mode=ssl.CERT_NONE
                ctx.minimum_version=ssl.TLSVersion.TLSv1_2
                conn=http.client.HTTPSConnection(host,int(port),context=ctx,timeout=30)
                try:
                    conn.connect()
                    assert hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest()==fingerprint
                    headers={"Content-Type":"application/json"}
                    if token:headers["Authorization"]="Bearer "+token
                    conn.request("GET" if body is None else "POST",path,None if body is None else json.dumps(body),headers)
                    response=conn.getresponse()
                    return response.status,json.loads(response.read())
                finally:conn.close()
            assert https("/operacao/estado")[0]==403
            st,paired=https("/operacao/parear",{"pairing":code})
            assert st==200
            token=paired["token"]
            assert https("/operacao/parear",{"pairing":code})[0]==403
            assert https("/operacao/preparar",{"action":"conectar_obs"},token)[0]==404
            assert local("/api/mobile/enable",{"confirm":"OPERACAO REAL"},admin)[1]["enabled"]
            def command(action):
                st,ticket=https("/operacao/preparar",{"action":action},token)
                assert st==200,(action,st)
                body={"action":action,"confirmation":ticket["confirmation"]}
                st,result=https("/operacao/confirmar",body,token)
                assert st==200,(action,st,result)
                assert https("/operacao/confirmar",body,token)[0]==409
                assert password not in json.dumps(result)
                return result
            assert local("/api/obs/disconnect",{},admin)[0]==200
            assert local("/api/obs/config",{"port":4455},admin)[0]==200
            assert not local("/api/obs")[1]["connected"]
            assert command("conectar_obs")["effect"]=="conectado"
            assert local("/api/obs")[1]["config"]["port"]==4465
            assert stable_items(client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"])==original
            assert "desativar_emergencia" in https("/operacao/estado",token=token)[1]["actions"]
            def wait_phase(phase):
                deadline=time.monotonic()+20
                while time.monotonic()<deadline:
                    actual=local("/api/obs")[1]
                    if actual.get("scene")==SCENES[phase] and https("/operacao/obs",token=token)[1]["obs"]=="automatico":
                        return
                    time.sleep(.3)
                raise AssertionError(("phase not confirmed",phase,actual.get("scene")))
            # Rendered output, not only scene name. Only synthetic fixture data.
            from PIL import Image,ImageChops,ImageStat
            evidence=ROOT/"obs-render-evidence"
            evidence.mkdir(exist_ok=True)
            captures={}
            def capture(phase):
                deadline=time.monotonic()+30
                while time.monotonic()<deadline:
                    try:
                        data=client.request("GetSourceScreenshot",{"sourceName":SCENES[phase],"imageFormat":"png","imageWidth":960,"imageHeight":540})["imageData"]
                        raw=base64.b64decode(data.split(",",1)[1],validate=True)
                        im=Image.open(io.BytesIO(raw)).convert("RGB")
                        assert im.size==(960,540)
                        # Focus on central scene, excluding header/date/clock.
                        crop=im.crop((160,105,900,465))
                        if max(ImageStat.Stat(crop).stddev)>12:
                            captures[phase]=crop
                            (evidence/(phase+".png")).write_bytes(raw)
                            print("RENDER CAPTURE",phase,im.size,flush=True)
                            return
                    except Exception as exc:
                        last=type(exc).__name__
                    time.sleep(1)
                raise AssertionError("No nonblank render for "+phase)
            def wait_capture(phase):
                wait_phase(phase)
                # Browser polls once per second; allow the phase update and video decode.
                time.sleep(4)
                capture(phase)
            for mode,phase in (("waiting","espera"),("results","resultados"),("closed","encerrada")):
                assert local("/api/screen",{"mode":mode},admin)[0]==200
                assert command("desativar_emergencia")["status"]=="verificado"
                wait_capture(phase)
                assert not local("/api/state")[1]["hold"]
                assert command("ativar_emergencia")["status"]=="verificado"
                wait_capture("emergencia")
                assert https("/operacao/estado",token=token)[1]["hold"] is True
                assert local("/api/obs/scene",{"name":SCENES[phase]},admin)[0]==400
                assert command("obs_automatico")["status"]=="verificado"
                assert local("/api/state")[1]["hold"] and not local("/api/state")[1]["publishing"]
                check_composition()
                print("PASS phase, emergency, safe resume:",phase,flush=True)
            assert set(captures)==set(SCENES)
            for a,b in (("espera","resultados"),("espera","emergencia"),("resultados","emergencia"),("encerrada","emergencia"),("encerrada","resultados"),("espera","encerrada")):
                diff=ImageStat.Stat(ImageChops.difference(captures[a],captures[b])).mean
                assert sum(diff)/3>2.0,("scene crops indistinguishable",a,b,diff)
                print("RENDER distinct",a,b,round(sum(diff)/3,2),flush=True)
            assert local("/api/screen",{"mode":"waiting"},admin)[0]==200
            assert local("/api/settings",{"key":"hold","value":False},admin)[0]==200
            wait_phase("espera")
            assert local("/api/obs/scene",{"name":SCENES["resultados"]},admin)[0]==200
            assert local("/api/state")[1]["screen_mode"]=="results"
            assert command("obs_automatico")["status"]=="verificado"
            wait_phase("resultados")
            assert command("ativar_emergencia")["status"]=="verificado"
            wait_phase("emergencia")
            check_composition()
            # A foreign composition referencing the managed source must block
            # re-preparation without altering either composition.
            foreign_id=client.request("CreateSceneItem",{"sceneName":"Cena 2","sourceName":SOURCE,"sceneItemEnabled":True})["sceneItemId"]
            foreign=stable_items(client.request("GetSceneItemList",{"sceneName":"Cena 2"})["sceneItems"])
            assert local("/api/obs/prepare-output",{"confirm":"PREPARAR KIARA","use_local_config":True},admin)[0]==400
            assert stable_items(client.request("GetSceneItemList",{"sceneName":"Cena 2"})["sceneItems"])==foreign
            check_composition()
            client.request("RemoveSceneItem",{"sceneName":"Cena 2","sceneItemId":foreign_id})
            print("PASS foreign composition collision rejected, unchanged",flush=True)
            assert local("/api/mobile/revoke",{"confirm":"REVOGAR"},admin)[0]==200
            assert https("/operacao/estado",token=token)[0]==403
            assert local("/api/mobile/stop",{},admin)[0]==200
            assert password not in (root/"config.json").read_text()
            idle(client.request)
            print("PASS: four physical scenes, legacy map repair, repeat preparation, three emergency cycles, PC/APK sync and revocation",flush=True)
        finally:
            subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait(timeout=15)
