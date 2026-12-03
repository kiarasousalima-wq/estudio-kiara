"""Real Windows BAT, local panel, pinned TLS Mobile and real OBS, isolated CI.
No private assets, real operator data or live output."""
import hashlib,http.client,json,os,re,ssl,subprocess,sys,tempfile,time,zipfile
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
assert os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true"
ROOT=Path(__file__).resolve().parent
archive=ROOT/"saida_r2/ESTUDIO_KIARA_RECUPERACAO_R2.zip"
password=os.environ["KIARA_TEST_OBS_PASSWORD"]
# Check the actual candidate module byte identity (the private media ZIP is not uploaded).
expected="2fb9758fc75643a5a5a4eefdddef41bc56cd86b6d3345493254336e93d5730aa"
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
    raw=(root/"kiara3/mobile_control.py").read_bytes()
    assert hashlib.sha256(raw.replace(b"\r\n",b"\n")).hexdigest()==expected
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
            scene=status["scene"]
            original=client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]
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
            assert client.request("GetSceneItemList",{"sceneName":scene})["sceneItems"]==original
            assert local("/api/settings",{"key":"hold","value":False},admin)[0]==200
            assert command("ativar_emergencia")["status"]=="verificado"
            assert https("/operacao/estado",token=token)[1]["hold"] is True
            assert local("/api/obs/scene",{"name":scene},admin)[0]==200
            assert command("obs_automatico")["status"]=="verificado"
            assert https("/operacao/obs",token=token)[1]["obs"]=="automatico"
            assert local("/api/state")[1]["hold"] and not local("/api/state")[1]["publishing"]
            assert local("/api/mobile/revoke",{"confirm":"REVOGAR"},admin)[0]==200
            assert https("/operacao/estado",token=token)[0]==403
            assert local("/api/mobile/stop",{},admin)[0]==200
            assert password not in (root/"config.json").read_text()
            idle(client.request)
            print("PASS: rebuilt R2 BAT, manifest, candidate module hash (LF), clean startup, real OBS, panel HTTP and pinned Mobile HTTPS reconnect, emergency, resume and revoke",flush=True)
        finally:
            subprocess.run(["taskkill.exe","/PID",str(p.pid),"/T","/F"],capture_output=True)
            p.wait(timeout=15)
