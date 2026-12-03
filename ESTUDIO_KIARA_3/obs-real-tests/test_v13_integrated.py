"""V13 package + actual OBS portable in isolated CI.
No external polling, real lottery data, operator credentials, or output starts.
NativeControl called directly with a synthetic authorized actor, not physical Android.
"""
import os,sys,tempfile,time,threading,json,zipfile,hashlib,secrets
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError

if os.environ.get("KIARA_OBS_ISOLATED_CI")!="1" or os.environ.get("GITHUB_ACTIONS")!="true":
    raise SystemExit("isolated CI only")
archive=Path(__file__).resolve().parents[1]/"saida_v13/ESTUDIO_KIARA_PC_V13.zip"
assert archive.is_file()
with tempfile.TemporaryDirectory(prefix="kiara-v13-integration-") as directory:
    root=Path(directory)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(root)
    package=root/"ESTUDIO_KIARA_V13"
    sys.path.insert(0,str(package))
    from kiara3.obs import OBS
    from kiara3.obs_setup import idle
    from kiara3.storage import Store
    from kiara3.server import KiaraServer
    from kiara3.build_identity import expected,legacy_guards,PORT,verify_package
    from kiara3.mobile_control import NativeBackend,NativeControl,PREP,CONF
    verify_package(package)
    client=OBS({"host":"127.0.0.1","port":4465})
    client.configure({"password":os.environ["KIARA_TEST_OBS_PASSWORD"]})
    deadline=time.monotonic()+75
    while time.monotonic()<deadline:
        try:
            version=client.request("GetVersion")
            print("OBS real:",version.get("obsVersion"),flush=True)
            break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError("OBS isolated unavailable")
    idle(client.request)
    collection="KIARA-V13-INTEGRATED"
    client.request("CreateSceneCollection",{"sceneCollectionName":collection})
    deadline=time.monotonic()+15
    while time.monotonic()<deadline:
        if client.request("GetSceneCollectionList").get("currentSceneCollectionName")==collection:
            break
        time.sleep(.25)
    else:raise RuntimeError("isolated collection not observed")
    oldscene="Kiara V12 fixture"
    oldsource="Navegador V12 fixture"
    client.request("CreateScene",{"sceneName":oldscene})
    client.request("CreateInput",{"sceneName":oldscene,"inputName":oldsource,"inputKind":"browser_source","inputSettings":{"url":"http://127.0.0.1:8790/live?v=4.2.1","width":1920,"height":1080,"reroute_audio":True},"sceneItemEnabled":True})
    client.request("SetInputMute",{"inputName":oldsource,"inputMuted":True})
    original=client.request("GetSceneList")["scenes"]
    before={s["sceneName"]:client.request("GetSceneItemList",{"sceneName":s["sceneName"]})["sceneItems"] for s in original if s["sceneName"]!=oldscene}
    with legacy_guards():
        store=Store(root/"test.sqlite3")
        server=KiaraServer(("127.0.0.1",PORT),store,{"sources":[]})
        server.release_identity=expected(package,"a"*32)
        server.obs.configure({"port":4465,"password":os.environ["KIARA_TEST_OBS_PASSWORD"]})
        thread=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":.02},daemon=True)
        thread.start()
        def http(path,data=None):
            req=Request(f"http://127.0.0.1:{PORT}"+path,data=None if data is None else json.dumps(data).encode(),headers={"Content-Type":"application/json","X-Kiara-Token":server.token})
            try:
                with urlopen(req,timeout=30) as r:return r.status,json.load(r)
            except HTTPError as e:return e.code,json.load(e)
        try:
            assert http("/healthz")[1]["release"]=="KIARA-PC-V13"
            status,result=http("/api/obs/prepare-output",{"confirm":"PREPARAR KIARA","use_local_config":False})
            assert status==200 and result["verified"] and result["selected"],(status,result)
            assert result["scene"]==oldscene and result["source"]==oldsource and not result["created"],result
            assert client.request("GetInputSettings",{"inputName":oldsource})["inputSettings"]["url"]=="http://127.0.0.1:8813/live"
            assert client.request("GetSceneList")["currentProgramSceneName"]==oldscene
            assert len(client.request("GetSceneItemList",{"sceneName":oldscene})["sceneItems"])==1
            for name,items in before.items():
                assert client.request("GetSceneItemList",{"sceneName":name})["sceneItems"]==items
            actor=secrets.token_urlsafe(32)
            native=NativeControl(NativeBackend(server),lambda t:t==actor)
            native.set_control(True)
            def command(action):
                status,ticket=native.handle(PREP,{"action":action},actor)
                assert status==200,ticket
                status,result=native.handle(CONF,{"action":action,"confirmation":ticket["confirmation"]},actor)
                assert status==200,(status,result)
                assert native.handle(CONF,{"action":action,"confirmation":ticket["confirmation"]},actor)[0]==409
                return result
            assert command("conectar_obs")["effect"]=="conectado"
            assert http("/api/settings",{"key":"hold","value":False})[0]==200
            assert not http("/api/state")[1]["hold"]
            assert command("ativar_emergencia")["status"]=="verificado"
            state=http("/api/state")[1]
            assert state["hold"] and state["presentation"]["phase"]=="emergencia"
            assert state["on_air"]["events"]==[] and state["presentation"]["events"]==[]
            assert command("obs_automatico")["status"]=="verificado"
            assert http("/api/state")[1]["hold"],"automatic scenes released emergency"
            assert http("/api/settings",{"key":"hold","value":False})[0]==200
            state=http("/api/state")[1]
            assert not state["hold"] and state["presentation"]["phase"]!="emergencia"
            idle(client.request)
            print("PASS: packaged V13, real OBS, old URL migrated without duplicate, mobile native contract emergency, automatic scene preserves hold, local release restores normal output state.",flush=True)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)
            store.close()
